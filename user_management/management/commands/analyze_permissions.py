"""
权限体系分析命令
生成详细的权限分析报告和建议
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import Permission, Group, User
from django.contrib.contenttypes.models import ContentType
from collections import defaultdict
import json
import csv
from datetime import datetime


class Command(BaseCommand):
    help = '分析现有权限体系并生成报告'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--format',
            choices=['json', 'csv', 'text'],
            default='text',
            help='输出格式'
        )
        
        parser.add_argument(
            '--output',
            type=str,
            help='输出文件路径'
        )
        
        parser.add_argument(
            '--detailed',
            action='store_true',
            help='生成详细报告'
        )
    
    def handle(self, *args, **options):
        self.stdout.write('开始权限体系分析...')
        
        # 收集数据
        analysis_data = self.collect_permission_data()
        
        # 生成报告
        if options['format'] == 'json':
            self.generate_json_report(analysis_data, options.get('output'))
        elif options['format'] == 'csv':
            self.generate_csv_report(analysis_data, options.get('output'))
        else:
            self.generate_text_report(analysis_data, options.get('detailed', False))
        
        self.stdout.write(self.style.SUCCESS('权限分析完成！'))
    
    def collect_permission_data(self):
        """收集权限数据"""
        data = {
            'timestamp': datetime.now().isoformat(),
            'summary': {},
            'apps': {},
            'groups': {},
            'users': {},
            'recommendations': []
        }
        
        # 基础统计
        total_permissions = Permission.objects.count()
        total_groups = Group.objects.count()
        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        superusers = User.objects.filter(is_superuser=True).count()
        
        data['summary'] = {
            'total_permissions': total_permissions,
            'total_groups': total_groups,
            'total_users': total_users,
            'active_users': active_users,
            'superusers': superusers,
        }
        
        # 按应用分析权限
        app_stats = defaultdict(lambda: {'models': 0, 'permissions': 0, 'details': []})
        
        for ct in ContentType.objects.all():
            permissions = Permission.objects.filter(content_type=ct)
            if permissions.exists():
                app_stats[ct.app_label]['models'] += 1
                app_stats[ct.app_label]['permissions'] += permissions.count()
                app_stats[ct.app_label]['details'].append({
                    'model': ct.model,
                    'permissions': [
                        {
                            'codename': p.codename,
                            'name': p.name
                        } for p in permissions
                    ]
                })
        
        data['apps'] = dict(app_stats)
        
        # 分析用户组
        for group in Group.objects.all():
            group_perms = group.permissions.all()
            perm_by_app = defaultdict(list)
            
            for perm in group_perms:
                perm_by_app[perm.content_type.app_label].append({
                    'codename': perm.codename,
                    'name': perm.name,
                    'model': perm.content_type.model
                })
            
            data['groups'][group.name] = {
                'id': group.id,
                'permission_count': group_perms.count(),
                'permissions_by_app': dict(perm_by_app),
                'user_count': group.user_set.count()
            }
        
        # 分析用户
        for user in User.objects.all():
            user_groups = user.groups.all()
            user_perms = user.user_permissions.all()
            
            data['users'][user.username] = {
                'id': user.id,
                'is_active': user.is_active,
                'is_superuser': user.is_superuser,
                'is_staff': user.is_staff,
                'groups': [g.name for g in user_groups],
                'direct_permissions': user_perms.count(),
                'total_permissions': user.get_all_permissions().__len__()
            }
        
        # 生成建议
        data['recommendations'] = self.generate_recommendations(data)
        
        return data
    
    def generate_recommendations(self, data):
        """生成改进建议"""
        recommendations = []
        
        # 检查权限分布
        products_perms = data['apps'].get('products', {}).get('permissions', 0)
        if products_perms > 80:
            recommendations.append({
                'type': 'warning',
                'category': '权限粒度',
                'message': f'产品模块权限过多({products_perms}个)，建议进行权限分组和模板化管理'
            })
        
        # 检查用户组配置
        for group_name, group_data in data['groups'].items():
            if group_data['permission_count'] < 5:
                recommendations.append({
                    'type': 'info',
                    'category': '角色权限',
                    'message': f'用户组"{group_name}"权限较少({group_data["permission_count"]}个)，可能需要扩展权限'
                })
            elif group_data['permission_count'] > 50:
                recommendations.append({
                    'type': 'warning',
                    'category': '角色权限',
                    'message': f'用户组"{group_name}"权限过多({group_data["permission_count"]}个)，建议拆分角色'
                })
        
        # 检查超级用户比例
        superuser_ratio = data['summary']['superusers'] / data['summary']['total_users']
        if superuser_ratio > 0.3:
            recommendations.append({
                'type': 'critical',
                'category': '安全风险',
                'message': f'超级用户比例过高({superuser_ratio:.1%})，存在安全风险'
            })
        
        # 检查未分组用户
        ungrouped_users = 0
        for user_data in data['users'].values():
            if not user_data['groups'] and not user_data['is_superuser']:
                ungrouped_users += 1
        
        if ungrouped_users > 0:
            recommendations.append({
                'type': 'warning',
                'category': '用户管理',
                'message': f'有{ungrouped_users}个用户未分配到任何用户组'
            })
        
        return recommendations
    
    def generate_text_report(self, data, detailed=False):
        """生成文本报告"""
        self.stdout.write('\n=== Flow 权限体系分析报告 ===')
        self.stdout.write(f'生成时间: {data["timestamp"]}')
        
        # 基础统计
        summary = data['summary']
        self.stdout.write('\n--- 基础统计 ---')
        self.stdout.write(f'总权限数: {summary["total_permissions"]}')
        self.stdout.write(f'用户组数: {summary["total_groups"]}')
        self.stdout.write(f'总用户数: {summary["total_users"]}')
        self.stdout.write(f'活跃用户: {summary["active_users"]}')
        self.stdout.write(f'超级用户: {summary["superusers"]}')
        
        # 应用权限分布
        self.stdout.write('\n--- 应用权限分布 ---')
        for app_name, app_data in data['apps'].items():
            self.stdout.write(f'{app_name}: {app_data["models"]}个模型, {app_data["permissions"]}个权限')
        
        # 用户组分析
        self.stdout.write('\n--- 用户组分析 ---')
        for group_name, group_data in data['groups'].items():
            self.stdout.write(f'{group_name}: {group_data["permission_count"]}个权限, {group_data["user_count"]}个用户')
            
            if detailed:
                for app_name, perms in group_data['permissions_by_app'].items():
                    self.stdout.write(f'  {app_name}: {len(perms)}个权限')
        
        # 改进建议
        self.stdout.write('\n--- 改进建议 ---')
        for rec in data['recommendations']:
            style = self.style.ERROR if rec['type'] == 'critical' else \
                   self.style.WARNING if rec['type'] == 'warning' else \
                   self.style.SUCCESS
            self.stdout.write(style(f'[{rec["category"]}] {rec["message"]}'))
    
    def generate_json_report(self, data, output_file=None):
        """生成JSON报告"""
        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.stdout.write(f'JSON报告已保存到: {output_file}')
        else:
            self.stdout.write(json.dumps(data, ensure_ascii=False, indent=2))
    
    def generate_csv_report(self, data, output_file=None):
        """生成CSV报告"""
        filename = output_file or f'permission_analysis_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            
            # 写入用户组权限统计
            writer.writerow(['用户组权限统计'])
            writer.writerow(['用户组名称', '权限数量', '用户数量'])
            
            for group_name, group_data in data['groups'].items():
                writer.writerow([group_name, group_data['permission_count'], group_data['user_count']])
            
            writer.writerow([])  # 空行
            
            # 写入应用权限统计
            writer.writerow(['应用权限统计'])
            writer.writerow(['应用名称', '模型数量', '权限数量'])
            
            for app_name, app_data in data['apps'].items():
                writer.writerow([app_name, app_data['models'], app_data['permissions']])
        
        self.stdout.write(f'CSV报告已保存到: {filename}')
