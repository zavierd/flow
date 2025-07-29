"""
创建初始菜单数据的管理命令
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from menus.models import Menu


class Command(BaseCommand):
    help = '创建初始菜单数据'
    
    def handle(self, *args, **options):
        self.stdout.write('开始创建初始菜单数据...')
        
        # 创建主菜单
        dashboard = Menu.objects.get_or_create(
            code='dashboard',
            defaults={
                'name': '仪表板',
                'url': '/admin/',
                'icon': 'fas fa-tachometer-alt',
                'order': 10,
                'is_active': True
            }
        )[0]
        
        # 产品管理菜单
        product_menu = Menu.objects.get_or_create(
            code='product_management',
            defaults={
                'name': '产品管理',
                'url': '',
                'icon': 'fas fa-box',
                'order': 20,
                'is_active': True
            }
        )[0]
        
        # 产品管理子菜单
        Menu.objects.get_or_create(
            code='category_management',
            defaults={
                'name': '分类管理',
                'url': '/admin/products/category/',
                'icon': 'fas fa-sitemap',
                'parent': product_menu,
                'order': 10,
                'is_active': True
            }
        )
        
        Menu.objects.get_or_create(
            code='brand_management',
            defaults={
                'name': '品牌管理',
                'url': '/admin/products/brand/',
                'icon': 'fas fa-tag',
                'parent': product_menu,
                'order': 20,
                'is_active': True
            }
        )
        
        Menu.objects.get_or_create(
            code='spu_management',
            defaults={
                'name': 'SPU管理',
                'url': '/admin/products/spu/',
                'icon': 'fas fa-cube',
                'parent': product_menu,
                'order': 30,
                'is_active': True
            }
        )
        
        Menu.objects.get_or_create(
            code='sku_management',
            defaults={
                'name': 'SKU管理',
                'url': '/admin/products/sku/',
                'icon': 'fas fa-cubes',
                'parent': product_menu,
                'order': 40,
                'is_active': True
            }
        )
        
        # 系统管理菜单
        system_menu = Menu.objects.get_or_create(
            code='system_management',
            defaults={
                'name': '系统管理',
                'url': '',
                'icon': 'fas fa-cogs',
                'order': 90,
                'is_active': True
            }
        )[0]
        
        # 系统管理子菜单
        Menu.objects.get_or_create(
            code='menu_management',
            defaults={
                'name': '菜单管理',
                'url': '/admin/menus/menu/',
                'icon': 'fas fa-bars',
                'parent': system_menu,
                'order': 10,
                'is_active': True
            }
        )
        
        Menu.objects.get_or_create(
            code='user_management',
            defaults={
                'name': '用户管理',
                'url': '/admin/auth/user/',
                'icon': 'fas fa-users',
                'parent': system_menu,
                'order': 20,
                'is_active': True
            }
        )
        
        Menu.objects.get_or_create(
            code='group_management',
            defaults={
                'name': '用户组管理',
                'url': '/admin/auth/group/',
                'icon': 'fas fa-users-cog',
                'parent': system_menu,
                'order': 30,
                'is_active': True
            }
        )
        
        self.stdout.write(
            self.style.SUCCESS('初始菜单数据创建完成！')
        )
