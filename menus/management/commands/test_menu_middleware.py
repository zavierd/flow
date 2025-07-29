"""
测试菜单权限中间件功能
"""

from django.core.management.base import BaseCommand
from django.test import RequestFactory, Client
from django.contrib.auth.models import User, AnonymousUser
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.auth.middleware import AuthenticationMiddleware
from django.contrib.messages.middleware import MessageMiddleware
from django.urls import reverse

from menus.middleware import MenuPermissionMiddleware, MenuContextMiddleware, MenuCacheMiddleware
from menus.models import Menu, MenuPermission


class Command(BaseCommand):
    help = '测试菜单权限中间件功能'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--test-permission-middleware',
            action='store_true',
            help='测试权限检查中间件'
        )
        parser.add_argument(
            '--test-context-middleware',
            action='store_true',
            help='测试菜单上下文中间件'
        )
        parser.add_argument(
            '--test-cache-middleware',
            action='store_true',
            help='测试菜单缓存中间件'
        )
        parser.add_argument(
            '--test-integration',
            action='store_true',
            help='测试中间件集成'
        )
    
    def handle(self, *args, **options):
        self.stdout.write('开始测试菜单权限中间件...')
        
        if options['test_permission_middleware']:
            self.test_permission_middleware()
        
        if options['test_context_middleware']:
            self.test_context_middleware()
        
        if options['test_cache_middleware']:
            self.test_cache_middleware()
        
        if options['test_integration']:
            self.test_middleware_integration()
        
        self.show_middleware_status()
        
        self.stdout.write(self.style.SUCCESS('菜单权限中间件测试完成！'))
    
    def test_permission_middleware(self):
        """测试权限检查中间件"""
        self.stdout.write('\n=== 测试权限检查中间件 ===')
        
        # 创建请求工厂
        factory = RequestFactory()
        middleware = MenuPermissionMiddleware(lambda r: None)
        
        # 获取测试用户和菜单
        test_user = User.objects.filter(username__startswith='menu_test_').first()
        test_menu = Menu.objects.filter(name__startswith='测试菜单').first()
        
        if not test_user or not test_menu:
            self.stdout.write('缺少测试数据，请先运行菜单权限测试')
            return
        
        # 测试1: 未认证用户访问保护页面
        self.stdout.write('测试1: 未认证用户访问保护页面')
        request = factory.get('/admin/menus/')
        request.user = AnonymousUser()
        self.add_middleware_attributes(request)
        
        response = middleware.process_request(request)
        if response:
            self.stdout.write(f'✓ 未认证用户被正确拒绝 (状态码: {response.status_code})')
        else:
            self.stdout.write('✗ 未认证用户未被拒绝')
        
        # 测试2: 有权限用户访问
        self.stdout.write('\n测试2: 有权限用户访问')
        request = factory.get(test_menu.url)
        request.user = test_user
        self.add_middleware_attributes(request)
        
        response = middleware.process_request(request)
        if response is None:
            self.stdout.write('✓ 有权限用户访问成功')
            if hasattr(request, 'current_menu'):
                self.stdout.write(f'  当前菜单: {request.current_menu.name}')
        else:
            self.stdout.write(f'✗ 有权限用户被拒绝 (状态码: {response.status_code})')
        
        # 测试3: 无权限用户访问
        self.stdout.write('\n测试3: 无权限用户访问')
        other_user = User.objects.create_user('temp_test_user', 'temp@test.com', 'password')
        request = factory.get(test_menu.url)
        request.user = other_user
        self.add_middleware_attributes(request)
        
        response = middleware.process_request(request)
        if response:
            self.stdout.write(f'✓ 无权限用户被正确拒绝 (状态码: {response.status_code})')
        else:
            self.stdout.write('✗ 无权限用户未被拒绝')
        
        # 清理临时用户
        other_user.delete()
        
        # 测试4: API请求权限检查
        self.stdout.write('\n测试4: API请求权限检查')
        request = factory.post('/api/menus/')
        request.user = test_user
        self.add_middleware_attributes(request)
        
        response = middleware.process_request(request)
        permission_type = middleware.get_permission_type(request)
        self.stdout.write(f'API POST请求权限类型: {permission_type}')
        
        # 测试5: 菜单查找功能
        self.stdout.write('\n测试5: 菜单查找功能')
        test_cases = [
            ('/test-home/', '精确匹配'),
            ('/test-home', '去斜杠匹配'),
            ('/test-products/list/', '前缀匹配'),
        ]
        
        for url, description in test_cases:
            request = factory.get(url)
            found_menu = middleware.find_menu_for_request(request)
            if found_menu:
                self.stdout.write(f'✓ {description}: 找到菜单 "{found_menu.name}"')
            else:
                self.stdout.write(f'✗ {description}: 未找到菜单')
    
    def test_context_middleware(self):
        """测试菜单上下文中间件"""
        self.stdout.write('\n=== 测试菜单上下文中间件 ===')
        
        factory = RequestFactory()
        middleware = MenuContextMiddleware(lambda r: None)
        
        # 获取测试用户
        test_user = User.objects.filter(username__startswith='menu_test_').first()
        if not test_user:
            self.stdout.write('缺少测试用户')
            return
        
        # 测试菜单上下文添加
        request = factory.get('/test-home/')
        request.user = test_user
        self.add_middleware_attributes(request)

        try:
            middleware.process_request(request)
        except Exception as e:
            self.stdout.write(f'中间件处理异常: {e}')
            import traceback
            traceback.print_exc()

        # 先直接测试MenuPermissionManager
        try:
            from menus.models import MenuPermissionManager, Menu
            accessible_menus = MenuPermissionManager.get_user_accessible_menus(test_user, 'view', request)
            self.stdout.write(f'直接调用MenuPermissionManager: {len(accessible_menus)} 个菜单')

            # 测试单个菜单的权限检查
            test_menu = Menu.objects.filter(name__startswith='测试菜单').first()
            if test_menu:
                has_perm = test_menu.has_permission(test_user, 'view', request)
                self.stdout.write(f'测试菜单 "{test_menu.name}" 权限检查: {has_perm}')

                # 检查MenuPermission配置
                from menus.models import MenuPermission
                menu_perms = MenuPermission.get_user_menu_permissions(test_user, test_menu)
                self.stdout.write(f'该菜单的MenuPermission数量: {len(menu_perms)}')

        except Exception as e:
            self.stdout.write(f'MenuPermissionManager调用异常: {e}')
            import traceback
            traceback.print_exc()

        # 检查是否添加了菜单上下文
        if hasattr(request, 'user_menus'):
            self.stdout.write(f'✓ 用户菜单上下文已添加 ({len(request.user_menus)} 个菜单)')

            for menu in request.user_menus[:3]:  # 显示前3个菜单
                self.stdout.write(f'  - {menu.name}')
        else:
            self.stdout.write('✗ 用户菜单上下文未添加')
        
        if hasattr(request, 'user_menu_tree'):
            self.stdout.write(f'✓ 用户菜单树已构建 ({len(request.user_menu_tree)} 个根菜单)')
        else:
            self.stdout.write('✗ 用户菜单树未构建')
        
        if hasattr(request, 'current_menu'):
            if request.current_menu:
                self.stdout.write(f'✓ 当前菜单已识别: {request.current_menu.name}')
            else:
                self.stdout.write('ℹ 当前菜单为空（正常情况）')
        else:
            self.stdout.write('✗ 当前菜单属性未添加')
    
    def test_cache_middleware(self):
        """测试菜单缓存中间件"""
        self.stdout.write('\n=== 测试菜单缓存中间件 ===')
        
        try:
            from django.core.cache import cache
        except ImportError:
            self.stdout.write('缓存系统未配置，跳过缓存测试')
            return
        
        factory = RequestFactory()
        middleware = MenuCacheMiddleware(lambda r: None)
        
        # 获取测试用户
        test_user = User.objects.filter(username__startswith='menu_test_').first()
        if not test_user:
            self.stdout.write('缺少测试用户')
            return
        
        # 清除现有缓存
        cache_key = f"user_menu_permissions_{test_user.id}"
        cache.delete(cache_key)
        
        # 测试缓存生成
        request = factory.get('/test-home/')
        request.user = test_user
        self.add_middleware_attributes(request)
        
        middleware.process_request(request)
        
        # 检查是否生成了缓存
        if hasattr(request, 'cached_menu_permissions'):
            self.stdout.write('✓ 菜单权限缓存已生成')
            
            cached_data = request.cached_menu_permissions
            if 'accessible_menu_ids' in cached_data:
                menu_count = len(cached_data['accessible_menu_ids'])
                self.stdout.write(f'  缓存的菜单数量: {menu_count}')
            
            if 'timestamp' in cached_data:
                self.stdout.write(f'  缓存时间戳: {cached_data["timestamp"]}')
        else:
            self.stdout.write('✗ 菜单权限缓存未生成')
        
        # 测试缓存读取
        request2 = factory.get('/test-products/')
        request2.user = test_user
        self.add_middleware_attributes(request2)
        
        middleware.process_request(request2)
        
        if hasattr(request2, 'cached_menu_permissions'):
            self.stdout.write('✓ 菜单权限缓存读取成功')
        else:
            self.stdout.write('✗ 菜单权限缓存读取失败')
        
        # 测试缓存清除
        MenuCacheMiddleware.clear_user_menu_cache(test_user.id)
        cached_data = cache.get(cache_key)
        if cached_data is None:
            self.stdout.write('✓ 菜单权限缓存清除成功')
        else:
            self.stdout.write('✗ 菜单权限缓存清除失败')
    
    def test_middleware_integration(self):
        """测试中间件集成"""
        self.stdout.write('\n=== 测试中间件集成 ===')
        
        # 使用Django测试客户端进行集成测试
        client = Client()
        
        # 获取测试用户
        test_user = User.objects.filter(username__startswith='menu_test_').first()
        if not test_user:
            self.stdout.write('缺少测试用户')
            return
        
        # 测试登录后的菜单访问
        client.force_login(test_user)
        
        # 测试访问有权限的页面
        test_menu = Menu.objects.filter(name__startswith='测试菜单').first()
        if test_menu and test_menu.url:
            try:
                response = client.get(test_menu.url)
                self.stdout.write(f'访问 {test_menu.url}: 状态码 {response.status_code}')
                
                # 检查是否有菜单上下文
                if hasattr(response, 'context') and response.context:
                    if 'user_menus' in response.context:
                        self.stdout.write('✓ 模板上下文包含用户菜单')
                    else:
                        self.stdout.write('ℹ 模板上下文不包含用户菜单（可能是404页面）')
            except Exception as e:
                self.stdout.write(f'访问测试: {e}')
        
        # 测试访问Admin页面
        try:
            response = client.get('/admin/')
            self.stdout.write(f'访问 /admin/: 状态码 {response.status_code}')
        except Exception as e:
            self.stdout.write(f'Admin访问测试: {e}')
        
        # 测试API访问
        try:
            response = client.get('/api/')
            self.stdout.write(f'访问 /api/: 状态码 {response.status_code}')
        except Exception as e:
            self.stdout.write(f'API访问测试: {e}')
    
    def show_middleware_status(self):
        """显示中间件状态"""
        self.stdout.write('\n=== 中间件系统状态 ===')
        
        # 检查中间件配置
        from django.conf import settings
        
        middleware_classes = getattr(settings, 'MIDDLEWARE', [])
        
        menu_middlewares = [
            'menus.middleware.MenuPermissionMiddleware',
            'menus.middleware.MenuContextMiddleware', 
            'menus.middleware.MenuCacheMiddleware',
        ]
        
        self.stdout.write('中间件配置状态:')
        for middleware in menu_middlewares:
            if middleware in middleware_classes:
                self.stdout.write(f'✓ {middleware.split(".")[-1]} 已配置')
            else:
                self.stdout.write(f'✗ {middleware.split(".")[-1]} 未配置')
        
        # 统计菜单和权限
        total_menus = Menu.objects.count()
        active_menus = Menu.objects.filter(is_active=True).count()
        total_permissions = MenuPermission.objects.count()
        
        self.stdout.write(f'\n菜单统计:')
        self.stdout.write(f'  总菜单数: {total_menus}')
        self.stdout.write(f'  活跃菜单: {active_menus}')
        self.stdout.write(f'  菜单权限: {total_permissions}')
        
        # 显示使用建议
        self.stdout.write('\n使用建议:')
        self.stdout.write('  测试权限中间件: python manage.py test_menu_middleware --test-permission-middleware')
        self.stdout.write('  测试上下文中间件: python manage.py test_menu_middleware --test-context-middleware')
        self.stdout.write('  测试缓存中间件: python manage.py test_menu_middleware --test-cache-middleware')
        self.stdout.write('  测试集成功能: python manage.py test_menu_middleware --test-integration')
        
        # 中间件配置建议
        if 'menus.middleware.MenuPermissionMiddleware' not in middleware_classes:
            self.stdout.write('\n⚠️ 建议在settings.py的MIDDLEWARE中添加:')
            self.stdout.write("    'menus.middleware.MenuPermissionMiddleware',")
            self.stdout.write("    'menus.middleware.MenuContextMiddleware',")
            self.stdout.write("    'menus.middleware.MenuCacheMiddleware',")
    
    def add_middleware_attributes(self, request):
        """为请求添加中间件属性"""
        # 添加session
        session_middleware = SessionMiddleware(lambda r: None)
        session_middleware.process_request(request)
        request.session.save()

        # 添加认证
        auth_middleware = AuthenticationMiddleware(lambda r: None)
        auth_middleware.process_request(request)

        # 添加消息
        message_middleware = MessageMiddleware(lambda r: None)
        message_middleware.process_request(request)
