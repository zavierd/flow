"""
细粒度权限控制系统
实现对象级、字段级、API级的权限控制
"""

from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.db import models
from functools import wraps
import json


class FieldPermissionMixin:
    """
    字段级权限控制混入类
    为模型添加字段级权限控制功能
    """
    
    # 定义字段权限配置
    FIELD_PERMISSIONS = {}
    
    @classmethod
    def get_field_permissions(cls):
        """获取字段权限配置"""
        return getattr(cls, 'FIELD_PERMISSIONS', {})
    
    def has_field_permission(self, user, field_name, action='view'):
        """检查用户是否有字段权限"""
        field_perms = self.get_field_permissions()
        
        if field_name not in field_perms:
            return True  # 没有配置权限要求的字段默认允许访问
        
        required_perms = field_perms[field_name].get(action, [])
        if not required_perms:
            return True
        
        # 检查用户权限
        user_perms = user.get_all_permissions()
        for perm in required_perms:
            if perm in user_perms:
                return True
        
        return False
    
    def get_accessible_fields(self, user, action='view'):
        """获取用户可访问的字段列表"""
        accessible_fields = []
        field_perms = self.get_field_permissions()
        
        # 获取模型所有字段
        for field in self._meta.fields:
            if self.has_field_permission(user, field.name, action):
                accessible_fields.append(field.name)
        
        return accessible_fields
    
    def filter_fields_for_user(self, user, data, action='view'):
        """根据用户权限过滤字段数据"""
        accessible_fields = self.get_accessible_fields(user, action)
        
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if k in accessible_fields}
        elif hasattr(data, '__dict__'):
            filtered_data = {}
            for field in accessible_fields:
                if hasattr(data, field):
                    filtered_data[field] = getattr(data, field)
            return filtered_data
        
        return data


class ObjectPermissionManager:
    """
    对象级权限管理器
    管理特定对象的权限分配和检查
    """
    
    @staticmethod
    def assign_object_permission(user, permission_codename, obj):
        """为用户分配对象权限"""
        content_type = ContentType.objects.get_for_model(obj)
        
        try:
            permission = Permission.objects.get(
                codename=permission_codename,
                content_type=content_type
            )
        except Permission.DoesNotExist:
            raise ValueError(f"权限 {permission_codename} 不存在")
        
        # 这里可以集成django-guardian或自定义对象权限表
        # 暂时使用简化实现
        from .models import ObjectPermission
        ObjectPermission.objects.get_or_create(
            user=user,
            permission=permission,
            content_type=content_type,
            object_id=obj.pk
        )
    
    @staticmethod
    def remove_object_permission(user, permission_codename, obj):
        """移除用户的对象权限"""
        content_type = ContentType.objects.get_for_model(obj)
        
        try:
            permission = Permission.objects.get(
                codename=permission_codename,
                content_type=content_type
            )
        except Permission.DoesNotExist:
            return False
        
        from .models import ObjectPermission
        ObjectPermission.objects.filter(
            user=user,
            permission=permission,
            content_type=content_type,
            object_id=obj.pk
        ).delete()
        
        return True
    
    @staticmethod
    def has_object_permission(user, permission_codename, obj):
        """检查用户是否有对象权限"""
        # 超级用户拥有所有权限
        if user.is_superuser:
            return True
        
        content_type = ContentType.objects.get_for_model(obj)
        
        try:
            permission = Permission.objects.get(
                codename=permission_codename,
                content_type=content_type
            )
        except Permission.DoesNotExist:
            return False
        
        # 检查全局权限
        if user.has_perm(f"{content_type.app_label}.{permission_codename}"):
            return True
        
        # 检查对象级权限
        from .models import ObjectPermission
        return ObjectPermission.objects.filter(
            user=user,
            permission=permission,
            content_type=content_type,
            object_id=obj.pk
        ).exists()


