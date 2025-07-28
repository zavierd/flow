# Django Admin界面定制规范

## **核心设计原则**

### **用户体验优先**
- **直观操作**：所有操作都应该直观易懂，减少学习成本
- **即时反馈**：操作结果立即可见，包括成功、错误、警告状态
- **响应式设计**：支持桌面和移动设备访问
- **中文本地化**：所有界面文本使用中文，符合国内用户习惯

### **性能优化原则**
- **查询优化**：使用select_related和prefetch_related避免N+1查询
- **分页处理**：大数据表使用自定义分页器优化性能
- **缓存策略**：频繁查询的数据使用Redis缓存
- **静态资源优化**：CSS和JS文件压缩，使用CDN加速

## **基础Admin类规范**

### **BaseModelAdmin设计**
```python
# ✅ DO: 统一的基础Admin类
class BaseModelAdmin(admin.ModelAdmin):
    """增强的基础Admin类，提供通用功能"""
    
    # 基础配置
    list_per_page = 50
    save_on_top = True
    preserve_filters = True
    
    # 通用字段配置
    readonly_fields = []
    
    def get_readonly_fields(self, request, obj=None):
        """动态设置只读字段"""
        readonly = list(self.readonly_fields)
        
        # 自动添加时间戳字段（如果存在）
        if hasattr(self.model, 'created_at'):
            readonly.append('created_at')
        if hasattr(self.model, 'updated_at'):
            readonly.append('updated_at')
            
        # 非超级用户的权限限制
        if not request.user.is_superuser:
            if hasattr(self.model, 'created_by'):
                readonly.append('created_by')
                
        return readonly
    
    def get_queryset(self, request):
        """优化查询性能"""
        qs = super().get_queryset(request)
        
        # 自动添加select_related优化
        if hasattr(self.model, '_meta'):
            foreign_keys = [
                field.name for field in self.model._meta.fields 
                if field.many_to_one
            ]
            if foreign_keys:
                qs = qs.select_related(*foreign_keys[:3])  # 限制数量避免过度优化
                
        return qs
    
    def save_model(self, request, obj, form, change):
        """保存时自动设置创建者"""
        if not change and hasattr(obj, 'created_by'):
            obj.created_by = request.user
        super().save_model(request, obj, form, change)
```

### **大数据表分页器**
```python
# ✅ DO: PostgreSQL优化分页器
class LargeTablePaginator(Paginator):
    """PostgreSQL优化分页器，适用于大数据表"""
    
    def count(self):
        if not hasattr(self, '_count'):
            # 使用PostgreSQL的统计信息估算，避免全表扫描
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT reltuples::bigint FROM pg_class WHERE relname = %s",
                    [self.object_list.model._meta.db_table]
                )
                result = cursor.fetchone()
                self._count = result[0] if result else 0
        return self._count
```

## **列表页面定制规范**

### **列表显示优化**
```python
# ✅ DO: 丰富的列表显示
class ProductAdmin(BaseModelAdmin):
    list_display = [
        'name', 'get_category_display', 'get_brand_display', 
        'get_price_display', 'get_stock_status', 'is_active', 'created_at'
    ]
    list_filter = ['category', 'brand', 'is_active', 'created_at']
    search_fields = ['name', 'code', 'brand__name']
    list_editable = ['is_active']
    ordering = ['-created_at']
    
    def get_category_display(self, obj):
        """显示完整分类路径"""
        if obj.category:
            return obj.category.get_full_path()
        return '-'
    get_category_display.short_description = '分类'
    
    def get_price_display(self, obj):
        """格式化价格显示"""
        if obj.price:
            return f'¥{obj.price:,.2f}'
        return '-'
    get_price_display.short_description = '价格'
    
    def get_stock_status(self, obj):
        """库存状态显示"""
        if obj.stock > 100:
            return format_html('<span style="color: green;">充足</span>')
        elif obj.stock > 0:
            return format_html('<span style="color: orange;">偏少</span>')
        else:
            return format_html('<span style="color: red;">缺货</span>')
    get_stock_status.short_description = '库存状态'
```

