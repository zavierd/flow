# Django Jazzmin Admin 开发规范

## **核心理念**
- **简洁优雅**：利用Jazzmin的现代化UI，创建直观易用的管理界面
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

### **配置文件组织**
- **settings.py**: 主要Jazzmin配置
- **各模块admin文件**: 具体业务逻辑配置

## **Jazzmin配置规范**

### **基础配置标准**
```python
JAZZMIN_SETTINGS = {
    # 站点基本信息 - 简洁明了
    "site_title": "Flow 整木定制产品库",
    "site_header": "Flow Admin", 
    "site_brand": "Flow",
    "welcome_sign": "欢迎使用Flow整木定制产品库管理系统",
    "copyright": "Flow Project © 2024",
    
    # 搜索配置 - 只配置核心模型
    "search_model": ["products.spu", "products.sku"],
    
    # 界面配置
    "show_sidebar": True,
    "navigation_expanded": True,
    "show_ui_builder": False,  # 生产环境关闭
    "related_modal_active": False,  # 避免弹窗混乱
}
```

### **图标配置规范**
```python
"icons": {
    # 系统模块
    "auth": "fas fa-users-cog",
    "auth.user": "fas fa-user", 
    "auth.Group": "fas fa-users",
    
    # 产品模块 - 使用语义化图标
    "products": "fas fa-box",
    "products.Category": "fas fa-sitemap",
    "products.Brand": "fas fa-tag", 
    "products.SPU": "fas fa-cube",
    "products.SKU": "fas fa-cubes",
    "products.Attribute": "fas fa-list",
    "products.AttributeValue": "fas fa-list-ul",
    
    # 导入模块
    "products.ImportTask": "fas fa-upload",
    "products.ImportError": "fas fa-exclamation-triangle",
}
```

### **自定义链接配置**
```python
"custom_links": {
    "products": [
        {
            "name": "产品数据智能导入",
            "url": "/products/import/",
            "icon": "fas fa-upload",
            "permissions": ["products.add_importtask"]
        },
        {
            "name": "数据清理工具", 
            "url": "/admin/tools/data-cleaner/",
            "icon": "fas fa-broom",
            "permissions": ["products.delete_sku"]
        }
    ]
}
```

## **Admin类开发规范**

### **基础Admin类结构**
```python
from .base import BaseModelAdmin
from .mixins import BulkActionMixin, DisplayMixin

class SPUAdmin(BaseModelAdmin, BulkActionMixin, DisplayMixin):
    """SPU管理 - 遵循单一职责原则"""
    
    # 基础配置
    list_display = ['name', 'category', 'brand', 'get_sku_count', 'is_active']
    list_filter = ['category', 'brand', 'is_active', 'created_at']
    search_fields = ['name', 'code', 'description']
    
    # 表单配置
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'code', 'category', 'brand')
        }),
        ('详细信息', {
            'fields': ('description', 'specifications', 'is_active'),
            'classes': ('collapse',)
        }),
    )
    
    # Jazzmin特定配置
    jazzmin_section_order = ('基本信息', '详细信息', 'SKU列表')
```

### **内联编辑规范**
```python
class SKUInline(admin.TabularInline):
    """SKU内联编辑 - 简洁高效"""
    model = SKU
    extra = 1
    min_num = 0
    max_num = 10  # 限制数量避免页面过长
    
    fields = ['name', 'price', 'stock', 'is_active']
    readonly_fields = ['created_at']
    
    class Media:
        css = {'all': ('admin/css/sku_inline.css',)}
        js = ('admin/js/sku_inline.js',)
```

### **自定义方法规范**
```python
def get_sku_count(self, obj):
    """获取SKU数量 - 简单直接"""
    return obj.sku_set.count()
get_sku_count.short_description = 'SKU数量'
get_sku_count.admin_order_field = 'sku_count'

def get_queryset(self, request):
    """查询优化 - 减少数据库查询"""
    return super().get_queryset(request).select_related(
        'category', 'brand'
    ).prefetch_related('sku_set').annotate(
        sku_count=Count('sku_set')
    )
```

## **表单布局规范**

### **水平标签页布局**
```python
JAZZMIN_SETTINGS = {
    "changeform_format": "horizontal_tabs",
    "changeform_format_overrides": {
        "products.spu": "horizontal_tabs",  # 复杂表单使用标签页
        "products.sku": "horizontal_tabs", 
        "auth.user": "collapsible",        # 简单表单使用折叠
    },
}
```

