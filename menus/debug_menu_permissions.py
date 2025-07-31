"""
菜单权限调试脚本
深入分析每个菜单的权限检查情况，找出为什么某些菜单没有显示
"""

from django.contrib.auth.models import User
from django.test import RequestFactory
from .models import Menu
from .simpleui_integration import get_dynamic_simpleui_config


def debug_menu_permissions():
    """调试菜单权限问题"""
    print("=== 菜单权限详细调试 ===")
    
    # 获取超级用户
    try:
        user = User.objects.filter(is_superuser=True).first()
        if not user:
            print("❌ 没有找到超级用户")
            return
        
        print(f"✅ 使用超级用户: {user.username}")
        print(f"   - is_superuser: {user.is_superuser}")
        print(f"   - is_staff: {user.is_staff}")
        print(f"   - is_active: {user.is_active}")
        
        # 获取所有激活菜单
        all_menus = Menu.objects.filter(is_active=True).order_by('order', 'id')
        print(f"\n📊 数据库中激活菜单总数: {all_menus.count()}")
        
        # 分析每个菜单的权限情况
        root_menus = []
        child_menus = []
        
        for menu in all_menus:
            if menu.parent is None:
                root_menus.append(menu)
            else:
                child_menus.append(menu)
        
        print(f"   - 根菜单数量: {len(root_menus)}")
        print(f"   - 子菜单数量: {len(child_menus)}")
        
        # 详细检查每个根菜单
        print(f"\n🔍 根菜单权限检查:")
        accessible_root_menus = []
        
        for i, menu in enumerate(root_menus, 1):
            has_perm = menu.has_permission(user, 'view')
            print(f"   {i}. {menu.name} (ID: {menu.id})")
            print(f"      - URL: {menu.url}")
            print(f"      - 权限检查结果: {'✅ 通过' if has_perm else '❌ 拒绝'}")
            
            if has_perm:
                accessible_root_menus.append(menu)
                
                # 检查子菜单
                children = menu.get_children().filter(is_active=True).order_by('order')
                if children.exists():
                    accessible_children = []
                    print(f"      - 子菜单检查:")
                    for j, child in enumerate(children, 1):
                        child_has_perm = child.has_permission(user, 'view')
                        print(f"        {i}.{j} {child.name} (ID: {child.id}): {'✅' if child_has_perm else '❌'}")
                        if child_has_perm:
                            accessible_children.append(child)
                    print(f"      - 可访问子菜单: {len(accessible_children)}/{len(children)}")
            else:
                # 分析为什么被拒绝
                print(f"      - 拒绝原因分析:")
                print(f"        * is_active: {menu.is_active}")
                print(f"        * is_superuser: {user.is_superuser}")
                
                # 检查MenuPermission
                try:
                    from .models import MenuPermission
                    menu_permissions = MenuPermission.get_user_menu_permissions(user, menu)
                    print(f"        * MenuPermission数量: {len(menu_permissions)}")
                    for perm in menu_permissions:
                        print(f"          - {perm.permission_type}: {'拒绝' if perm.is_denied else '允许'}")
                except Exception as e:
                    print(f"        * MenuPermission检查失败: {e}")
                
                # 检查传统权限
                try:
                    legacy_result = menu._check_legacy_permissions(user)
                    print(f"        * 传统权限检查: {'✅' if legacy_result else '❌'}")
                    print(f"        * 用户组要求: {menu.groups.count()}")
                    print(f"        * 权限要求: {menu.permissions.count()}")
                except Exception as e:
                    print(f"        * 传统权限检查失败: {e}")
        
        print(f"\n📋 权限检查总结:")
        print(f"   - 可访问根菜单: {len(accessible_root_menus)}/{len(root_menus)}")
        
        # 测试SimpleUI配置生成
        print(f"\n🔧 SimpleUI配置生成测试:")
        factory = RequestFactory()
        request = factory.get('/admin/')
        request.user = user
        
        config = get_dynamic_simpleui_config(request)
        generated_menus = config.get('menus', [])
        print(f"   - 生成的菜单数量: {len(generated_menus)}")
        
        # 对比分析
        if len(generated_menus) != len(accessible_root_menus):
            print(f"   ⚠️  生成菜单数量与权限检查结果不一致!")
            print(f"   - 权限检查通过: {len(accessible_root_menus)}")
            print(f"   - 实际生成: {len(generated_menus)}")
        
        return {
            'total_menus': all_menus.count(),
            'root_menus': len(root_menus),
            'accessible_root_menus': len(accessible_root_menus),
            'generated_menus': len(generated_menus),
            'user': user
        }
        
    except Exception as e:
        print(f"❌ 调试失败: {e}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    import os
    import django
    
    # 设置Django环境
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
    django.setup()
    
    debug_menu_permissions()