### **批量操作定制**
```python
# ✅ DO: 智能批量操作
class BulkActionMixin:
    """批量操作混入类"""
    
    def bulk_activate(self, request, queryset):
        """批量激活"""
        updated = queryset.update(is_active=True)
        self.message_user(request, f'成功激活 {updated} 个项目')
    bulk_activate.short_description = '激活选中的项目'
    
    def bulk_deactivate(self, request, queryset):
        """批量停用（带安全检查）"""
        # 检查是否有关联数据
        protected_items = []
        for item in queryset:
            if hasattr(item, 'skus') and item.skus.filter(is_active=True).exists():
                protected_items.append(str(item))
        
        if protected_items:
            self.message_user(
                request, 
                f'以下项目有活跃关联数据，无法停用：{", ".join(protected_items)}',
                level=messages.WARNING
            )
            return
        
        updated = queryset.update(is_active=False)
        self.message_user(request, f'成功停用 {updated} 个项目')
    bulk_deactivate.short_description = '停用选中的项目'
    
    actions = ['bulk_activate', 'bulk_deactivate']
```

## **表单页面定制规范**

### **字段分组和布局**
```python
# ✅ DO: 清晰的字段分组
class ProductAdmin(BaseModelAdmin):
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'code', 'category', 'brand'),
            'classes': ('wide',)
        }),
        ('详细信息', {
            'fields': ('description', 'specifications'),
            'classes': ('collapse',)
        }),
        ('价格和库存', {
            'fields': ('price', 'cost_price', 'stock', 'min_stock'),
            'classes': ('wide',)
        }),
        ('状态和时间', {
            'fields': ('is_active', 'created_at', 'updated_at'),
            'classes': ('collapse',),
            'description': '系统自动维护的状态和时间信息'
        }),
    )
```

### **内联编辑优化**
```python
# ✅ DO: 优化的内联编辑
class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    max_num = 10
    
    fields = ['image', 'get_image_preview', 'alt_text', 'is_primary', 'order']
    readonly_fields = ['get_image_preview']
    
    def get_image_preview(self, obj):
        """图片预览"""
        if obj.image:
            return format_html(
                '<img src="{}" style="max-width: 100px; max-height: 100px; border-radius: 4px;">',
                obj.image.url
            )
        return '无图片'
    get_image_preview.short_description = '预览'
    
    class Media:
        css = {
            'all': ('admin/css/product_image_inline.css',)
        }
        js = ('admin/js/product_image_inline.js',)
```

## **自定义视图和API规范**

### **Admin内嵌API**
```python
# ✅ DO: Admin内嵌API设计
class ProductAdmin(BaseModelAdmin):
    def get_urls(self):
        """添加自定义URL"""
        urls = super().get_urls()
        custom_urls = [
            path('api/categories/', self.admin_site.admin_view(self.categories_api), name='products_categories_api'),
            path('api/attributes/<int:category_id>/', self.admin_site.admin_view(self.attributes_api), name='products_attributes_api'),
        ]
        return custom_urls + urls
    
    def categories_api(self, request):
        """分类API"""
        categories = Category.objects.filter(is_active=True).values('id', 'name', 'parent_id')
        return JsonResponse({'categories': list(categories)})
    
    def attributes_api(self, request, category_id):
        """属性API"""
        cache_key = f'category_attributes_{category_id}'
        cached_data = cache.get(cache_key)
        
        if cached_data:
            return JsonResponse(cached_data)
        
        # 查询分类相关属性
        attributes = Attribute.objects.filter(
            spus__category_id=category_id
        ).distinct().values('id', 'name', 'type', 'code')
        
        data = {'attributes': list(attributes)}
        cache.set(cache_key, data, 300)  # 缓存5分钟
        return JsonResponse(data)
```

