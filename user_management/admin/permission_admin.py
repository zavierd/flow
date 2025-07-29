"""
权限管理 Admin 配置
实现权限分组和自定义权限的可视化管理
"""

from django.contrib import admin
from django.db.models import Count
from django.urls import reverse, path
from django.utils.html import format_html
from django.contrib import messages
from django.shortcuts import render
from django.http import JsonResponse

# 导入产品模块的基础Admin组件
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from products.admin.base import BaseModelAdmin
from products.admin.mixins import BulkActionMixin, DisplayMixin, PermissionMixin

from ..models import CustomPermission, PermissionGroup, ObjectPermission, FieldPermissionRule


@admin.register(CustomPermission)
class CustomPermissionAdmin(BaseModelAdmin, DisplayMixin):
    """自定义权限管理"""
    
    list_display = [
        'get_permission_name',
        'get_category_display',
        'get_level_display',
        'get_content_type_display',
        'is_sensitive',
        'requires_approval',
        'created_at'
    ]
    list_filter = ['category', 'level', 'is_sensitive', 'requires_approval', 'created_at']
    search_fields = ['permission__name', 'permission__codename', 'business_description']
    filter_horizontal = ['depends_on', 'conflicts_with']
    
    fieldsets = (
        ('关联权限', {
            'fields': ('permission',),
            'classes': ('wide',)
        }),
        ('权限分类', {
            'fields': ('category', 'level'),
            'classes': ('wide',)
        }),
        ('权限描述', {
            'fields': ('business_description', 'usage_notes'),
            'classes': ('wide',)
        }),
        ('权限约束', {
            'fields': ('requires_approval', 'is_sensitive'),
            'classes': ('wide',)
        }),
        ('权限关系', {
            'fields': ('depends_on', 'conflicts_with'),
            'classes': ('collapse',),
            'description': '设置权限的依赖关系和冲突关系'
        }),
        ('扩展信息', {
            'fields': ('metadata',),
            'classes': ('collapse',)
        }),
    )
    
    readonly_fields = ['created_at', 'updated_at']
    
    def get_queryset(self, request):
        """优化查询性能"""
        return super().get_queryset(request).select_related(
            'permission__content_type'
        ).prefetch_related(
            'depends_on', 'conflicts_with'
        )
    
    def get_permission_name(self, obj):
        """显示权限名称"""
        return obj.permission.name
    get_permission_name.short_description = '权限名称'
    get_permission_name.admin_order_field = 'permission__name'
    
    def get_category_display(self, obj):
        """显示权限分类"""
        category_icons = {
            'view': 'fas fa-eye',
            'add': 'fas fa-plus',
            'change': 'fas fa-edit',
            'delete': 'fas fa-trash',
            'export': 'fas fa-download',
            'import': 'fas fa-upload',
            'approve': 'fas fa-check',
            'manage': 'fas fa-cogs',
            'system': 'fas fa-shield-alt',
            'custom': 'fas fa-user-cog'
        }
        icon = category_icons.get(obj.category, 'fas fa-question')
        return format_html(
            '<i class="{}"></i> {}',
            icon, obj.get_category_display()
        )
    get_category_display.short_description = '分类'
    get_category_display.admin_order_field = 'category'
    
    def get_level_display(self, obj):
        """显示权限级别"""
        level_colors = {
            1: 'secondary', 2: 'info', 3: 'primary', 
            4: 'warning', 5: 'danger'
        }
        color = level_colors.get(obj.level, 'secondary')
        level_name = dict(obj.PERMISSION_LEVELS)[obj.level]
        return format_html(
            '<span class="badge badge-{}" title="{}">{}</span>',
            color, level_name, obj.level
        )
    get_level_display.short_description = '级别'
    get_level_display.admin_order_field = 'level'
    
    def get_content_type_display(self, obj):
        """显示内容类型"""
        ct = obj.permission.content_type
        return format_html(
            '<span class="text-muted">{}.{}</span>',
            ct.app_label, ct.model
        )
    get_content_type_display.short_description = '应用模型'


