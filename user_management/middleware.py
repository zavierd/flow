"""
用户权限管理中间件
实现权限验证和审计日志记录
"""

import json
import time
from django.utils.deprecation import MiddlewareMixin
from django.contrib.auth.models import AnonymousUser
from django.http import JsonResponse
from django.core.exceptions import PermissionDenied
from django.urls import resolve
from django.utils import timezone
from django.conf import settings

from .models import AuditLog, Role, ObjectPermission
from .permissions import ObjectPermissionManager


class PermissionAuditMiddleware(MiddlewareMixin):
    """
    权限审计中间件
    记录所有权限相关的操作
    """
    
    # 需要审计的操作类型
    AUDIT_ACTIONS = {
        'POST': 'create',
        'PUT': 'update',
        'PATCH': 'update',
        'DELETE': 'delete',
    }
    
    # 需要审计的URL模式
    AUDIT_PATTERNS = [
        'admin:user_management_',
        'admin:auth_user_',
        'admin:auth_group_',
    ]
    
    # 敏感操作模式
    SENSITIVE_PATTERNS = [
        'role',
        'permission',
        'user',
        'group',
    ]
    
    def __init__(self, get_response):
        self.get_response = get_response
        super().__init__(get_response)
    
    def process_request(self, request):
        """处理请求前的审计准备"""
        # 记录请求开始时间
        request._audit_start_time = time.time()
        
        # 获取客户端信息
        request._audit_ip = self.get_client_ip(request)
        request._audit_user_agent = request.META.get('HTTP_USER_AGENT', '')
        
        # 检查是否需要审计
        request._needs_audit = self.should_audit_request(request)
        
        return None
    
    def process_response(self, request, response):
        """处理响应后的审计记录"""
        if not getattr(request, '_needs_audit', False):
            return response
        
        # 只审计成功的操作
        if 200 <= response.status_code < 400:
            self.log_audit_event(request, response)
        
        return response
    
    def process_exception(self, request, exception):
        """处理异常时的审计记录"""
        if not getattr(request, '_needs_audit', False):
            return None
        
        # 记录权限相关的异常
        if isinstance(exception, PermissionDenied):
            self.log_permission_denied(request, exception)
        
        return None
    
    def should_audit_request(self, request):
        """判断是否需要审计此请求"""
        # 只审计已认证用户的操作
        if isinstance(request.user, AnonymousUser):
            return False
        
        # 检查URL模式
        try:
            resolver_match = resolve(request.path)
            url_name = resolver_match.url_name or ''
            namespace = resolver_match.namespace or ''
            
            # 检查是否匹配审计模式
            full_name = f"{namespace}:{url_name}" if namespace else url_name
            
            for pattern in self.AUDIT_PATTERNS:
                if pattern in full_name:
                    return True
            
            # 检查敏感操作
            for pattern in self.SENSITIVE_PATTERNS:
                if pattern in request.path.lower():
                    return True
        
        except Exception:
            pass
        
        return False
    
    def log_audit_event(self, request, response):
        """记录审计事件"""
        try:
            # 获取操作信息
            action_type = self.get_action_type(request)
            target_info = self.get_target_info(request)
            
            # 计算处理时间
            processing_time = time.time() - getattr(request, '_audit_start_time', time.time())
            
            # 构建审计详情
            details = {
                'method': request.method,
                'path': request.path,
                'status_code': response.status_code,
                'processing_time': round(processing_time * 1000, 2),  # 毫秒
                'ip_address': getattr(request, '_audit_ip', ''),
                'user_agent': getattr(request, '_audit_user_agent', ''),
                'target_info': target_info,
            }
            
            # 添加请求数据（敏感信息过滤）
            if request.method in ['POST', 'PUT', 'PATCH']:
                details['request_data'] = self.filter_sensitive_data(
                    self.get_request_data(request)
                )
            
            # 记录审计日志
            AuditLog.log_action(
                action_type=action_type,
                operator=request.user,
                description=self.generate_description(action_type, target_info, request),
                details=details,
                ip_address=getattr(request, '_audit_ip', ''),
                user_agent=getattr(request, '_audit_user_agent', '')
            )
        
        except Exception as e:
            # 审计日志记录失败不应影响正常业务
            if settings.DEBUG:
                print(f"Audit logging failed: {e}")
    
    def log_permission_denied(self, request, exception):
        """记录权限拒绝事件"""
        try:
            details = {
                'method': request.method,
                'path': request.path,
                'exception': str(exception),
                'ip_address': getattr(request, '_audit_ip', ''),
                'user_agent': getattr(request, '_audit_user_agent', ''),
            }
            
            AuditLog.log_action(
                action_type='permission_denied',
                operator=request.user,
                description=f'权限拒绝: {request.path}',
                details=details,
                ip_address=getattr(request, '_audit_ip', ''),
                user_agent=getattr(request, '_audit_user_agent', '')
            )
        
        except Exception as e:
            if settings.DEBUG:
                print(f"Permission denied audit logging failed: {e}")
    
    def get_action_type(self, request):
        """获取操作类型"""
        method = request.method
        path = request.path.lower()
        
        # 基础操作类型
        base_action = self.AUDIT_ACTIONS.get(method, 'view')
        
        # 特定操作类型
        if 'role' in path:
            return f'{base_action}_role'
        elif 'permission' in path:
            return f'{base_action}_permission'
        elif 'user' in path:
            return f'{base_action}_user'
        elif 'group' in path:
            return f'{base_action}_group'
        
        return base_action
    
    def get_target_info(self, request):
        """获取操作目标信息"""
        target_info = {}
        
        try:
            # 从URL中提取ID
            path_parts = request.path.strip('/').split('/')
            for i, part in enumerate(path_parts):
                if part.isdigit():
                    target_info['target_id'] = part
                    if i > 0:
                        target_info['target_type'] = path_parts[i-1]
                    break
            
            # 从POST数据中提取目标信息
            if request.method in ['POST', 'PUT', 'PATCH']:
                data = self.get_request_data(request)
                if isinstance(data, dict):
                    # 提取常见的目标字段
                    for field in ['name', 'username', 'title', 'code']:
                        if field in data:
                            target_info[f'target_{field}'] = data[field]
                            break
        
        except Exception:
            pass
        
        return target_info
    
    def get_request_data(self, request):
        """获取请求数据"""
        try:
            if hasattr(request, 'data'):
                # DRF request
                return request.data
            elif request.content_type == 'application/json':
                return json.loads(request.body.decode('utf-8'))
            else:
                return dict(request.POST)
        except Exception:
            return {}
    
    def filter_sensitive_data(self, data):
        """过滤敏感数据"""
        if not isinstance(data, dict):
            return data
        
        sensitive_fields = [
            'password', 'password1', 'password2', 'old_password',
            'token', 'secret', 'key', 'api_key', 'csrf_token',
            'csrfmiddlewaretoken'
        ]
        
        filtered_data = {}
        for key, value in data.items():
            if any(sensitive in key.lower() for sensitive in sensitive_fields):
                filtered_data[key] = '***'
            else:
                filtered_data[key] = value
        
        return filtered_data
    
    def generate_description(self, action_type, target_info, request):
        """生成操作描述"""
        action_map = {
            'create_role': '创建角色',
            'update_role': '更新角色',
            'delete_role': '删除角色',
            'create_permission': '创建权限',
            'update_permission': '更新权限',
            'delete_permission': '删除权限',
            'create_user': '创建用户',
            'update_user': '更新用户',
            'delete_user': '删除用户',
            'create_group': '创建用户组',
            'update_group': '更新用户组',
            'delete_group': '删除用户组',
        }
        
        base_desc = action_map.get(action_type, action_type)
        
        # 添加目标信息
        if target_info.get('target_name'):
            base_desc += f': {target_info["target_name"]}'
        elif target_info.get('target_username'):
            base_desc += f': {target_info["target_username"]}'
        elif target_info.get('target_id'):
            base_desc += f' (ID: {target_info["target_id"]})'
        
        return base_desc
    
    def get_client_ip(self, request):
        """获取客户端IP地址"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class PermissionEnforcementMiddleware(MiddlewareMixin):
    """
    权限强制执行中间件
    在视图执行前检查权限
    """
    
    # 需要权限检查的URL模式
    PROTECTED_PATTERNS = [
        '/admin/',
        '/api/',
    ]
    
    # 排除的URL模式
    EXCLUDED_PATTERNS = [
        '/admin/login/',
        '/admin/logout/',
        '/api/auth/',
        '/static/',
        '/media/',
    ]
    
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
        
        # 检查特定权限
        permission_required = self.get_required_permission(request)
        if permission_required and not request.user.has_perm(permission_required):
            return self.handle_permission_denied(request, permission_required)
        
        return None
    
    def should_check_permission(self, request):
        """判断是否需要检查权限"""
        path = request.path
        
        # 检查排除模式
        for pattern in self.EXCLUDED_PATTERNS:
            if path.startswith(pattern):
                return False
        
        # 检查保护模式
        for pattern in self.PROTECTED_PATTERNS:
            if path.startswith(pattern):
                return True
        
        return False
    
    def get_required_permission(self, request):
        """获取所需权限"""
        path = request.path
        method = request.method
        
        # Admin权限检查
        if path.startswith('/admin/'):
            if 'user_management' in path:
                if method in ['POST', 'PUT', 'PATCH']:
                    return 'user_management.change_role'
                elif method == 'DELETE':
                    return 'user_management.delete_role'
                else:
                    return 'user_management.view_role'
        
        # API权限检查
        elif path.startswith('/api/'):
            # 根据API路径确定所需权限
            if 'roles' in path:
                if method in ['POST']:
                    return 'user_management.add_role'
                elif method in ['PUT', 'PATCH']:
                    return 'user_management.change_role'
                elif method == 'DELETE':
                    return 'user_management.delete_role'
                else:
                    return 'user_management.view_role'
        
        return None
    
    def handle_unauthenticated(self, request):
        """处理未认证用户"""
        if request.path.startswith('/api/'):
            return JsonResponse({
                'error': 'Authentication required',
                'code': 'UNAUTHENTICATED'
            }, status=401)
        else:
            # 重定向到登录页面
            from django.shortcuts import redirect
            return redirect('admin:login')
    
    def handle_permission_denied(self, request, permission):
        """处理权限拒绝"""
        # 记录权限拒绝事件
        try:
            AuditLog.log_action(
                action_type='permission_denied',
                operator=request.user,
                description=f'权限不足: {permission}',
                details={
                    'required_permission': permission,
                    'path': request.path,
                    'method': request.method,
                },
                ip_address=self.get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')
            )
        except Exception:
            pass
        
        if request.path.startswith('/api/'):
            return JsonResponse({
                'error': 'Permission denied',
                'code': 'PERMISSION_DENIED',
                'required_permission': permission
            }, status=403)
        else:
            raise PermissionDenied(f'需要权限: {permission}')
    
    def get_client_ip(self, request):
        """获取客户端IP地址"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