### **字段集组织**
```python
fieldsets = (
    ('基本信息', {
        'fields': ('name', 'code', 'category', 'brand'),
        'classes': ('wide',)  # 使用宽布局
    }),
    ('价格信息', {
        'fields': ('base_price', 'cost_price', 'profit_margin'),
        'classes': ('collapse',)  # 默认折叠
    }),
    ('库存信息', {
        'fields': ('stock', 'min_stock', 'max_stock'),
        'description': '库存管理相关设置'
    }),
)
```

## **过滤器和搜索规范**

### **自定义过滤器**
```python
# filters.py
class ActiveFilter(admin.SimpleListFilter):
    """激活状态过滤器 - 简单实用"""
    title = '激活状态'
    parameter_name = 'is_active'
    
    def lookups(self, request, model_admin):
        return (
            ('1', '激活'),
            ('0', '未激活'),
        )
    
    def queryset(self, request, queryset):
        if self.value() == '1':
            return queryset.filter(is_active=True)
        if self.value() == '0':
            return queryset.filter(is_active=False)
        return queryset
```

### **搜索配置**
```python
class SPUAdmin(BaseModelAdmin):
    # 搜索字段 - 覆盖核心字段
    search_fields = [
        'name',           # 产品名称
        'code',           # 产品编码  
        'description',    # 描述
        'category__name', # 分类名称
        'brand__name',    # 品牌名称
    ]
    
    # 搜索帮助文本
    search_help_text = "搜索产品名称、编码、描述、分类或品牌"
```

## **性能优化规范**

### **查询优化**
```python
def get_queryset(self, request):
    """查询优化 - 减少N+1问题"""
    return super().get_queryset(request).select_related(
        'category',    # 一对一/多对一关系
        'brand', 
        'created_by'
    ).prefetch_related(
        'sku_set',     # 一对多关系
        'attributes'   # 多对多关系
    ).annotate(
        sku_count=Count('sku_set'),
        avg_price=Avg('sku_set__price')
    )
```

### **分页配置**
```python
class SPUAdmin(BaseModelAdmin):
    list_per_page = 25  # 合理的分页大小
    list_max_show_all = 100  # 最大显示数量
    
    # 启用分页器优化
    show_full_result_count = False  # 大数据集时禁用总数统计
```

## **用户体验优化**

### **列表显示优化**
```python
list_display = [
    'name',              # 产品名称
    'get_category_path', # 分类路径
    'brand',             # 品牌
    'get_sku_count',     # SKU数量
    'get_price_range',   # 价格区间
    'is_active',         # 状态
    'created_at',        # 创建时间
]

def get_category_path(self, obj):
    """显示完整分类路径"""
    return obj.category.get_full_path() if obj.category else '-'
get_category_path.short_description = '分类路径'
```

### **批量操作**
```python
actions = ['make_active', 'make_inactive', 'bulk_update_category']

def make_active(self, request, queryset):
    """批量激活"""
    updated = queryset.update(is_active=True)
    self.message_user(request, f'成功激活 {updated} 个产品')
make_active.short_description = '激活选中的产品'
```

## **错误处理规范**

### **表单验证**
```python
def clean(self):
    """表单清理 - 简单验证"""
    cleaned_data = super().clean()
    
    # 简单的业务规则验证
    if cleaned_data.get('base_price', 0) <= 0:
        raise ValidationError('基础价格必须大于0')
    
    return cleaned_data
```

### **异常处理**
```python
def save_model(self, request, obj, form, change):
    """保存模型 - 异常处理"""
    try:
        obj.created_by = request.user
        super().save_model(request, obj, form, change)
        messages.success(request, f'产品 {obj.name} 保存成功')
    except Exception as e:
        messages.error(request, f'保存失败: {str(e)}')
        raise
```

## **国际化规范**

### **字段标签**
```python
class SPU(models.Model):
    name = models.CharField('产品名称', max_length=200)
    code = models.CharField('产品编码', max_length=100)
    description = models.TextField('产品描述', blank=True)
    
    class Meta:
        verbose_name = 'SPU产品'
        verbose_name_plural = 'SPU产品管理'
```

### **Admin标题**
```python
class SPUAdmin(BaseModelAdmin):
    verbose_name = 'SPU产品'
    verbose_name_plural = 'SPU产品管理'
    
    # 自定义页面标题
    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        extra_context['title'] = 'SPU产品管理'
        return super().changelist_view(request, extra_context)
```

## **测试规范**

### **Admin测试**
```python
from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse

class SPUAdminTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            'admin', 'admin@test.com', 'password'
        )
        self.client.login(username='admin', password='password')
    
    def test_spu_list_view(self):
        """测试SPU列表页面"""
        response = self.client.get(reverse('admin:products_spu_changelist'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'SPU产品管理')
```

---

**记住：简洁的Admin配置 = 更好的用户体验 + 更容易的维护**
