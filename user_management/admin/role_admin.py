"""
角色管理 Admin 配置
实现角色继承的可视化管理界面
"""

from django.contrib import admin
from django.db.models import Count
from django.urls import reverse, path
from django.utils.html import format_html
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib.auth.models import User

# 导入产品模块的基础Admin组件
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from products.admin.base import BaseModelAdmin
from products.admin.mixins import BulkActionMixin, DisplayMixin, PermissionMixin

from ..models import Role, UserProfile, RolePermissionTemplate, AuditLog
from .views import (
    role_permission_matrix, bulk_assign_permissions, 
    permission_inheritance_tree, user_role_assignment
)


@admin.register(Role)
class RoleAdmin(BaseModelAdmin, BulkActionMixin, DisplayMixin, PermissionMixin):
    """角色管理 - 支持角色继承和权限可视化"""
    
    # 列表显示配置
    list_display = [
        'get_role_name',
        'code',
        'get_level_display',
        'get_parent_display',
        'get_role_type_display',
        'get_permissions_count',
        'get_users_count',
        'is_active',
        'get_actions'
    ]
    list_display_links = ('get_role_name',)
    list_filter = ['role_type', 'level', 'is_active', 'is_system_role']
    search_fields = ['group__name', 'code', 'description']
    list_editable = ['is_active']
    actions = [
        'bulk_activate', 
        'bulk_deactivate', 
        'sync_permissions',
        'export_role_structure'
    ]
    
    # 性能优化
    list_per_page = 50
    show_full_result_count = False
    
    # 表单配置
    fieldsets = (
        ('基本信息', {
            'fields': ('group', 'code', 'description'),
            'classes': ('wide',)
        }),
        ('角色层级', {
            'fields': ('parent', 'level', 'inherit_permissions'),
            'classes': ('wide',),
            'description': '设置角色的继承关系和级别'
        }),
        ('角色配置', {
            'fields': ('role_type', 'is_system_role'),
            'classes': ('collapse',)
        }),
        ('扩展信息', {
            'fields': ('metadata',),
            'classes': ('collapse',),
            'description': '角色的扩展配置信息'
        }),
    )
    
    # 只读字段
    readonly_fields = ['created_at', 'updated_at']
    
    # 静态文件
    class Media:
        css = {
            'all': ('admin/css/role_admin.css',)
        }
        js = ('admin/js/role_admin.js',)
    
    def get_urls(self):
        """添加自定义URL"""
        urls = super().get_urls()
        custom_urls = [
            path('permission-matrix/', self.admin_site.admin_view(role_permission_matrix), 
                 name='user_management_role_permission_matrix'),
            path('bulk-assign/', self.admin_site.admin_view(bulk_assign_permissions), 
                 name='user_management_role_bulk_assign'),
            path('inheritance-tree/', self.admin_site.admin_view(permission_inheritance_tree), 
                 name='user_management_role_inheritance_tree'),
            path('user-assignment/', self.admin_site.admin_view(user_role_assignment), 
                 name='user_management_role_user_assignment'),
        ]
        return custom_urls + urls
    
    def get_queryset(self, request):
        """优化查询性能"""
        return super().get_queryset(request).select_related(
            'group', 'parent__group'
        ).prefetch_related(
            'group__permissions',
            'group__user_set',
            'children'
        ).annotate(
            permissions_count=Count('group__permissions'),
            users_count=Count('group__user_set')
        )
    
    def get_role_name(self, obj):
        """显示角色名称"""
        return obj.group.name
    get_role_name.short_description = '角色名称'
    get_role_name.admin_order_field = 'group__name'
    
    def get_level_display(self, obj):
        """显示角色级别"""
        level_colors = {
            1: 'secondary', 2: 'info', 3: 'primary', 
            4: 'warning', 5: 'success', 10: 'danger'
        }
        color = level_colors.get(obj.level, 'secondary')
        return format_html(
            '<span class="badge badge-{}">{}</span>',
            color, obj.level
        )
    get_level_display.short_description = '级别'
    get_level_display.admin_order_field = 'level'
    
    def get_parent_display(self, obj):
        """显示父角色"""
        if obj.parent:
            url = reverse('admin:user_management_role_change', args=[obj.parent.pk])
            return format_html(
                '<a href="{}" title="查看父角色">{}</a>',
                url, obj.parent.group.name
            )
        return format_html('<span class="text-muted">无</span>')
    get_parent_display.short_description = '父角色'
    
    def get_role_type_display(self, obj):
        """显示角色类型"""
        type_icons = {
            'business': 'fas fa-briefcase',
            'system': 'fas fa-cogs',
            'custom': 'fas fa-user-cog'
        }
        icon = type_icons.get(obj.role_type, 'fas fa-question')
        return format_html(
            '<i class="{}"></i> {}',
            icon, obj.get_role_type_display()
        )
    get_role_type_display.short_description = '类型'
    get_role_type_display.admin_order_field = 'role_type'
    
    def get_permissions_count(self, obj):
        """获取权限数量"""
        direct_count = getattr(obj, 'permissions_count', 0)
        total_count = len(obj.get_all_permissions())
        inherited_count = total_count - direct_count
        
        if inherited_count > 0:
            return format_html(
                '<span title="直接权限: {}, 继承权限: {}">{} <small>(+{})</small></span>',
                direct_count, inherited_count, direct_count, inherited_count
            )
        return str(direct_count)
    get_permissions_count.short_description = '权限数量'
    get_permissions_count.admin_order_field = 'permissions_count'
    
    def get_users_count(self, obj):
        """获取用户数量"""
        count = getattr(obj, 'users_count', 0)
        if count > 0:
            url = reverse('admin:auth_user_changelist') + f'?groups__id__exact={obj.group.id}'
            return format_html(
                '<a href="{}" title="查看用户">{} 个用户</a>',
                url, count
            )
        return '0 个用户'
    get_users_count.short_description = '用户数量'
    get_users_count.admin_order_field = 'users_count'
    
    def get_actions(self, obj):
        """获取操作按钮"""
        actions = []
        
        # 权限管理
        perm_url = reverse('admin:user_management_role_permission_matrix') + f'?role_id={obj.id}'
        actions.append(f'<a href="{perm_url}" class="btn btn-sm btn-primary" title="权限管理">'
                      '<i class="fas fa-shield-alt"></i></a>')
        
        # 用户分配
        user_url = reverse('admin:user_management_role_user_assignment') + f'?role_id={obj.id}'
        actions.append(f'<a href="{user_url}" class="btn btn-sm btn-success" title="用户分配">'
                      '<i class="fas fa-users"></i></a>')
        
        # 继承树
        tree_url = reverse('admin:user_management_role_inheritance_tree') + f'?role_id={obj.id}'
        actions.append(f'<a href="{tree_url}" class="btn btn-sm btn-info" title="继承树">'
                      '<i class="fas fa-sitemap"></i></a>')
        
        return format_html(' '.join(actions))
    get_actions.short_description = '操作'
    
    def save_model(self, request, obj, form, change):
        """保存模型时的额外处理"""
        try:
            super().save_model(request, obj, form, change)
            
            # 记录审计日志
            AuditLog.log_action(
                action_type='update_role' if change else 'create_role',
                operator=request.user,
                description=f'{"更新" if change else "创建"}角色: {obj.group.name}',
                target_role=obj,
                ip_address=request.META.get('REMOTE_ADDR'),
                user_agent=request.META.get('HTTP_USER_AGENT', '')
            )
            
            if change:
                messages.success(request, f'角色 "{obj.group.name}" 更新成功')
            else:
                messages.success(request, f'角色 "{obj.group.name}" 创建成功')
        except ValidationError as e:
            messages.error(request, f'保存失败: {e}')
            raise
    
    def delete_model(self, request, obj):
        """删除模型时的额外处理"""
        can_delete, reason = obj.can_delete()
        if not can_delete:
            messages.error(request, f'删除失败: {reason}')
            return
        
        role_name = obj.group.name
        
        # 记录审计日志
        AuditLog.log_action(
            action_type='delete_role',
            operator=request.user,
            description=f'删除角色: {role_name}',
            target_role=obj,
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT', '')
        )
        
        super().delete_model(request, obj)
        messages.success(request, f'角色 "{role_name}" 删除成功')
    
    # 自定义操作
    def sync_permissions(self, request, queryset):
        """同步权限继承"""
        updated_count = 0
        for role in queryset:
            if role.inherit_permissions:
                role.update_inherited_permissions()
                updated_count += 1
        
        messages.success(request, f'已同步 {updated_count} 个角色的权限继承')
    sync_permissions.short_description = '同步权限继承'
    
    def export_role_structure(self, request, queryset):
        """导出角色结构"""
        # 这里可以实现角色结构的导出功能
        messages.info(request, '角色结构导出功能开发中...')
    export_role_structure.short_description = '导出角色结构'


