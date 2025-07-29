# Django Jazzmin 集成开发指南

## **集成原则**
- **渐进式集成**：逐步替换默认Admin功能
- **向后兼容**：确保现有功能不受影响
- **配置驱动**：通过配置文件控制功能开关
- **测试覆盖**：每个集成点都要有对应测试

## **基础集成配置**

### **安装和基础设置**
```python
# requirements.txt
django-jazzmin>=2.6.0

# settings.py
INSTALLED_APPS = [
    'jazzmin',  # 必须放在django.contrib.admin之前
    'django.contrib.admin',
    # ... 其他应用
]

# 基础Jazzmin配置
JAZZMIN_SETTINGS = {
    # 站点信息
    "site_title": "Flow 整木定制产品库",
    "site_header": "Flow Admin",
    "site_brand": "Flow",
    "welcome_sign": "欢迎使用Flow整木定制产品库管理系统",
    "copyright": "Flow Project © 2024",
    
    # 基础UI配置
    "show_sidebar": True,
    "navigation_expanded": True,
    "show_ui_builder": False,  # 生产环境关闭
    "related_modal_active": False,
    
    # 搜索配置
    "search_model": ["products.spu", "products.sku"],
}
```

### **主题集成**
```python
# settings.py
JAZZMIN_UI_TWEAKS = {
    # 主题配置
    "theme": "flatly",
    "dark_mode_theme": "darkly",
    
    # 布局配置
    "navbar_small_text": False,
    "footer_small_text": False,
    "body_small_text": False,
    "brand_small_text": False,
    "brand_colour": False,
    "accent": "accent-primary",
    "navbar": "navbar-white navbar-light",
    "no_navbar_border": False,
    "navbar_fixed": False,
    "layout_boxed": False,
    "footer_fixed": False,
    "sidebar_fixed": False,
    "sidebar": "sidebar-dark-primary",
    "sidebar_nav_small_text": False,
    "sidebar_disable_expand": False,
    "sidebar_nav_child_indent": False,
    "sidebar_nav_compact_style": False,
    "sidebar_nav_legacy_style": False,
    "sidebar_nav_flat_style": False,
    "sidebar_search": False,
}
```

## **Admin类集成规范**

### **基础Admin集成**
```python
# admin/base.py
from django.contrib import admin
from django.db.models import Count, Avg
from django.utils.html import format_html

class JazzminBaseAdmin(admin.ModelAdmin):
    """Jazzmin优化的基础Admin类"""
    
    # Jazzmin特定配置
    jazzmin_section_order = ()  # 子类中定义
    
    # 通用配置
    list_per_page = 25
    list_max_show_all = 100
    show_full_result_count = False  # 大数据集优化
    
    # 通用字段
    readonly_fields = ['created_at', 'updated_at']
    
    def get_queryset(self, request):
        """基础查询优化"""
        return super().get_queryset(request).select_related()
    
    def get_list_display(self, request):
        """动态调整显示字段"""
        list_display = list(self.list_display)
        
        # 根据权限调整显示字段
        if not request.user.has_perm(f'{self.model._meta.app_label}.change_{self.model._meta.model_name}'):
            # 移除操作相关字段
            list_display = [f for f in list_display if not f.startswith('action_')]
        
        return list_display
    
    def colored_status(self, obj):
        """彩色状态显示"""
        if obj.is_active:
            return format_html(
                '<span style="color: #28a745; font-weight: bold;">●</span> 激活'
            )
        else:
            return format_html(
                '<span style="color: #dc3545; font-weight: bold;">●</span> 未激活'
            )
    colored_status.short_description = '状态'
```

### **SPU Admin集成示例**
```python
# admin/spu_admin.py
from .base import JazzminBaseAdmin
from .mixins import BulkActionMixin, ExportMixin

@admin.register(SPU)
class SPUAdmin(JazzminBaseAdmin, BulkActionMixin, ExportMixin):
    """SPU管理 - Jazzmin集成版"""
    
    # 基础配置
    list_display = [
        'name', 'category', 'brand', 'get_sku_count', 
        'colored_status', 'created_at'
    ]
    list_filter = ['category', 'brand', 'is_active', 'created_at']
    search_fields = ['name', 'code', 'description']
    list_editable = ['is_active']
    
    # 表单配置
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'code', 'category', 'brand'),
            'classes': ('wide',)
        }),
        ('详细信息', {
            'fields': ('description', 'specifications'),
            'classes': ('collapse',)
        }),
        ('状态信息', {
            'fields': ('is_active', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    # Jazzmin特定配置
    jazzmin_section_order = ('基本信息', '详细信息', 'SKU列表', '状态信息')
    
    # 内联配置
    inlines = [SKUInline]
    
    def get_queryset(self, request):
        """优化查询"""
        return super().get_queryset(request).select_related(
            'category', 'brand'
        ).prefetch_related(
            'sku_set'
        ).annotate(
            sku_count=Count('sku_set'),
            avg_price=Avg('sku_set__base_price')
        )
    
    def get_sku_count(self, obj):
        """SKU数量显示"""
        count = getattr(obj, 'sku_count', 0)
        if count > 0:
            return format_html(
                '<a href="/admin/products/sku/?spu__id__exact={}">{} 个SKU</a>',
                obj.id, count
            )
        return '0 个SKU'
    get_sku_count.short_description = 'SKU数量'
    get_sku_count.admin_order_field = 'sku_count'
```

