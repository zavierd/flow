"""
菜单权限检查中间件
验证用户访问菜单的权限，实现基于菜单的访问控制
"""

import re
import json
from django.utils.deprecation import MiddlewareMixin
from django.contrib.auth.models import AnonymousUser
from django.http import JsonResponse, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import resolve, reverse
from django.core.exceptions import PermissionDenied
from django.contrib import messages
from django.conf import settings
from django.utils import timezone

from .models import Menu, MenuPermission, MenuPermissionManager
import logging

logger = logging.getLogger(__name__)


class MenuPermissionMiddleware(MiddlewareMixin):
    """
    菜单权限检查中间件
    在视图执行前检查用户是否有访问对应菜单的权限
    """
    
    # 需要权限检查的URL模式
    PROTECTED_PATTERNS = [
        r'^/admin/',
        r'^/api/',
        r'^/dashboard/',
        r'^/products/',
        r'^/users/',
        r'^/menus/',
    ]
    
    # 排除的URL模式（不需要权限检查）
    EXCLUDED_PATTERNS = [
        r'^/admin/login/',
        r'^/admin/logout/',
        r'^/admin/password_change/',
        r'^/api/auth/',
        r'^/api/public/',
        r'^/static/',
        r'^/media/',
        r'^/favicon\.ico$',
        r'^/$',  # 首页
    ]
    
    # API端点的权限映射
    API_PERMISSION_MAPPING = {
        'GET': 'view',
        'POST': 'manage',
        'PUT': 'manage',
        'PATCH': 'manage',
        'DELETE': 'admin',
    }
    
    def __init__(self, get_response):
        self.get_response = get_response
        super().__init__(get_response)
    
    def process_request(self, request):
        """处理请求前的权限检查"""
        # 检查是否需要权限验证
        if not self.should_check_permission(request):
            return None
        
        # 检查用户认证
        if isinstance(request.user, AnonymousUser):
            return self.handle_unauthenticated(request)
        
        # 查找对应的菜单
        menu = self.find_menu_for_request(request)
        if not menu:
            # 如果没有找到对应菜单，使用默认权限检查
            return self.check_default_permissions(request)
        
        # 检查菜单权限
        permission_type = self.get_permission_type(request)
        if not menu.has_permission(request.user, permission_type, request):
            return self.handle_permission_denied(request, menu, permission_type)
        
        # 将菜单信息添加到请求中，供后续使用
        request.current_menu = menu
        request.menu_permission_type = permission_type
        
        return None
    
    def should_check_permission(self, request):
        """判断是否需要检查权限"""
        path = request.path
        
        # 检查排除模式
        for pattern in self.EXCLUDED_PATTERNS:
            if re.match(pattern, path):
                return False
        
        # 检查保护模式
        for pattern in self.PROTECTED_PATTERNS:
            if re.match(pattern, path):
                return True
        
        return False
    
    def find_menu_for_request(self, request):
        """根据请求查找对应的菜单"""
        path = request.path
        
        # 首先尝试精确匹配URL
        menu = Menu.objects.filter(url=path, is_active=True).first()
        if menu:
            return menu
        
        # 尝试模糊匹配（去掉末尾的斜杠）
        normalized_path = path.rstrip('/')
        menu = Menu.objects.filter(
            url__in=[normalized_path, normalized_path + '/'],
            is_active=True
        ).first()
        if menu:
            return menu
        
        # 尝试前缀匹配（找到最长匹配的菜单）
        menus = Menu.objects.filter(is_active=True).exclude(url='').order_by('-url')
        for menu in menus:
            if menu.url and path.startswith(menu.url.rstrip('/')):
                return menu
        
        # 尝试通过URL名称匹配
        try:
            resolver_match = resolve(path)
            url_name = resolver_match.url_name
            namespace = resolver_match.namespace
            
            # 构建完整的URL名称
            full_url_name = f"{namespace}:{url_name}" if namespace else url_name
            
            # 查找匹配的菜单
            menu = Menu.objects.filter(
                url_name=full_url_name,
                is_active=True
            ).first()
            if menu:
                return menu
            
            # 尝试部分匹配
            menu = Menu.objects.filter(
                url_name__icontains=url_name,
                is_active=True
            ).first()
            if menu:
                return menu
        
        except Exception:
            pass
        
        return None
    
    def get_permission_type(self, request):
        """根据请求方法获取权限类型"""
        method = request.method
        
        # API请求的权限映射
        if request.path.startswith('/api/'):
            return self.API_PERMISSION_MAPPING.get(method, 'view')
        
        # Admin请求的权限映射
        if request.path.startswith('/admin/'):
            if 'add' in request.path or method == 'POST':
                return 'manage'
            elif 'change' in request.path or method in ['PUT', 'PATCH']:
                return 'manage'
            elif 'delete' in request.path or method == 'DELETE':
                return 'admin'
            else:
                return 'view'
        
        # 默认权限类型
        if method in ['POST', 'PUT', 'PATCH', 'DELETE']:
            return 'manage'
        else:
            return 'view'
    
    def check_default_permissions(self, request):
        """检查默认权限（当没有找到对应菜单时）"""
        # 对于Admin页面，检查用户是否是staff
        if request.path.startswith('/admin/'):
            if not request.user.is_staff:
                return self.handle_permission_denied(request, None, 'admin')
        
        # 对于API请求，可以添加默认的API权限检查
        if request.path.startswith('/api/'):
            # 这里可以添加默认的API权限检查逻辑
            pass
        
        return None
    
    def handle_unauthenticated(self, request):
        """处理未认证用户"""
        if request.path.startswith('/api/'):
            return JsonResponse({
                'error': 'Authentication required',
                'code': 'UNAUTHENTICATED',
                'message': '需要登录才能访问此资源'
            }, status=401)
        else:
            # 记录原始请求URL，登录后重定向
            request.session['next'] = request.get_full_path()
            return redirect('admin:login')
    
    def handle_permission_denied(self, request, menu, permission_type):
        """处理权限拒绝"""
        # 记录权限拒绝事件
        self.log_permission_denied(request, menu, permission_type)
        
        if request.path.startswith('/api/'):
            return JsonResponse({
                'error': 'Permission denied',
                'code': 'PERMISSION_DENIED',
                'message': f'您没有{self.get_permission_type_display(permission_type)}权限',
                'required_permission': permission_type,
                'menu': menu.name if menu else None
            }, status=403)
        else:
            # 对于Web请求，显示友好的错误页面
            if menu:
                error_message = f'您没有访问"{menu.name}"的{self.get_permission_type_display(permission_type)}权限'
            else:
                error_message = f'您没有访问此页面的{self.get_permission_type_display(permission_type)}权限'
            
            # 如果是AJAX请求，返回JSON响应
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'error': error_message,
                    'code': 'PERMISSION_DENIED'
                }, status=403)
            
            # 普通请求，显示错误页面或重定向
            messages.error(request, error_message)
            
            # 可以重定向到无权限页面或返回403页面
            if hasattr(settings, 'PERMISSION_DENIED_URL'):
                return redirect(settings.PERMISSION_DENIED_URL)
            else:
                return HttpResponseForbidden(
                    render(request, 'menus/permission_denied.html', {
                        'error_message': error_message,
                        'menu': menu,
                        'permission_type': permission_type
                    }).content
                )
    
    def log_permission_denied(self, request, menu, permission_type):
        """记录权限拒绝事件"""
        try:
            # 如果有审计日志系统，记录权限拒绝事件
            from user_management.models import AuditLog
            
            AuditLog.log_action(
                action_type='menu_permission_denied',
                operator=request.user,
                description=f'菜单权限拒绝: {menu.name if menu else request.path}',
                details={
                    'path': request.path,
                    'method': request.method,
                    'menu_id': menu.id if menu else None,
                    'menu_name': menu.name if menu else None,
                    'permission_type': permission_type,
                    'user_agent': request.META.get('HTTP_USER_AGENT', ''),
                },
                ip_address=self.get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')
            )
        except Exception:
            # 审计日志记录失败不应影响正常流程
            pass
    
    def get_permission_type_display(self, permission_type):
        """获取权限类型的显示名称"""
        type_map = {
            'view': '查看',
            'access': '访问',
            'manage': '管理',
            'admin': '管理员'
        }
        return type_map.get(permission_type, permission_type)
    
    def get_client_ip(self, request):
        """获取客户端IP地址"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR', '')
        return ip


class MenuContextMiddleware(MiddlewareMixin):
    """
    菜单上下文中间件
    为模板提供当前用户的菜单上下文
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        super().__init__(get_response)
    
    def process_request(self, request):
        """处理请求，添加菜单上下文"""
        # 只为已认证用户添加菜单上下文
        if not isinstance(request.user, AnonymousUser):
            try:
                # 获取用户可访问的菜单
                accessible_menus = MenuPermissionManager.get_user_accessible_menus(
                    request.user, 'view', request
                )

                # 构建菜单树
                menu_tree = MenuPermissionManager.build_user_menu_tree(
                    request.user, 'view', request
                )

                # 添加到请求上下文
                request.user_menus = accessible_menus
                request.user_menu_tree = menu_tree

                # 查找当前激活的菜单
                current_menu = getattr(request, 'current_menu', None)
                if not current_menu:
                    # 尝试根据当前路径查找菜单
                    for menu in accessible_menus:
                        if menu.url and request.path.startswith(menu.url.rstrip('/')):
                            current_menu = menu
                            break

                request.current_menu = current_menu

                # 调试信息
                if getattr(settings, 'DEBUG', False):
                    print(f"MenuContextMiddleware: Added {len(accessible_menus)} menus for user {request.user.username}")

            except Exception as e:
                # 菜单上下文添加失败不应影响正常流程
                if getattr(settings, 'DEBUG', False):
                    print(f"Menu context middleware error: {e}")
                    import traceback
                    traceback.print_exc()

                # 设置默认值
                request.user_menus = []
                request.user_menu_tree = []
                request.current_menu = None
        else:
            # 为匿名用户设置空值
            request.user_menus = []
            request.user_menu_tree = []
            request.current_menu = None

        return None