class DataFilterPermissionMixin:
    """
    数据过滤权限混入类
    根据用户权限过滤查询结果
    """
    
    @classmethod
    def filter_for_user(cls, queryset, user, action='view'):
        """根据用户权限过滤查询集"""
        if user.is_superuser:
            return queryset
        
        # 检查是否有全局权限
        content_type = ContentType.objects.get_for_model(cls)
        global_perm = f"{content_type.app_label}.{action}_{content_type.model}"
        
        if user.has_perm(global_perm):
            return queryset
        
        # 过滤用户有权限的对象
        from .models import ObjectPermission
        permission = Permission.objects.filter(
            codename=f"{action}_{content_type.model}",
            content_type=content_type
        ).first()
        
        if not permission:
            return queryset.none()
        
        allowed_ids = ObjectPermission.objects.filter(
            user=user,
            permission=permission,
            content_type=content_type
        ).values_list('object_id', flat=True)
        
        return queryset.filter(pk__in=allowed_ids)


def require_permission(permission_codename, obj_param=None):
    """
    权限装饰器
    用于视图函数的权限检查
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            user = request.user
            
            if not user.is_authenticated:
                raise PermissionDenied("用户未登录")
            
            # 如果指定了对象参数，进行对象级权限检查
            if obj_param:
                obj = kwargs.get(obj_param)
                if obj and not ObjectPermissionManager.has_object_permission(
                    user, permission_codename, obj
                ):
                    raise PermissionDenied(f"用户没有权限执行操作: {permission_codename}")
            else:
                # 全局权限检查
                if not user.has_perm(permission_codename):
                    raise PermissionDenied(f"用户没有权限: {permission_codename}")
            
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


def require_field_permission(model_class, field_name, action='view'):
    """
    字段权限装饰器
    用于API视图的字段级权限检查
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            user = request.user
            
            if not user.is_authenticated:
                raise PermissionDenied("用户未登录")
            
            # 创建模型实例进行权限检查
            if hasattr(model_class, 'has_field_permission'):
                instance = model_class()
                if not instance.has_field_permission(user, field_name, action):
                    raise PermissionDenied(f"用户没有字段权限: {field_name}")
            
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


class PermissionQuerySet(models.QuerySet):
    """
    权限查询集
    自动根据用户权限过滤查询结果
    """
    
    def for_user(self, user, action='view'):
        """根据用户权限过滤查询集"""
        if hasattr(self.model, 'filter_for_user'):
            return self.model.filter_for_user(self, user, action)
        return self


class PermissionManager(models.Manager):
    """
    权限管理器
    提供权限相关的查询方法
    """
    
    def get_queryset(self):
        return PermissionQuerySet(self.model, using=self._db)
    
    def for_user(self, user, action='view'):
        """获取用户有权限访问的对象"""
        return self.get_queryset().for_user(user, action)


class APIPermissionMixin:
    """
    API权限控制混入类
    为DRF视图添加细粒度权限控制
    """
    
    def check_object_permissions(self, request, obj):
        """检查对象权限"""
        super().check_object_permissions(request, obj)
        
        # 获取操作类型
        action_map = {
            'GET': 'view',
            'POST': 'add',
            'PUT': 'change',
            'PATCH': 'change',
            'DELETE': 'delete',
        }
        
        action = action_map.get(request.method, 'view')
        permission_codename = f"{action}_{obj._meta.model_name}"
        
        if not ObjectPermissionManager.has_object_permission(
            request.user, permission_codename, obj
        ):
            self.permission_denied(
                request,
                message=f"您没有权限执行此操作: {action}"
            )
    
    def filter_queryset_by_permissions(self, queryset):
        """根据权限过滤查询集"""
        if hasattr(queryset.model, 'filter_for_user'):
            return queryset.model.filter_for_user(
                queryset, 
                self.request.user, 
                'view'
            )
        return queryset
    
    def serialize_with_field_permissions(self, instance, serializer_class):
        """根据字段权限序列化对象"""
        if hasattr(instance, 'get_accessible_fields'):
            accessible_fields = instance.get_accessible_fields(
                self.request.user, 
                'view'
            )
            
            # 动态创建只包含可访问字段的序列化器
            class FilteredSerializer(serializer_class):
                class Meta(serializer_class.Meta):
                    fields = accessible_fields
            
            return FilteredSerializer(instance)
        
        return serializer_class(instance)
