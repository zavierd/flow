"""
初始化角色数据的管理命令
基于权限分析结果创建标准角色体系
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from user_management.models import Role, RolePermissionTemplate, PermissionGroup
from django.db import transaction


class Command(BaseCommand):
    help = '初始化角色数据和权限体系'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='强制重新创建角色（会删除现有角色）'
        )
        
        parser.add_argument(
            '--migrate-existing',
            action='store_true',
            help='迁移现有用户组到新角色体系'
        )
    
    def handle(self, *args, **options):
        self.stdout.write('开始初始化角色数据...')
        
        with transaction.atomic():
            if options['force']:
                self.cleanup_existing_roles()
            
            # 创建权限分组
            self.create_permission_groups()
            
            # 创建权限模板
            self.create_permission_templates()
            
            # 创建角色体系
            self.create_role_hierarchy()
            
            if options['migrate_existing']:
                self.migrate_existing_groups()
        
        self.stdout.write(self.style.SUCCESS('角色数据初始化完成！'))
    
    def cleanup_existing_roles(self):
        """清理现有角色数据"""
        self.stdout.write('清理现有角色数据...')
        Role.objects.all().delete()
        RolePermissionTemplate.objects.all().delete()
        PermissionGroup.objects.all().delete()
    
    def create_permission_groups(self):
        """创建权限分组"""
        self.stdout.write('创建权限分组...')
        
        groups_data = [
            {
                'name': '产品查看权限',
                'code': 'product_view',
                'description': '产品相关的查看权限',
                'group_type': 'module',
                'icon': 'fas fa-eye',
                'color': 'info',
                'permissions': ['products.view_spu', 'products.view_sku', 'products.view_category', 'products.view_brand']
            },
            {
                'name': '产品管理权限',
                'code': 'product_manage',
                'description': '产品相关的管理权限',
                'group_type': 'module',
                'icon': 'fas fa-cogs',
                'color': 'primary',
                'permissions': ['products.add_spu', 'products.change_spu', 'products.add_sku', 'products.change_sku']
            },
            {
                'name': '导入导出权限',
                'code': 'import_export',
                'description': '数据导入导出相关权限',
                'group_type': 'function',
                'icon': 'fas fa-exchange-alt',
                'color': 'warning',
                'permissions': ['products.add_importtask', 'products.change_importtask', 'products.view_importtask']
            },
            {
                'name': '系统管理权限',
                'code': 'system_admin',
                'description': '系统级管理权限',
                'group_type': 'system',
                'icon': 'fas fa-shield-alt',
                'color': 'danger',
                'permissions': ['auth.add_user', 'auth.change_user', 'auth.add_group', 'auth.change_group']
            },
            {
                'name': '菜单管理权限',
                'code': 'menu_manage',
                'description': '菜单管理相关权限',
                'group_type': 'system',
                'icon': 'fas fa-bars',
                'color': 'success',
                'permissions': ['menus.add_menu', 'menus.change_menu', 'menus.view_menu']
            }
        ]
        
        for group_data in groups_data:
            permissions_codenames = group_data.pop('permissions')
            group, created = PermissionGroup.objects.get_or_create(
                code=group_data['code'],
                defaults=group_data
            )
            
            if created:
                # 添加权限到分组
                for perm_codename in permissions_codenames:
                    try:
                        app_label, codename = perm_codename.split('.')
                        permission = Permission.objects.get(
                            codename=codename,
                            content_type__app_label=app_label
                        )
                        group.permissions.add(permission)
                    except (Permission.DoesNotExist, ValueError):
                        self.stdout.write(
                            self.style.WARNING(f'权限 {perm_codename} 不存在，跳过')
                        )
                
                self.stdout.write(f'✓ 创建权限分组: {group.name}')
    
    def create_permission_templates(self):
        """创建权限模板"""
        self.stdout.write('创建权限模板...')
        
        templates_data = [
            {
                'name': '基础查看模板',
                'code': 'basic_view',
                'description': '基础的查看权限模板',
                'template_type': 'basic',
                'permission_groups': ['product_view']
            },
            {
                'name': '产品管理模板',
                'code': 'product_management',
                'description': '产品管理相关权限模板',
                'template_type': 'business',
                'permission_groups': ['product_view', 'product_manage', 'import_export']
            },
            {
                'name': '系统管理模板',
                'code': 'system_management',
                'description': '系统管理权限模板',
                'template_type': 'system',
                'permission_groups': ['system_admin', 'menu_manage']
            }
        ]
        
        for template_data in templates_data:
            permission_groups = template_data.pop('permission_groups')
            template, created = RolePermissionTemplate.objects.get_or_create(
                code=template_data['code'],
                defaults=template_data
            )
            
            if created:
                # 添加权限组的权限到模板
                for group_code in permission_groups:
                    try:
                        perm_group = PermissionGroup.objects.get(code=group_code)
                        template.permissions.add(*perm_group.permissions.all())
                    except PermissionGroup.DoesNotExist:
                        self.stdout.write(
                            self.style.WARNING(f'权限组 {group_code} 不存在，跳过')
                        )
                
                self.stdout.write(f'✓ 创建权限模板: {template.name}')
    
    def create_role_hierarchy(self):
        """创建角色继承体系"""
        self.stdout.write('创建角色继承体系...')
        
        # 角色定义
        roles_data = [
            {
                'name': '系统管理员',
                'code': 'system_administrator',
                'description': '系统级管理员，拥有最高权限',
                'level': 10,
                'role_type': 'system',
                'is_system_role': True,
                'template': 'system_management'
            },
            {
                'name': '产品管理员',
                'code': 'product_manager',
                'description': '产品管理员，负责产品体系管理',
                'level': 5,
                'role_type': 'business',
                'parent': 'system_administrator',
                'template': 'product_management'
            },
            {
                'name': '产品专员',
                'code': 'product_specialist',
                'description': '产品专员，负责产品信息维护',
                'level': 3,
                'role_type': 'business',
                'parent': 'product_manager',
                'template': 'product_management'
            },
            {
                'name': '销售设计师',
                'code': 'sales_designer',
                'description': '销售设计师，负责产品展示和客户沟通',
                'level': 2,
                'role_type': 'business',
                'parent': 'product_specialist',
                'template': 'basic_view'
            },
            {
                'name': '数据分析师',
                'code': 'data_analyst',
                'description': '数据分析师，负责数据分析和报表',
                'level': 3,
                'role_type': 'business',
                'parent': 'product_manager',
                'template': 'basic_view'
            }
        ]
        
        # 第一轮：创建角色和用户组
        created_roles = {}
        for role_data in roles_data:
            template_code = role_data.pop('template', None)
            parent_code = role_data.pop('parent', None)
            role_name = role_data.pop('name')  # 提取name字段

            # 创建或获取用户组
            group, group_created = Group.objects.get_or_create(
                name=role_name
            )

            # 创建角色
            role, role_created = Role.objects.get_or_create(
                code=role_data['code'],
                defaults={
                    'group': group,
                    **role_data
                }
            )
            
            created_roles[role_data['code']] = {
                'role': role,
                'parent_code': parent_code,
                'template_code': template_code
            }

            if role_created:
                self.stdout.write(f'✓ 创建角色: {role.group.name}')
        
        # 第二轮：设置父子关系和应用权限模板
        for role_code, role_info in created_roles.items():
            role = role_info['role']
            parent_code = role_info['parent_code']
            template_code = role_info['template_code']
            
            # 设置父角色
            if parent_code and parent_code in created_roles:
                parent_role = created_roles[parent_code]['role']
                role.parent = parent_role
                role.save()
                self.stdout.write(f'✓ 设置 {role.group.name} 的父角色为 {parent_role.group.name}')
            
            # 应用权限模板
            if template_code:
                try:
                    template = RolePermissionTemplate.objects.get(code=template_code)
                    template.apply_to_role(role)
                    self.stdout.write(f'✓ 为 {role.group.name} 应用权限模板 {template.name}')
                except RolePermissionTemplate.DoesNotExist:
                    self.stdout.write(
                        self.style.WARNING(f'权限模板 {template_code} 不存在，跳过')
                    )
    
    def migrate_existing_groups(self):
        """迁移现有用户组"""
        self.stdout.write('迁移现有用户组...')
        
        # 映射现有用户组到新角色
        group_mapping = {
            '产品专员': 'product_specialist',
            '销售设计师': 'sales_designer', 
            '产品管理员': 'product_manager'
        }
        
        for old_group_name, new_role_code in group_mapping.items():
            try:
                old_group = Group.objects.get(name=old_group_name)
                new_role = Role.objects.get(code=new_role_code)
                
                # 迁移用户
                for user in old_group.user_set.all():
                    user.groups.remove(old_group)
                    user.groups.add(new_role.group)
                    self.stdout.write(f'✓ 迁移用户 {user.username} 到角色 {new_role.group.name}')
                
                # 删除旧用户组（如果没有其他用户）
                if not old_group.user_set.exists():
                    old_group.delete()
                    self.stdout.write(f'✓ 删除旧用户组 {old_group_name}')
                
            except Group.DoesNotExist:
                self.stdout.write(
                    self.style.WARNING(f'旧用户组 {old_group_name} 不存在，跳过')
                )
            except Role.DoesNotExist:
                self.stdout.write(
                    self.style.WARNING(f'新角色 {new_role_code} 不存在，跳过')
                )