class MenuCacheMiddleware(MiddlewareMixin):
    """
    菜单缓存中间件
    缓存用户的菜单权限，提高性能
    """
    
    CACHE_TIMEOUT = 300  # 5分钟缓存
    
    def __init__(self, get_response):
        self.get_response = get_response
        super().__init__(get_response)
    
    def process_request(self, request):
        """处理请求，使用缓存的菜单权限"""
        if isinstance(request.user, AnonymousUser):
            return None
        
        # 生成缓存键
        cache_key = f"user_menu_permissions_{request.user.id}"
        
        try:
            from django.core.cache import cache
            
            # 尝试从缓存获取菜单权限
            cached_permissions = cache.get(cache_key)
            if cached_permissions:
                request.cached_menu_permissions = cached_permissions
                return None
            
            # 如果缓存中没有，计算并缓存
            accessible_menus = MenuPermissionManager.get_user_accessible_menus(
                request.user, 'view', request
            )
            
            # 构建权限缓存数据
            permissions_data = {
                'accessible_menu_ids': [menu.id for menu in accessible_menus],
                'timestamp': timezone.now().isoformat(),
            }
            
            # 缓存权限数据
            cache.set(cache_key, permissions_data, self.CACHE_TIMEOUT)
            request.cached_menu_permissions = permissions_data
        
        except Exception:
            # 缓存失败不应影响正常流程
            pass
        
        return None
    
    @staticmethod
    def clear_user_menu_cache(user_id):
        """清除用户的菜单权限缓存"""
        try:
            from django.core.cache import cache
            cache_key = f"user_menu_permissions_{user_id}"
            cache.delete(cache_key)
        except Exception:
            pass


