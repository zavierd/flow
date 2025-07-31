"""
菜单显示方式对比脚本
对比不同的菜单显示策略，帮助用户选择最合适的显示方式
"""

from django.contrib.auth.models import User
from django.test import RequestFactory
from .models import Menu
from .simpleui_integration import get_dynamic_simpleui_config


def compare_menu_display_strategies():
    """对比不同的菜单显示策略"""
    print("=== 菜单显示策略对比 ===")
    
    # 获取超级用户
    user = User.objects.filter(is_superuser=True).first()
    if not user:
        print("❌ 没有找到超级用户")
        return
    
    # 获取所有激活菜单
    all_menus = Menu.objects.filter(is_active=True).order_by('order', 'id')
    root_menus = all_menus.filter(parent=None)
    child_menus = all_menus.exclude(parent=None)
    
    print(f"📊 菜单数据统计:")
    print(f"   - 总菜单数: {all_menus.count()}")
    print(f"   - 根菜单数: {root_menus.count()}")
    print(f"   - 子菜单数: {child_menus.count()}")
    
    # 策略1：当前的层级结构显示
    print(f"\n🏗️  策略1：层级结构显示（当前实现）")
    factory = RequestFactory()
    request = factory.get('/admin/')
    request.user = user
    
    hierarchical_config = get_dynamic_simpleui_config(request)
    hierarchical_menus = hierarchical_config.get('menus', [])
    
    print(f"   - 显示的菜单项数: {len(hierarchical_menus)}")
    print(f"   - 菜单结构:")
    total_items = 0
    for i, menu in enumerate(hierarchical_menus, 1):
        print(f"     {i}. {menu['name']}")
        total_items += 1
        if menu.get('models'):
            for j, model in enumerate(menu['models'], 1):
                print(f"        {i}.{j} {model['name']}")
                total_items += 1
    print(f"   - 实际可见菜单项总数: {total_items}")
    
    # 策略2：扁平化显示（所有菜单都在同一级别）
    print(f"\n📋 策略2：扁平化显示")
    flat_menus = []
    for menu in all_menus:
        if menu.has_permission(user, 'view'):
            flat_menus.append({
                'name': menu.name,
                'icon': menu.icon or 'fas fa-circle',
                'url': menu.url or '#',
            })
    
    print(f"   - 显示的菜单项数: {len(flat_menus)}")
    print(f"   - 菜单列表:")
    for i, menu in enumerate(flat_menus, 1):
        print(f"     {i}. {menu['name']}")
    
    # 策略3：混合显示（保留系统菜单 + 动态菜单）
    print(f"\n🔀 策略3：混合显示（系统菜单 + 动态菜单）")
    mixed_config = {
        'system_keep': True,  # 保留系统菜单
        'dynamic': True,
        'menus': hierarchical_menus
    }
    print(f"   - 动态菜单项数: {len(hierarchical_menus)}")
    print(f"   - 系统菜单: 保留Django原生应用菜单")
    print(f"   - 总显示项: 系统菜单 + {len(hierarchical_menus)} 个动态菜单")
    
    # 策略4：只显示有URL的菜单（过滤掉纯分组菜单）
    print(f"\n🔗 策略4：只显示可点击菜单")
    clickable_menus = []
    for menu in all_menus:
        if menu.has_permission(user, 'view') and menu.url and menu.url.strip():
            clickable_menus.append({
                'name': menu.name,
                'icon': menu.icon or 'fas fa-circle',
                'url': menu.url,
            })
    
    print(f"   - 可点击菜单项数: {len(clickable_menus)}")
    print(f"   - 菜单列表:")
    for i, menu in enumerate(clickable_menus, 1):
        print(f"     {i}. {menu['name']} -> {menu['url']}")
    
    # 推荐策略
    print(f"\n💡 推荐策略分析:")
    print(f"   - 如果用户希望看到更多菜单项，推荐策略3（混合显示）")
    print(f"   - 如果用户希望简洁的层级结构，推荐策略1（当前实现）")
    print(f"   - 如果用户希望所有菜单平铺显示，推荐策略2（扁平化）")
    print(f"   - 如果用户只关心可操作的菜单，推荐策略4（只显示可点击）")
    
    return {
        'hierarchical': len(hierarchical_menus),
        'hierarchical_total_items': total_items,
        'flat': len(flat_menus),
        'clickable': len(clickable_menus),
        'total_in_db': all_menus.count()
    }


if __name__ == "__main__":
    import os
    import django
    
    # 设置Django环境
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
    django.setup()
    
    compare_menu_display_strategies()