@admin.register(UserProfile)
class UserProfileAdmin(BaseModelAdmin, DisplayMixin):
    """用户扩展信息管理"""
    
    list_display = [
        'get_username',
        'employee_id',
        'department',
        'position',
        'get_roles_display',
        'get_status_display',
        'last_login_ip',
        'created_at'
    ]
    list_filter = ['status', 'department', 'position', 'created_at']
    search_fields = ['user__username', 'user__email', 'employee_id', 'department']
    list_editable = []  # 移除status，因为它不在list_display中
    
    fieldsets = (
        ('关联用户', {
            'fields': ('user',),
            'classes': ('wide',)
        }),
        ('基本信息', {
            'fields': ('employee_id', 'department', 'position'),
            'classes': ('wide',)
        }),
        ('联系信息', {
            'fields': ('phone',),
            'classes': ('wide',)
        }),
        ('状态信息', {
            'fields': ('status', 'last_login_ip', 'password_changed_at'),
            'classes': ('collapse',)
        }),
        ('扩展信息', {
            'fields': ('preferences',),
            'classes': ('collapse',)
        }),
    )
    
    readonly_fields = ['last_login_ip', 'password_changed_at', 'created_at', 'updated_at']
    
    def get_queryset(self, request):
        """优化查询性能"""
        return super().get_queryset(request).select_related('user').prefetch_related(
            'user__groups__role'
        )
    
    def get_username(self, obj):
        """显示用户名"""
        url = reverse('admin:auth_user_change', args=[obj.user.pk])
        return format_html(
            '<a href="{}">{}</a>',
            url, obj.user.username
        )
    get_username.short_description = '用户名'
    get_username.admin_order_field = 'user__username'
    
    def get_roles_display(self, obj):
        """显示用户角色"""
        roles = obj.get_roles()
        if roles:
            role_badges = []
            for role in roles:
                role_badges.append(f'<span class="badge badge-primary">{role.group.name}</span>')
            return format_html(' '.join(role_badges))
        return format_html('<span class="text-muted">无角色</span>')
    get_roles_display.short_description = '角色'
    
    def get_status_display(self, obj):
        """显示用户状态"""
        status_colors = {
            'active': 'success',
            'inactive': 'secondary',
            'locked': 'danger',
            'pending': 'warning'
        }
        color = status_colors.get(obj.status, 'secondary')
        return format_html(
            '<span class="badge badge-{}">{}</span>',
            color, obj.get_status_display()
        )
    get_status_display.short_description = '状态'
    get_status_display.admin_order_field = 'status'


