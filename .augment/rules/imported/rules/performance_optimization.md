# Flow项目性能优化规范

## **核心优化原则**

### **数据库查询优化**
- **避免N+1查询**：使用select_related和prefetch_related
- **索引优化**：为常用查询字段添加数据库索引
- **查询缓存**：使用Redis缓存频繁查询的结果
- **分页优化**：大数据表使用估算计数避免全表扫描

### **缓存策略**
- **分层缓存**：数据库查询缓存、API响应缓存、静态资源缓存
- **缓存失效**：智能缓存失效机制，确保数据一致性
- **缓存预热**：系统启动时预加载热点数据
- **缓存监控**：监控缓存命中率和性能指标

## **数据库优化规范**

### **查询优化模式**
```python
# ✅ DO: 优化的查询模式
class OptimizedQueryMixin:
    """查询优化混入类"""
    
    def get_queryset(self):
        """基础查询优化"""
        qs = super().get_queryset()
        
        # 自动添加select_related
        if hasattr(self.model, '_meta'):
            foreign_keys = [
                field.name for field in self.model._meta.fields 
                if field.many_to_one and not field.null
            ]
            if foreign_keys:
                qs = qs.select_related(*foreign_keys[:3])
        
        return qs
    
    def get_prefetch_related(self):
        """获取需要预取的关联字段"""
        return []
    
    def get_optimized_queryset(self):
        """完全优化的查询集"""
        qs = self.get_queryset()
        prefetch_fields = self.get_prefetch_related()
        
        if prefetch_fields:
            qs = qs.prefetch_related(*prefetch_fields)
            
        return qs

# ✅ DO: SKU查询优化示例
class SKUAdmin(BaseModelAdmin, OptimizedQueryMixin):
    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'spu', 'spu__category', 'spu__brand'
        ).prefetch_related(
            'sku_attribute_values__attribute',
            'sku_attribute_values__attribute_value',
            'images'
        ).annotate(
            attribute_count=Count('sku_attribute_values'),
            image_count=Count('images')
        )
```

### **大数据表处理**
```python
# ✅ DO: PostgreSQL优化分页器
class LargeTablePaginator(Paginator):
    """PostgreSQL优化分页器"""
    
    def count(self):
        if not hasattr(self, '_count'):
            # 使用PostgreSQL统计信息估算
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT reltuples::bigint FROM pg_class WHERE relname = %s",
                    [self.object_list.model._meta.db_table]
                )
                result = cursor.fetchone()
                self._count = result[0] if result else 0
        return self._count

# ✅ DO: 大数据表Admin配置
class LargeDataAdmin(BaseModelAdmin):
    paginator = LargeTablePaginator
    list_per_page = 25  # 减少每页显示数量
    
    def get_queryset(self, request):
        # 只查询必要字段
        return super().get_queryset(request).only(
            'id', 'name', 'code', 'is_active', 'created_at'
        )
```

## **缓存优化规范**

### **Redis缓存策略**
```python
# ✅ DO: 分层缓存实现
from django.core.cache import cache
from django.core.cache.utils import make_template_fragment_key

class CacheManager:
    """缓存管理器"""
    
    # 缓存时间配置
    CACHE_TIMEOUTS = {
        'short': 300,      # 5分钟
        'medium': 1800,    # 30分钟
        'long': 3600,      # 1小时
        'daily': 86400,    # 24小时
    }
    
    @classmethod
    def get_cache_key(cls, prefix, *args):
        """生成缓存键"""
        key_parts = [prefix] + [str(arg) for arg in args]
        return ':'.join(key_parts)
    
    @classmethod
    def cache_queryset(cls, key, queryset, timeout='medium'):
        """缓存查询集"""
        timeout_seconds = cls.CACHE_TIMEOUTS[timeout]
        cache.set(key, list(queryset.values()), timeout_seconds)
    
    @classmethod
    def get_cached_queryset(cls, key, model_class):
        """获取缓存的查询集"""
        cached_data = cache.get(key)
        if cached_data:
            return model_class.objects.filter(
                id__in=[item['id'] for item in cached_data]
            )
        return None

# ✅ DO: API缓存装饰器
def cache_api_response(timeout='medium', key_prefix='api'):
    """API响应缓存装饰器"""
    def decorator(view_func):
        def wrapper(request, *args, **kwargs):
            # 生成缓存键
            cache_key = CacheManager.get_cache_key(
                key_prefix, 
                request.path, 
                request.GET.urlencode(),
                *args
            )
            
            # 尝试从缓存获取
            cached_response = cache.get(cache_key)
            if cached_response:
                return JsonResponse(cached_response)
            
            # 执行视图函数
            response = view_func(request, *args, **kwargs)
            
            # 缓存响应
            if hasattr(response, 'data'):
                timeout_seconds = CacheManager.CACHE_TIMEOUTS[timeout]
                cache.set(cache_key, response.data, timeout_seconds)
            
            return response
        return wrapper
    return decorator
```

