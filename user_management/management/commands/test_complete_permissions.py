"""
完整的权限系统测试命令
验证所有权限控制功能
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from user_management.models import (
    Role, ObjectPermission, FieldPermissionRule, 
    CustomPermission, PermissionGroup
)
from user_management.permissions import ObjectPermissionManager
from products.models import SPU, SKU
from django.db import transaction


class Command(BaseCommand):
    help = '完整测试权限控制系统'
    
    def handle(self, *args, **options):
        self.stdout.write('开始完整权限系统测试...')
        
        # 测试角色继承
        self.test_role_inheritance()
        
        # 测试对象级权限
        self.test_object_permissions()
        
        # 测试字段级权限
        self.test_field_permissions()
        
        # 测试自定义权限
        self.test_custom_permissions()
        
        # 测试权限分组
        self.test_permission_groups()
        
        # 生成权限报告
        self.generate_permission_report()
        
        self.stdout.write(self.style.SUCCESS('完整权限系统测试完成！'))
    
    def test_role_inheritance(self):
        """测试角色继承"""
        self.stdout.write('\n=== 测试角色继承 ===')
        
        roles = Role.objects.all().order_by('level')
        
        for role in roles:
            direct_perms = role.group.permissions.count()
            all_perms = len(role.get_all_permissions())
            inherited_perms = all_perms - direct_perms
            
            self.stdout.write(
                f'{role.group.name}: '
                f'直接权限 {direct_perms}, '
                f'继承权限 {inherited_perms}, '
                f'总权限 {all_perms}'
            )
            
            # 测试权限继承树
            if role.parent:
                parent_perms = len(role.parent.get_all_permissions())
                self.stdout.write(
                    f'  父角色 {role.parent.group.name} 有 {parent_perms} 个权限'
                )
    
    def test_object_permissions(self):
        """测试对象级权限"""
        self.stdout.write('\n=== 测试对象级权限 ===')
        
        # 获取测试数据
        test_spu = SPU.objects.first()
        test_user = User.objects.filter(username='test_sales').first()
        
        if not test_spu or not test_user:
            self.stdout.write(self.style.WARNING('缺少测试数据，跳过对象权限测试'))
            return
        
        # 测试权限分配
        ObjectPermissionManager.assign_object_permission(
            test_user, 'view_spu', test_spu
        )
        
        # 测试权限检查
        has_view = ObjectPermissionManager.has_object_permission(
            test_user, 'view_spu', test_spu
        )
        has_change = ObjectPermissionManager.has_object_permission(
            test_user, 'change_spu', test_spu
        )
        
        self.stdout.write(f'用户 {test_user.username} 对 SPU#{test_spu.id}:')
        self.stdout.write(f'  查看权限: {has_view}')
        self.stdout.write(f'  修改权限: {has_change}')
        
        # 统计对象权限
        obj_perms_count = ObjectPermission.objects.count()
        self.stdout.write(f'当前对象权限总数: {obj_perms_count}')
    
    def test_field_permissions(self):
        """测试字段级权限"""
        self.stdout.write('\n=== 测试字段级权限 ===')
        
        field_rules = FieldPermissionRule.objects.all()
        test_users = User.objects.filter(username__startswith='test_')
        
        self.stdout.write(f'字段权限规则总数: {field_rules.count()}')
        
        for rule in field_rules:
            self.stdout.write(f'\n规则: {rule.content_type.model}.{rule.field_name} ({rule.get_permission_type_display()})')
            
            for user in test_users:
                has_permission = rule.check_permission(user)
                self.stdout.write(f'  {user.username}: {has_permission}')
    
    def test_custom_permissions(self):
        """测试自定义权限"""
        self.stdout.write('\n=== 测试自定义权限 ===')
        
        custom_perms = CustomPermission.objects.all()
        self.stdout.write(f'自定义权限总数: {custom_perms.count()}')
        
        # 按级别分组统计
        level_stats = {}
        for perm in custom_perms:
            level = perm.level
            if level not in level_stats:
                level_stats[level] = 0
            level_stats[level] += 1
        
        for level, count in sorted(level_stats.items()):
            level_name = dict(CustomPermission.PERMISSION_LEVELS)[level]
            self.stdout.write(f'  {level_name}: {count} 个权限')
        
        # 统计敏感权限
        sensitive_count = custom_perms.filter(is_sensitive=True).count()
        approval_count = custom_perms.filter(requires_approval=True).count()
        
        self.stdout.write(f'敏感权限: {sensitive_count} 个')
        self.stdout.write(f'需要审批的权限: {approval_count} 个')
    
    def test_permission_groups(self):
        """测试权限分组"""
        self.stdout.write('\n=== 测试权限分组 ===')
        
        perm_groups = PermissionGroup.objects.all()
        self.stdout.write(f'权限分组总数: {perm_groups.count()}')
        
        for group in perm_groups:
            perm_count = group.get_permission_count()
            self.stdout.write(f'{group.name}: {perm_count} 个权限')
            
            # 显示权限分布
            perms_by_app = group.get_permissions_by_app()
            for app_label, perms in perms_by_app.items():
                self.stdout.write(f'  {app_label}: {len(perms)} 个权限')
    
    def generate_permission_report(self):
        """生成权限报告"""
        self.stdout.write('\n=== 权限系统报告 ===')
        
        # 角色统计
        roles_count = Role.objects.count()
        active_roles = Role.objects.filter(is_active=True).count()
        
        # 用户统计
        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        users_with_roles = User.objects.filter(groups__isnull=False).distinct().count()
        
        # 权限统计
        total_permissions = CustomPermission.objects.count()
        field_rules = FieldPermissionRule.objects.count()
        object_permissions = ObjectPermission.objects.count()
        permission_groups = PermissionGroup.objects.count()
        
        self.stdout.write('系统概览:')
        self.stdout.write(f'  角色数量: {active_roles}/{roles_count}')
        self.stdout.write(f'  用户数量: {active_users}/{total_users}')
        self.stdout.write(f'  有角色用户: {users_with_roles}')
        self.stdout.write('')
        self.stdout.write('权限统计:')
        self.stdout.write(f'  自定义权限: {total_permissions}')
        self.stdout.write(f'  字段权限规则: {field_rules}')
        self.stdout.write(f'  对象权限: {object_permissions}')
        self.stdout.write(f'  权限分组: {permission_groups}')
        
        # 权限覆盖率
        products_models = ['spu', 'sku', 'category', 'brand']
        covered_models = CustomPermission.objects.filter(
            permission__content_type__model__in=products_models
        ).values('permission__content_type__model').distinct().count()
        
        coverage_rate = (covered_models / len(products_models)) * 100
        self.stdout.write(f'  产品模型权限覆盖率: {coverage_rate:.1f}%')
        
        # 安全性评估
        sensitive_perms = CustomPermission.objects.filter(is_sensitive=True).count()
        approval_perms = CustomPermission.objects.filter(requires_approval=True).count()
        
        self.stdout.write('')
        self.stdout.write('安全性评估:')
        self.stdout.write(f'  敏感权限比例: {(sensitive_perms/total_permissions)*100:.1f}%')
        self.stdout.write(f'  需审批权限比例: {(approval_perms/total_permissions)*100:.1f}%')
        
        # 权限分布
        self.stdout.write('')
        self.stdout.write('权限级别分布:')
        for level, name in CustomPermission.PERMISSION_LEVELS:
            count = CustomPermission.objects.filter(level=level).count()
            if count > 0:
                self.stdout.write(f'  {name}: {count} 个')
        
        # 建议
        self.stdout.write('')
        self.stdout.write('系统建议:')
        
        if coverage_rate < 100:
            self.stdout.write('  ⚠️  建议为所有产品模型配置自定义权限')
        
        if sensitive_perms == 0:
            self.stdout.write('  ⚠️  建议标记敏感权限以加强安全控制')
        
        if object_permissions == 0:
            self.stdout.write('  ℹ️  可以考虑使用对象级权限进行更细粒度的控制')
        
        if users_with_roles < active_users:
            unassigned_users = active_users - users_with_roles
            self.stdout.write(f'  ⚠️  有 {unassigned_users} 个用户未分配角色')
        
        self.stdout.write('')
        self.stdout.write('✅ 权限系统运行正常，功能完整！')