@admin.register(RolePermissionTemplate)
class RolePermissionTemplateAdmin(BaseModelAdmin, DisplayMixin):
    """权限模板管理"""
    
    list_display = [
        'name',
        'code',
        'get_template_type_display',
        'get_permissions_count',
        'is_system_template',
        'created_at'
    ]
    list_filter = ['template_type', 'is_system_template', 'created_at']
    search_fields = ['name', 'code', 'description']
    filter_horizontal = ['permissions']
    
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'code', 'description'),
            'classes': ('wide',)
        }),
        ('模板配置', {
            'fields': ('template_type', 'is_system_template'),
            'classes': ('wide',)
        }),
        ('权限列表', {
            'fields': ('permissions',),
            'classes': ('wide',),
            'description': '选择要包含在此模板中的权限'
        }),
    )
    
    def get_template_type_display(self, obj):
        """显示模板类型"""
        type_icons = {
            'basic': 'fas fa-layer-group',
            'business': 'fas fa-briefcase',
            'system': 'fas fa-cogs'
        }
        icon = type_icons.get(obj.template_type, 'fas fa-question')
        return format_html(
            '<i class="{}"></i> {}',
            icon, obj.get_template_type_display()
        )
    get_template_type_display.short_description = '模板类型'
    get_template_type_display.admin_order_field = 'template_type'
    
    def get_permissions_count(self, obj):
        """获取权限数量"""
        count = obj.get_permission_count()
        return format_html(
            '<span class="badge badge-info">{} 个权限</span>',
            count
        )
    get_permissions_count.short_description = '权限数量'


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """审计日志管理"""
    
    list_display = [
        'timestamp',
        'get_operator_display',
        'get_action_type_display',
        'get_target_display',
        'ip_address',
        'get_description_short'
    ]
    list_filter = ['action_type', 'timestamp']
    search_fields = ['operator__username', 'description', 'ip_address']
    readonly_fields = ['timestamp', 'operator', 'action_type', 'target_user', 'target_role', 
                      'description', 'details', 'ip_address', 'user_agent']
    
    # 性能优化
    list_per_page = 100
    show_full_result_count = False
    
    def has_add_permission(self, request):
        """禁止添加审计日志"""
        return False
    
    def has_change_permission(self, request, obj=None):
        """禁止修改审计日志"""
        return False
    
    def has_delete_permission(self, request, obj=None):
        """禁止删除审计日志"""
        return False
    
    def get_queryset(self, request):
        """优化查询性能"""
        return super().get_queryset(request).select_related(
            'operator', 'target_user', 'target_role__group'
        )
    
    def get_operator_display(self, obj):
        """显示操作者"""
        if obj.operator:
            return obj.operator.username
        return '系统'
    get_operator_display.short_description = '操作者'
    get_operator_display.admin_order_field = 'operator__username'
    
    def get_action_type_display(self, obj):
        """显示操作类型"""
        action_colors = {
            'create': 'success',
            'update': 'primary',
            'delete': 'danger',
            'login': 'info',
            'logout': 'secondary'
        }
        
        action_base = obj.action_type.split('_')[0]
        color = action_colors.get(action_base, 'secondary')
        
        return format_html(
            '<span class="badge badge-{}">{}</span>',
            color, obj.get_action_type_display()
        )
    get_action_type_display.short_description = '操作类型'
    get_action_type_display.admin_order_field = 'action_type'
    
    def get_target_display(self, obj):
        """显示操作目标"""
        if obj.target_user:
            return f'用户: {obj.target_user.username}'
        elif obj.target_role:
            return f'角色: {obj.target_role.group.name}'
        return '-'
    get_target_display.short_description = '操作目标'
    
    def get_description_short(self, obj):
        """显示简短描述"""
        if len(obj.description) > 50:
            return obj.description[:50] + '...'
        return obj.description
    get_description_short.short_description = '操作描述'