@admin.register(PermissionGroup)
class PermissionGroupAdmin(BaseModelAdmin, DisplayMixin):
    """权限分组管理"""
    
    list_display = [
        'get_name_with_icon',
        'code',
        'get_group_type_display',
        'get_permissions_count',
        'order',
        'is_active'
    ]
    list_filter = ['group_type', 'is_active']
    search_fields = ['name', 'code', 'description']
    list_editable = ['order', 'is_active']
    filter_horizontal = ['permissions']
    
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'code', 'description'),
            'classes': ('wide',)
        }),
        ('分组配置', {
            'fields': ('group_type', 'order'),
            'classes': ('wide',)
        }),
        ('显示设置', {
            'fields': ('icon', 'color'),
            'classes': ('wide',)
        }),
        ('权限列表', {
            'fields': ('permissions',),
            'classes': ('wide',),
            'description': '选择要包含在此分组中的权限'
        }),
    )
    
    def get_queryset(self, request):
        """优化查询性能"""
        return super().get_queryset(request).prefetch_related('permissions').annotate(
            permissions_count=Count('permissions')
        )
    
    def get_name_with_icon(self, obj):
        """显示带图标的名称"""
        return format_html(
            '<i class="{}" style="color: {};"></i> {}',
            obj.icon, self.get_color_code(obj.color), obj.name
        )
    get_name_with_icon.short_description = '分组名称'
    get_name_with_icon.admin_order_field = 'name'
    
    def get_color_code(self, color_name):
        """获取颜色代码"""
        color_map = {
            'primary': '#007bff',
            'secondary': '#6c757d',
            'success': '#28a745',
            'danger': '#dc3545',
            'warning': '#ffc107',
            'info': '#17a2b8',
        }
        return color_map.get(color_name, '#6c757d')
    
    def get_group_type_display(self, obj):
        """显示分组类型"""
        type_colors = {
            'module': 'primary',
            'function': 'success',
            'data': 'info',
            'system': 'warning'
        }
        color = type_colors.get(obj.group_type, 'secondary')
        return format_html(
            '<span class="badge badge-{}">{}</span>',
            color, obj.get_group_type_display()
        )
    get_group_type_display.short_description = '分组类型'
    get_group_type_display.admin_order_field = 'group_type'
    
    def get_permissions_count(self, obj):
        """获取权限数量"""
        count = getattr(obj, 'permissions_count', 0)
        return format_html(
            '<span class="badge badge-info">{} 个权限</span>',
            count
        )
    get_permissions_count.short_description = '权限数量'
    get_permissions_count.admin_order_field = 'permissions_count'


@admin.register(ObjectPermission)
class ObjectPermissionAdmin(BaseModelAdmin, DisplayMixin):
    """对象权限管理"""
    
    list_display = [
        'get_user_display',
        'get_permission_display',
        'get_object_display',
        'get_granted_by_display',
        'granted_at',
        'get_expires_display',
        'is_active'
    ]
    list_filter = ['permission__content_type', 'is_active', 'granted_at', 'expires_at']
    search_fields = ['user__username', 'permission__name', 'object_id']
    list_editable = ['is_active']
    
    fieldsets = (
        ('权限分配', {
            'fields': ('user', 'permission', 'content_type', 'object_id'),
            'classes': ('wide',)
        }),
        ('权限约束', {
            'fields': ('granted_by', 'expires_at', 'is_active'),
            'classes': ('wide',)
        }),
        ('扩展信息', {
            'fields': ('metadata',),
            'classes': ('collapse',)
        }),
    )
    
    readonly_fields = ['granted_at', 'created_at', 'updated_at']
    
    def get_queryset(self, request):
        """优化查询性能"""
        return super().get_queryset(request).select_related(
            'user', 'permission__content_type', 'granted_by'
        )
    
    def get_user_display(self, obj):
        """显示用户"""
        url = reverse('admin:auth_user_change', args=[obj.user.pk])
        return format_html(
            '<a href="{}">{}</a>',
            url, obj.user.username
        )
    get_user_display.short_description = '用户'
    get_user_display.admin_order_field = 'user__username'
    
    def get_permission_display(self, obj):
        """显示权限"""
        return format_html(
            '<span title="{}">{}</span>',
            obj.permission.name, obj.permission.codename
        )
    get_permission_display.short_description = '权限'
    get_permission_display.admin_order_field = 'permission__name'
    
    def get_object_display(self, obj):
        """显示对象"""
        target_obj = obj.get_object()
        if target_obj:
            return format_html(
                '<span title="{}">{} #{}</span>',
                str(target_obj), obj.content_type.model, obj.object_id
            )
        return format_html(
            '<span class="text-muted">{} #{}</span>',
            obj.content_type.model, obj.object_id
        )
    get_object_display.short_description = '目标对象'
    
    def get_granted_by_display(self, obj):
        """显示授权者"""
        if obj.granted_by:
            return obj.granted_by.username
        return '系统'
    get_granted_by_display.short_description = '授权者'
    get_granted_by_display.admin_order_field = 'granted_by__username'
    
    def get_expires_display(self, obj):
        """显示过期时间"""
        if obj.expires_at:
            if obj.is_expired():
                return format_html(
                    '<span class="text-danger" title="已过期">{}</span>',
                    obj.expires_at.strftime('%Y-%m-%d %H:%M')
                )
            else:
                return format_html(
                    '<span title="有效期至">{}</span>',
                    obj.expires_at.strftime('%Y-%m-%d %H:%M')
                )
        return format_html('<span class="text-muted">永不过期</span>')
    get_expires_display.short_description = '过期时间'
    get_expires_display.admin_order_field = 'expires_at'


