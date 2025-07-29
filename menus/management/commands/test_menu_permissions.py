"""
测试菜单权限功能的管理命令
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User, Group
from django.utils import timezone
from django.db import models
from datetime import timedelta

from menus.models import Menu, MenuPermission, MenuPermissionManager
from user_management.models import Role


class Command(BaseCommand):
    help = '测试菜单权限功能'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--create-test-data',
            action='store_true',
            help='创建测试数据'
        )
        parser.add_argument(
            '--test-permissions',
            action='store_true',
            help='测试权限检查'
        )
        parser.add_argument(
            '--test-manager',
            action='store_true',
            help='测试权限管理器'
        )
        parser.add_argument(
            '--cleanup',
            action='store_true',
            help='清理测试数据'
        )
    
    def handle(self, *args, **options):
        self.stdout.write('开始测试菜单权限功能...')
        
        if options['cleanup']:
            self.cleanup_test_data()
        
        if options['create_test_data']:
            self.create_test_data()
        
        if options['test_permissions']:
            self.test_permission_checking()
        
        if options['test_manager']:
            self.test_permission_manager()
        
        self.show_system_status()
        
        self.stdout.write(self.style.SUCCESS('菜单权限功能测试完成！'))
    
    def cleanup_test_data(self):
        """清理测试数据"""
        self.stdout.write('清理测试数据...')
        
        # 删除测试菜单权限
        MenuPermission.objects.filter(
            menu__name__startswith='测试菜单'
        ).delete()
        
        # 删除测试菜单
        Menu.objects.filter(name__startswith='测试菜单').delete()
        
        # 删除测试用户
        User.objects.filter(username__startswith='menu_test_').delete()
        
        self.stdout.write('测试数据清理完成')
    
    def create_test_data(self):
        """创建测试数据"""
        self.stdout.write('创建测试数据...')
        
        # 创建测试用户
        test_users = []
        for i in range(3):
            username = f'menu_test_user_{i+1}'
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': f'{username}@test.com',
                    'first_name': f'MenuTest{i+1}',
                    'last_name': 'User'
                }
            )
            if created:
                user.set_password('testpass123')
                user.save()
            test_users.append(user)
        
        # 创建测试菜单
        test_menus = []
        menu_configs = [
            {'name': '测试菜单-主页', 'code': 'test_home', 'url': '/test-home/', 'icon': 'fas fa-home'},
            {'name': '测试菜单-产品', 'code': 'test_products', 'url': '/test-products/', 'icon': 'fas fa-box'},
            {'name': '测试菜单-用户', 'code': 'test_users', 'url': '/test-users/', 'icon': 'fas fa-users'},
            {'name': '测试菜单-设置', 'code': 'test_settings', 'url': '/test-settings/', 'icon': 'fas fa-cog'},
        ]

        for config in menu_configs:
            menu, created = Menu.objects.get_or_create(
                code=config['code'],
                defaults={
                    'name': config['name'],
                    'url': config['url'],
                    'icon': config['icon'],
                    'order': len(test_menus) + 1,
                    'is_active': True
                }
            )
            test_menus.append(menu)
        
        # 创建子菜单
        if len(test_menus) >= 2:
            submenu, created = Menu.objects.get_or_create(
                code='test_product_list',
                defaults={
                    'name': '测试菜单-产品列表',
                    'parent': test_menus[1],  # 产品菜单的子菜单
                    'url': '/test-products/list/',
                    'icon': 'fas fa-list',
                    'order': 1,
                    'is_active': True
                }
            )
            test_menus.append(submenu)
        
        self.stdout.write(f'✓ 创建了 {len(test_users)} 个测试用户')
        self.stdout.write(f'✓ 创建了 {len(test_menus)} 个测试菜单')
        
        # 创建测试权限
        self.create_test_permissions(test_users, test_menus)
    
    def create_test_permissions(self, users, menus):
        """创建测试权限"""
        self.stdout.write('创建测试权限...')
        
        permissions_created = 0
        
        # 为第一个用户分配所有菜单的查看权限
        for menu in menus:
            perm, created = MenuPermission.objects.get_or_create(
                menu=menu,
                user=users[0],
                permission_type='view',
                defaults={
                    'source': 'manual',
                    'priority': 1
                }
            )
            if created:
                permissions_created += 1
        
        # 为第二个用户分配部分菜单的管理权限
        for menu in menus[:2]:
            perm, created = MenuPermission.objects.get_or_create(
                menu=menu,
                user=users[1],
                permission_type='manage',
                defaults={
                    'source': 'manual',
                    'priority': 2
                }
            )
            if created:
                permissions_created += 1
        
        # 为第三个用户创建拒绝权限
        if len(menus) > 2:
            perm, created = MenuPermission.objects.get_or_create(
                menu=menus[2],
                user=users[2],
                permission_type='view',
                defaults={
                    'is_denied': True,
                    'source': 'manual',
                    'priority': 3
                }
            )
            if created:
                permissions_created += 1
        
        # 创建带有时间限制的权限
        if len(menus) > 3:
            perm, created = MenuPermission.objects.get_or_create(
                menu=menus[3],
                user=users[0],
                permission_type='access',
                defaults={
                    'valid_from': timezone.now(),
                    'valid_until': timezone.now() + timedelta(days=30),
                    'source': 'manual',
                    'priority': 1,
                    'conditions': {
                        'time_restrictions': {
                            'weekdays': [0, 1, 2, 3, 4],  # 工作日
                            'hours': list(range(9, 18))   # 工作时间
                        }
                    }
                }
            )
            if created:
                permissions_created += 1
        
        self.stdout.write(f'✓ 创建了 {permissions_created} 个测试权限')
    
    def test_permission_checking(self):
        """测试权限检查"""
        self.stdout.write('\n=== 测试权限检查 ===')
        
        # 获取测试数据
        test_users = User.objects.filter(username__startswith='menu_test_')
        test_menus = Menu.objects.filter(name__startswith='测试菜单')
        
        if not test_users.exists() or not test_menus.exists():
            self.stdout.write('缺少测试数据，请先运行 --create-test-data')
            return
        
        # 测试每个用户对每个菜单的权限
        for user in test_users:
            self.stdout.write(f'\n用户 {user.username} 的菜单权限:')
            
            for menu in test_menus:
                permissions = {
                    'view': menu.has_permission(user, 'view'),
                    'access': menu.has_permission(user, 'access'),
                    'manage': menu.has_permission(user, 'manage'),
                }
                
                perm_summary = menu.get_permission_summary(user)
                
                # 显示权限状态
                perm_icons = []
                for perm_type, has_perm in permissions.items():
                    icon = '✓' if has_perm else '✗'
                    perm_icons.append(f'{perm_type}:{icon}')
                
                perm_str = ' '.join(perm_icons)
                sources_str = ', '.join(perm_summary['sources']) if perm_summary['sources'] else '无'
                
                self.stdout.write(f'  {menu.name}: {perm_str} (来源: {sources_str})')
    
    def test_permission_manager(self):
        """测试权限管理器"""
        self.stdout.write('\n=== 测试权限管理器 ===')
        
        # 获取测试数据
        test_users = User.objects.filter(username__startswith='menu_test_')
        test_menus = Menu.objects.filter(name__startswith='测试菜单')
        
        if not test_users.exists() or not test_menus.exists():
            self.stdout.write('缺少测试数据，请先运行 --create-test-data')
            return
        
        user = test_users.first()
        
        # 测试获取用户可访问的菜单
        accessible_menus = MenuPermissionManager.get_user_accessible_menus(user, 'view')
        self.stdout.write(f'用户 {user.username} 可访问的菜单数量: {len(accessible_menus)}')
        
        for menu in accessible_menus:
            self.stdout.write(f'  - {menu.name}')
        
        # 测试构建菜单树
        menu_tree = MenuPermissionManager.build_user_menu_tree(user, 'view')
        self.stdout.write(f'\n用户 {user.username} 的菜单树:')
        
        for root_menu in menu_tree:
            self.display_menu_tree(root_menu, 0)
        
        # 测试权限冲突检查
        conflicts = MenuPermissionManager.get_permission_conflicts(user)
        if conflicts:
            self.stdout.write(f'\n检测到 {len(conflicts)} 个权限冲突:')
            for conflict in conflicts:
                menu = Menu.objects.get(id=conflict['menu_id'])
                self.stdout.write(f'  菜单: {menu.name}, 权限类型: {conflict["permission_type"]}')
        else:
            self.stdout.write('\n未检测到权限冲突')
        
        # 测试批量权限分配
        if len(test_users) >= 2 and len(test_menus) >= 2:
            self.stdout.write('\n测试批量权限分配...')
            
            targets = test_users[:2]
            menus = test_menus[:2]
            
            permissions = MenuPermissionManager.bulk_assign_permissions(
                targets, menus, 'access', source='bulk_test'
            )
            
            self.stdout.write(f'批量分配了 {len(permissions)} 个权限')
    
    def display_menu_tree(self, menu, level):
        """递归显示菜单树"""
        indent = '  ' * level
        tree_symbol = '└─ ' if level > 0 else ''
        
        self.stdout.write(f'{indent}{tree_symbol}{menu.name}')
        
        # 显示子菜单
        if hasattr(menu, '_children'):
            for child in menu._children:
                self.display_menu_tree(child, level + 1)
    
    def show_system_status(self):
        """显示系统状态"""
        self.stdout.write('\n=== 菜单权限系统状态 ===')
        
        # 统计信息
        total_menus = Menu.objects.count()
        active_menus = Menu.objects.filter(is_active=True).count()
        total_permissions = MenuPermission.objects.count()
        active_permissions = MenuPermission.objects.filter(
            models.Q(valid_until__isnull=True) | models.Q(valid_until__gte=timezone.now())
        ).count()
        
        self.stdout.write(f'菜单总数: {total_menus}')
        self.stdout.write(f'活跃菜单: {active_menus}')
        self.stdout.write(f'权限总数: {total_permissions}')
        self.stdout.write(f'有效权限: {active_permissions}')
        
        # 权限类型分布
        permission_types = MenuPermission.objects.values('permission_type').annotate(
            count=models.Count('id')
        )
        
        self.stdout.write('\n权限类型分布:')
        for perm_type in permission_types:
            self.stdout.write(f'  {perm_type["permission_type"]}: {perm_type["count"]} 个')
        
        # 权限来源分布
        permission_sources = MenuPermission.objects.values('source').annotate(
            count=models.Count('id')
        )
        
        self.stdout.write('\n权限来源分布:')
        for source in permission_sources:
            self.stdout.write(f'  {source["source"]}: {source["count"]} 个')
        
        # 显示使用建议
        self.stdout.write('\n使用建议:')
        self.stdout.write('  创建测试数据: python manage.py test_menu_permissions --create-test-data')
        self.stdout.write('  测试权限检查: python manage.py test_menu_permissions --test-permissions')
        self.stdout.write('  测试管理器: python manage.py test_menu_permissions --test-manager')
        self.stdout.write('  清理数据: python manage.py test_menu_permissions --cleanup')
