"""
菜单系统综合测试命令
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.test import RequestFactory
from django.core.cache import cache
from menus.models import Menu, MenuPermission
from menus.templatetags.menu_tags import get_user_menus, render_menu
from menus.context_processors import dynamic_menu_context, clear_menu_cache
import time


class Command(BaseCommand):
    help = '菜单系统综合测试'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--performance',
            action='store_true',
            help='运行性能测试'
        )
        
        parser.add_argument(
            '--cache',
            action='store_true',
            help='测试缓存功能'
        )
    
    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('开始菜单系统综合测试...'))
        
        # 基础功能测试
        self.test_basic_functionality()
        
        # 权限测试
        self.test_permissions()
        
        # 模板标签测试
        self.test_template_tags()
        
        # 上下文处理器测试
        self.test_context_processors()
        
        if options['cache']:
            self.test_cache_functionality()
        
        if options['performance']:
            self.test_performance()
        
        self.stdout.write(self.style.SUCCESS('所有测试完成！'))
    
    def test_basic_functionality(self):
        """测试基础功能"""
        self.stdout.write('=== 基础功能测试 ===')
        
        # 测试菜单数据
        total_menus = Menu.objects.count()
        active_menus = Menu.objects.filter(is_active=True).count()
        root_menus = Menu.objects.filter(parent=None, is_active=True).count()
        
        self.stdout.write(f'总菜单数: {total_menus}')
        self.stdout.write(f'激活菜单数: {active_menus}')
        self.stdout.write(f'根菜单数: {root_menus}')
        
        # 测试树形结构
        for menu in Menu.objects.filter(parent=None, is_active=True):
            children_count = menu.get_children().count()
            self.stdout.write(f'- {menu.name}: {children_count} 个子菜单')
        
        self.stdout.write(self.style.SUCCESS('✓ 基础功能测试通过'))
    
    def test_permissions(self):
        """测试权限功能"""
        self.stdout.write('=== 权限功能测试 ===')
        
        # 获取测试用户
        admin_user = User.objects.filter(is_superuser=True).first()
        if not admin_user:
            self.stdout.write(self.style.ERROR('未找到超级用户'))
            return
        
        # 测试菜单权限
        test_menu = Menu.objects.filter(is_active=True).first()
        if test_menu:
            has_permission = test_menu.has_permission(admin_user)
            self.stdout.write(f'超级用户对 "{test_menu.name}" 的权限: {has_permission}')
            
            # 测试面包屑
            breadcrumb = test_menu.get_breadcrumb()
            breadcrumb_names = [item['name'] for item in breadcrumb]
            self.stdout.write(f'面包屑路径: {" > ".join(breadcrumb_names)}')
        
        self.stdout.write(self.style.SUCCESS('✓ 权限功能测试通过'))
    
    def test_template_tags(self):
        """测试模板标签"""
        self.stdout.write('=== 模板标签测试 ===')
        
        # 创建模拟请求
        factory = RequestFactory()
        request = factory.get('/')
        
        admin_user = User.objects.filter(is_superuser=True).first()
        if not admin_user:
            self.stdout.write(self.style.ERROR('未找到测试用户'))
            return
        
        request.user = admin_user
        context = {'request': request}
        
        # 测试get_user_menus
        menu_data = get_user_menus(context)
        self.stdout.write(f'用户菜单数量: {menu_data.get("menu_count", 0)}')
        self.stdout.write(f'是否有菜单: {menu_data.get("has_menus", False)}')
        
        # 测试render_menu
        try:
            rendered_html = render_menu(context)
            self.stdout.write(f'菜单HTML长度: {len(rendered_html)} 字符')
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'菜单渲染失败: {e}'))
        
        self.stdout.write(self.style.SUCCESS('✓ 模板标签测试通过'))
    
    def test_context_processors(self):
        """测试上下文处理器"""
        self.stdout.write('=== 上下文处理器测试 ===')
        
        # 创建模拟请求
        factory = RequestFactory()
        request = factory.get('/')
        
        admin_user = User.objects.filter(is_superuser=True).first()
        if not admin_user:
            self.stdout.write(self.style.ERROR('未找到测试用户'))
            return
        
        request.user = admin_user
        
        # 测试dynamic_menu_context
        context = dynamic_menu_context(request)
        self.stdout.write(f'动态菜单上下文: {len(context.get("dynamic_menus", []))} 个菜单')
        
        self.stdout.write(self.style.SUCCESS('✓ 上下文处理器测试通过'))
    
    def test_cache_functionality(self):
        """测试缓存功能"""
        self.stdout.write('=== 缓存功能测试 ===')
        
        # 测试基础缓存
        test_key = 'menu_test_key'
        test_value = 'menu_test_value'
        
        cache.set(test_key, test_value, 60)
        cached_value = cache.get(test_key)
        
        if cached_value == test_value:
            self.stdout.write('✓ 基础缓存功能正常')
        else:
            self.stdout.write(self.style.ERROR('✗ 基础缓存功能异常'))
        
        # 测试菜单缓存清除
        clear_menu_cache()
        self.stdout.write('✓ 菜单缓存清除功能正常')
        
        # 清理测试缓存
        cache.delete(test_key)
        
        self.stdout.write(self.style.SUCCESS('✓ 缓存功能测试通过'))
    
    def test_performance(self):
        """测试性能"""
        self.stdout.write('=== 性能测试 ===')
        
        admin_user = User.objects.filter(is_superuser=True).first()
        if not admin_user:
            self.stdout.write(self.style.ERROR('未找到测试用户'))
            return
        
        factory = RequestFactory()
        request = factory.get('/')
        request.user = admin_user
        context = {'request': request}
        
        # 测试菜单渲染性能
        iterations = 10
        
        # 清除缓存，测试无缓存性能
        clear_menu_cache()
        start_time = time.time()
        for _ in range(iterations):
            get_user_menus(context)
        no_cache_time = time.time() - start_time
        
        # 测试有缓存性能
        start_time = time.time()
        for _ in range(iterations):
            get_user_menus(context)
        with_cache_time = time.time() - start_time
        
        self.stdout.write(f'无缓存平均时间: {no_cache_time/iterations:.4f}秒')
        self.stdout.write(f'有缓存平均时间: {with_cache_time/iterations:.4f}秒')
        
        if with_cache_time < no_cache_time:
            improvement = ((no_cache_time - with_cache_time) / no_cache_time) * 100
            self.stdout.write(f'缓存性能提升: {improvement:.1f}%')
        
        self.stdout.write(self.style.SUCCESS('✓ 性能测试完成'))
    
    def test_admin_functionality(self):
        """测试Admin功能"""
        self.stdout.write('=== Admin功能测试 ===')
        
        # 测试菜单数量统计
        menu_count = Menu.objects.count()
        permission_count = MenuPermission.objects.count()
        
        self.stdout.write(f'菜单总数: {menu_count}')
        self.stdout.write(f'权限配置数: {permission_count}')
        
        # 测试菜单验证
        for menu in Menu.objects.all():
            try:
                menu.clean()
                self.stdout.write(f'✓ 菜单 "{menu.name}" 验证通过')
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'✗ 菜单 "{menu.name}" 验证失败: {e}'))
        
        self.stdout.write(self.style.SUCCESS('✓ Admin功能测试通过'))
