"""
测试动态菜单渲染功能
"""

from django.core.management.base import BaseCommand
from django.template import Template, Context
from django.template.loader import get_template
from django.contrib.auth.models import User
from django.test import RequestFactory

from menus.models import Menu, MenuPermission
from menus.templatetags.menu_tags import render_menu, get_user_menus, build_menu_tree


class Command(BaseCommand):
    help = '测试动态菜单渲染功能'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--test-template-tags',
            action='store_true',
            help='测试模板标签'
        )
        parser.add_argument(
            '--test-menu-rendering',
            action='store_true',
            help='测试菜单渲染'
        )
        parser.add_argument(
            '--test-permission-types',
            action='store_true',
            help='测试不同权限类型的菜单渲染'
        )
        parser.add_argument(
            '--generate-demo-html',
            action='store_true',
            help='生成演示HTML文件'
        )
        parser.add_argument(
            '--user-id',
            type=int,
            help='指定测试用户ID'
        )
    
    def handle(self, *args, **options):
        self.stdout.write('开始测试动态菜单渲染功能...')
        
        if options['test_template_tags']:
            self.test_template_tags(options.get('user_id'))
        
        if options['test_menu_rendering']:
            self.test_menu_rendering(options.get('user_id'))
        
        if options['test_permission_types']:
            self.test_permission_types(options.get('user_id'))
        
        if options['generate_demo_html']:
            self.generate_demo_html(options.get('user_id'))
        
        self.show_rendering_status()
        
        self.stdout.write(self.style.SUCCESS('动态菜单渲染功能测试完成！'))
    
    def test_template_tags(self, user_id=None):
        """测试模板标签"""
        self.stdout.write('\n=== 测试模板标签 ===')
        
        # 获取测试用户
        if user_id:
            try:
                test_user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                self.stdout.write(f'用户ID {user_id} 不存在')
                return
        else:
            test_user = User.objects.filter(username__startswith='menu_test_').first()
        
        if not test_user:
            self.stdout.write('缺少测试用户')
            return
        
        # 创建请求工厂
        factory = RequestFactory()
        request = factory.get('/test/')
        request.user = test_user
        
        # 测试get_user_menus标签
        self.stdout.write('测试 get_user_menus 标签:')
        
        context = Context({'request': request})
        
        try:
            menu_data = get_user_menus(context, 'view', True)
            self.stdout.write(f'✓ 获取用户菜单数据成功')
            self.stdout.write(f'  菜单数量: {menu_data.get("menu_count", 0)}')
            self.stdout.write(f'  有菜单: {menu_data.get("has_menus", False)}')
            self.stdout.write(f'  权限类型: {menu_data.get("permission_type", "未知")}')
            self.stdout.write(f'  总可访问菜单: {menu_data.get("total_accessible_menus", 0)}')
            
            if menu_data.get('user_permissions'):
                self.stdout.write(f'  权限摘要: {len(menu_data["user_permissions"])} 个菜单')
        
        except Exception as e:
            self.stdout.write(f'✗ get_user_menus 标签测试失败: {e}')
            import traceback
            traceback.print_exc()
        
        # 测试render_menu标签
        self.stdout.write('\n测试 render_menu 标签:')
        
        try:
            rendered_html = render_menu(context, template_name='menus/menu.html', permission_type='view')
            if rendered_html:
                self.stdout.write(f'✓ 菜单渲染成功 ({len(rendered_html)} 字符)')
                
                # 检查HTML内容
                if 'menu-list' in rendered_html:
                    self.stdout.write('  ✓ 包含菜单列表')
                if 'menu-item' in rendered_html:
                    self.stdout.write('  ✓ 包含菜单项')
                if 'permission-type' in rendered_html:
                    self.stdout.write('  ✓ 包含权限类型')
            else:
                self.stdout.write('✗ 菜单渲染返回空内容')
        
        except Exception as e:
            self.stdout.write(f'✗ render_menu 标签测试失败: {e}')
            import traceback
            traceback.print_exc()
        
        # 测试build_menu_tree函数
        self.stdout.write('\n测试 build_menu_tree 函数:')
        
        test_menu = Menu.objects.filter(name__startswith='测试菜单').first()
        if test_menu:
            try:
                menu_tree = build_menu_tree(test_menu, test_user, 'view', request)
                if menu_tree:
                    self.stdout.write(f'✓ 菜单树构建成功')
                    self.stdout.write(f'  菜单名称: {menu_tree.get("name")}')
                    self.stdout.write(f'  菜单URL: {menu_tree.get("url")}')
                    self.stdout.write(f'  子菜单数量: {menu_tree.get("children_count", 0)}')
                    self.stdout.write(f'  权限状态: {menu_tree.get("has_permission", False)}')
                    self.stdout.write(f'  CSS类: {menu_tree.get("css_class_string", "无")}')
                else:
                    self.stdout.write('✗ 菜单树构建返回空')
            except Exception as e:
                self.stdout.write(f'✗ build_menu_tree 函数测试失败: {e}')
                import traceback
                traceback.print_exc()
        else:
            self.stdout.write('未找到测试菜单')
    
    def test_menu_rendering(self, user_id=None):
        """测试菜单渲染"""
        self.stdout.write('\n=== 测试菜单渲染 ===')
        
        # 获取测试用户
        if user_id:
            try:
                test_user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                self.stdout.write(f'用户ID {user_id} 不存在')
                return
        else:
            test_user = User.objects.filter(username__startswith='menu_test_').first()
        
        if not test_user:
            self.stdout.write('缺少测试用户')
            return
        
        # 创建请求
        factory = RequestFactory()
        request = factory.get('/test/')
        request.user = test_user
        
        # 测试不同模板的渲染
        templates = [
            ('基础菜单', 'menus/menu.html'),
            ('侧边栏菜单', 'menus/sidebar_menu.html'),
        ]
        
        for template_name, template_path in templates:
            self.stdout.write(f'\n测试 {template_name} 渲染:')
            
            try:
                context = Context({'request': request})
                rendered_html = render_menu(context, template_name=template_path, permission_type='view')
                
                if rendered_html:
                    self.stdout.write(f'✓ {template_name} 渲染成功 ({len(rendered_html)} 字符)')
                    
                    # 分析HTML内容
                    if 'menu' in rendered_html.lower():
                        self.stdout.write('  ✓ 包含菜单内容')
                    if 'permission' in rendered_html.lower():
                        self.stdout.write('  ✓ 包含权限信息')
                    if 'javascript' in rendered_html.lower() or 'script' in rendered_html.lower():
                        self.stdout.write('  ✓ 包含交互脚本')
                    if 'css' in rendered_html.lower() or 'style' in rendered_html.lower():
                        self.stdout.write('  ✓ 包含样式定义')
                else:
                    self.stdout.write(f'✗ {template_name} 渲染返回空内容')
            
            except Exception as e:
                self.stdout.write(f'✗ {template_name} 渲染失败: {e}')
    
    def test_permission_types(self, user_id=None):
        """测试不同权限类型的菜单渲染"""
        self.stdout.write('\n=== 测试不同权限类型的菜单渲染 ===')
        
        # 获取测试用户
        if user_id:
            try:
                test_user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                self.stdout.write(f'用户ID {user_id} 不存在')
                return
        else:
            test_user = User.objects.filter(username__startswith='menu_test_').first()
        
        if not test_user:
            self.stdout.write('缺少测试用户')
            return
        
        # 创建请求
        factory = RequestFactory()
        request = factory.get('/test/')
        request.user = test_user
        
        # 测试不同权限类型
        permission_types = ['view', 'access', 'manage', 'admin']
        
        for perm_type in permission_types:
            self.stdout.write(f'\n测试 {perm_type} 权限类型:')
            
            try:
                context = Context({'request': request})
                menu_data = get_user_menus(context, perm_type, True)
                
                self.stdout.write(f'  菜单数量: {menu_data.get("menu_count", 0)}')
                self.stdout.write(f'  有菜单: {menu_data.get("has_menus", False)}')
                
                # 渲染菜单
                rendered_html = render_menu(context, permission_type=perm_type)
                if rendered_html:
                    self.stdout.write(f'  ✓ 渲染成功 ({len(rendered_html)} 字符)')
                else:
                    self.stdout.write(f'  ✗ 渲染失败或无内容')
            
            except Exception as e:
                self.stdout.write(f'  ✗ {perm_type} 权限类型测试失败: {e}')
    
    def generate_demo_html(self, user_id=None):
        """生成演示HTML文件"""
        self.stdout.write('\n=== 生成演示HTML文件 ===')
        
        # 获取测试用户
        if user_id:
            try:
                test_user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                self.stdout.write(f'用户ID {user_id} 不存在')
                return
        else:
            test_user = User.objects.filter(username__startswith='menu_test_').first()
        
        if not test_user:
            self.stdout.write('缺少测试用户')
            return
        
        # 创建请求
        factory = RequestFactory()
        request = factory.get('/test/')
        request.user = test_user
        
        # 生成演示HTML
        demo_html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>动态菜单渲染演示 - Flow系统</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
