"""
测试响应式菜单功能
"""

from django.core.management.base import BaseCommand
from django.template import Template, Context
from django.template.loader import get_template
from django.contrib.auth.models import User
from django.test import RequestFactory

from menus.models import Menu, MenuPermission
from menus.templatetags.menu_tags import (
    render_responsive_menu, render_breadcrumb_navigation, 
    render_menu_card_grid, get_menu_statistics, menu_debug_info
)


class Command(BaseCommand):
    help = '测试响应式菜单功能'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--test-responsive',
            action='store_true',
            help='测试响应式菜单渲染'
        )
        parser.add_argument(
            '--test-breadcrumb',
            action='store_true',
            help='测试面包屑导航'
        )
        parser.add_argument(
            '--test-card-grid',
            action='store_true',
            help='测试卡片网格菜单'
        )
        parser.add_argument(
            '--test-new-tags',
            action='store_true',
            help='测试新的模板标签'
        )
        parser.add_argument(
            '--generate-demo-pages',
            action='store_true',
            help='生成响应式演示页面'
        )
        parser.add_argument(
            '--user-id',
            type=int,
            help='指定测试用户ID'
        )
    
    def handle(self, *args, **options):
        self.stdout.write('开始测试响应式菜单功能...')
        
        if options['test_responsive']:
            self.test_responsive_menu(options.get('user_id'))
        
        if options['test_breadcrumb']:
            self.test_breadcrumb_navigation(options.get('user_id'))
        
        if options['test_card_grid']:
            self.test_card_grid_menu(options.get('user_id'))
        
        if options['test_new_tags']:
            self.test_new_template_tags(options.get('user_id'))
        
        if options['generate_demo_pages']:
            self.generate_demo_pages(options.get('user_id'))
        
        self.show_responsive_status()
        
        self.stdout.write(self.style.SUCCESS('响应式菜单功能测试完成！'))
    
    def test_responsive_menu(self, user_id=None):
        """测试响应式菜单"""
        self.stdout.write('\n=== 测试响应式菜单 ===')
        
        # 获取测试用户
        test_user = self.get_test_user(user_id)
        if not test_user:
            return
        
        # 创建不同设备的请求
        factory = RequestFactory()
        
        # 桌面端请求
        desktop_request = factory.get('/test/')
        desktop_request.user = test_user
        desktop_request.META['HTTP_USER_AGENT'] = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        
        # 移动端请求
        mobile_request = factory.get('/test/')
        mobile_request.user = test_user
        mobile_request.META['HTTP_USER_AGENT'] = 'Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15'
        
        # 平板端请求
        tablet_request = factory.get('/test/')
        tablet_request.user = test_user
        tablet_request.META['HTTP_USER_AGENT'] = 'Mozilla/5.0 (iPad; CPU OS 14_0 like Mac OS X) AppleWebKit/605.1.15'
        
        devices = [
            ('桌面端', desktop_request),
            ('移动端', mobile_request),
            ('平板端', tablet_request),
        ]
        
        for device_name, request in devices:
            self.stdout.write(f'\n测试 {device_name} 响应式菜单:')
            
            try:
                context = Context({'request': request})
                rendered_html = render_responsive_menu(context)
                
                if rendered_html:
                    self.stdout.write(f'✓ {device_name} 菜单渲染成功 ({len(rendered_html)} 字符)')
                    
                    # 分析HTML内容
                    if 'responsive-menu-container' in rendered_html:
                        self.stdout.write('  ✓ 包含响应式容器')
                    if 'desktop-navbar' in rendered_html:
                        self.stdout.write('  ✓ 包含桌面端导航')
                    if 'mobile-menu' in rendered_html:
                        self.stdout.write('  ✓ 包含移动端菜单')
                    if 'breadcrumb-container' in rendered_html:
                        self.stdout.write('  ✓ 包含面包屑导航')
                else:
                    self.stdout.write(f'✗ {device_name} 菜单渲染失败')
            
            except Exception as e:
                self.stdout.write(f'✗ {device_name} 菜单渲染异常: {e}')
    
    def test_breadcrumb_navigation(self, user_id=None):
        """测试面包屑导航"""
        self.stdout.write('\n=== 测试面包屑导航 ===')
        
        test_user = self.get_test_user(user_id)
        if not test_user:
            return
        
        # 获取有父级的菜单作为测试
        test_menu = Menu.objects.filter(parent__isnull=False, is_active=True).first()
        if not test_menu:
            self.stdout.write('没有找到有父级的菜单，创建测试菜单...')
            # 创建测试菜单层级
            parent_menu = Menu.objects.filter(parent=None, is_active=True).first()
            if parent_menu:
                test_menu = Menu.objects.create(
                    name='测试子菜单',
                    code='test_submenu',
                    url='/test/submenu/',
                    parent=parent_menu,
                    is_active=True
                )
        
        if test_menu:
            factory = RequestFactory()
            request = factory.get(test_menu.url)
            request.user = test_user
            request.current_menu = test_menu
            
            try:
                context = Context({'request': request})
                breadcrumb_html = render_breadcrumb_navigation(context)
                
                if breadcrumb_html:
                    self.stdout.write(f'✓ 面包屑导航渲染成功 ({len(breadcrumb_html)} 字符)')
                    
                    if 'breadcrumb' in breadcrumb_html:
                        self.stdout.write('  ✓ 包含面包屑结构')
                    if test_menu.name in breadcrumb_html:
                        self.stdout.write(f'  ✓ 包含当前菜单: {test_menu.name}')
                    if test_menu.parent and test_menu.parent.name in breadcrumb_html:
                        self.stdout.write(f'  ✓ 包含父级菜单: {test_menu.parent.name}')
                else:
                    self.stdout.write('✗ 面包屑导航渲染失败')
            
            except Exception as e:
                self.stdout.write(f'✗ 面包屑导航渲染异常: {e}')
        else:
            self.stdout.write('无法找到或创建测试菜单')
    
    def test_card_grid_menu(self, user_id=None):
        """测试卡片网格菜单"""
        self.stdout.write('\n=== 测试卡片网格菜单 ===')
        
        test_user = self.get_test_user(user_id)
        if not test_user:
            return
        
        factory = RequestFactory()
        request = factory.get('/test/')
        request.user = test_user
        
        try:
            context = Context({'request': request})
            card_grid_html = render_menu_card_grid(context, columns=3, show_icons=True)
            
            if card_grid_html:
                self.stdout.write(f'✓ 卡片网格菜单渲染成功 ({len(card_grid_html)} 字符)')
                
                if 'menu-card-grid' in card_grid_html:
                    self.stdout.write('  ✓ 包含网格容器')
                if 'menu-card' in card_grid_html:
                    self.stdout.write('  ✓ 包含菜单卡片')
                
                # 统计卡片数量
                card_count = card_grid_html.count('menu-card') - card_grid_html.count('menu-card-grid')
                self.stdout.write(f'  📊 生成了 {card_count} 个菜单卡片')
            else:
                self.stdout.write('✗ 卡片网格菜单渲染失败')
        
        except Exception as e:
            self.stdout.write(f'✗ 卡片网格菜单渲染异常: {e}')
    
    def test_new_template_tags(self, user_id=None):
        """测试新的模板标签"""
        self.stdout.write('\n=== 测试新的模板标签 ===')
        
        test_user = self.get_test_user(user_id)
        if not test_user:
            return
        
        factory = RequestFactory()
        request = factory.get('/test/')
        request.user = test_user
        
        # 测试菜单统计
        self.stdout.write('测试菜单统计标签:')
        try:
            stats = get_menu_statistics()
            self.stdout.write(f'✓ 菜单统计获取成功')
            self.stdout.write(f'  总菜单数: {stats.get("total_menus", 0)}')
            self.stdout.write(f'  活跃菜单: {stats.get("active_menus", 0)}')
            self.stdout.write(f'  根菜单数: {stats.get("root_menus", 0)}')
            self.stdout.write(f'  权限总数: {stats.get("total_permissions", 0)}')
        except Exception as e:
            self.stdout.write(f'✗ 菜单统计获取异常: {e}')
        
        # 测试调试信息
        self.stdout.write('\n测试调试信息标签:')
        try:
            context = Context({'request': request})
            debug_html = menu_debug_info(context)
            
            if debug_html:
                self.stdout.write(f'✓ 调试信息生成成功 ({len(debug_html)} 字符)')
                if 'menu-debug-info' in debug_html:
                    self.stdout.write('  ✓ 包含调试信息容器')
            else:
                self.stdout.write('ℹ 调试信息为空（非DEBUG模式）')
        except Exception as e:
            self.stdout.write(f'✗ 调试信息生成异常: {e}')
        
        # 测试设备类过滤器
        self.stdout.write('\n测试设备类过滤器:')
        try:
            from menus.templatetags.menu_tags import device_class
            
            # 模拟不同设备的User-Agent
            test_agents = [
                ('桌面端', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'),
                ('移动端', 'Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X)'),
                ('平板端', 'Mozilla/5.0 (iPad; CPU OS 14_0 like Mac OS X)'),
            ]
            
            for device_name, user_agent in test_agents:
                request.META['HTTP_USER_AGENT'] = user_agent
                device_cls = device_class(request)
                self.stdout.write(f'  {device_name}: {device_cls}')
        
        except Exception as e:
            self.stdout.write(f'✗ 设备类过滤器测试异常: {e}')
    
    def generate_demo_pages(self, user_id=None):
        """生成响应式演示页面"""
        self.stdout.write('\n=== 生成响应式演示页面 ===')
        
        test_user = self.get_test_user(user_id)
        if not test_user:
            return
        
        # 生成完整的响应式演示页面
        demo_html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>响应式菜单演示 - Flow系统</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }}
        .demo-section {{ margin: 30px 0; padding: 20px; border: 1px solid #dee2e6; border-radius: 8px; }}
        .demo-title {{ color: #007bff; margin-bottom: 15px; }}
        .device-preview {{ border: 2px solid #ccc; border-radius: 10px; margin: 10px 0; overflow: hidden; }}
        .device-preview.mobile {{ max-width: 375px; }}
        .device-preview.tablet {{ max-width: 768px; }}
        .device-preview.desktop {{ max-width: 100%; }}
    </style>
</head>
<body>
    <div class="container-fluid">
        <div class="row">
            <div class="col-12">
                <h1 class="text-center my-4">响应式菜单系统演示</h1>
                
                <div class="demo-section">
                    <h3 class="demo-title"><i class="fas fa-desktop"></i> 桌面端菜单</h3>
                    <div class="device-preview desktop">
                        <!-- 这里会插入桌面端菜单 -->
                        <p class="text-center p-4">桌面端菜单演示区域</p>
                    </div>
                </div>
                
                <div class="demo-section">
                    <h3 class="demo-title"><i class="fas fa-tablet-alt"></i> 平板端菜单</h3>
                    <div class="device-preview tablet mx-auto">
                        <!-- 这里会插入平板端菜单 -->
                        <p class="text-center p-4">平板端菜单演示区域</p>
                    </div>
                </div>
                
                <div class="demo-section">
                    <h3 class="demo-title"><i class="fas fa-mobile-alt"></i> 移动端菜单</h3>
                    <div class="device-preview mobile mx-auto">
                        <!-- 这里会插入移动端菜单 -->
                        <p class="text-center p-4">移动端菜单演示区域</p>
                    </div>
                </div>
                
                <div class="demo-section">
                    <h3 class="demo-title"><i class="fas fa-route"></i> 面包屑导航</h3>
                    <div class="device-preview">
                        <!-- 这里会插入面包屑导航 -->
                        <p class="text-center p-4">面包屑导航演示区域</p>
                    </div>
                </div>
                
                <div class="demo-section">
                    <h3 class="demo-title"><i class="fas fa-th-large"></i> 卡片网格菜单</h3>
                    <div class="device-preview">
                        <!-- 这里会插入卡片网格菜单 -->
                        <p class="text-center p-4">卡片网格菜单演示区域</p>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        console.log('响应式菜单演示页面已加载');
        
        // 设备检测演示
        function detectDevice() {{
            const width = window.innerWidth;
            if (width < 768) return 'mobile';
            if (width < 992) return 'tablet';
            return 'desktop';
        }}
        
        console.log('当前设备类型:', detectDevice());
        
        // 响应式变化监听
        window.addEventListener('resize', function() {{
            console.log('设备类型变化:', detectDevice());
        }});
    </script>
</body>
</html>
        """
        
        # 保存演示文件
        demo_file_path = 'menus/templates/menus/responsive_demo.html'
        try:
            with open(demo_file_path, 'w', encoding='utf-8') as f:
                f.write(demo_html)
            self.stdout.write(f'✓ 响应式演示页面已生成: {demo_file_path}')
        except Exception as e:
            self.stdout.write(f'✗ 响应式演示页面生成失败: {e}')
    
    def get_test_user(self, user_id=None):
        """获取测试用户"""
        if user_id:
            try:
                return User.objects.get(id=user_id)
            except User.DoesNotExist:
                self.stdout.write(f'用户ID {user_id} 不存在')
                return None
        else:
            test_user = User.objects.filter(username__startswith='menu_test_').first()
            if not test_user:
                self.stdout.write('缺少测试用户，请先运行菜单权限测试')
                return None
            return test_user
    
    def show_responsive_status(self):
        """显示响应式菜单系统状态"""
        self.stdout.write('\n=== 响应式菜单系统状态 ===')
        
        # 检查模板文件
        templates = [
            'menus/responsive_menu.html',
            'menus/navbar_menu.html',
            'menus/mobile_menu.html',
            'menus/breadcrumb_menu.html',
            'menus/navbar_menu_item.html',
            'menus/mobile_menu_item.html',
        ]
        
        self.stdout.write('模板文件状态:')
        for template in templates:
            try:
                get_template(template)
                self.stdout.write(f'✓ {template} 存在')
            except Exception:
                self.stdout.write(f'✗ {template} 不存在或有错误')
        
        # 统计菜单数据
        total_menus = Menu.objects.count()
        active_menus = Menu.objects.filter(is_active=True).count()
        root_menus = Menu.objects.filter(parent=None, is_active=True).count()
        total_permissions = MenuPermission.objects.count()
        
        self.stdout.write(f'\n菜单数据统计:')
        self.stdout.write(f'  总菜单数: {total_menus}')
        self.stdout.write(f'  活跃菜单: {active_menus}')
        self.stdout.write(f'  根菜单数: {root_menus}')
        self.stdout.write(f'  菜单权限: {total_permissions}')
        
        # 显示使用建议
        self.stdout.write('\n使用建议:')
        self.stdout.write('  测试响应式菜单: python manage.py test_responsive_menu --test-responsive')
        self.stdout.write('  测试面包屑导航: python manage.py test_responsive_menu --test-breadcrumb')
        self.stdout.write('  测试卡片网格: python manage.py test_responsive_menu --test-card-grid')
        self.stdout.write('  测试新标签: python manage.py test_responsive_menu --test-new-tags')
        self.stdout.write('  生成演示页面: python manage.py test_responsive_menu --generate-demo-pages')
        self.stdout.write('  指定用户测试: python manage.py test_responsive_menu --test-responsive --user-id=1')
        
        # 模板使用示例
        self.stdout.write('\n模板使用示例:')
        self.stdout.write('  {% load menu_tags %}')
        self.stdout.write('  {% render_responsive_menu %}')
        self.stdout.write('  {% render_breadcrumb_navigation %}')
        self.stdout.write('  {% render_menu_card_grid columns=4 %}')
        self.stdout.write('  {% get_menu_statistics as stats %}')
        self.stdout.write('  {% menu_debug_info %}')
