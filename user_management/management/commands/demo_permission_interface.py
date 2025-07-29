"""
演示权限分配界面功能
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User, Permission
from user_management.models import Role, CustomPermission, PermissionGroup, ObjectPermission
from user_management.permissions import ObjectPermissionManager
from products.models import SPU
import json


class Command(BaseCommand):
    help = '演示权限分配界面功能'
    
    def handle(self, *args, **options):
        self.stdout.write('开始演示权限分配界面功能...')
        
        # 演示权限矩阵
        self.demo_permission_matrix()
        
        # 演示批量权限分配
        self.demo_bulk_permission_assignment()
        
        # 演示角色继承树
        self.demo_role_inheritance_tree()
        
        # 演示用户角色分配
        self.demo_user_role_assignment()
        
        # 演示对象级权限
        self.demo_object_permissions()
        
        self.stdout.write(self.style.SUCCESS('权限分配界面演示完成！'))
    
    def demo_permission_matrix(self):
        """演示权限矩阵功能"""
        self.stdout.write('\n=== 权限矩阵演示 ===')
        
        # 获取所有角色和权限组
        roles = Role.objects.filter(is_active=True)
        permission_groups = PermissionGroup.objects.filter(is_active=True)
        
        self.stdout.write(f'角色数量: {roles.count()}')
        self.stdout.write(f'权限组数量: {permission_groups.count()}')
        
        # 构建权限矩阵
        matrix = {}
        for role in roles:
            role_permissions = role.get_all_permissions()
            matrix[role.group.name] = {
                'direct_permissions': role.group.permissions.count(),
                'total_permissions': len(role_permissions),
                'inherited_permissions': len(role_permissions) - role.group.permissions.count()
            }
        
        # 显示权限矩阵
        self.stdout.write('\n权限分配矩阵:')
        self.stdout.write(f'{"角色":<15} {"直接权限":<10} {"继承权限":<10} {"总权限":<10}')
        self.stdout.write('-' * 50)
        
        for role_name, perms in matrix.items():
            self.stdout.write(
                f'{role_name:<15} '
                f'{perms["direct_permissions"]:<10} '
                f'{perms["inherited_permissions"]:<10} '
                f'{perms["total_permissions"]:<10}'
            )
        
        # 权限覆盖率分析
        total_permissions = Permission.objects.count()
        covered_permissions = set()
        for role in roles:
            covered_permissions.update(role.get_all_permissions())
        
        coverage_rate = (len(covered_permissions) / total_permissions) * 100
        self.stdout.write(f'\n权限覆盖率: {coverage_rate:.1f}% ({len(covered_permissions)}/{total_permissions})')
    
    def demo_bulk_permission_assignment(self):
        """演示批量权限分配"""
        self.stdout.write('\n=== 批量权限分配演示 ===')
        
        # 获取测试角色
        test_roles = Role.objects.filter(group__name__in=['销售设计师', '产品专员'])
        
        if test_roles.count() < 2:
            self.stdout.write('需要至少2个测试角色')
            return
        
        # 获取产品相关权限
        product_permissions = Permission.objects.filter(
            content_type__app_label='products'
        )[:5]  # 取前5个权限作为示例
        
        self.stdout.write(f'选择角色: {[role.group.name for role in test_roles]}')
        self.stdout.write(f'选择权限: {[perm.name for perm in product_permissions]}')
        
        # 模拟批量分配
        assignment_results = []
        for role in test_roles:
            for permission in product_permissions:
                # 检查是否已有权限
                has_permission = permission in role.get_all_permissions()
                assignment_results.append({
                    'role': role.group.name,
                    'permission': permission.name,
                    'action': 'skip' if has_permission else 'assign',
                    'status': 'already_has' if has_permission else 'assigned'
                })
        
        # 显示分配结果
        self.stdout.write('\n批量分配结果:')
        for result in assignment_results:
            status_icon = '✓' if result['status'] == 'assigned' else '○'
            self.stdout.write(
                f'{status_icon} {result["role"]} -> {result["permission"]} ({result["action"]})'
            )
        
        # 统计
        assigned_count = sum(1 for r in assignment_results if r['status'] == 'assigned')
        skipped_count = sum(1 for r in assignment_results if r['status'] == 'already_has')
        
        self.stdout.write(f'\n分配统计: 新分配 {assigned_count}, 已有权限 {skipped_count}')
    
    def demo_role_inheritance_tree(self):
        """演示角色继承树"""
        self.stdout.write('\n=== 角色继承树演示 ===')
        
        # 获取根角色
        root_roles = Role.objects.filter(parent=None, is_active=True)
        
        for root_role in root_roles:
            self.display_role_tree(root_role, 0)
    
    def display_role_tree(self, role, level):
        """递归显示角色树"""
        indent = '  ' * level
        tree_symbol = '└─ ' if level > 0 else ''
        
        # 获取权限统计
        direct_perms = role.group.permissions.count()
        total_perms = len(role.get_all_permissions())
        inherited_perms = total_perms - direct_perms
        
        self.stdout.write(
            f'{indent}{tree_symbol}{role.group.name} '
            f'(级别: {role.level}, 直接: {direct_perms}, 继承: {inherited_perms}, 总计: {total_perms})'
        )
        
        # 显示子角色
        children = role.children.filter(is_active=True)
        for child in children:
            self.display_role_tree(child, level + 1)
    
    def demo_user_role_assignment(self):
        """演示用户角色分配"""
        self.stdout.write('\n=== 用户角色分配演示 ===')
        
        # 获取测试用户
        test_users = User.objects.filter(username__startswith='test_')[:3]
        roles = Role.objects.filter(is_active=True)
        
        if not test_users.exists():
            self.stdout.write('没有找到测试用户')
            return
        
        self.stdout.write('用户角色分配矩阵:')
        
        # 表头
        role_names = [role.group.name for role in roles]
        header = f'{"用户":<15} ' + ' '.join(f'{name:<12}' for name in role_names)
        self.stdout.write(header)
        self.stdout.write('-' * len(header))
        
        # 用户角色矩阵
        for user in test_users:
            user_roles = user.groups.filter(role__isnull=False)
            row = f'{user.username:<15} '
            
            for role in roles:
                has_role = role.group in user_roles
                symbol = '✓' if has_role else '○'
                row += f'{symbol:<12} '
            
            self.stdout.write(row)
        
        # 统计信息
        total_assignments = 0
        for user in test_users:
            total_assignments += user.groups.filter(role__isnull=False).count()
        
        self.stdout.write(f'\n分配统计: {test_users.count()} 个用户, {total_assignments} 个角色分配')
    
    def demo_object_permissions(self):
        """演示对象级权限"""
        self.stdout.write('\n=== 对象级权限演示 ===')
        
        # 获取测试数据
        test_users = User.objects.filter(username__startswith='test_')[:2]
        test_spus = SPU.objects.all()[:3]
        
        if not test_users.exists() or not test_spus.exists():
            self.stdout.write('缺少测试数据')
            return
        
        # 模拟对象权限分配
        object_permissions = []
        
        for i, user in enumerate(test_users):
            for j, spu in enumerate(test_spus):
                if (i + j) % 2 == 0:  # 模拟部分权限分配
                    # 检查是否已有权限
                    has_view = ObjectPermissionManager.has_object_permission(
                        user, 'view_spu', spu
                    )
                    has_change = ObjectPermissionManager.has_object_permission(
                        user, 'change_spu', spu
                    )
                    
                    object_permissions.append({
                        'user': user.username,
                        'object': f'SPU#{spu.id}',
                        'view': has_view,
                        'change': has_change
                    })
        
        # 显示对象权限矩阵
        self.stdout.write('对象权限分配:')
        self.stdout.write(f'{"用户":<15} {"对象":<15} {"查看":<8} {"修改":<8}')
        self.stdout.write('-' * 50)
        
        for perm in object_permissions:
            view_symbol = '✓' if perm['view'] else '○'
            change_symbol = '✓' if perm['change'] else '○'
            
            self.stdout.write(
                f'{perm["user"]:<15} '
                f'{perm["object"]:<15} '
                f'{view_symbol:<8} '
                f'{change_symbol:<8}'
            )
        
        # 统计对象权限
        total_object_perms = ObjectPermission.objects.filter(is_active=True).count()
        active_object_perms = ObjectPermission.objects.filter(
            is_active=True,
            expires_at__isnull=True
        ).count()
        
        self.stdout.write(f'\n对象权限统计: 总计 {total_object_perms}, 永久 {active_object_perms}')
    
    def demo_permission_analytics(self):
        """演示权限分析"""
        self.stdout.write('\n=== 权限分析演示 ===')
        
        # 权限分布分析
        permission_stats = {
            'total_permissions': Permission.objects.count(),
            'custom_permissions': CustomPermission.objects.count(),
            'sensitive_permissions': CustomPermission.objects.filter(is_sensitive=True).count(),
            'approval_permissions': CustomPermission.objects.filter(requires_approval=True).count(),
        }
        
        # 角色分析
        role_stats = {
            'total_roles': Role.objects.count(),
            'active_roles': Role.objects.filter(is_active=True).count(),
            'system_roles': Role.objects.filter(is_system_role=True).count(),
        }
        
        # 用户分析
        user_stats = {
            'total_users': User.objects.count(),
            'active_users': User.objects.filter(is_active=True).count(),
            'users_with_roles': User.objects.filter(groups__role__isnull=False).distinct().count(),
        }
        
        # 显示分析结果
        self.stdout.write('权限系统分析报告:')
        self.stdout.write(f'  权限总数: {permission_stats["total_permissions"]}')
        self.stdout.write(f'  自定义权限: {permission_stats["custom_permissions"]}')
        self.stdout.write(f'  敏感权限: {permission_stats["sensitive_permissions"]}')
        self.stdout.write(f'  需审批权限: {permission_stats["approval_permissions"]}')
        self.stdout.write('')
        self.stdout.write(f'  角色总数: {role_stats["total_roles"]}')
        self.stdout.write(f'  活跃角色: {role_stats["active_roles"]}')
        self.stdout.write(f'  系统角色: {role_stats["system_roles"]}')
        self.stdout.write('')
        self.stdout.write(f'  用户总数: {user_stats["total_users"]}')
        self.stdout.write(f'  活跃用户: {user_stats["active_users"]}')
        self.stdout.write(f'  有角色用户: {user_stats["users_with_roles"]}')
        
        # 权限覆盖率
        if permission_stats['total_permissions'] > 0:
            custom_rate = (permission_stats['custom_permissions'] / permission_stats['total_permissions']) * 100
            sensitive_rate = (permission_stats['sensitive_permissions'] / permission_stats['custom_permissions']) * 100 if permission_stats['custom_permissions'] > 0 else 0
            
            self.stdout.write('')
            self.stdout.write(f'  自定义权限覆盖率: {custom_rate:.1f}%')
            self.stdout.write(f'  敏感权限比例: {sensitive_rate:.1f}%')
        
        # 建议
        self.stdout.write('')
        self.stdout.write('系统建议:')
        
        if user_stats['users_with_roles'] < user_stats['active_users']:
            unassigned = user_stats['active_users'] - user_stats['users_with_roles']
            self.stdout.write(f'  ⚠️  有 {unassigned} 个用户未分配角色')
        
        if permission_stats['sensitive_permissions'] == 0:
            self.stdout.write('  ⚠️  建议标记敏感权限以加强安全控制')
        
        if permission_stats['custom_permissions'] < 10:
            self.stdout.write('  ℹ️  可以考虑添加更多业务相关的自定义权限')
        
        self.stdout.write('  ✅ 权限系统配置完整，功能正常')
    
    def generate_interface_demo_data(self):
        """生成界面演示数据"""
        demo_data = {
            'permission_matrix': self.get_permission_matrix_data(),
            'role_tree': self.get_role_tree_data(),
            'user_assignments': self.get_user_assignment_data(),
            'object_permissions': self.get_object_permission_data(),
        }
        
        # 保存演示数据
        with open('/tmp/permission_demo_data.json', 'w', encoding='utf-8') as f:
            json.dump(demo_data, f, ensure_ascii=False, indent=2)
        
        self.stdout.write('演示数据已保存到 /tmp/permission_demo_data.json')
        
        return demo_data
    
    def get_permission_matrix_data(self):
        """获取权限矩阵数据"""
        roles = Role.objects.filter(is_active=True)
        permission_groups = PermissionGroup.objects.filter(is_active=True)
        
        matrix_data = []
        for group in permission_groups:
            group_data = {
                'group_name': group.name,
                'permissions': []
            }
            
            for permission in group.permissions.all():
                perm_data = {
                    'permission_name': permission.name,
                    'roles': {}
                }
                
                for role in roles:
                    has_permission = permission in role.get_all_permissions()
                    is_inherited = permission not in role.group.permissions.all() and has_permission
                    
                    perm_data['roles'][role.group.name] = {
                        'has_permission': has_permission,
                        'is_inherited': is_inherited
                    }
                
                group_data['permissions'].append(perm_data)
            
            matrix_data.append(group_data)
        
        return matrix_data
    
    def get_role_tree_data(self):
        """获取角色树数据"""
        def build_tree(role):
            return {
                'name': role.group.name,
                'level': role.level,
                'direct_permissions': role.group.permissions.count(),
                'total_permissions': len(role.get_all_permissions()),
                'children': [build_tree(child) for child in role.children.filter(is_active=True)]
            }
        
        root_roles = Role.objects.filter(parent=None, is_active=True)
        return [build_tree(role) for role in root_roles]
    
    def get_user_assignment_data(self):
        """获取用户分配数据"""
        users = User.objects.filter(is_active=True)[:10]  # 限制数量
        roles = Role.objects.filter(is_active=True)
        
        assignments = []
        for user in users:
            user_roles = user.groups.filter(role__isnull=False)
            assignments.append({
                'username': user.username,
                'roles': [role.role.group.name for role in user_roles]
            })
        
        return assignments
    
    def get_object_permission_data(self):
        """获取对象权限数据"""
        object_perms = ObjectPermission.objects.filter(is_active=True)[:20]  # 限制数量
        
        permissions = []
        for perm in object_perms:
            permissions.append({
                'user': perm.user.username,
                'permission': perm.permission.name,
                'object_type': perm.content_type.model,
                'object_id': perm.object_id,
                'granted_at': perm.granted_at.isoformat(),
                'expires_at': perm.expires_at.isoformat() if perm.expires_at else None
            })
        
        return permissions
