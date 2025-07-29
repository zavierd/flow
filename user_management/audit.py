"""
审计日志查询和分析工具
提供审计日志的查询、统计和分析功能
"""

from django.db.models import Count, Q, Min, Max
from django.utils import timezone
from django.contrib.auth.models import User
from datetime import datetime, timedelta
import json

from .models import AuditLog, Role


class AuditLogAnalyzer:
    """
    审计日志分析器
    提供各种审计日志分析功能
    """
    
    def __init__(self):
        self.queryset = AuditLog.objects.all()
    
    def filter_by_date_range(self, start_date=None, end_date=None):
        """按日期范围过滤"""
        if start_date:
            self.queryset = self.queryset.filter(timestamp__gte=start_date)
        if end_date:
            self.queryset = self.queryset.filter(timestamp__lte=end_date)
        return self
    
    def filter_by_user(self, user):
        """按用户过滤"""
        if user:
            self.queryset = self.queryset.filter(operator=user)
        return self
    
    def filter_by_action_type(self, action_types):
        """按操作类型过滤"""
        if action_types:
            if isinstance(action_types, str):
                action_types = [action_types]
            self.queryset = self.queryset.filter(action_type__in=action_types)
        return self
    
    def filter_by_ip(self, ip_address):
        """按IP地址过滤"""
        if ip_address:
            self.queryset = self.queryset.filter(ip_address=ip_address)
        return self
    
    def get_action_statistics(self):
        """获取操作统计"""
        stats = self.queryset.values('action_type').annotate(
            count=Count('id')
        ).order_by('-count')
        
        return {
            'total_actions': self.queryset.count(),
            'action_breakdown': list(stats),
            'unique_action_types': len(stats)
        }
    
    def get_user_activity_stats(self):
        """获取用户活动统计"""
        stats = self.queryset.filter(operator__isnull=False).values(
            'operator__username'
        ).annotate(
            count=Count('id')
        ).order_by('-count')
        
        return {
            'total_user_actions': self.queryset.filter(operator__isnull=False).count(),
            'active_users': len(stats),
            'top_users': list(stats[:10])
        }
    
    def get_time_distribution(self, period='hour'):
        """获取时间分布统计"""
        if period == 'hour':
            # 按小时统计
            stats = {}
            for log in self.queryset:
                hour = log.timestamp.hour
                stats[hour] = stats.get(hour, 0) + 1
        elif period == 'day':
            # 按天统计
            stats = {}
            for log in self.queryset:
                day = log.timestamp.strftime('%Y-%m-%d')
                stats[day] = stats.get(day, 0) + 1
        elif period == 'weekday':
            # 按星期统计
            stats = {}
            weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            for log in self.queryset:
                weekday = weekdays[log.timestamp.weekday()]
                stats[weekday] = stats.get(weekday, 0) + 1
        
        return stats
    
    def get_security_events(self):
        """获取安全事件"""
        security_actions = [
            'user_login_failed',
            'permission_denied',
            'delete_user',
            'delete_role',
            'assign_object_permission',
            'remove_object_permission'
        ]
        
        security_logs = self.queryset.filter(action_type__in=security_actions)
        
        return {
            'total_security_events': security_logs.count(),
            'failed_logins': security_logs.filter(action_type='user_login_failed').count(),
            'permission_denials': security_logs.filter(action_type='permission_denied').count(),
            'critical_operations': security_logs.filter(
                action_type__in=['delete_user', 'delete_role']
            ).count(),
            'recent_events': list(security_logs.order_by('-timestamp')[:10].values(
                'timestamp', 'action_type', 'operator__username', 'description', 'ip_address'
            ))
        }
    
    def get_ip_statistics(self):
        """获取IP地址统计"""
        stats = self.queryset.exclude(ip_address='').values('ip_address').annotate(
            count=Count('id')
        ).order_by('-count')
        
        return {
            'unique_ips': len(stats),
            'top_ips': list(stats[:10])
        }
    
    def detect_anomalies(self):
        """检测异常活动"""
        anomalies = []
        
        # 检测频繁失败登录
        failed_logins = self.queryset.filter(
            action_type='user_login_failed',
            timestamp__gte=timezone.now() - timedelta(hours=1)
        ).values('ip_address').annotate(count=Count('id')).filter(count__gte=5)
        
        for item in failed_logins:
            anomalies.append({
                'type': 'frequent_failed_logins',
                'description': f'IP {item["ip_address"]} 在1小时内失败登录 {item["count"]} 次',
                'severity': 'high',
                'ip_address': item['ip_address'],
                'count': item['count']
            })
        
        # 检测异常权限操作
        permission_ops = self.queryset.filter(
            action_type__in=['assign_permission', 'remove_permission'],
            timestamp__gte=timezone.now() - timedelta(hours=1)
        ).values('operator__username').annotate(count=Count('id')).filter(count__gte=10)
        
        for item in permission_ops:
            anomalies.append({
                'type': 'excessive_permission_changes',
                'description': f'用户 {item["operator__username"]} 在1小时内进行了 {item["count"]} 次权限操作',
                'severity': 'medium',
                'username': item['operator__username'],
                'count': item['count']
            })
        
        # 检测深夜操作
        night_ops = self.queryset.filter(
            timestamp__time__gte=datetime.strptime('23:00', '%H:%M').time(),
            timestamp__time__lte=datetime.strptime('06:00', '%H:%M').time(),
            timestamp__gte=timezone.now() - timedelta(days=1)
        ).exclude(action_type__in=['user_login', 'user_logout'])
        
        if night_ops.count() > 0:
            anomalies.append({
                'type': 'night_operations',
                'description': f'检测到 {night_ops.count()} 次深夜操作',
                'severity': 'low',
                'count': night_ops.count()
            })
        
        return anomalies
    
    def generate_report(self, report_type='summary'):
        """生成审计报告"""
        if report_type == 'summary':
            return self._generate_summary_report()
        elif report_type == 'security':
            return self._generate_security_report()
        elif report_type == 'user_activity':
            return self._generate_user_activity_report()
        elif report_type == 'detailed':
            return self._generate_detailed_report()
    
    def _generate_summary_report(self):
        """生成摘要报告"""
        return {
            'report_type': 'summary',
            'generated_at': timezone.now().isoformat(),
            'period': {
                'start': self.queryset.aggregate(min_time=Min('timestamp'))['min_time'],
                'end': self.queryset.aggregate(max_time=Max('timestamp'))['max_time']
            },
            'action_stats': self.get_action_statistics(),
            'user_stats': self.get_user_activity_stats(),
            'security_events': self.get_security_events(),
            'anomalies': self.detect_anomalies()
        }
    
    def _generate_security_report(self):
        """生成安全报告"""
        return {
            'report_type': 'security',
            'generated_at': timezone.now().isoformat(),
            'security_events': self.get_security_events(),
            'ip_statistics': self.get_ip_statistics(),
            'anomalies': self.detect_anomalies(),
            'recommendations': self._get_security_recommendations()
        }
    
    def _generate_user_activity_report(self):
        """生成用户活动报告"""
        return {
            'report_type': 'user_activity',
            'generated_at': timezone.now().isoformat(),
            'user_stats': self.get_user_activity_stats(),
            'time_distribution': {
                'hourly': self.get_time_distribution('hour'),
                'daily': self.get_time_distribution('day'),
                'weekday': self.get_time_distribution('weekday')
            },
            'top_actions_by_user': self._get_top_actions_by_user()
        }
    
    def _generate_detailed_report(self):
        """生成详细报告"""
        return {
            'report_type': 'detailed',
            'generated_at': timezone.now().isoformat(),
            'summary': self._generate_summary_report(),
            'detailed_logs': list(self.queryset.order_by('-timestamp')[:100].values(
                'timestamp', 'action_type', 'operator__username', 
                'target_user__username', 'target_role__group__name',
                'description', 'ip_address'
            ))
        }
    
    def _get_security_recommendations(self):
        """获取安全建议"""
        recommendations = []
        
        # 检查失败登录
        failed_logins = self.queryset.filter(action_type='user_login_failed').count()
        if failed_logins > 10:
            recommendations.append({
                'type': 'security',
                'priority': 'high',
                'message': f'检测到 {failed_logins} 次登录失败，建议启用账户锁定机制'
            })
        
        # 检查权限拒绝
        permission_denials = self.queryset.filter(action_type='permission_denied').count()
        if permission_denials > 20:
            recommendations.append({
                'type': 'access_control',
                'priority': 'medium',
                'message': f'检测到 {permission_denials} 次权限拒绝，建议检查权限配置'
            })
        
        # 检查超级用户活动
        superuser_actions = self.queryset.filter(
            operator__is_superuser=True
        ).exclude(action_type__in=['user_login', 'user_logout']).count()
        
        if superuser_actions > 50:
            recommendations.append({
                'type': 'privilege_management',
                'priority': 'medium',
                'message': f'超级用户进行了 {superuser_actions} 次操作，建议使用普通管理员账户'
            })
        
        return recommendations
    
    def _get_top_actions_by_user(self):
        """获取用户操作排行"""
        users = User.objects.filter(auditlog_operator__isnull=False).distinct()
        user_actions = []
        
        for user in users:
            user_logs = self.queryset.filter(operator=user)
            action_stats = user_logs.values('action_type').annotate(
                count=Count('id')
            ).order_by('-count')
            
            user_actions.append({
                'username': user.username,
                'total_actions': user_logs.count(),
                'top_actions': list(action_stats[:5])
            })
        
        return sorted(user_actions, key=lambda x: x['total_actions'], reverse=True)[:10]