## **前端资源管理规范**

### **CSS组织结构**
```css
/* ✅ DO: 模块化CSS结构 */
/* static/admin/css/base_admin.css - 基础样式 */
.admin-container {
    max-width: 1200px;
    margin: 0 auto;
    padding: 20px;
}

.field-group {
    margin-bottom: 20px;
    padding: 15px;
    border: 1px solid #ddd;
    border-radius: 4px;
}

.required-field label::after {
    content: " *";
    color: #e74c3c;
}

/* 响应式设计 */
@media (max-width: 768px) {
    .admin-container {
        padding: 10px;
    }
    
    .field-group {
        margin-bottom: 10px;
        padding: 10px;
    }
}
```

### **JavaScript模块化**
```javascript
// ✅ DO: 模块化JavaScript
// static/admin/js/admin_base.js
const AdminBase = {
    // 通用工具函数
    showMessage: function(message, type = 'info') {
        const messageDiv = $(`
            <div class="admin-message ${type}">
                ${message}
                <button class="close-btn">&times;</button>
            </div>
        `);
        
        $('.admin-messages').append(messageDiv);
        
        // 自动消失
        setTimeout(() => {
            messageDiv.fadeOut(() => messageDiv.remove());
        }, 5000);
    },
    
    // CSRF令牌获取
    getCsrfToken: function() {
        return $('[name=csrfmiddlewaretoken]').val();
    },
    
    // AJAX请求封装
    apiRequest: function(url, data = {}, method = 'GET') {
        const config = {
            url: url,
            method: method,
            headers: {
                'X-CSRFToken': this.getCsrfToken()
            }
        };
        
        if (method !== 'GET') {
            config.data = JSON.stringify(data);
            config.headers['Content-Type'] = 'application/json';
        }
        
        return $.ajax(config);
    }
};

// 全局初始化
$(document).ready(function() {
    AdminBase.init();
});
```

## **权限和安全规范**

### **字段级权限控制**
```python
# ✅ DO: 细粒度权限控制
class ProductAdmin(BaseModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        readonly = super().get_readonly_fields(request, obj)
        
        # 成本价格只有超级用户可编辑
        if not request.user.is_superuser:
            readonly = list(readonly) + ['cost_price']
        
        # 创建者只能修改自己创建的记录
        if obj and hasattr(obj, 'created_by') and obj.created_by != request.user:
            if not request.user.has_perm('products.change_all_products'):
                readonly = list(readonly) + ['name', 'price', 'description']
        
        return readonly
    
    def has_delete_permission(self, request, obj=None):
        if obj and hasattr(obj, 'skus') and obj.skus.exists():
            return False  # 有关联SKU的产品不能删除
        return super().has_delete_permission(request, obj)
```

## **测试规范**

### **Admin功能测试**
```python
# ✅ DO: 完整的Admin测试
class ProductAdminTest(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            'admin', 'admin@test.com', 'password'
        )
        self.client.login(username='admin', password='password')
    
    def test_product_list_view(self):
        """测试产品列表页面"""
        response = self.client.get('/admin/products/product/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '产品管理')
    
    def test_product_add_view(self):
        """测试产品添加页面"""
        response = self.client.get('/admin/products/product/add/')
        self.assertEqual(response.status_code, 200)
        
    def test_bulk_actions(self):
        """测试批量操作"""
        products = [Product.objects.create(name=f'产品{i}') for i in range(3)]
        
        response = self.client.post('/admin/products/product/', {
            'action': 'bulk_activate',
            '_selected_action': [p.id for p in products]
        })
        
        self.assertEqual(response.status_code, 302)
        for product in products:
            product.refresh_from_db()
            self.assertTrue(product.is_active)
```

---

遵循这些规范可以确保Django Admin界面的一致性、用户体验和可维护性。所有Admin定制都应参考这些最佳实践。
