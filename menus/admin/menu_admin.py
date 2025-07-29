"""
菜单管理 Admin 配置
基于项目现有的Admin设计模式，实现菜单的树形管理界面
"""

from django.contrib import admin
from django.db.models import Count
from django.urls import reverse, path
from django.utils.html import format_html
from django.contrib import messages
from django.core.exceptions import ValidationError
from mptt.admin import DraggableMPTTAdmin

# 导入产品模块的基础Admin组件
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from products.admin.base import BaseModelAdmin
from products.admin.mixins import BulkActionMixin, DisplayMixin, PermissionMixin

from ..models import Menu, MenuPermission
from .views import menu_preview, check_permissions, export_menu_structure, bulk_update_order, clear_cache, menu_demo


@admin.register(Menu)
class MenuAdmin(DraggableMPTTAdmin, BaseModelAdmin, BulkActionMixin, DisplayMixin, PermissionMixin):
    """菜单管理 - 支持树状结构和拖拽排序"""
    
    # 列表显示配置
    list_display = [
        'tree_actions',
        'indented_title',  # 层级显示的菜单名称
        'code',
        'get_url_display',
        'get_icon_display',
        'order',
        'is_active',
        'get_children_count',
        'get_permissions_count',
        'created_at'
    ]
    list_display_links = ('indented_title',)
    list_filter = ['is_active', 'is_external', 'target', 'created_at']
    search_fields = ['name', 'code', 'url']
    list_editable = ['order', 'is_active']
    actions = [
        'bulk_activate', 
        'bulk_deactivate', 
        'reset_order', 
        'check_permissions',
        'export_menu_structure'
    ]
    
    # MPTT 相关设置
    mptt_level_indent = 20
    mptt_indent_field = 'name'
    expand_tree_by_default = True
    
    # 性能优化
    list_per_page = 50
    show_full_result_count = False
    
    # 表单配置
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'code', 'parent'),
            'classes': ('wide',)
        }),
        ('链接配置', {
            'fields': ('url', 'is_external', 'target'),
            'classes': ('collapse',)
        }),
        ('显示配置', {
            'fields': ('icon', 'order', 'is_active'),
            'classes': ('wide',)
        }),
        ('权限配置', {
            'fields': ('permissions', 'groups'),
            'classes': ('collapse',),
            'description': '选择访问该菜单所需的权限和用户组'
        }),
    )
    
    # 多对多字段配置
    filter_horizontal = ['permissions', 'groups']
    
    # 只读字段
    readonly_fields = ['created_at', 'updated_at']

    # 静态文件
    class Media:
        css = {
            'all': ('admin/css/menu_admin.css',)
        }
        js = ('admin/js/menu_admin.js',)

    def get_urls(self):
        """添加自定义URL"""
        urls = super().get_urls()
        custom_urls = [
            path('preview/', self.admin_site.admin_view(menu_preview), name='menus_menu_preview'),
            path('check-permissions/', self.admin_site.admin_view(check_permissions), name='menus_menu_check_permissions'),
            path('export/', self.admin_site.admin_view(export_menu_structure), name='menus_menu_export'),
            path('bulk-update-order/', self.admin_site.admin_view(bulk_update_order), name='menus_menu_bulk_update_order'),
            path('clear-cache/', self.admin_site.admin_view(clear_cache), name='menus_menu_clear_cache'),
            path('demo/', self.admin_site.admin_view(menu_demo), name='menus_menu_demo'),
        ]
        return custom_urls + urls
    
    def get_queryset(self, request):
        """优化查询性能"""
        return super().get_queryset(request).select_related(
            'parent'
        ).prefetch_related(
            'permissions',
            'groups',
            'children'
        ).annotate(
            children_count=Count('children'),
            permissions_count=Count('permissions')
        )
    
    def indented_title(self, obj):
        """显示带层级缩进的菜单名称"""
        return obj.name
    indented_title.short_description = '菜单名称'
    
    def get_url_display(self, obj):
        """显示URL链接"""
        if not obj.url:
            return '-'
        
        if obj.is_external:
            return format_html(
                '<a href="{}" target="_blank" title="外部链接">'
                '<i class="fas fa-external-link-alt"></i> {}</a>',
                obj.url,
                obj.url[:30] + '...' if len(obj.url) > 30 else obj.url
            )
        else:
            return format_html(
                '<a href="{}" title="内部链接">'
                '<i class="fas fa-link"></i> {}</a>',
                obj.url,
                obj.url[:30] + '...' if len(obj.url) > 30 else obj.url
            )
    get_url_display.short_description = '链接地址'
    get_url_display.admin_order_field = 'url'
    
    def get_icon_display(self, obj):
        """显示图标"""
        if obj.icon:
            return format_html(
                '<i class="{}" title="{}"></i> {}',
                obj.icon,
                obj.icon,
                obj.icon
            )
        return '-'
    get_icon_display.short_description = '图标'
    get_icon_display.admin_order_field = 'icon'
    
    def get_children_count(self, obj):
        """获取子菜单数量"""
        count = getattr(obj, 'children_count', 0)
        if count > 0:
            url = reverse('admin:menus_menu_changelist') + f'?parent__id__exact={obj.id}'
            return format_html(
                '<a href="{}">{} 个子菜单</a>',
                url,
                count
            )
        return '0 个子菜单'
    get_children_count.short_description = '子菜单'
    get_children_count.admin_order_field = 'children_count'
    
    def get_permissions_count(self, obj):
        """获取权限数量"""
        count = getattr(obj, 'permissions_count', 0)
        if count > 0:
            return format_html(
                '<span class="text-success">{} 个权限</span>',
                count
            )
        return format_html('<span class="text-muted">无权限要求</span>')
    get_permissions_count.short_description = '权限要求'
    get_permissions_count.admin_order_field = 'permissions_count'
    
    def save_model(self, request, obj, form, change):
        """保存模型时的额外处理"""
        try:
            super().save_model(request, obj, form, change)
            if change:
                messages.success(request, f'菜单 "{obj.name}" 更新成功')
            else:
                messages.success(request, f'菜单 "{obj.name}" 创建成功')
        except ValidationError as e:
            messages.error(request, f'保存失败: {e}')
            raise
    
    def delete_model(self, request, obj):
        """删除模型时的额外处理"""
        can_delete, reason = obj.can_delete()
        if not can_delete:
            messages.error(request, f'删除失败: {reason}')
            return
        
        menu_name = obj.name
        super().delete_model(request, obj)
        messages.success(request, f'菜单 "{menu_name}" 删除成功')
    
    # 自定义操作
    def check_permissions(self, request, queryset):
        """检查菜单权限配置"""
        issues = []
        for menu in queryset:
            if not menu.permissions.exists() and not menu.groups.exists():
                issues.append(f'菜单 "{menu.name}" 未配置任何权限要求')
        
        if issues:
            messages.warning(request, '发现权限配置问题:\n' + '\n'.join(issues))
        else:
            messages.success(request, f'检查完成，{queryset.count()} 个菜单权限配置正常')
    check_permissions.short_description = '检查权限配置'
    
    def export_menu_structure(self, request, queryset):
        """导出菜单结构"""
        # 这里可以实现菜单结构的导出功能
        messages.info(request, '菜单结构导出功能开发中...')
    export_menu_structure.short_description = '导出菜单结构'
    
    def reset_order(self, request, queryset):
        """重置排序"""
        for i, menu in enumerate(queryset.order_by('name'), 1):
            menu.order = i * 10
            menu.save(update_fields=['order'])
        
        messages.success(request, f'已重置 {queryset.count()} 个菜单的排序')
    reset_order.short_description = '重置排序'


