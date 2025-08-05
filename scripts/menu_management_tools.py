#!/usr/bin/env python
"""
Flow 菜单管理工具脚本
提供菜单创建、更新、维护的实用工具

使用方法:
python manage.py shell -c "exec(open('scripts/menu_management_tools.py').read())"
"""

import json
from django.contrib.auth.models import User, Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.db.models import Count
from menus.models import Menu


class MenuManager:
    """菜单管理器 - 提供完整的菜单管理功能"""
    
    def __init__(self):
        self.created_count = 0
        self.updated_count = 0
        self.deleted_count = 0
    
    def create_menu(self, name, code, url='', icon='fas fa-circle', 
                   parent_code=None, order=None, is_active=True, 
                   is_external=False, target='_self'):
        """
        创建菜单项
        
        Args:
            name: 菜单显示名称
            code: 菜单唯一编码
            url: 菜单链接地址
            icon: FontAwesome图标类名
            parent_code: 父菜单编码
            order: 排序顺序
            is_active: 是否激活
            is_external: 是否外部链接
            target: 打开方式
        
        Returns:
            Menu: 创建的菜单对象
        """
        parent = None
        if parent_code:
            parent = Menu.objects.filter(code=parent_code).first()
            if not parent:
                print(f"❌ 父菜单不存在: {parent_code}")
                return None
        
        menu, created = Menu.objects.get_or_create(
            code=code,
            defaults={
                'name': name,
                'url': url,
                'icon': icon,
                'parent': parent,
                'order': order or 999,
                'is_active': is_active,
                'is_external': is_external,
                'target': target
            }
        )
        
        if created:
            self.created_count += 1
            print(f"✅ 创建菜单: {name} ({code})")
        else:
            # 更新现有菜单
            menu.name = name
            menu.url = url
            menu.icon = icon
            menu.parent = parent
            if order:
                menu.order = order
            menu.is_active = is_active
            menu.is_external = is_external
            menu.target = target
            menu.save()
            self.updated_count += 1
            print(f"📝 更新菜单: {name} ({code})")
        
        return menu
    
    def create_system_tools_menu(self):
        """创建标准的系统工具菜单"""
        print("🔧 创建系统工具菜单...")
        
        # 创建主菜单
        system_tools = self.create_menu(
            name='系统工具',
            code='system_tools_app',
            url='',
            icon='fas fa-tools',
            order=70
        )
        
        if not system_tools:
            return
        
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
            self.create_menu(
                name=tool['name'],
                code=tool['code'],
                url=tool['url'],
                icon=tool['icon'],
                parent_code='system_tools_app',
                order=tool['order']
            )
        
        print("✅ 系统工具菜单创建完成!")
    
    def batch_update_menus(self, updates):
        """
        批量更新菜单
        
        Args:
            updates: 更新配置列表
            [
                {
                    'code': 'menu_code',
                    'name': '新名称',
                    'url': '新URL',
                    'icon': '新图标',
                    'order': 新顺序
                }
            ]
        """
        print(f"📝 批量更新 {len(updates)} 个菜单...")
        
        for update in updates:
            try:
                menu = Menu.objects.get(code=update['code'])
                
                # 更新字段
                updated_fields = []
                if 'name' in update and update['name'] != menu.name:
                    menu.name = update['name']
                    updated_fields.append('name')
                
                if 'url' in update and update['url'] != menu.url:
                    menu.url = update['url']
                    updated_fields.append('url')
                
                if 'icon' in update and update['icon'] != menu.icon:
                    menu.icon = update['icon']
                    updated_fields.append('icon')
                
                if 'order' in update and update['order'] != menu.order:
                    menu.order = update['order']
                    updated_fields.append('order')
                
                if 'is_active' in update and update['is_active'] != menu.is_active:
                    menu.is_active = update['is_active']
                    updated_fields.append('is_active')
                
                if updated_fields:
                    menu.save()
                    self.updated_count += 1
                    print(f"✅ 更新菜单: {menu.name} ({', '.join(updated_fields)})")
                
            except Menu.DoesNotExist:
                print(f"❌ 菜单不存在: {update['code']}")
    
    def reorder_menus(self, parent_code=None, menu_orders=None):
        """
        重新排序菜单
        
        Args:
            parent_code: 父菜单编码，None表示顶级菜单
            menu_orders: 菜单顺序配置 {'menu_code': order}
        """
        if parent_code:
            try:
                parent = Menu.objects.get(code=parent_code)
                menus = parent.get_children()
                print(f"🔄 重新排序菜单: {parent.name}")
            except Menu.DoesNotExist:
                print(f"❌ 父菜单不存在: {parent_code}")
                return
        else:
            menus = Menu.objects.filter(parent=None)
            print("🔄 重新排序顶级菜单")
        
        if menu_orders:
            # 按指定顺序更新
            for menu in menus:
                if menu.code in menu_orders:
                    new_order = menu_orders[menu.code]
                    if menu.order != new_order:
                        menu.order = new_order
                        menu.save()
                        self.updated_count += 1
                        print(f"  📝 {menu.name}: {menu.order} -> {new_order}")
        else:
            # 自动重新排序
            for i, menu in enumerate(menus.order_by('order'), 1):
                new_order = i * 10
                if menu.order != new_order:
                    menu.order = new_order
                    menu.save()
                    self.updated_count += 1
                    print(f"  📝 {menu.name}: 顺序 -> {new_order}")
        
        print("✅ 菜单顺序调整完成")
    
    def set_menu_permissions(self, menu_code, permission_codes=None, group_names=None):
        """
        设置菜单权限
        
        Args:
            menu_code: 菜单编码
            permission_codes: 权限编码列表
            group_names: 用户组名称列表
        """
        try:
            menu = Menu.objects.get(code=menu_code)
            
            # 设置权限
            if permission_codes:
                permissions = Permission.objects.filter(codename__in=permission_codes)
                menu.permissions.set(permissions)
                print(f"✅ 设置菜单权限: {menu.name} -> {permission_codes}")
            
            # 设置用户组
            if group_names:
                groups = Group.objects.filter(name__in=group_names)
                menu.groups.set(groups)
                print(f"✅ 设置菜单用户组: {menu.name} -> {group_names}")
            
            menu.save()
            
        except Menu.DoesNotExist:
            print(f"❌ 菜单不存在: {menu_code}")
    
    def rebuild_tree(self):
        """重建菜单树结构"""
        print("🌳 重建菜单树结构...")
        Menu.objects.rebuild()
        print("✅ 菜单树结构重建完成!")
    
    def cleanup_invalid_menus(self):
        """清理无效菜单"""
        print("🧹 清理无效菜单...")
        
        # 1. 清理重复菜单
        duplicate_menus = Menu.objects.values('code').annotate(
            count=Count('id')
        ).filter(count__gt=1)
        
        for dup in duplicate_menus:
            menus = Menu.objects.filter(code=dup['code']).order_by('id')
            # 保留第一个，删除其他
            for menu in menus[1:]:
                print(f"🗑️ 删除重复菜单: {menu.name} (ID: {menu.id})")
                menu.delete()
                self.deleted_count += 1
        
        # 2. 清理无效父菜单引用
        invalid_parents = Menu.objects.filter(
            parent__isnull=False,
            parent__is_active=False
        )
        
        for menu in invalid_parents:
            print(f"🔧 修复无效父菜单: {menu.name}")
            menu.parent = None
            menu.save()
            self.updated_count += 1
        
        print(f"✅ 清理完成，删除 {self.deleted_count} 个，修复 {self.updated_count} 个")
    
    def check_health(self):
        """检查菜单系统健康状态"""
        print("🏥 检查菜单系统健康状态...")
        issues = []
        
        # 1. 检查重复编码
        duplicate_codes = Menu.objects.values('code').annotate(
            count=Count('id')
        ).filter(count__gt=1)
        
        if duplicate_codes:
            issues.append(f"发现 {len(duplicate_codes)} 个重复编码")
        
        # 2. 检查孤儿菜单
        orphan_menus = []
        for menu in Menu.objects.exclude(parent=None):
            if menu.parent and not menu.parent.is_active:
                orphan_menus.append(menu)
        
        if orphan_menus:
            issues.append(f"发现 {len(orphan_menus)} 个孤儿菜单")
        
        # 3. 检查MPTT树完整性
        try:
            Menu.objects.rebuild()
        except Exception as e:
            issues.append(f"MPTT树结构异常: {str(e)}")
        
        if issues:
            print("❌ 菜单系统存在问题:")
            for issue in issues:
                print(f"  - {issue}")
        else:
            print("✅ 菜单系统健康状态良好!")
        
        return len(issues) == 0
    
    def get_stats(self):
        """获取菜单统计信息"""
        stats = {
            'total_menus': Menu.objects.count(),
            'active_menus': Menu.objects.filter(is_active=True).count(),
            'top_level_menus': Menu.objects.filter(parent=None).count(),
            'external_menus': Menu.objects.filter(is_external=True).count(),
            'menus_with_permissions': Menu.objects.filter(permissions__isnull=False).distinct().count(),
            'menus_with_groups': Menu.objects.filter(groups__isnull=False).distinct().count(),
        }
        
        print("📊 菜单统计信息:")
        print(f"  总菜单数: {stats['total_menus']}")
        print(f"  激活菜单: {stats['active_menus']}")
        print(f"  顶级菜单: {stats['top_level_menus']}")
        print(f"  外部链接: {stats['external_menus']}")
        print(f"  有权限限制: {stats['menus_with_permissions']}")
        print(f"  有用户组限制: {stats['menus_with_groups']}")
        
        return stats
    
    def print_summary(self):
        """打印操作摘要"""
        print(f"\n📋 操作摘要:")
        print(f"  创建: {self.created_count} 个菜单")
        print(f"  更新: {self.updated_count} 个菜单")
        print(f"  删除: {self.deleted_count} 个菜单")