@admin.register(FieldPermissionRule)
class FieldPermissionRuleAdmin(BaseModelAdmin, DisplayMixin):
    """字段权限规则管理"""
    
    list_display = [
        'get_model_field_display',
        'get_permission_type_display',
        'get_required_permissions_display',
        'get_required_roles_display',
        'priority',
        'is_active'
    ]
    list_filter = ['content_type', 'permission_type', 'priority', 'is_active']
    search_fields = ['field_name', 'content_type__model']
    list_editable = ['priority', 'is_active']
    filter_horizontal = ['required_permissions', 'required_roles']
    
    fieldsets = (
        ('规则目标', {
            'fields': ('content_type', 'field_name', 'permission_type'),
            'classes': ('wide',)
        }),
        ('权限要求', {
            'fields': ('required_permissions', 'required_roles'),
            'classes': ('wide',),
            'description': '用户必须满足以下权限或角色要求之一'
        }),
        ('规则配置', {
            'fields': ('priority', 'rule_config'),
            'classes': ('wide',)
        }),
    )
    
    def get_queryset(self, request):
        """优化查询性能"""
        return super().get_queryset(request).select_related('content_type').prefetch_related(
            'required_permissions', 'required_roles'
        )
    
    def get_model_field_display(self, obj):
        """显示模型字段"""
        return format_html(
            '<code>{}.{}</code>',
            obj.content_type.model, obj.field_name
        )
    get_model_field_display.short_description = '模型字段'
    get_model_field_display.admin_order_field = 'content_type__model'
    
    def get_permission_type_display(self, obj):
        """显示权限类型"""
        type_colors = {
            'view': 'info',
            'edit': 'warning',
            'create': 'success'
        }
        color = type_colors.get(obj.permission_type, 'secondary')
        return format_html(
            '<span class="badge badge-{}">{}</span>',
            color, obj.get_permission_type_display()
        )
    get_permission_type_display.short_description = '权限类型'
    get_permission_type_display.admin_order_field = 'permission_type'
    
    def get_required_permissions_display(self, obj):
        """显示所需权限"""
        perms = obj.required_permissions.all()
        if perms:
            perm_list = [f'<span class="badge badge-light">{p.codename}</span>' for p in perms[:3]]
            if perms.count() > 3:
                perm_list.append(f'<span class="text-muted">+{perms.count() - 3} 更多</span>')
            return format_html(' '.join(perm_list))
        return format_html('<span class="text-muted">无</span>')
    get_required_permissions_display.short_description = '所需权限'
    
    def get_required_roles_display(self, obj):
        """显示所需角色"""
        roles = obj.required_roles.all()
        if roles:
            role_list = [f'<span class="badge badge-primary">{r.group.name}</span>' for r in roles[:2]]
            if roles.count() > 2:
                role_list.append(f'<span class="text-muted">+{roles.count() - 2} 更多</span>')
            return format_html(' '.join(role_list))
        return format_html('<span class="text-muted">无</span>')
    get_required_roles_display.short_description = '所需角色'
