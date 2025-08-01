# Django SimpleUI 开发规范

## **核心理念**
- **简洁高效**：利用SimpleUI的现代化界面，提供直观的管理体验
- **模块化设计**：按功能模块组织Admin配置，便于维护和扩展
- **用户体验优先**：优化管理员的日常操作流程
- **性能优化**：合理使用查询优化和缓存机制

## **项目结构规范**

### **Admin模块组织**
```
products/admin/
├── __init__.py          # 统一注册所有Admin
├── base.py             # 基础Admin类和通用配置
├── mixins.py           # 可复用的Admin混入类
├── filters.py          # 自定义过滤器
├── spu_admin.py        # SPU管理配置
├── sku_admin.py        # SKU管理配置
├── category_admin.py   # 分类管理配置
├── brand_admin.py      # 品牌管理配置
├── attribute_admin.py  # 属性管理配置
└── import_admin.py     # 导入功能管理配置
```

## **SimpleUI配置规范**

### **基础配置标准**
```python
# settings.py
INSTALLED_APPS = [
    'simpleui',  # 必须放在django.contrib.admin之前
    'django.contrib.admin',
    # ... 其他应用
]

# SimpleUI基础配置
SIMPLEUI_DEFAULT_THEME = 'admin.lte.css'  # 使用Admin LTE主题
SIMPLEUI_LOGIN_PARTICLES = True           # 启用登录页粒子动画
SIMPLEUI_ANALYSIS = False                 # 关闭使用分析
SIMPLEUI_STATIC_OFFLINE = True            # 离线模式，从本地加载资源

# 首页配置
SIMPLEUI_HOME_TITLE = 'Flow 整木定制产品库管理系统'
SIMPLEUI_HOME_ICON = 'fas fa-home'
SIMPLEUI_INDEX = '/admin/'

# 首页模块显示配置
SIMPLEUI_HOME_INFO = True      # 显示服务器信息
SIMPLEUI_HOME_QUICK = True     # 显示快速操作
SIMPLEUI_HOME_ACTION = True    # 显示最近动作
```

### **图标配置规范**
```python
SIMPLEUI_ICON = {
    '产品管理': 'fas fa-box',
    'SPU管理': 'fas fa-cube',
    'SKU管理': 'fas fa-cubes',
    '分类管理': 'fas fa-sitemap',
    '品牌管理': 'fas fa-tag',
    '属性管理': 'fas fa-list',
    '菜单管理': 'fas fa-bars',
    '用户管理': 'fas fa-users',
    '权限管理': 'fas fa-shield-alt',
    '系统管理': 'fas fa-cogs',
}
```

### **动态菜单配置**
```python
SIMPLEUI_CONFIG = {
    'system_keep': False,  # 不保留系统默认菜单
    'dynamic': True,       # 启用动态菜单
    'menus': []            # 初始为空，将在运行时动态填充
}
```

## **Admin类开发规范**

### **基础Admin类**
```python
# products/admin/base.py
from django.contrib import admin
from django.utils.html import format_html

class BaseModelAdmin(admin.ModelAdmin):
    """SimpleUI优化的基础Admin类"""
    
    # 通用配置
    list_per_page = 25
    list_max_show_all = 100
    show_full_result_count = False  # 大数据集优化
    
    # 通用字段
    readonly_fields = ['created_at', 'updated_at']
    
    def get_queryset(self, request):
        """基础查询优化"""
        return super().get_queryset(request).select_related()
    
    def colored_status(self, obj):
        """彩色状态显示"""
        if hasattr(obj, 'is_active'):
            if obj.is_active:
                return format_html(
                    '<span style="color: #28a745; font-weight: bold;">●</span> 激活'
                )
            else:
                return format_html(
                    '<span style="color: #dc3545; font-weight: bold;">●</span> 停用'
                )
        return '-'
    colored_status.short_description = '状态'
```

