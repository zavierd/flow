# Django Jazzmin 性能优化规范

## **核心优化原则**
- **查询优化优先**：减少数据库查询次数和复杂度
- **缓存策略合理**：在合适的层级使用缓存
- **前端资源优化**：压缩和合并静态资源
- **监控驱动优化**：基于实际性能数据进行优化

## **数据库查询优化**

### **Admin查询优化**
```python
# admin/base.py
class OptimizedModelAdmin(admin.ModelAdmin):
    """优化的基础Admin类"""
    
    def get_queryset(self, request):
        """统一查询优化"""
        qs = super().get_queryset(request)
        
        # 根据list_display自动优化查询
        select_related_fields = []
        prefetch_related_fields = []
        
        for field_name in self.list_display:
            if hasattr(self.model, field_name):
                field = self.model._meta.get_field(field_name)
                if field.is_relation:
                    if field.many_to_one or field.one_to_one:
                        select_related_fields.append(field_name)
                    elif field.many_to_many or field.one_to_many:
                        prefetch_related_fields.append(field_name)
        
        if select_related_fields:
            qs = qs.select_related(*select_related_fields)
        if prefetch_related_fields:
            qs = qs.prefetch_related(*prefetch_related_fields)
            
        return qs
    
    def get_list_display(self, request):
        """动态调整列表显示字段"""
        # 根据用户权限或数据量调整显示字段
        list_display = list(self.list_display)
        
        # 大数据集时移除复杂计算字段
        if self.get_queryset(request).count() > 10000:
            expensive_fields = getattr(self, 'expensive_fields', [])
            list_display = [f for f in list_display if f not in expensive_fields]
        
        return list_display
```

### **复杂查询优化**
```python
# admin/spu_admin.py
class SPUAdmin(OptimizedModelAdmin):
    list_display = ['name', 'category', 'brand', 'get_sku_count', 'is_active']
    expensive_fields = ['get_sku_count']  # 标记昂贵的计算字段
    
    def get_queryset(self, request):
        """SPU查询优化"""
        return super().get_queryset(request).select_related(
            'category', 'brand', 'created_by'
        ).prefetch_related(
            'sku_set'
        ).annotate(
            sku_count=Count('sku_set'),
            avg_price=Avg('sku_set__base_price')
        )
    
    def get_sku_count(self, obj):
        """使用注解避免额外查询"""
        return getattr(obj, 'sku_count', obj.sku_set.count())
    get_sku_count.short_description = 'SKU数量'
    get_sku_count.admin_order_field = 'sku_count'
    
    def changelist_view(self, request, extra_context=None):
        """列表页面优化"""
        # 添加查询统计信息
        extra_context = extra_context or {}
        
        # 只在需要时计算总数
        if 'show_full_result_count' not in request.GET:
            self.show_full_result_count = False
        
        return super().changelist_view(request, extra_context)
```

### **内联查询优化**
```python
# admin/spu_admin.py
class SKUInline(admin.TabularInline):
    model = SKU
    extra = 0  # 不显示额外的空行
    max_num = 20  # 限制最大显示数量
    
    fields = ['name', 'base_price', 'stock', 'is_active']
    readonly_fields = ['created_at']
    
    def get_queryset(self, request):
        """内联查询优化"""
        return super().get_queryset(request).select_related(
            'spu'
        ).prefetch_related(
            'attribute_values__attribute'
        )
    
    def get_formset(self, request, obj=None, **kwargs):
        """动态调整内联数量"""
        if obj and obj.sku_set.count() > 50:
            # 大量SKU时使用分页
            kwargs['max_num'] = 10
            kwargs['extra'] = 0
        return super().get_formset(request, obj, **kwargs)
```

## **缓存策略优化**

### **查询结果缓存**
```python
# utils/cache_decorators.py
from functools import wraps
from django.core.cache import cache
from django.conf import settings

def cache_admin_queryset(timeout=300):
    """Admin查询结果缓存装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(self, request):
            # 生成缓存键
            cache_key = f"admin_queryset:{self.model._meta.label}:{request.user.id}:{hash(request.GET.urlencode())}"
            
            # 尝试从缓存获取
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                return cached_result
            
            # 执行查询
            result = func(self, request)
            
            # 缓存结果
            cache.set(cache_key, result, timeout)
            return result
        return wrapper
    return decorator

# 使用示例
class SPUAdmin(OptimizedModelAdmin):
    @cache_admin_queryset(timeout=600)  # 缓存10分钟
    def get_queryset(self, request):
        return super().get_queryset(request)
```