### **智能缓存失效**
```python
# ✅ DO: 智能缓存失效
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

class CacheInvalidator:
    """缓存失效管理器"""
    
    @staticmethod
    def invalidate_model_cache(model_name, obj_id=None):
        """失效模型相关缓存"""
        patterns = [
            f'{model_name}:*',
            f'api:{model_name}:*',
            f'list:{model_name}:*'
        ]
        
        if obj_id:
            patterns.extend([
                f'{model_name}:{obj_id}:*',
                f'detail:{model_name}:{obj_id}:*'
            ])
        
        for pattern in patterns:
            cache.delete_pattern(pattern)
    
    @staticmethod
    def invalidate_related_cache(model_instance):
        """失效相关模型缓存"""
        model_name = model_instance._meta.model_name
        
        # 失效自身缓存
        CacheInvalidator.invalidate_model_cache(model_name, model_instance.id)
        
        # 失效相关模型缓存
        if model_name == 'spu':
            CacheInvalidator.invalidate_model_cache('sku')
            CacheInvalidator.invalidate_model_cache('category')
        elif model_name == 'attribute':
            CacheInvalidator.invalidate_model_cache('spu')
            CacheInvalidator.invalidate_model_cache('sku')

# ✅ DO: 自动缓存失效信号
@receiver([post_save, post_delete], sender=SPU)
@receiver([post_save, post_delete], sender=SKU)
@receiver([post_save, post_delete], sender=Attribute)
def invalidate_cache_on_model_change(sender, instance, **kwargs):
    """模型变更时自动失效缓存"""
    CacheInvalidator.invalidate_related_cache(instance)
```

## **前端性能优化**

### **静态资源优化**
```python
# ✅ DO: 静态资源配置
# settings.py
STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.ManifestStaticFilesStorage'

# 启用Gzip压缩
MIDDLEWARE = [
    'django.middleware.gzip.GZipMiddleware',
    # ... 其他中间件
]

# 静态文件缓存
STATICFILES_FINDERS = [
    'django.contrib.staticfiles.finders.FileSystemFinder',
    'django.contrib.staticfiles.finders.AppDirectoriesFinder',
]
```

### **JavaScript优化**
```javascript
// ✅ DO: 防抖和节流
const Utils = {
    // 防抖函数
    debounce: function(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    },
    
    // 节流函数
    throttle: function(func, limit) {
        let inThrottle;
        return function() {
            const args = arguments;
            const context = this;
            if (!inThrottle) {
                func.apply(context, args);
                inThrottle = true;
                setTimeout(() => inThrottle = false, limit);
            }
        };
    },
    
    // 懒加载
    lazyLoad: function(selector, callback) {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    callback(entry.target);
                    observer.unobserve(entry.target);
                }
            });
        });
        
        document.querySelectorAll(selector).forEach(el => {
            observer.observe(el);
        });
    }
};

// ✅ DO: 搜索优化
const SearchOptimizer = {
    init: function() {
        const searchInput = document.getElementById('search-input');
        if (searchInput) {
            searchInput.addEventListener('input', 
                Utils.debounce(this.performSearch.bind(this), 300)
            );
        }
    },
    
    performSearch: function(event) {
        const query = event.target.value;
        if (query.length < 2) return;
        
        // 使用fetch API进行搜索
        fetch(`/api/search/?q=${encodeURIComponent(query)}`)
            .then(response => response.json())
            .then(data => this.displayResults(data))
            .catch(error => console.error('搜索失败:', error));
    },
    
    displayResults: function(data) {
        // 显示搜索结果
        const resultsContainer = document.getElementById('search-results');
        resultsContainer.innerHTML = data.results.map(item => 
            `<div class="search-result">${item.name}</div>`
        ).join('');
    }
};
```

