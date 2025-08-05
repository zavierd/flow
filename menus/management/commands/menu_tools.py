"""
Django管理命令：菜单工具
提供菜单创建、更新、维护的命令行工具

使用方法:
python manage.py menu_tools --help
python manage.py menu_tools create_system_tools
python manage.py menu_tools check_health
python manage.py menu_tools rebuild_tree
"""

from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User, Group, Permission
from django.db.models import Count
from menus.models import Menu
import json


class Command(BaseCommand):
    help = 'Flow 菜单管理工具'

    def add_arguments(self, parser):
        parser.add_argument(
            'action',
            choices=[
                'create_system_tools',
                'check_health', 
                'rebuild_tree',
                'cleanup',
                'stats',
                'list',
                'create',
                'update',
                'delete',
                'export',
                'import'
            ],
            help='要执行的操作'
        )
        
        # 创建菜单的参数
        parser.add_argument('--name', help='菜单名称')
        parser.add_argument('--code', help='菜单编码')
        parser.add_argument('--url', default='', help='菜单URL')
        parser.add_argument('--icon', default='fas fa-circle', help='菜单图标')
        parser.add_argument('--parent', help='父菜单编码')
        parser.add_argument('--order', type=int, help='排序顺序')
        
        # 导入导出参数
        parser.add_argument('--file', help='导入/导出文件路径')
        
        # 通用参数
        parser.add_argument('--force', action='store_true', help='强制执行操作')
        parser.add_argument('--verbose', action='store_true', help='详细输出')

    def handle(self, *args, **options):
        self.verbosity = options.get('verbosity', 1)
        self.verbose = options.get('verbose', False)
        
        action = options['action']
        
        try:
            if action == 'create_system_tools':
                self.create_system_tools()
            elif action == 'check_health':
                self.check_health()
            elif action == 'rebuild_tree':
                self.rebuild_tree()
            elif action == 'cleanup':
                self.cleanup_menus()
            elif action == 'stats':
                self.show_stats()
            elif action == 'list':
                self.list_menus()
            elif action == 'create':
                self.create_menu(options)
            elif action == 'update':
                self.update_menu(options)
            elif action == 'delete':
                self.delete_menu(options)
            elif action == 'export':
                self.export_menus(options)
            elif action == 'import':
                self.import_menus(options)
            else:
                raise CommandError(f'未知操作: {action}')
                
        except Exception as e:
            raise CommandError(f'操作失败: {str(e)}')

    def create_system_tools(self):
        """创建系统工具菜单"""
        self.stdout.write(self.style.SUCCESS('🔧 创建系统工具菜单...'))
        
        # 创建主菜单
        system_tools, created = Menu.objects.get_or_create(
            code='system_tools_app',
            defaults={
                'name': '系统工具',
                'url': '',
                'icon': 'fas fa-tools',
                'order': 70,
                'is_active': True
            }
        )
        
        if created:
            self.stdout.write('✅ 创建主菜单: 系统工具')
        else:
            self.stdout.write('📝 更新主菜单: 系统工具')
        
        # 创建子菜单
        tools = [
            {
                'name': '系统状态监控',
                'code': 'system_status_monitor',
                'url': '/admin/tools/system-status/',
                'icon': 'fas fa-heartbeat',
                'order': 10
            },
            {
                'name': '价格计算器',
                'code': 'pricing_calculator',
                'url': '/admin/tools/pricing-calculator/',
                'icon': 'fas fa-calculator',
                'order': 20
            },
            {
                'name': '数据清理工具',
                'code': 'data_cleaner',
                'url': '/admin/tools/data-cleaner/',
                'icon': 'fas fa-broom',
                'order': 30
            },
            {
                'name': '数据导入工具',
                'code': 'data_import',
                'url': '/admin/tools/data-import/',
                'icon': 'fas fa-upload',
                'order': 40
            }
        ]
        
        for tool in tools:
            menu, created = Menu.objects.get_or_create(
                code=tool['code'],
                defaults={
                    'name': tool['name'],
                    'url': tool['url'],
                    'icon': tool['icon'],
                    'parent': system_tools,
                    'order': tool['order'],
                    'is_active': True
                }
            )
            
            if created:
                self.stdout.write(f'✅ 创建子菜单: {tool["name"]}')
            else:
                # 更新现有菜单
                menu.name = tool['name']
                menu.url = tool['url']
                menu.icon = tool['icon']
                menu.parent = system_tools
                menu.order = tool['order']
                menu.save()
                self.stdout.write(f'📝 更新子菜单: {tool["name"]}')
        
        # 重建树结构
        Menu.objects.rebuild()
        self.stdout.write(self.style.SUCCESS('✅ 系统工具菜单创建完成!'))

    def check_health(self):
        """检查菜单系统健康状态"""
        self.stdout.write(self.style.SUCCESS('🏥 检查菜单系统健康状态...'))
        issues = []
        
        # 1. 检查重复编码
        duplicate_codes = Menu.objects.values('code').annotate(
            count=Count('id')
        ).filter(count__gt=1)
        
        if duplicate_codes:
            issues.append(f"发现 {len(duplicate_codes)} 个重复编码")
            if self.verbose:
                for dup in duplicate_codes:
                    menus = Menu.objects.filter(code=dup['code'])
                    self.stdout.write(f"  重复编码: {dup['code']} ({menus.count()} 个)")
        
        # 2. 检查孤儿菜单
        orphan_menus = []
        for menu in Menu.objects.exclude(parent=None):
            if menu.parent and not menu.parent.is_active:
                orphan_menus.append(menu)
        
        if orphan_menus:
            issues.append(f"发现 {len(orphan_menus)} 个孤儿菜单")
            if self.verbose:
                for menu in orphan_menus:
                    self.stdout.write(f"  孤儿菜单: {menu.name} (父菜单已停用)")
        
        # 3. 检查MPTT树完整性
        try:
            Menu.objects.rebuild()
        except Exception as e:
            issues.append(f"MPTT树结构异常: {str(e)}")
        
        if issues:
            self.stdout.write(self.style.ERROR('❌ 菜单系统存在问题:'))
            for issue in issues:
                self.stdout.write(f"  - {issue}")
        else:
            self.stdout.write(self.style.SUCCESS('✅ 菜单系统健康状态良好!'))
        
        return len(issues) == 0

    def rebuild_tree(self):
        """重建菜单树结构"""
        self.stdout.write(self.style.SUCCESS('🌳 重建菜单树结构...'))
        Menu.objects.rebuild()
        self.stdout.write(self.style.SUCCESS('✅ 菜单树结构重建完成!'))

    def cleanup_menus(self):
        """清理无效菜单"""
        self.stdout.write(self.style.SUCCESS('🧹 清理无效菜单...'))
        deleted_count = 0
        updated_count = 0
        
        # 1. 清理重复菜单
        duplicate_menus = Menu.objects.values('code').annotate(
            count=Count('id')
        ).filter(count__gt=1)
        
        for dup in duplicate_menus:
            menus = Menu.objects.filter(code=dup['code']).order_by('id')
            # 保留第一个，删除其他
            for menu in menus[1:]:
                self.stdout.write(f'🗑️ 删除重复菜单: {menu.name} (ID: {menu.id})')
                menu.delete()
                deleted_count += 1
        
        # 2. 清理无效父菜单引用
        invalid_parents = Menu.objects.filter(
            parent__isnull=False,
            parent__is_active=False
        )
        
        for menu in invalid_parents:
            self.stdout.write(f'🔧 修复无效父菜单: {menu.name}')
            menu.parent = None
            menu.save()
            updated_count += 1
        
        self.stdout.write(self.style.SUCCESS(
            f'✅ 清理完成，删除 {deleted_count} 个，修复 {updated_count} 个'
        ))

    def show_stats(self):
        """显示菜单统计信息"""
        stats = {
            'total_menus': Menu.objects.count(),
            'active_menus': Menu.objects.filter(is_active=True).count(),
            'top_level_menus': Menu.objects.filter(parent=None).count(),
            'external_menus': Menu.objects.filter(is_external=True).count(),
            'menus_with_permissions': Menu.objects.filter(permissions__isnull=False).distinct().count(),
            'menus_with_groups': Menu.objects.filter(groups__isnull=False).distinct().count(),
        }
        
        self.stdout.write(self.style.SUCCESS('📊 菜单统计信息:'))
        self.stdout.write(f'  总菜单数: {stats["total_menus"]}')
        self.stdout.write(f'  激活菜单: {stats["active_menus"]}')
        self.stdout.write(f'  顶级菜单: {stats["top_level_menus"]}')
        self.stdout.write(f'  外部链接: {stats["external_menus"]}')
        self.stdout.write(f'  有权限限制: {stats["menus_with_permissions"]}')
        self.stdout.write(f'  有用户组限制: {stats["menus_with_groups"]}')

    def list_menus(self):
        """列出所有菜单"""
        self.stdout.write(self.style.SUCCESS('📋 菜单列表:'))
        
        # 获取顶级菜单
        root_menus = Menu.objects.filter(parent=None, is_active=True).order_by('order')
        
        for menu in root_menus:
            self.stdout.write(f'📁 {menu.name} ({menu.code})')
            
            # 获取子菜单
            children = menu.get_children().filter(is_active=True).order_by('order')
            for child in children:
                self.stdout.write(f'  📄 {child.name} -> {child.url}')

    def create_menu(self, options):
        """创建菜单"""
        if not options['name'] or not options['code']:
            raise CommandError('创建菜单需要指定 --name 和 --code 参数')
        
        parent = None
        if options['parent']:
            try:
                parent = Menu.objects.get(code=options['parent'])
            except Menu.DoesNotExist:
                raise CommandError(f'父菜单不存在: {options["parent"]}')
        
        menu, created = Menu.objects.get_or_create(
            code=options['code'],
            defaults={
                'name': options['name'],
                'url': options['url'],
                'icon': options['icon'],
                'parent': parent,
                'order': options['order'] or 999,
                'is_active': True
            }
        )
        
        if created:
            self.stdout.write(self.style.SUCCESS(f'✅ 创建菜单: {options["name"]}'))
        else:
            self.stdout.write(self.style.WARNING(f'📝 菜单已存在: {options["name"]}'))

    def update_menu(self, options):
        """更新菜单"""
        if not options['code']:
            raise CommandError('更新菜单需要指定 --code 参数')
        
        try:
            menu = Menu.objects.get(code=options['code'])
            
            if options['name']:
                menu.name = options['name']
            if options['url'] is not None:
                menu.url = options['url']
            if options['icon']:
                menu.icon = options['icon']
            if options['order'] is not None:
                menu.order = options['order']
            
            menu.save()
            self.stdout.write(self.style.SUCCESS(f'✅ 更新菜单: {menu.name}'))
            
        except Menu.DoesNotExist:
            raise CommandError(f'菜单不存在: {options["code"]}')

    def delete_menu(self, options):
        """删除菜单"""
        if not options['code']:
            raise CommandError('删除菜单需要指定 --code 参数')
        
        try:
            menu = Menu.objects.get(code=options['code'])
            
            if not options['force']:
                # 检查是否有子菜单
                children_count = menu.get_children().count()
                if children_count > 0:
                    raise CommandError(
                        f'菜单 {menu.name} 有 {children_count} 个子菜单，'
                        f'请使用 --force 参数强制删除'
                    )
            
            menu_name = menu.name
            menu.delete()
            self.stdout.write(self.style.SUCCESS(f'✅ 删除菜单: {menu_name}'))
            
        except Menu.DoesNotExist:
            raise CommandError(f'菜单不存在: {options["code"]}')

    def export_menus(self, options):
        """导出菜单配置"""
        filename = options.get('file', 'menus_export.json')
        
        menus = Menu.objects.all().order_by('tree_id', 'lft')
        menu_data = []
        
        for menu in menus:
            menu_dict = {
                'name': menu.name,
                'code': menu.code,
                'url': menu.url,
                'icon': menu.icon,
                'parent_code': menu.parent.code if menu.parent else None,
                'order': menu.order,
                'is_active': menu.is_active,
                'is_external': menu.is_external,
                'target': menu.target,
            }
            menu_data.append(menu_dict)
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(menu_data, f, ensure_ascii=False, indent=2)
        
        self.stdout.write(self.style.SUCCESS(f'✅ 菜单配置已导出到: {filename}'))

    def import_menus(self, options):
        """导入菜单配置"""
        filename = options.get('file', 'menus_export.json')
        
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                menu_data = json.load(f)
        except FileNotFoundError:
            raise CommandError(f'文件不存在: {filename}')
        except json.JSONDecodeError:
            raise CommandError(f'JSON格式错误: {filename}')
        
        created_count = 0
        updated_count = 0
        
        # 先创建所有父菜单
        for menu_dict in menu_data:
            if not menu_dict['parent_code']:
                self._create_menu_from_dict(menu_dict)
                created_count += 1
        
        # 再创建子菜单
        for menu_dict in menu_data:
            if menu_dict['parent_code']:
                self._create_menu_from_dict(menu_dict)
                created_count += 1
        
        Menu.objects.rebuild()
        self.stdout.write(self.style.SUCCESS(
            f'✅ 菜单配置导入完成! 创建/更新 {created_count} 个菜单'
        ))

    def _create_menu_from_dict(self, menu_dict):
        """从字典创建菜单"""
        parent = None
        if menu_dict['parent_code']:
            parent = Menu.objects.filter(code=menu_dict['parent_code']).first()
        
        menu, created = Menu.objects.get_or_create(
            code=menu_dict['code'],
            defaults={
                'name': menu_dict['name'],
                'url': menu_dict['url'],
                'icon': menu_dict['icon'],
                'parent': parent,
                'order': menu_dict['order'],
                'is_active': menu_dict['is_active'],
                'is_external': menu_dict['is_external'],
                'target': menu_dict['target']
            }
        )
        
        return menu