### **模板片段缓存**
```html
<!-- templates/admin/products/spu/change_list.html -->
{% load cache %}

{% cache 300 spu_stats request.user.id %}
<div class="stats-panel">
    <div class="stat-item">
        <span class="stat-value">{{ total_spus }}</span>
        <span class="stat-label">总产品数</span>
    </div>
    <div class="stat-item">
        <span class="stat-value">{{ active_spus }}</span>
        <span class="stat-label">激活产品</span>
    </div>
</div>
{% endcache %}
```

### **静态数据缓存**
```python
# utils/static_cache.py
class StaticDataCache:
    """静态数据缓存管理"""
    
    @staticmethod
    def get_categories():
        """获取分类列表（带缓存）"""
        cache_key = 'categories_tree'
        categories = cache.get(cache_key)
        
        if categories is None:
            from products.models import Category
            categories = Category.objects.select_related('parent').all()
            cache.set(cache_key, categories, 3600)  # 缓存1小时
        
        return categories
    
    @staticmethod
    def invalidate_categories():
        """清除分类缓存"""
        cache.delete('categories_tree')
    
    @staticmethod
    def get_brands():
        """获取品牌列表（带缓存）"""
        cache_key = 'brands_list'
        brands = cache.get(cache_key)
        
        if brands is None:
            from products.models import Brand
            brands = list(Brand.objects.filter(is_active=True).values('id', 'name'))
            cache.set(cache_key, brands, 1800)  # 缓存30分钟
        
        return brands
```

## **前端性能优化**

### **静态资源优化**
```python
# settings.py
STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.ManifestStaticFilesStorage'

# 压缩配置
COMPRESS_ENABLED = not DEBUG
COMPRESS_CSS_FILTERS = [
    'compressor.filters.css_default.CssAbsoluteFilter',
    'compressor.filters.cssmin.rCSSMinFilter',
]
COMPRESS_JS_FILTERS = [
    'compressor.filters.jsmin.JSMinFilter',
]

# Jazzmin静态文件优化
JAZZMIN_SETTINGS = {
    "use_google_fonts_cdn": False,  # 使用本地字体
    "custom_css": "admin/css/jazzmin_optimized.css",
    "custom_js": "admin/js/jazzmin_optimized.js",
}
```

### **JavaScript优化**
```javascript
// static/admin/js/jazzmin_optimized.js

// 延迟加载非关键功能
document.addEventListener('DOMContentLoaded', function() {
    // 关键功能立即加载
    initCriticalFeatures();
    
    // 非关键功能延迟加载
    setTimeout(function() {
        initNonCriticalFeatures();
    }, 100);
});

// 使用事件委托减少事件监听器
document.addEventListener('click', function(e) {
    if (e.target.matches('.btn-action')) {
        handleAction(e.target);
    }
    if (e.target.matches('.toggle-status')) {
        toggleStatus(e.target);
    }
});

// 防抖函数优化搜索
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// 优化的搜索功能
const optimizedSearch = debounce(function(query) {
    if (query.length < 2) return;
    
    fetch(`/admin/search/?q=${encodeURIComponent(query)}`, {
        method: 'GET',
        headers: {
            'X-Requested-With': 'XMLHttpRequest'
        }
    })
    .then(response => response.json())
    .then(data => displaySearchResults(data))
    .catch(error => console.error('搜索失败:', error));
}, 300);
```

### **CSS优化**
```css
/* static/admin/css/jazzmin_optimized.css */

/* 使用CSS变量减少重复 */
:root {
    --primary-color: #2c3e50;
    --transition-fast: 0.15s ease-in-out;
    --border-radius: 0.375rem;
    --box-shadow: 0 0.125rem 0.25rem rgba(0, 0, 0, 0.075);
}

/* 优化动画性能 */
.optimized-animation {
    transform: translateZ(0); /* 启用硬件加速 */
    will-change: transform;
    backface-visibility: hidden;
}

/* 使用contain属性优化重排 */
.table-container {
    contain: layout style paint;
}

/* 优化表格渲染 */
.table-large {
    table-layout: fixed; /* 固定表格布局 */
}

.table-large td {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}

/* 延迟加载图片 */
img[data-src] {
    opacity: 0;
    transition: opacity 0.3s;
}

img[data-src].loaded {
    opacity: 1;
}
```

## **分页和数据加载优化**

### **智能分页**
```python
# admin/mixins.py
class SmartPaginationMixin:
    """智能分页混入"""
    
    def get_list_per_page(self, request):
        """动态调整分页大小"""
        # 根据数据量调整分页
        total_count = self.get_queryset(request).count()
        
        if total_count < 100:
            return 25
        elif total_count < 1000:
            return 50
        else:
            return 100
    
    def get_list_max_show_all(self, request):
        """动态调整最大显示数量"""
        return min(200, self.get_queryset(request).count())

class SPUAdmin(SmartPaginationMixin, OptimizedModelAdmin):
    # 其他配置...
    pass
```