## **监控和分析**

### **性能监控**
```python
# ✅ DO: 性能监控中间件
import time
import logging
from django.db import connection

logger = logging.getLogger('performance')

class PerformanceMonitoringMiddleware:
    """性能监控中间件"""
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        start_time = time.time()
        start_queries = len(connection.queries)
        
        response = self.get_response(request)
        
        end_time = time.time()
        end_queries = len(connection.queries)
        
        # 记录性能指标
        duration = end_time - start_time
        query_count = end_queries - start_queries
        
        if duration > 1.0 or query_count > 10:  # 慢请求阈值
            logger.warning(
                f'慢请求: {request.path} - '
                f'耗时: {duration:.2f}s, '
                f'查询数: {query_count}'
            )
        
        # 添加性能头
        response['X-Response-Time'] = f'{duration:.3f}s'
        response['X-Query-Count'] = str(query_count)
        
        return response
```

### **缓存监控**
```python
# ✅ DO: 缓存性能监控
class CacheMonitor:
    """缓存监控器"""
    
    @staticmethod
    def get_cache_stats():
        """获取缓存统计信息"""
        from django.core.cache import cache
        
        # Redis缓存信息
        if hasattr(cache, '_cache') and hasattr(cache._cache, '_client'):
            redis_client = cache._cache._client.get_client()
            info = redis_client.info()
            
            return {
                'used_memory': info.get('used_memory_human'),
                'connected_clients': info.get('connected_clients'),
                'keyspace_hits': info.get('keyspace_hits', 0),
                'keyspace_misses': info.get('keyspace_misses', 0),
                'hit_rate': info.get('keyspace_hits', 0) / 
                          max(info.get('keyspace_hits', 0) + info.get('keyspace_misses', 0), 1)
            }
        
        return {}
    
    @staticmethod
    def log_cache_performance():
        """记录缓存性能"""
        stats = CacheMonitor.get_cache_stats()
        logger.info(f'缓存性能: {stats}')
```

## **性能测试规范**

### **负载测试**
```python
# ✅ DO: 性能测试用例
from django.test import TestCase
from django.test.utils import override_settings
from django.core.cache import cache
import time

class PerformanceTestCase(TestCase):
    """性能测试基类"""
    
    def setUp(self):
        cache.clear()
    
    def assertResponseTime(self, response, max_time=1.0):
        """断言响应时间"""
        response_time = float(response.get('X-Response-Time', '0').rstrip('s'))
        self.assertLess(response_time, max_time, 
                       f'响应时间 {response_time}s 超过阈值 {max_time}s')
    
    def assertQueryCount(self, response, max_queries=10):
        """断言查询数量"""
        query_count = int(response.get('X-Query-Count', '0'))
        self.assertLess(query_count, max_queries,
                       f'查询数量 {query_count} 超过阈值 {max_queries}')

class SKUPerformanceTest(PerformanceTestCase):
    """SKU性能测试"""
    
    def test_sku_list_performance(self):
        """测试SKU列表性能"""
        response = self.client.get('/admin/products/sku/')
        self.assertEqual(response.status_code, 200)
        self.assertResponseTime(response, 0.5)
        self.assertQueryCount(response, 5)
    
    def test_sku_detail_performance(self):
        """测试SKU详情性能"""
        sku = SKU.objects.create(name='测试SKU')
        response = self.client.get(f'/admin/products/sku/{sku.id}/change/')
        self.assertEqual(response.status_code, 200)
        self.assertResponseTime(response, 0.3)
        self.assertQueryCount(response, 3)
```

---

遵循这些性能优化规范可以确保Flow项目在大数据量和高并发场景下的稳定运行。定期进行性能监控和优化是保持系统高性能的关键。
