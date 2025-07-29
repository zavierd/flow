"""
审计报告生成命令
生成各种类型的审计报告
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth.models import User
from datetime import datetime, timedelta
import json
import os

from user_management.audit import AuditLogAnalyzer, AuditLogExporter
from user_management.models import AuditLog


class Command(BaseCommand):
    help = '生成审计报告'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--type',
            choices=['summary', 'security', 'user_activity', 'detailed'],
            default='summary',
            help='报告类型'
        )
        parser.add_argument(
            '--days',
            type=int,
            default=7,
            help='报告时间范围（天数）'
        )
        parser.add_argument(
            '--user',
            type=str,
            help='特定用户的报告'
        )
        parser.add_argument(
            '--output',
            type=str,
            help='输出文件路径'
        )
        parser.add_argument(
            '--format',
            choices=['json', 'csv', 'excel'],
            default='json',
            help='输出格式'
        )
        parser.add_argument(
            '--export',
            action='store_true',
            help='导出原始日志数据'
        )
        parser.add_argument(
            '--analyze',
            action='store_true',
            help='显示分析结果'
        )
        parser.add_argument(
            '--anomalies',
            action='store_true',
            help='检测异常活动'
        )
    
    def handle(self, *args, **options):
        self.stdout.write('开始生成审计报告...')
        
        # 设置时间范围
        end_date = timezone.now()
        start_date = end_date - timedelta(days=options['days'])
        
        # 创建分析器
        analyzer = AuditLogAnalyzer().filter_by_date_range(start_date, end_date)
        
        # 按用户过滤
        if options['user']:
            try:
                user = User.objects.get(username=options['user'])
                analyzer = analyzer.filter_by_user(user)
                self.stdout.write(f'过滤用户: {user.username}')
            except User.DoesNotExist:
                self.stdout.write(self.style.ERROR(f'用户不存在: {options["user"]}'))
                return
        
        # 生成报告或导出数据
        if options['export']:
            self.export_audit_data(analyzer, options)
        else:
            self.generate_report(analyzer, options)
        
        # 显示分析结果
        if options['analyze']:
            self.show_analysis(analyzer)
        
        # 检测异常
        if options['anomalies']:
            self.detect_anomalies(analyzer)
        
        self.stdout.write(self.style.SUCCESS('审计报告生成完成！'))
    
    def generate_report(self, analyzer, options):
        """生成报告"""
        report_type = options['type']
        
        self.stdout.write(f'生成 {report_type} 报告...')
        
        # 生成报告
        report = analyzer.generate_report(report_type)
        
        # 输出报告
        if options['output']:
            self.save_report(report, options['output'])
            self.stdout.write(f'报告已保存到: {options["output"]}')
        else:
            self.display_report(report, report_type)
    
    def export_audit_data(self, analyzer, options):
        """导出审计数据"""
        self.stdout.write(f'导出审计数据 ({options["format"]} 格式)...')
        
        exporter = AuditLogExporter(analyzer.queryset)
        
        if options['output']:
            output_file = options['output']
        else:
            timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
            output_file = f'audit_logs_{timestamp}.{options["format"]}'
        
        if options['format'] == 'csv':
            exporter.export_to_csv(output_file)
        elif options['format'] == 'json':
            exporter.export_to_json(output_file)
        elif options['format'] == 'excel':
            exporter.export_to_excel(output_file)
        
        self.stdout.write(f'数据已导出到: {output_file}')
        
        # 显示导出统计
        total_logs = analyzer.queryset.count()
        file_size = os.path.getsize(output_file) if os.path.exists(output_file) else 0
        self.stdout.write(f'导出记录数: {total_logs}')
        self.stdout.write(f'文件大小: {file_size / 1024:.2f} KB')
    
    def display_report(self, report, report_type):
        """显示报告内容"""
        self.stdout.write(f'\n=== {report_type.upper()} 报告 ===')
        
        if report_type == 'summary':
            self.display_summary_report(report)
        elif report_type == 'security':
            self.display_security_report(report)
        elif report_type == 'user_activity':
            self.display_user_activity_report(report)
        elif report_type == 'detailed':
            self.display_detailed_report(report)
    
    def display_summary_report(self, report):
        """显示摘要报告"""
        action_stats = report['action_stats']
        user_stats = report['user_stats']
        security_events = report['security_events']
        
        self.stdout.write(f'总操作数: {action_stats["total_actions"]}')
        self.stdout.write(f'操作类型数: {action_stats["unique_action_types"]}')
        self.stdout.write(f'活跃用户数: {user_stats["active_users"]}')
        self.stdout.write(f'安全事件数: {security_events["total_security_events"]}')
        
        # 显示热门操作
        self.stdout.write('\n热门操作:')
        for action in action_stats['action_breakdown'][:5]:
            self.stdout.write(f'  {action["action_type"]}: {action["count"]} 次')
        
        # 显示活跃用户
        self.stdout.write('\n活跃用户:')
        for user in user_stats['top_users'][:5]:
            self.stdout.write(f'  {user["operator__username"]}: {user["count"]} 次操作')
        
        # 显示异常
        anomalies = report.get('anomalies', [])
        if anomalies:
            self.stdout.write('\n检测到的异常:')
            for anomaly in anomalies:
                severity_color = {
                    'high': self.style.ERROR,
                    'medium': self.style.WARNING,
                    'low': self.style.NOTICE
                }.get(anomaly['severity'], self.style.NOTICE)
                
                self.stdout.write(severity_color(f'  [{anomaly["severity"].upper()}] {anomaly["description"]}'))
    
    def display_security_report(self, report):
        """显示安全报告"""
        security_events = report['security_events']
        ip_stats = report['ip_statistics']
        anomalies = report['anomalies']
        recommendations = report['recommendations']
        
        self.stdout.write('安全事件统计:')
        self.stdout.write(f'  总安全事件: {security_events["total_security_events"]}')
        self.stdout.write(f'  登录失败: {security_events["failed_logins"]}')
        self.stdout.write(f'  权限拒绝: {security_events["permission_denials"]}')
        self.stdout.write(f'  关键操作: {security_events["critical_operations"]}')
        
        self.stdout.write(f'\nIP地址统计:')
        self.stdout.write(f'  唯一IP数: {ip_stats["unique_ips"]}')
        
        if ip_stats['top_ips']:
            self.stdout.write('  热门IP:')
            for ip in ip_stats['top_ips'][:5]:
                self.stdout.write(f'    {ip["ip_address"]}: {ip["count"]} 次')
        
        # 显示异常
        if anomalies:
            self.stdout.write('\n安全异常:')
            for anomaly in anomalies:
                severity_color = {
                    'high': self.style.ERROR,
                    'medium': self.style.WARNING,
                    'low': self.style.NOTICE
                }.get(anomaly['severity'], self.style.NOTICE)
                
                self.stdout.write(severity_color(f'  [{anomaly["severity"].upper()}] {anomaly["description"]}'))
        
        # 显示建议
        if recommendations:
            self.stdout.write('\n安全建议:')
            for rec in recommendations:
                priority_color = {
                    'high': self.style.ERROR,
                    'medium': self.style.WARNING,
                    'low': self.style.NOTICE
                }.get(rec['priority'], self.style.NOTICE)
                
                self.stdout.write(priority_color(f'  [{rec["priority"].upper()}] {rec["message"]}'))
    
    def display_user_activity_report(self, report):
        """显示用户活动报告"""
        user_stats = report['user_stats']
        time_dist = report['time_distribution']
        top_actions = report['top_actions_by_user']
        
        self.stdout.write('用户活动统计:')
        self.stdout.write(f'  总用户操作: {user_stats["total_user_actions"]}')
        self.stdout.write(f'  活跃用户数: {user_stats["active_users"]}')
        
        # 显示时间分布
        self.stdout.write('\n按小时分布:')
        hourly = time_dist['hourly']
        for hour in sorted(hourly.keys()):
            self.stdout.write(f'  {hour:02d}:00 - {hourly[hour]} 次操作')
        
        # 显示用户操作排行
        self.stdout.write('\n用户操作排行:')
        for user in top_actions[:5]:
            self.stdout.write(f'  {user["username"]}: {user["total_actions"]} 次操作')
            for action in user['top_actions'][:3]:
                self.stdout.write(f'    - {action["action_type"]}: {action["count"]} 次')
    
    def display_detailed_report(self, report):
        """显示详细报告"""
        summary = report['summary']
        detailed_logs = report['detailed_logs']
        
        # 显示摘要
        self.display_summary_report(summary)
        
        # 显示详细日志
        self.stdout.write('\n最近操作记录:')
        for log in detailed_logs[:10]:
            timestamp = log['timestamp'][:19]  # 去掉微秒
            operator = log['operator__username'] or 'System'
            action = log['action_type']
            description = log['description']
            
            self.stdout.write(f'  {timestamp} | {operator} | {action} | {description}')
    
    def show_analysis(self, analyzer):
        """显示分析结果"""
        self.stdout.write('\n=== 分析结果 ===')
        
        # 操作统计
        action_stats = analyzer.get_action_statistics()
        self.stdout.write(f'总操作数: {action_stats["total_actions"]}')
        self.stdout.write(f'操作类型数: {action_stats["unique_action_types"]}')
        
        # 用户活动
        user_stats = analyzer.get_user_activity_stats()
        self.stdout.write(f'活跃用户数: {user_stats["active_users"]}')
        
        # 安全事件
        security_events = analyzer.get_security_events()
        self.stdout.write(f'安全事件数: {security_events["total_security_events"]}')
        
        # 时间分布
        time_dist = analyzer.get_time_distribution('weekday')
        self.stdout.write('\n按星期分布:')
        for day, count in time_dist.items():
            self.stdout.write(f'  {day}: {count} 次操作')
    
    def detect_anomalies(self, analyzer):
        """检测异常活动"""
        self.stdout.write('\n=== 异常检测 ===')
        
        anomalies = analyzer.detect_anomalies()
        
        if not anomalies:
            self.stdout.write(self.style.SUCCESS('未检测到异常活动'))
            return
        
        self.stdout.write(f'检测到 {len(anomalies)} 个异常:')
        
        for anomaly in anomalies:
            severity_color = {
                'high': self.style.ERROR,
                'medium': self.style.WARNING,
                'low': self.style.NOTICE
            }.get(anomaly['severity'], self.style.NOTICE)
            
            self.stdout.write(severity_color(
                f'  [{anomaly["severity"].upper()}] {anomaly["type"]}: {anomaly["description"]}'
            ))
    
    def save_report(self, report, filename):
        """保存报告到文件"""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2, default=str)
    
    def get_audit_summary(self):
        """获取审计摘要"""
        total_logs = AuditLog.objects.count()
        recent_logs = AuditLog.objects.filter(
            timestamp__gte=timezone.now() - timedelta(days=7)
        ).count()
        
        unique_users = AuditLog.objects.filter(
            operator__isnull=False
        ).values('operator').distinct().count()
        
        security_events = AuditLog.objects.filter(
            action_type__in=[
                'user_login_failed', 'permission_denied', 
                'delete_user', 'delete_role'
            ]
        ).count()
        
        self.stdout.write('\n=== 审计系统摘要 ===')
        self.stdout.write(f'总审计记录: {total_logs}')
        self.stdout.write(f'最近7天记录: {recent_logs}')
        self.stdout.write(f'涉及用户数: {unique_users}')
        self.stdout.write(f'安全事件数: {security_events}')
        
        if total_logs > 0:
            oldest_log = AuditLog.objects.order_by('timestamp').first()
            newest_log = AuditLog.objects.order_by('-timestamp').first()
            
            self.stdout.write(f'最早记录: {oldest_log.timestamp.strftime("%Y-%m-%d %H:%M:%S")}')
            self.stdout.write(f'最新记录: {newest_log.timestamp.strftime("%Y-%m-%d %H:%M:%S")}')
        
        # 显示使用建议
        self.stdout.write('\n使用建议:')
        self.stdout.write('  生成摘要报告: python manage.py audit_report --type summary')
        self.stdout.write('  生成安全报告: python manage.py audit_report --type security')
        self.stdout.write('  导出CSV数据: python manage.py audit_report --export --format csv')
        self.stdout.write('  检测异常活动: python manage.py audit_report --anomalies')