class SimpleUIDynamicMenuMiddleware(MiddlewareMixin):
    """
    SimpleUI动态菜单中间件
    在每次admin请求时动态更新菜单配置
    """

    def process_request(self, request):
        """
        处理请求，动态更新SimpleUI菜单配置
        """
        # 只处理admin页面的请求
        if not request.path.startswith('/admin/'):
            return None

        # 只为已认证用户处理
        if not hasattr(request, 'user') or not request.user.is_authenticated:
            return None

        try:
            # 导入动态配置函数
            from .simpleui_integration import get_dynamic_simpleui_config

            # 获取动态配置
            dynamic_config = get_dynamic_simpleui_config(request)

            # 更新SimpleUI配置
            if hasattr(settings, 'SIMPLEUI_CONFIG'):
                # 保留现有配置，只更新菜单部分
                settings.SIMPLEUI_CONFIG['menus'] = dynamic_config.get('menus', [])
                settings.SIMPLEUI_CONFIG['system_keep'] = dynamic_config.get('system_keep', False)
                settings.SIMPLEUI_CONFIG['dynamic'] = dynamic_config.get('dynamic', True)
            else:
                settings.SIMPLEUI_CONFIG = dynamic_config

            logger.debug(f"已为用户 {request.user.username} 更新SimpleUI动态菜单配置")

        except Exception as e:
            logger.error(f"更新SimpleUI动态菜单配置失败: {e}")

        return None
