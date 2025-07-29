"""
测试审计系统功能
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User, Group, Permission
from django.utils import timezone
from django.test import RequestFactory
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.auth.middleware import AuthenticationMiddleware

from user_management.models import Role, AuditLog, ObjectPermission
from user_management.permissions import ObjectPermissionManager
from user_management.audit import AuditLogAnalyzer, AuditLogExporter
from products.models import SPU
import time


class Command(BaseCommand):
    help = '测试审计系统功能'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--generate-test-data',
            action='store_true',
            help='生成测试审计数据'
        )
        parser.add_argument(
            '--test-middleware',
            action='store_true',
            help='测试审计中间件'
        )
        parser.add_argument(
            '--test-signals',
            action='store_true',
            help='测试信号处理器'
        )
        parser.add_argument(
            '--test-analysis',
            action='store_true',
            help='测试审计分析'
        )
        parser.add_argument(
            '--cleanup',
            action='store_true',
            help='清理测试数据'
        )
    
    def handle(self, *args, **options):
        self.stdout.write('开始测试审计系统...')
        
        if options['cleanup']:
            self.cleanup_test_data()
        
        if options['generate_test_data']:
            self.generate_test_audit_data()
        
        if options['test_middleware']:
            self.test_audit_middleware()
        
        if options['test_signals']:
            self.test_signal_handlers()
        
        if options['test_analysis']:
            self.test_audit_analysis()
        
        # 显示审计系统状态
        self.show_audit_system_status()
        
        self.stdout.write(self.style.SUCCESS('审计系统测试完成！'))
    
    def cleanup_test_data(self):
        """清理测试数据"""
        self.stdout.write('清理测试审计数据...')
        
        # 删除测试用户创建的审计日志
        test_users = User.objects.filter(username__startswith='audit_test_')
        AuditLog.objects.filter(operator__in=test_users).delete()
        AuditLog.objects.filter(target_user__in=test_users).delete()
        
        # 删除测试用户
        test_users.delete()
        
        self.stdout.write('测试数据清理完成')
    
    def generate_test_audit_data(self):
        """生成测试审计数据"""
        self.stdout.write('生成测试审计数据...')
        
        # 创建测试用户
        test_users = []
        for i in range(3):
            username = f'audit_test_user_{i+1}'
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': f'{username}@test.com',
                    'first_name': f'Test{i+1}',
                    'last_name': 'User'
                }
            )
            if created:
                user.set_password('testpass123')
                user.save()
            test_users.append(user)
        
        # 模拟各种操作生成审计日志
        self.simulate_user_operations(test_users)
        
        self.stdout.write(f'✓ 生成了测试用户和审计数据')
    
    def simulate_user_operations(self, users):
        """模拟用户操作"""
        operations = [
            ('user_login', '用户登录'),
            ('create_role', '创建角色'),
            ('update_role', '更新角色'),
            ('assign_permission', '分配权限'),
            ('remove_permission', '移除权限'),
            ('assign_user_group', '分配用户组'),
            ('user_logout', '用户登出'),
        ]
        
        for i, user in enumerate(users):
            for j, (action_type, description) in enumerate(operations):
                # 模拟不同时间的操作
                timestamp = timezone.now() - timezone.timedelta(
                    hours=i*8 + j, 
                    minutes=j*10
                )
                
                AuditLog.objects.create(
                    action_type=action_type,
                    operator=user,
                    target_user=user if action_type in ['user_login', 'user_logout'] else None,
                    description=f'{description}: {user.username}',
                    details={
                        'test_data': True,
                        'operation_index': j,
                        'user_index': i,
                        'simulated_at': timestamp.isoformat()
                    },
                    ip_address=f'192.168.1.{100+i}',
                    user_agent=f'TestAgent/{i+1}.0',
                    timestamp=timestamp
                )
        
        # 模拟一些安全事件
        security_events = [
            ('user_login_failed', '登录失败'),
            ('permission_denied', '权限拒绝'),
        ]
        
        for action_type, description in security_events:
            for i in range(3):
                AuditLog.objects.create(
                    action_type=action_type,
                    operator=None,
                    description=f'{description}: 测试事件 {i+1}',
                    details={
                        'test_security_event': True,
                        'event_index': i,
                        'failed_username': f'unknown_user_{i+1}'
                    },
                    ip_address=f'10.0.0.{50+i}',
                    user_agent='SecurityTestAgent/1.0',
                    timestamp=timezone.now() - timezone.timedelta(hours=i*2)
                )
    
    def test_audit_middleware(self):
        """测试审计中间件"""
        self.stdout.write('\n=== 测试审计中间件 ===')
        
        try:
            from user_management.middleware import PermissionAuditMiddleware, PermissionEnforcementMiddleware
            
            # 创建请求工厂
            factory = RequestFactory()
            
            # 创建测试用户
            test_user = User.objects.filter(username='audit_test_user_1').first()
            if not test_user:
                test_user = User.objects.create_user('audit_test_user_1', 'test@test.com', 'password')
            
            # 测试审计中间件
            audit_middleware = PermissionAuditMiddleware(lambda r: None)
            
            # 创建测试请求
            request = factory.post('/admin/user_management/role/add/', {
                'name': 'Test Role',
                'code': 'test_role'
            })
            request.user = test_user
            
            # 添加必要的属性
            self.add_middleware_attributes(request)
            
            # 测试请求处理
            should_audit = audit_middleware.should_audit_request(request)
            self.stdout.write(f'应该审计此请求: {should_audit}')
            
            if should_audit:
                action_type = audit_middleware.get_action_type(request)
                target_info = audit_middleware.get_target_info(request)
                
                self.stdout.write(f'操作类型: {action_type}')
                self.stdout.write(f'目标信息: {target_info}')
            
            # 测试权限强制中间件
            perm_middleware = PermissionEnforcementMiddleware(lambda r: None)
            
            should_check = perm_middleware.should_check_permission(request)
            self.stdout.write(f'应该检查权限: {should_check}')
            
            if should_check:
                required_perm = perm_middleware.get_required_permission(request)
                self.stdout.write(f'所需权限: {required_perm}')
            
            self.stdout.write('✓ 审计中间件测试完成')
        
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'✗ 审计中间件测试失败: {e}'))
    
    def test_signal_handlers(self):
        """测试信号处理器"""
        self.stdout.write('\n=== 测试信号处理器 ===')
        
        initial_log_count = AuditLog.objects.count()
        
        try:
            # 测试用户创建信号
            test_user = User.objects.create_user(
                'signal_test_user',
                'signal@test.com',
                'password'
            )
            test_user._audit_operator = User.objects.filter(is_superuser=True).first()
            test_user.save()
            
            # 测试用户修改信号
            test_user.email = 'updated@test.com'
            test_user.save()
            
            # 测试角色创建信号
            test_group = Group.objects.create(name='Signal Test Role')
            test_role = Role.objects.create(
                group=test_group,
                code='signal_test_role',
                level=1
            )
            test_role._audit_operator = User.objects.filter(is_superuser=True).first()
            test_role.save()
            
            # 测试权限分配信号
            permission = Permission.objects.first()
            if permission:
                test_group.permissions.add(permission)
            
            # 测试用户组分配信号
            test_user.groups.add(test_group)
            
            # 检查是否生成了审计日志
            new_log_count = AuditLog.objects.count()
            generated_logs = new_log_count - initial_log_count
            
            self.stdout.write(f'生成的审计日志数量: {generated_logs}')
            
            if generated_logs > 0:
                # 显示最新的审计日志
                recent_logs = AuditLog.objects.order_by('-timestamp')[:generated_logs]
                for log in recent_logs:
                    self.stdout.write(f'  {log.action_type}: {log.description}')
                
                self.stdout.write('✓ 信号处理器测试完成')
            else:
                self.stdout.write(self.style.WARNING('⚠ 未生成审计日志，请检查信号配置'))
            
            # 清理测试数据
            test_user.delete()
            test_role.delete()
            test_group.delete()
        
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'✗ 信号处理器测试失败: {e}'))
    
    def test_audit_analysis(self):
        """测试审计分析"""
        self.stdout.write('\n=== 测试审计分析 ===')
        
        try:
            # 创建分析器
            analyzer = AuditLogAnalyzer()
            
            # 测试基本统计
            action_stats = analyzer.get_action_statistics()
            self.stdout.write(f'总操作数: {action_stats["total_actions"]}')
            self.stdout.write(f'操作类型数: {action_stats["unique_action_types"]}')
            
            # 测试用户活动统计
            user_stats = analyzer.get_user_activity_stats()
            self.stdout.write(f'活跃用户数: {user_stats["active_users"]}')
            
            # 测试安全事件统计
            security_events = analyzer.get_security_events()
            self.stdout.write(f'安全事件数: {security_events["total_security_events"]}')
            self.stdout.write(f'登录失败数: {security_events["failed_logins"]}')
            
            # 测试异常检测
            anomalies = analyzer.detect_anomalies()
            self.stdout.write(f'检测到的异常数: {len(anomalies)}')
            
            for anomaly in anomalies:
                self.stdout.write(f'  {anomaly["type"]}: {anomaly["description"]}')
            
            # 测试报告生成
            summary_report = analyzer.generate_report('summary')
            self.stdout.write(f'摘要报告生成成功: {len(str(summary_report))} 字符')
            
            # 测试数据导出
            exporter = AuditLogExporter(analyzer.queryset)
            
            # 测试JSON导出
            json_data = exporter.export_to_json()
            self.stdout.write(f'JSON导出成功: {len(json_data)} 字符')
            
            # 测试CSV导出
            csv_data = exporter.export_to_csv()
            self.stdout.write(f'CSV导出成功: {len(csv_data)} 字符')
            
            self.stdout.write('✓ 审计分析测试完成')
        
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'✗ 审计分析测试失败: {e}'))
    
    def show_audit_system_status(self):
        """显示审计系统状态"""
        self.stdout.write('\n=== 审计系统状态 ===')
        
        # 审计日志统计
        total_logs = AuditLog.objects.count()
        recent_logs = AuditLog.objects.filter(
            timestamp__gte=timezone.now() - timezone.timedelta(days=1)
        ).count()
        
        self.stdout.write(f'总审计记录: {total_logs}')
        self.stdout.write(f'最近24小时记录: {recent_logs}')
        
        # 操作类型统计
        action_types = AuditLog.objects.values('action_type').distinct().count()
        self.stdout.write(f'操作类型数: {action_types}')
        
        # 用户活动统计
        active_users = AuditLog.objects.filter(
            operator__isnull=False
        ).values('operator').distinct().count()
        self.stdout.write(f'有操作记录的用户数: {active_users}')
        
        # 安全事件统计
        security_events = AuditLog.objects.filter(
            action_type__in=[
                'user_login_failed', 'permission_denied',
                'delete_user', 'delete_role'
            ]
        ).count()
        self.stdout.write(f'安全事件数: {security_events}')
        
        # 最新操作
        latest_log = AuditLog.objects.order_by('-timestamp').first()
        if latest_log:
            self.stdout.write(f'最新操作: {latest_log.timestamp.strftime("%Y-%m-%d %H:%M:%S")} - {latest_log.description}')
        
        # 系统健康状态
        if total_logs > 0:
            self.stdout.write(self.style.SUCCESS('✓ 审计系统运行正常'))
        else:
            self.stdout.write(self.style.WARNING('⚠ 审计系统无记录，请检查配置'))
        
        # 显示使用建议
        self.stdout.write('\n使用建议:')
        self.stdout.write('  生成测试数据: python manage.py test_audit_system --generate-test-data')
        self.stdout.write('  测试中间件: python manage.py test_audit_system --test-middleware')
        self.stdout.write('  测试信号: python manage.py test_audit_system --test-signals')
        self.stdout.write('  测试分析: python manage.py test_audit_system --test-analysis')
        self.stdout.write('  生成报告: python manage.py audit_report --type summary')
        self.stdout.write('  清理数据: python manage.py test_audit_system --cleanup')
    
    def add_middleware_attributes(self, request):
        """为请求添加中间件属性"""
        # 添加session
        middleware = SessionMiddleware()
        middleware.process_request(request)
        request.session.save()
        
        # 添加认证
        auth_middleware = AuthenticationMiddleware()
        auth_middleware.process_request(request)
    
    def test_object_permission_audit(self):
        """测试对象权限审计"""
        self.stdout.write('\n=== 测试对象权限审计 ===')
        
        try:
            # 获取测试数据
            test_user = User.objects.filter(username='audit_test_user_1').first()
            test_spu = SPU.objects.first()
            
            if not test_user or not test_spu:
                self.stdout.write('缺少测试数据，跳过对象权限审计测试')
                return
            
            initial_log_count = AuditLog.objects.count()
            
            # 分配对象权限
            ObjectPermissionManager.assign_object_permission(
                test_user, 'view_spu', test_spu
            )
            
            # 检查审计日志
            new_log_count = AuditLog.objects.count()
            if new_log_count > initial_log_count:
                latest_log = AuditLog.objects.order_by('-timestamp').first()
                self.stdout.write(f'✓ 对象权限分配已记录: {latest_log.description}')
            
            # 移除对象权限
            ObjectPermissionManager.remove_object_permission(
                test_user, 'view_spu', test_spu
            )
            
            self.stdout.write('✓ 对象权限审计测试完成')
        
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'✗ 对象权限审计测试失败: {e}'))