## **自定义视图集成**

### **自定义Admin视图**
```python
# admin/custom_views.py
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.urls import path
from django.http import JsonResponse

class CustomAdminViewMixin:
    """自定义Admin视图混入"""
    
    def get_urls(self):
        """添加自定义URL"""
        urls = super().get_urls()
        custom_urls = [
            path('tools/', self.admin_site.admin_view(self.tools_view), name='tools'),
            path('stats/', self.admin_site.admin_view(self.stats_view), name='stats'),
            path('export/', self.admin_site.admin_view(self.export_view), name='export'),
        ]
        return custom_urls + urls
    
    def tools_view(self, request):
        """工具页面"""
        context = {
            'title': '管理工具',
            'opts': self.model._meta,
            'has_change_permission': self.has_change_permission(request),
        }
        return render(request, 'admin/tools/tools.html', context)
    
    def stats_view(self, request):
        """统计页面"""
        stats = {
            'total_count': self.model.objects.count(),
            'active_count': self.model.objects.filter(is_active=True).count(),
            'recent_count': self.model.objects.filter(
                created_at__gte=timezone.now() - timedelta(days=7)
            ).count(),
        }
        
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse(stats)
        
        context = {
            'title': '统计信息',
            'stats': stats,
            'opts': self.model._meta,
        }
        return render(request, 'admin/stats/stats.html', context)
```

### **自定义模板集成**
```html
<!-- templates/admin/tools/tools.html -->
{% extends "admin/base_site.html" %}
{% load i18n admin_urls static admin_list %}

{% block title %}管理工具 - {{ site_title|default:_('Django site admin') }}{% endblock %}

{% block breadcrumbs %}
<div class="breadcrumb">
    <a href="{% url 'admin:index' %}">{% trans 'Home' %}</a>
    &rsaquo; <a href="{% url 'admin:app_list' app_label=opts.app_label %}">{{ opts.app_config.verbose_name }}</a>
    &rsaquo; 管理工具
</div>
{% endblock %}

{% block content %}
<div class="row">
    <div class="col-md-6">
        <div class="card">
            <div class="card-header">
                <h3 class="card-title">
                    <i class="fas fa-upload"></i> 数据导入
                </h3>
            </div>
            <div class="card-body">
                <p>批量导入产品数据</p>
                <a href="/products/import/" class="btn btn-primary">
                    <i class="fas fa-upload"></i> 开始导入
                </a>
            </div>
        </div>
    </div>
    
    <div class="col-md-6">
        <div class="card">
            <div class="card-header">
                <h3 class="card-title">
                    <i class="fas fa-broom"></i> 数据清理
                </h3>
            </div>
            <div class="card-body">
                <p>清理无效或重复数据</p>
                <button class="btn btn-warning" onclick="startDataCleanup()">
                    <i class="fas fa-broom"></i> 开始清理
                </button>
            </div>
        </div>
    </div>
</div>

<script>
function startDataCleanup() {
    if (confirm('确定要开始数据清理吗？此操作不可逆。')) {
        // 执行清理逻辑
        fetch('/admin/tools/cleanup/', {
            method: 'POST',
            headers: {
                'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value
            }
        }).then(response => {
            if (response.ok) {
                alert('数据清理已开始');
            } else {
                alert('清理失败，请重试');
            }
        });
    }
}
</script>
{% endblock %}
```

## **菜单和导航集成**

### **自定义菜单结构**
```python
# settings.py
JAZZMIN_SETTINGS = {
    # 自定义菜单链接
    "custom_links": {
        "products": [
            {
                "name": "产品数据智能导入",
                "url": "/products/import/",
                "icon": "fas fa-upload",
                "permissions": ["products.add_importtask"]
            },
            {
                "name": "数据质量报告",
                "url": "/admin/reports/quality/",
                "icon": "fas fa-chart-line",
                "permissions": ["products.view_spu"]
            },
            {
                "name": "价格计算器",
                "url": "/admin/tools/pricing/",
                "icon": "fas fa-calculator",
                "permissions": ["products.view_sku"]
            }
        ],
        "系统管理": [
            {
                "name": "系统监控",
                "url": "/admin/monitoring/",
                "icon": "fas fa-heartbeat",
                "permissions": ["auth.view_user"]
            },
            {
                "name": "日志查看",
                "url": "/admin/logs/",
                "icon": "fas fa-file-alt",
                "permissions": ["auth.view_user"]
            }
        ]
    },
    
    # 菜单排序
    "order_with_respect_to": [
        "products",
        "products.category", 
        "products.brand",
        "products.spu",
        "products.sku",
        "auth"
    ],
    
    # 隐藏不需要的模型
    "hide_models": [
        "auth.permission",
        "contenttypes.contenttype",
        "sessions.session",
    ],
}
```