@admin.register(MenuPermission)
class MenuPermissionAdmin(BaseModelAdmin, DisplayMixin):
    """菜单权限管理"""
    
    list_display = [
        'menu',
        'get_target_display',
        'permission_type',
        'is_denied',
        'get_status_display',
        'created_at'
    ]
    list_filter = ['permission_type', 'is_denied', 'created_at']
    search_fields = ['menu__name', 'user__username', 'group__name']
    list_editable = ['permission_type', 'is_denied']
    
    fieldsets = (
        ('基本信息', {
            'fields': ('menu', 'permission_type'),
            'classes': ('wide',)
        }),
        ('权限对象', {
            'fields': ('user', 'group'),
            'classes': ('wide',),
            'description': '选择用户或用户组，不能同时选择'
        }),
        ('权限设置', {
            'fields': ('is_denied',),
            'classes': ('wide',),
            'description': '勾选表示拒绝访问，优先级高于允许权限'
        }),
    )
    
    def get_queryset(self, request):
        """优化查询性能"""
        return super().get_queryset(request).select_related(
            'menu',
            'user',
            'group'
        )
    
    def get_target_display(self, obj):
        """显示权限对象"""
        if obj.user:
            return format_html(
                '<i class="fas fa-user"></i> {}',
                obj.user.username
            )
        elif obj.group:
            return format_html(
                '<i class="fas fa-users"></i> {}',
                obj.group.name
            )
        return '-'
    get_target_display.short_description = '权限对象'
    
    def get_status_display(self, obj):
        """显示权限状态"""
        if obj.is_denied:
            return format_html(
                '<span class="text-danger"><i class="fas fa-ban"></i> 拒绝</span>'
            )
        else:
            return format_html(
                '<span class="text-success"><i class="fas fa-check"></i> 允许</span>'
            )
    get_status_display.short_description = '权限状态'
    get_status_display.admin_order_field = 'is_denied'