### **异步数据加载**
```python
# views/ajax_views.py
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib.admin.views.decorators import staff_member_required

@staff_member_required
@require_http_methods(["GET"])
def load_sku_data(request, spu_id):
    """异步加载SKU数据"""
    try:
        spu = SPU.objects.get(id=spu_id)
        skus = spu.sku_set.select_related().prefetch_related(
            'attribute_values__attribute'
        )[:20]  # 限制数量
        
        data = [{
            'id': sku.id,
            'name': sku.name,
            'price': str(sku.base_price),
            'stock': sku.stock,
            'attributes': sku.get_attribute_display()
        } for sku in skus]
        
        return JsonResponse({'skus': data})
    except SPU.DoesNotExist:
        return JsonResponse({'error': 'SPU不存在'}, status=404)
```

## **监控和性能分析**

### **查询监控**
```python
# middleware/performance_middleware.py
import time
from django.db import connection
from django.conf import settings
import logging

logger = logging.getLogger('performance')

class QueryMonitoringMiddleware:
    """查询监控中间件"""
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        if settings.DEBUG and request.path.startswith('/admin/'):
            start_time = time.time()
            start_queries = len(connection.queries)
            
            response = self.get_response(request)
            
            end_time = time.time()
            end_queries = len(connection.queries)
            
            # 记录性能数据
            duration = end_time - start_time
            query_count = end_queries - start_queries
            
            if duration > 1.0 or query_count > 20:  # 慢请求阈值
                logger.warning(
                    f"慢请求: {request.path}",
                    extra={
                        'duration': duration,
                        'query_count': query_count,
                        'user': request.user.username if request.user.is_authenticated else 'anonymous'
                    }
                )
            
            return response
        
        return self.get_response(request)
```

### **性能指标收集**
```python
# utils/performance_metrics.py
from django.core.cache import cache
from django.db import connection
import time

class PerformanceMetrics:
    """性能指标收集器"""
    
    @staticmethod
    def record_admin_action(action_name, duration, query_count):
        """记录Admin操作性能"""
        cache_key = f"perf_metrics:{action_name}"
        metrics = cache.get(cache_key, {'count': 0, 'total_duration': 0, 'total_queries': 0})
        
        metrics['count'] += 1
        metrics['total_duration'] += duration
        metrics['total_queries'] += query_count
        metrics['avg_duration'] = metrics['total_duration'] / metrics['count']
        metrics['avg_queries'] = metrics['total_queries'] / metrics['count']
        
        cache.set(cache_key, metrics, 3600)  # 缓存1小时
    
    @staticmethod
    def get_performance_report():
        """获取性能报告"""
        # 收集各种性能指标
        return {
            'slow_queries': connection.queries_log.get_slow_queries(),
            'cache_hit_rate': cache.get_stats().get('hit_rate', 0),
            'avg_response_time': cache.get('avg_response_time', 0)
        }
```

## **生产环境优化配置**

### **数据库连接优化**
```python
# settings/production.py
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DB_NAME'),
        'USER': os.getenv('DB_USER'),
        'PASSWORD': os.getenv('DB_PASSWORD'),
        'HOST': os.getenv('DB_HOST'),
        'PORT': os.getenv('DB_PORT'),
        'OPTIONS': {
            'MAX_CONNS': 20,
            'OPTIONS': {
                'MAX_CONNS': 20,
            }
        },
        'CONN_MAX_AGE': 600,  # 连接池
    }
}

# 缓存配置
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': os.getenv('REDIS_URL'),
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'CONNECTION_POOL_KWARGS': {
                'max_connections': 50,
                'retry_on_timeout': True,
            },
            'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
        }
    }
}
```

### **Jazzmin生产配置**
```python
# settings/production.py
JAZZMIN_SETTINGS = {
    # 禁用开发功能
    "show_ui_builder": False,
    "related_modal_active": False,
    
    # 优化配置
    "use_google_fonts_cdn": False,
    "custom_css": "admin/css/jazzmin_production.css",
    "custom_js": "admin/js/jazzmin_production.min.js",
    
    # 减少不必要的功能
    "topmenu_links": [],  # 简化顶部菜单
}

# 静态文件优化
STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.ManifestStaticFilesStorage'
STATIC_ROOT = '/var/www/static/'
```

---

**记住：性能优化是一个持续的过程，需要基于实际数据进行调整**