class AuditLogExporter:
    """
    审计日志导出器
    支持多种格式的审计日志导出
    """
    
    def __init__(self, queryset=None):
        self.queryset = queryset or AuditLog.objects.all()
    
    def export_to_csv(self, filename=None):
        """导出为CSV格式"""
        import csv
        from io import StringIO
        
        output = StringIO()
        writer = csv.writer(output)
        
        # 写入表头
        headers = [
            'Timestamp', 'Action Type', 'Operator', 'Target User', 
            'Target Role', 'Description', 'IP Address', 'User Agent'
        ]
        writer.writerow(headers)
        
        # 写入数据
        for log in self.queryset.order_by('-timestamp'):
            row = [
                log.timestamp.isoformat(),
                log.action_type,
                log.operator.username if log.operator else '',
                log.target_user.username if log.target_user else '',
                log.target_role.group.name if log.target_role else '',
                log.description,
                log.ip_address,
                log.user_agent
            ]
            writer.writerow(row)
        
        content = output.getvalue()
        output.close()
        
        if filename:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(content)
        
        return content
    
    def export_to_json(self, filename=None):
        """导出为JSON格式"""
        data = []
        
        for log in self.queryset.order_by('-timestamp'):
            item = {
                'timestamp': log.timestamp.isoformat(),
                'action_type': log.action_type,
                'operator': log.operator.username if log.operator else None,
                'target_user': log.target_user.username if log.target_user else None,
                'target_role': log.target_role.group.name if log.target_role else None,
                'description': log.description,
                'details': log.details,
                'ip_address': log.ip_address,
                'user_agent': log.user_agent
            }
            data.append(item)
        
        json_content = json.dumps(data, ensure_ascii=False, indent=2)
        
        if filename:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(json_content)
        
        return json_content
    
    def export_to_excel(self, filename):
        """导出为Excel格式"""
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill
        except ImportError:
            raise ImportError("需要安装 openpyxl 库: pip install openpyxl")
        
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Audit Logs"
        
        # 设置表头
        headers = [
            'Timestamp', 'Action Type', 'Operator', 'Target User', 
            'Target Role', 'Description', 'IP Address', 'User Agent'
        ]
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="CCCCCC", end_color="CCCCCC", fill_type="solid")
        
        # 写入数据
        for row, log in enumerate(self.queryset.order_by('-timestamp'), 2):
            ws.cell(row=row, column=1, value=log.timestamp.isoformat())
            ws.cell(row=row, column=2, value=log.action_type)
            ws.cell(row=row, column=3, value=log.operator.username if log.operator else '')
            ws.cell(row=row, column=4, value=log.target_user.username if log.target_user else '')
            ws.cell(row=row, column=5, value=log.target_role.group.name if log.target_role else '')
            ws.cell(row=row, column=6, value=log.description)
            ws.cell(row=row, column=7, value=log.ip_address)
            ws.cell(row=row, column=8, value=log.user_agent)
        
        # 自动调整列宽
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
        
        wb.save(filename)
        return filename


# 便捷函数
def get_recent_audit_logs(days=7):
    """获取最近几天的审计日志"""
    start_date = timezone.now() - timedelta(days=days)
    return AuditLogAnalyzer().filter_by_date_range(start_date=start_date)


def get_user_audit_logs(user, days=30):
    """获取特定用户的审计日志"""
    start_date = timezone.now() - timedelta(days=days)
    return AuditLogAnalyzer().filter_by_date_range(start_date=start_date).filter_by_user(user)


def get_security_audit_logs(days=7):
    """获取安全相关的审计日志"""
    start_date = timezone.now() - timedelta(days=days)
    security_actions = [
        'user_login_failed', 'permission_denied', 'delete_user', 
        'delete_role', 'assign_object_permission', 'remove_object_permission'
    ]
    return AuditLogAnalyzer().filter_by_date_range(start_date=start_date).filter_by_action_type(security_actions)