# 创建全局菜单管理器实例
menu_manager = MenuManager()

# 提供便捷的函数接口
def create_menu(*args, **kwargs):
    """创建菜单的便捷函数"""
    return menu_manager.create_menu(*args, **kwargs)

def create_system_tools():
    """创建系统工具菜单的便捷函数"""
    return menu_manager.create_system_tools_menu()

def rebuild_menu_tree():
    """重建菜单树的便捷函数"""
    return menu_manager.rebuild_tree()

def check_menu_health():
    """检查菜单健康状态的便捷函数"""
    return menu_manager.check_health()

def get_menu_stats():
    """获取菜单统计的便捷函数"""
    return menu_manager.get_stats()

def cleanup_menus():
    """清理菜单的便捷函数"""
    return menu_manager.cleanup_invalid_menus()

# 打印使用说明
print("🎉 菜单管理工具已加载!")
print("\n📖 可用函数:")
print("  - create_menu(name, code, url, icon, parent_code, order)")
print("  - create_system_tools()")
print("  - rebuild_menu_tree()")
print("  - check_menu_health()")
print("  - get_menu_stats()")
print("  - cleanup_menus()")
print("  - menu_manager.方法名() # 使用完整的管理器功能")
print("\n💡 示例:")
print("  create_system_tools()  # 创建系统工具菜单")
print("  check_menu_health()    # 检查菜单健康状态")
print("  get_menu_stats()       # 查看菜单统计")