</head>
<body>
    <div class="container-fluid">
        <div class="row">
            <div class="col-md-3">
                <h3>侧边栏菜单</h3>
                <div class="border p-3">
                    <!-- 这里会插入侧边栏菜单 -->
                    <p>侧边栏菜单渲染区域</p>
                </div>
            </div>
            <div class="col-md-9">
                <h3>基础菜单</h3>
                <div class="border p-3">
                    <!-- 这里会插入基础菜单 -->
                    <p>基础菜单渲染区域</p>
                </div>
                
                <h3 class="mt-4">用户菜单数据</h3>
                <div class="border p-3">
                    <pre id="menu-data">加载中...</pre>
                </div>
            </div>
        </div>
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        // 这里可以添加菜单交互脚本
        console.log('动态菜单演示页面已加载');
    </script>
</body>
</html>
        """
        
        # 保存演示文件
        demo_file_path = 'menus/templates/menus/demo.html'
        try:
            with open(demo_file_path, 'w', encoding='utf-8') as f:
                f.write(demo_html)
            self.stdout.write(f'✓ 演示HTML文件已生成: {demo_file_path}')
        except Exception as e:
            self.stdout.write(f'✗ 演示HTML文件生成失败: {e}')
    
    def show_rendering_status(self):
        """显示渲染系统状态"""
        self.stdout.write('\n=== 动态菜单渲染系统状态 ===')
        
        # 统计菜单数据
        total_menus = Menu.objects.count()
        active_menus = Menu.objects.filter(is_active=True).count()
        total_permissions = MenuPermission.objects.count()
        
        self.stdout.write(f'菜单总数: {total_menus}')
        self.stdout.write(f'活跃菜单: {active_menus}')
        self.stdout.write(f'菜单权限: {total_permissions}')
        
        # 检查模板文件
        templates = [
            'menus/menu.html',
            'menus/menu_item.html',
            'menus/sidebar_menu.html',
            'menus/sidebar_menu_item.html',
        ]
        
        self.stdout.write('\n模板文件状态:')
        for template in templates:
            try:
                get_template(template)
                self.stdout.write(f'✓ {template} 存在')
            except Exception:
                self.stdout.write(f'✗ {template} 不存在或有错误')
        
        # 显示使用建议
        self.stdout.write('\n使用建议:')
        self.stdout.write('  测试模板标签: python manage.py test_dynamic_menu --test-template-tags')
        self.stdout.write('  测试菜单渲染: python manage.py test_dynamic_menu --test-menu-rendering')
        self.stdout.write('  测试权限类型: python manage.py test_dynamic_menu --test-permission-types')
        self.stdout.write('  生成演示页面: python manage.py test_dynamic_menu --generate-demo-html')
        self.stdout.write('  指定用户测试: python manage.py test_dynamic_menu --test-template-tags --user-id=1')
        
        # 模板使用示例
        self.stdout.write('\n模板使用示例:')
        self.stdout.write('  {% load menu_tags %}')
        self.stdout.write('  {% render_menu permission_type="view" %}')
        self.stdout.write('  {% render_dynamic_menu menu_style="sidebar" %}')
        self.stdout.write('  {% get_user_menus as menu_data %}')
        self.stdout.write('  {% get_menu_permissions_summary as perm_summary %}')
