"""
测试Admin界面功能的管理命令
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.contrib.admin.sites import site
from django.test import RequestFactory
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.auth.middleware import AuthenticationMiddleware
from django.contrib.messages.middleware import MessageMiddleware

from user_management.models import Role, CustomPermission, PermissionGroup
from user_management.admin import RoleAdmin, CustomPermissionAdmin, PermissionGroupAdmin


class Command(BaseCommand):
    help = '测试Admin界面功能'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--create-superuser',
            action='store_true',
            help='创建超级用户用于测试'
        )
        parser.add_argument(
            '--test-views',
            action='store_true',
            help='测试自定义Admin视图'
        )
    
    def handle(self, *args, **options):
        if options['create_superuser']:
            self.create_test_superuser()
        
        if options['test_views']:
            self.test_admin_views()
        
        self.test_admin_configuration()
        self.stdout.write(self.style.SUCCESS('Admin界面测试完成！'))
    
    def create_test_superuser(self):
        """创建测试超级用户"""
        self.stdout.write('创建测试超级用户...')
        
        username = 'admin_test'
        email = 'admin@test.com'
        password = 'admin123456'
        
        if User.objects.filter(username=username).exists():
            self.stdout.write(f'用户 {username} 已存在')
            return
        
        user = User.objects.create_superuser(
            username=username,
            email=email,
            password=password
        )
        
        self.stdout.write(f'✓ 创建超级用户: {username} / {password}')
        self.stdout.write(f'  邮箱: {email}')
        self.stdout.write(f'  访问地址: http://localhost:8000/admin/')
    
    def test_admin_configuration(self):
        """测试Admin配置"""
        self.stdout.write('\n=== 测试Admin配置 ===')
        
        # 检查模型是否已注册
        registered_models = [
            'Role', 'UserProfile', 'RolePermissionTemplate', 'AuditLog',
            'CustomPermission', 'PermissionGroup', 'ObjectPermission', 'FieldPermissionRule'
        ]
        
        for model_name in registered_models:
            try:
                from user_management.models import Role
                model_class = getattr(__import__('user_management.models', fromlist=[model_name]), model_name)
                
                if model_class in site._registry:
                    admin_class = site._registry[model_class]
                    self.stdout.write(f'✓ {model_name}: {admin_class.__class__.__name__}')
                    
                    # 测试Admin配置
                    self.test_admin_class_config(model_class, admin_class)
                else:
                    self.stdout.write(f'✗ {model_name}: 未注册')
            except AttributeError:
                self.stdout.write(f'✗ {model_name}: 模型不存在')
    
    def test_admin_class_config(self, model_class, admin_class):
        """测试Admin类配置"""
        # 检查基本配置
        config_items = [
            'list_display', 'list_filter', 'search_fields', 
            'fieldsets', 'readonly_fields'
        ]
        
        for item in config_items:
            if hasattr(admin_class, item):
                value = getattr(admin_class, item)
                if value:
                    self.stdout.write(f'    {item}: ✓')
                else:
                    self.stdout.write(f'    {item}: 空')
            else:
                self.stdout.write(f'    {item}: 未配置')
    
    def test_admin_views(self):
        """测试自定义Admin视图"""
        self.stdout.write('\n=== 测试自定义Admin视图 ===')
        
        # 创建请求工厂
        factory = RequestFactory()
        
        # 创建测试用户
        user = User.objects.filter(is_superuser=True).first()
        if not user:
            user = User.objects.create_superuser('test_admin', 'test@admin.com', 'password')
        
        # 测试权限矩阵视图
        self.test_permission_matrix_view(factory, user)
        
        # 测试继承树视图
        self.test_inheritance_tree_view(factory, user)
        
        # 测试用户角色分配视图
        self.test_user_role_assignment_view(factory, user)
    
    def test_permission_matrix_view(self, factory, user):
        """测试权限矩阵视图"""
        self.stdout.write('测试权限矩阵视图...')
        
        try:
            from user_management.admin.views import role_permission_matrix
            
            # 创建请求
            request = factory.get('/admin/user_management/role/permission-matrix/')
            request.user = user
            
            # 添加必要的中间件属性
            self.add_middleware_to_request(request)
            
            # 调用视图
            response = role_permission_matrix(request)
            
            if response.status_code == 200:
                self.stdout.write('✓ 权限矩阵视图正常')
            else:
                self.stdout.write(f'✗ 权限矩阵视图错误: {response.status_code}')
        
        except Exception as e:
            self.stdout.write(f'✗ 权限矩阵视图异常: {e}')
    
    def test_inheritance_tree_view(self, factory, user):
        """测试继承树视图"""
        self.stdout.write('测试继承树视图...')
        
        try:
            from user_management.admin.views import permission_inheritance_tree
            
            # 创建请求
            request = factory.get('/admin/user_management/role/inheritance-tree/')
            request.user = user
            
            # 添加必要的中间件属性
            self.add_middleware_to_request(request)
            
            # 调用视图
            response = permission_inheritance_tree(request)
            
            if response.status_code == 200:
                self.stdout.write('✓ 继承树视图正常')
            else:
                self.stdout.write(f'✗ 继承树视图错误: {response.status_code}')
        
        except Exception as e:
            self.stdout.write(f'✗ 继承树视图异常: {e}')
    
    def test_user_role_assignment_view(self, factory, user):
        """测试用户角色分配视图"""
        self.stdout.write('测试用户角色分配视图...')
        
        try:
            from user_management.admin.views import user_role_assignment
            
            # 创建请求
            request = factory.get('/admin/user_management/role/user-assignment/')
            request.user = user
            
            # 添加必要的中间件属性
            self.add_middleware_to_request(request)
            
            # 调用视图
            response = user_role_assignment(request)
            
            if response.status_code == 200:
                self.stdout.write('✓ 用户角色分配视图正常')
            else:
                self.stdout.write(f'✗ 用户角色分配视图错误: {response.status_code}')
        
        except Exception as e:
            self.stdout.write(f'✗ 用户角色分配视图异常: {e}')
    
    def add_middleware_to_request(self, request):
        """为请求添加必要的中间件属性"""
        # 添加session
        middleware = SessionMiddleware()
        middleware.process_request(request)
        request.session.save()
        
        # 添加messages
        messages_middleware = MessageMiddleware()
        messages_middleware.process_request(request)
    
    def test_admin_permissions(self):
        """测试Admin权限"""
        self.stdout.write('\n=== 测试Admin权限 ===')
        
        # 创建测试用户
        test_user = User.objects.create_user('test_user', 'test@user.com', 'password')
        
        # 测试不同权限级别的访问
        permissions_to_test = [
            'user_management.view_role',
            'user_management.add_role',
            'user_management.change_role',
            'user_management.delete_role',
        ]
        
        for perm in permissions_to_test:
            has_perm = test_user.has_perm(perm)
            self.stdout.write(f'{perm}: {"✓" if has_perm else "✗"}')
        
        # 清理测试用户
        test_user.delete()
    
    def generate_admin_usage_guide(self):
        """生成Admin使用指南"""
        self.stdout.write('\n=== Admin使用指南 ===')
        
        guide = """
        权限管理Admin界面使用指南:
        
        1. 角色管理 (/admin/user_management/role/)
           - 查看所有角色及其继承关系
           - 创建、编辑、删除角色
           - 管理角色权限
           - 查看角色用户数量
        
        2. 权限矩阵 (/admin/user_management/role/permission-matrix/)
           - 可视化权限分配矩阵
           - 批量权限分配和撤销
           - 权限继承关系显示
           - 权限搜索和过滤
        
        3. 继承树 (/admin/user_management/role/inheritance-tree/)
           - 角色继承关系树形图
           - 权限继承路径追踪
           - 权限同步功能
        
        4. 用户角色分配 (/admin/user_management/role/user-assignment/)
           - 用户角色分配管理
           - 批量用户角色操作
           - 用户权限查看
        
        5. 自定义权限 (/admin/user_management/custompermission/)
           - 业务权限定义
           - 权限级别管理
           - 权限依赖关系
        
        6. 权限分组 (/admin/user_management/permissiongroup/)
           - 权限分组管理
           - 权限组织和分类
        
        7. 对象权限 (/admin/user_management/objectpermission/)
           - 特定对象权限分配
           - 权限过期管理
        
        8. 字段权限规则 (/admin/user_management/fieldpermissionrule/)
           - 字段级权限控制
           - 权限规则配置
        """
        
        self.stdout.write(guide)
    
    def display_admin_statistics(self):
        """显示Admin统计信息"""
        self.stdout.write('\n=== Admin统计信息 ===')
        
        # 角色统计
        total_roles = Role.objects.count()
        active_roles = Role.objects.filter(is_active=True).count()
        
        # 权限统计
        total_custom_perms = CustomPermission.objects.count()
        sensitive_perms = CustomPermission.objects.filter(is_sensitive=True).count()
        
        # 权限组统计
        total_groups = PermissionGroup.objects.count()
        active_groups = PermissionGroup.objects.filter(is_active=True).count()
        
        # 用户统计
        total_users = User.objects.count()
        admin_users = User.objects.filter(is_staff=True).count()
        
        self.stdout.write(f'角色数量: {active_roles}/{total_roles}')
        self.stdout.write(f'自定义权限: {total_custom_perms} (敏感: {sensitive_perms})')
        self.stdout.write(f'权限分组: {active_groups}/{total_groups}')
        self.stdout.write(f'用户数量: {total_users} (管理员: {admin_users})')
        
        # 显示Admin访问建议
        self.stdout.write('\n建议操作:')
        self.stdout.write('1. 创建超级用户: python manage.py test_admin_interface --create-superuser')
        self.stdout.write('2. 访问Admin: http://localhost:8000/admin/')
        self.stdout.write('3. 测试权限矩阵: 角色管理 -> 权限矩阵')
        self.stdout.write('4. 测试继承树: 角色管理 -> 继承树')
        self.stdout.write('5. 测试用户分配: 角色管理 -> 用户分配')