### **具体模型Admin示例**
```python
# products/admin/spu_admin.py
from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Count, Avg
from .base import BaseModelAdmin
from ..models import SPU, SKU

class SKUInline(admin.TabularInline):
    """SKU内联编辑"""
    model = SKU
    extra = 0
    fields = ['name', 'code', 'base_price', 'is_active']
    readonly_fields = ['created_at']

@admin.register(SPU)
class SPUAdmin(BaseModelAdmin):
    """SPU管理"""
    
    # 列表显示
    list_display = [
        'name', 'code', 'category', 'brand', 
        'get_sku_count', 'get_avg_price', 'colored_status'
    ]
    
    # 过滤器
    list_filter = ['category', 'brand', 'is_active', 'created_at']
    
    # 搜索字段
    search_fields = ['name', 'code', 'description']
    
    # 字段分组
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'code', 'category', 'brand')
        }),
        ('详细信息', {
            'fields': ('description', 'specifications', 'is_active'),
            'classes': ('collapse',)
        }),
        ('时间信息', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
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
    
    def get_avg_price(self, obj):
        """平均价格显示"""
        avg_price = getattr(obj, 'avg_price', 0)
        if avg_price:
            return format_html(
                '<span style="color: #28a745; font-weight: bold;">¥{:.2f}</span>',
                avg_price
            )
        return '-'
    get_avg_price.short_description = '平均价格'
    get_avg_price.admin_order_field = 'avg_price'
```

## **模板定制规范**

### **基础模板结构**
```html
<!-- templates/review/base.html -->
{% extends "admin/base_site.html" %}
{% load static %}

{% block title %}{{ page_title }} - {{ block.super }}{% endblock %}

{% block extrahead %}
{{ block.super }}
<link rel="stylesheet" href="{% static 'css/review.css' %}">
{% endblock %}

{% block content %}
<div class="review-container">
    <div class="review-header">
        <h1>{{ page_title }}</h1>
        <div class="review-actions">
            {% block review_actions %}{% endblock %}
        </div>
    </div>
    
    <div class="review-content">
        {% block review_content %}{% endblock %}
    </div>
</div>
{% endblock %}
```

### **CSS样式规范**
```css
/* static/css/review.css */
.review-container {
    max-width: 1200px;
    margin: 0 auto;
    padding: 20px;
}

.review-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 30px;
    padding-bottom: 15px;
    border-bottom: 2px solid #e9ecef;
}

.review-header h1 {
    color: #2c3e50;
    font-size: 2rem;
    margin: 0;
}

.review-actions {
    display: flex;
    gap: 10px;
}

.btn {
    padding: 8px 16px;
    border: none;
    border-radius: 4px;
    text-decoration: none;
    font-weight: 500;
    cursor: pointer;
    transition: all 0.2s ease;
}

.btn-primary {
    background: #007bff;
    color: white;
}

.btn-primary:hover {
    background: #0056b3;
}

.btn-success {
    background: #28a745;
    color: white;
}

.btn-success:hover {
    background: #1e7e34;
}
```

## **性能优化规范**

### **查询优化**
```python
# 使用select_related优化外键查询
queryset = SPU.objects.select_related('category', 'brand')

# 使用prefetch_related优化反向外键查询
queryset = SPU.objects.prefetch_related('sku_set')

# 使用annotate添加聚合字段
queryset = SPU.objects.annotate(
    sku_count=Count('sku_set'),
    avg_price=Avg('sku_set__base_price')
)
```

### **分页优化**
```python
class LargeTablePaginator(Paginator):
    """大数据表分页器"""
    
    def count(self):
        """优化count查询"""
        if self._count is None:
            try:
                self._count = self.object_list.count()
            except (AttributeError, TypeError):
                self._count = len(self.object_list)
        return self._count
```

## **最佳实践**

### **代码组织**
- 每个模型对应一个独立的admin文件
- 使用基类提取公共功能
- 合理使用内联编辑
- 适当的字段分组和折叠

### **用户体验**
- 提供有意义的字段标签和帮助文本
- 使用颜色和图标增强视觉效果
- 合理的列表显示和过滤器配置
- 响应式设计适配移动设备

### **安全性**
- 合理的权限控制
- 输入验证和数据清理
- 敏感操作的确认机制
- 操作日志记录

---

遵循这些规范，可以确保SimpleUI管理界面的一致性、可维护性和用户体验。
