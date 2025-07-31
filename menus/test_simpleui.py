"""
SimpleUI动态菜单测试脚本
用于验证动态菜单配置是否正确工作
"""

from django.conf import settings
from django.contrib.auth.models import User
from django.test import RequestFactory
from .simpleui_integration import get_dynamic_simpleui_config


def test_simpleui_config():
    """测试SimpleUI动态配置"""
    print("=== SimpleUI动态菜单配置测试 ===")
    
    # 创建模拟请求
    factory = RequestFactory()
    request = factory.get('/admin/')
    
    # 获取超级用户
    try:
        user = User.objects.filter(is_superuser=True).first()
        if not user:
            print("❌ 没有找到超级用户")
            return
        
        request.user = user
        print(f"✅ 使用用户: {user.username}")
        
        # 获取动态配置
        config = get_dynamic_simpleui_config(request)
        
        print(f"✅ 动态配置获取成功")
        print(f"   - system_keep: {config.get('system_keep')}")
        print(f"   - dynamic: {config.get('dynamic')}")
        print(f"   - 菜单数量: {len(config.get('menus', []))}")
        
        # 显示菜单详情
        menus = config.get('menus', [])
        if menus:
            print("\n📋 动态菜单列表:")
            for i, menu in enumerate(menus[:5], 1):  # 只显示前5个
                print(f"   {i}. {menu.get('name')} ({menu.get('url')})")
                if menu.get('models'):
                    for j, model in enumerate(menu['models'][:3], 1):  # 只显示前3个子菜单
                        print(f"      {i}.{j} {model.get('name')} ({model.get('url')})")
            
            if len(menus) > 5:
                print(f"   ... 还有 {len(menus) - 5} 个菜单")
        else:
            print("⚠️  没有找到动态菜单")
        
        # 检查当前SimpleUI配置
        print(f"\n🔧 当前SIMPLEUI_CONFIG:")
        simpleui_config = getattr(settings, 'SIMPLEUI_CONFIG', {})
        print(f"   - system_keep: {simpleui_config.get('system_keep')}")
        print(f"   - dynamic: {simpleui_config.get('dynamic')}")
        print(f"   - 配置菜单数量: {len(simpleui_config.get('menus', []))}")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    import os
    import django
    
    # 设置Django环境
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
    django.setup()
    
    test_simpleui_config()
