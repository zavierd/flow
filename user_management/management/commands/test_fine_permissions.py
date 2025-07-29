"""
测试细粒度权限控制的管理命令
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User, Permission
from django.contrib.contenttypes.models import ContentType
from user_management.models import ObjectPermission, FieldPermissionRule, Role
from user_management.permissions import ObjectPermissionManager
from products.models import SPU, SKU
from django.db import transaction


class Command(BaseCommand):
    help = '测试细粒度权限控制功能'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--cleanup',
            action='store_true',
            help='清理测试数据'
        )
    
    def handle(self, *args, **options):
        if options['cleanup']:
            self.cleanup_test_data()
        else:
            self.run_permission_tests()
    
    def cleanup_test_data(self):
        """清理测试数据"""
        self.stdout.write('清理测试数据...')
        
        # 删除测试用户
        User.objects.filter(username__startswith='test_').delete()
        
        # 删除测试权限规则
        FieldPermissionRule.objects.filter(
            content_type__app_label='products'
        ).delete()
        
        self.stdout.write(self.style.SUCCESS('测试数据清理完成'))
    
    def run_permission_tests(self):
        """运行权限测试"""
        self.stdout.write('开始细粒度权限控制测试...')
        
        with transaction.atomic():
            # 创建测试用户
            test_users = self.create_test_users()
            
            # 创建字段权限规则
            self.create_field_permission_rules()
            
            # 测试对象级权限
            self.test_object_permissions(test_users)
            
            # 测试字段级权限
            self.test_field_permissions(test_users)
            
            # 测试权限继承
            self.test_permission_inheritance(test_users)
        
        self.stdout.write(self.style.SUCCESS('细粒度权限控制测试完成！'))
    
    def create_test_users(self):
        """创建测试用户"""
        self.stdout.write('创建测试用户...')
        
        users = {}
        
        # 创建不同角色的测试用户
        user_configs = [
            ('test_sales', '销售设计师'),
            ('test_specialist', '产品专员'),
            ('test_manager', '产品管理员'),
            ('test_admin', '系统管理员'),
        ]
        
        for username, role_name in user_configs:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': f'{username}@example.com',
                    'first_name': username.replace('test_', '').title(),
                }
            )
            
            if created:
                user.set_password('testpass123')
                user.save()
            
            # 分配角色
            try:
                role = Role.objects.get(group__name=role_name)
                user.groups.add(role.group)
                self.stdout.write(f'✓ 创建用户 {username} 并分配角色 {role_name}')
            except Role.DoesNotExist:
                self.stdout.write(
                    self.style.WARNING(f'角色 {role_name} 不存在，跳过分配')
                )
            
            users[username] = user
        
        return users
    
    def create_field_permission_rules(self):
        """创建字段权限规则"""
        self.stdout.write('创建字段权限规则...')
        
        # 获取内容类型
        spu_ct = ContentType.objects.get_for_model(SPU)
        sku_ct = ContentType.objects.get_for_model(SKU)
        
        # 获取权限
        try:
            view_pricing_perm = Permission.objects.get(
                codename='view_pricing',
                content_type__app_label='products'
            )
        except Permission.DoesNotExist:
            # 创建自定义权限
            view_pricing_perm = Permission.objects.create(
                codename='view_pricing',
                name='Can view pricing information',
                content_type=spu_ct
            )
        
        # 创建SPU价格字段权限规则
        spu_price_rule, created = FieldPermissionRule.objects.get_or_create(
            content_type=spu_ct,
            field_name='price',
            permission_type='view',
            defaults={
                'priority': 10,
                'rule_config': {
                    'description': 'SPU价格查看权限',
                    'sensitive_level': 'high'
                }
            }
        )
        
        if created:
            spu_price_rule.required_permissions.add(view_pricing_perm)
            self.stdout.write('✓ 创建SPU价格字段权限规则')
        
        # 创建SKU成本字段权限规则
        try:
            manage_cost_perm = Permission.objects.get(
                codename='manage_cost',
                content_type__app_label='products'
            )
        except Permission.DoesNotExist:
            manage_cost_perm = Permission.objects.create(
                codename='manage_cost',
                name='Can manage cost information',
                content_type=sku_ct
            )
        
        sku_cost_rule, created = FieldPermissionRule.objects.get_or_create(
            content_type=sku_ct,
            field_name='cost',
            permission_type='view',
            defaults={
                'priority': 10,
                'rule_config': {
                    'description': 'SKU成本查看权限',
                    'sensitive_level': 'critical'
                }
            }
        )
        
        if created:
            sku_cost_rule.required_permissions.add(manage_cost_perm)
            self.stdout.write('✓ 创建SKU成本字段权限规则')
    
    def test_object_permissions(self, users):
        """测试对象级权限"""
        self.stdout.write('\n=== 测试对象级权限 ===')
        
        # 获取测试SPU
        test_spu = SPU.objects.first()
        if not test_spu:
            self.stdout.write(self.style.WARNING('没有找到测试SPU，跳过对象权限测试'))
            return
        
        sales_user = users['test_sales']
        manager_user = users['test_manager']
        
        # 为销售用户分配特定SPU的查看权限
        ObjectPermissionManager.assign_object_permission(
            sales_user, 'view_spu', test_spu
        )
        
        # 为管理员分配SPU的管理权限
        ObjectPermissionManager.assign_object_permission(
            manager_user, 'change_spu', test_spu
        )
        
        # 测试权限检查
        sales_can_view = ObjectPermissionManager.has_object_permission(
            sales_user, 'view_spu', test_spu
        )
        sales_can_change = ObjectPermissionManager.has_object_permission(
            sales_user, 'change_spu', test_spu
        )
        manager_can_change = ObjectPermissionManager.has_object_permission(
            manager_user, 'change_spu', test_spu
        )
        
        self.stdout.write(f'销售用户能查看SPU: {sales_can_view}')
        self.stdout.write(f'销售用户能修改SPU: {sales_can_change}')
        self.stdout.write(f'管理员能修改SPU: {manager_can_change}')
        
        # 统计对象权限
        obj_perms_count = ObjectPermission.objects.count()
        self.stdout.write(f'当前对象权限数量: {obj_perms_count}')
    
    def test_field_permissions(self, users):
        """测试字段级权限"""
        self.stdout.write('\n=== 测试字段级权限 ===')
        
        # 获取字段权限规则
        field_rules = FieldPermissionRule.objects.all()
        self.stdout.write(f'当前字段权限规则数量: {field_rules.count()}')
        
        for rule in field_rules:
            self.stdout.write(f'规则: {rule.content_type.model}.{rule.field_name} - {rule.get_permission_type_display()}')
            
            # 测试不同用户的字段权限
            for username, user in users.items():
                has_permission = rule.check_permission(user)
                self.stdout.write(f'  {username}: {has_permission}')
    
    def test_permission_inheritance(self, users):
        """测试权限继承"""
        self.stdout.write('\n=== 测试权限继承 ===')
        
        # 测试角色权限继承
        for username, user in users.items():
            user_groups = user.groups.all()
            total_permissions = user.get_all_permissions()
            
            self.stdout.write(f'{username}:')
            self.stdout.write(f'  用户组: {[g.name for g in user_groups]}')
            self.stdout.write(f'  总权限数: {len(total_permissions)}')
            
            # 显示部分权限
            sample_perms = list(total_permissions)[:5]
            if sample_perms:
                self.stdout.write(f'  示例权限: {sample_perms}')
    
    def test_data_filtering(self, users):
        """测试数据过滤"""
        self.stdout.write('\n=== 测试数据过滤 ===')
        
        # 测试基于权限的数据过滤
        for username, user in users.items():
            # 获取用户可访问的SPU
            accessible_spus = SPU.objects.filter(is_active=True)
            
            # 这里可以添加更复杂的过滤逻辑
            # 基于用户角色和权限过滤数据
            
            self.stdout.write(f'{username} 可访问的SPU数量: {accessible_spus.count()}')