### **动态菜单生成**
```python
# context_processors.py
def admin_menu_context(request):
    """动态生成Admin菜单上下文"""
    if not request.path.startswith('/admin/'):
        return {}
    
    menu_items = []
    
    # 产品管理菜单
    if request.user.has_perm('products.view_spu'):
        menu_items.append({
            'name': '产品管理',
            'icon': 'fas fa-box',
            'items': [
                {
                    'name': 'SPU管理',
                    'url': '/admin/products/spu/',
                    'icon': 'fas fa-cube'
                },
                {
                    'name': 'SKU管理', 
                    'url': '/admin/products/sku/',
                    'icon': 'fas fa-cubes'
                }
            ]
        })
    
    # 系统管理菜单
    if request.user.is_superuser:
        menu_items.append({
            'name': '系统管理',
            'icon': 'fas fa-cogs',
            'items': [
                {
                    'name': '用户管理',
                    'url': '/admin/auth/user/',
                    'icon': 'fas fa-users'
                },
                {
                    'name': '系统监控',
                    'url': '/admin/monitoring/',
                    'icon': 'fas fa-heartbeat'
                }
            ]
        })
    
    return {'dynamic_menu_items': menu_items}
```

## **表单和字段集成**

### **自定义表单字段**
```python
# forms/custom_fields.py
from django import forms
from django.contrib.admin.widgets import AdminFileWidget

class ImagePreviewWidget(AdminFileWidget):
    """图片预览组件"""
    template_name = 'admin/widgets/image_preview.html'
    
    def format_value(self, value):
        if value and hasattr(value, 'url'):
            return {
                'url': value.url,
                'name': value.name,
                'size': value.size if hasattr(value, 'size') else None
            }
        return value

class ColorPickerWidget(forms.TextInput):
    """颜色选择器组件"""
    template_name = 'admin/widgets/color_picker.html'
    
    class Media:
        css = {
            'all': ('admin/css/color-picker.css',)
        }
        js = ('admin/js/color-picker.js',)

# 在Admin中使用
class ProductAdmin(JazzminBaseAdmin):
    formfield_overrides = {
        models.ImageField: {'widget': ImagePreviewWidget},
        models.CharField: {'widget': ColorPickerWidget},
    }
```

### **动态表单集成**
```python
# admin/dynamic_forms.py
class DynamicFormMixin:
    """动态表单混入"""
    
    def get_form(self, request, obj=None, **kwargs):
        """动态调整表单"""
        form = super().get_form(request, obj, **kwargs)
        
        # 根据用户权限调整字段
        if not request.user.is_superuser:
            # 移除敏感字段
            if 'cost_price' in form.base_fields:
                del form.base_fields['cost_price']
        
        # 根据对象状态调整字段
        if obj and obj.pk:
            if obj.sku_set.exists():
                # 有SKU时某些字段不可编辑
                form.base_fields['category'].disabled = True
        
        return form
    
    def get_fieldsets(self, request, obj=None):
        """动态调整字段集"""
        fieldsets = list(self.fieldsets)
        
        # 新建时隐藏某些字段集
        if not obj:
            fieldsets = [fs for fs in fieldsets if fs[0] != '统计信息']
        
        return fieldsets
```

## **集成测试规范**

### **Admin集成测试**
```python
# tests/test_admin_integration.py
from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse

class JazzminAdminIntegrationTest(TestCase):
    """Jazzmin Admin集成测试"""
    
    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_superuser(
            'admin', 'admin@test.com', 'password'
        )
        self.client.login(username='admin', password='password')
    
    def test_admin_index_loads(self):
        """测试Admin首页加载"""
        response = self.client.get('/admin/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Flow Admin')
    
    def test_spu_admin_list(self):
        """测试SPU列表页面"""
        response = self.client.get('/admin/products/spu/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'SPU产品管理')
    
    def test_custom_tools_view(self):
        """测试自定义工具页面"""
        response = self.client.get('/admin/products/spu/tools/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '管理工具')
    
    def test_jazzmin_settings_applied(self):
        """测试Jazzmin设置是否生效"""
        response = self.client.get('/admin/')
        # 检查自定义标题
        self.assertContains(response, 'Flow 整木定制产品库')
        # 检查自定义菜单
        self.assertContains(response, '产品数据智能导入')
```

### **UI组件测试**
```python
# tests/test_ui_components.py
from django.test import TestCase
from django.template import Template, Context

class UIComponentTest(TestCase):
    """UI组件测试"""
    
    def test_status_display(self):
        """测试状态显示组件"""
        template = Template("""
            {% load admin_tags %}
            {{ obj|colored_status }}
        """)
        
        # 测试激活状态
        context = Context({'obj': MockObject(is_active=True)})
        rendered = template.render(context)
        self.assertIn('color: #28a745', rendered)
        self.assertIn('激活', rendered)
    
    def test_image_preview_widget(self):
        """测试图片预览组件"""
        widget = ImagePreviewWidget()
        html = widget.render('image', None)
        self.assertIn('image-preview', html)
```

---

**记住：良好的集成需要循序渐进，确保每一步都经过充分测试**
