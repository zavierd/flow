---
type: "always_apply"
---

# Flow 产品模块开发规范

## **模块架构原则**
- **领域驱动设计**：按业务领域组织代码结构
- **单一职责**：每个模块只负责一个业务领域
- **松耦合高内聚**：模块间通过明确接口交互
- **可测试性**：所有业务逻辑都可以独立测试

## **核心业务模块**

### **SPU (Standard Product Unit) 模块**
```python
# models/spu_models.py
class SPU(BaseModel):
    """标准产品单元 - 产品的抽象定义"""
    name = models.CharField('产品名称', max_length=200)
    code = models.CharField('产品编码', max_length=100, unique=True)
    category = models.ForeignKey('Category', on_delete=models.PROTECT)
    brand = models.ForeignKey('Brand', on_delete=models.PROTECT)
    description = models.TextField('产品描述', blank=True)
    
    # 可配置属性 - 用于生成SKU
    configurable_attributes = models.ManyToManyField(
        'Attribute', 
        through='SPUAttribute',
        verbose_name='可配置属性'
    )
    
    class Meta:
        verbose_name = 'SPU产品'
        verbose_name_plural = 'SPU产品管理'
        
    def get_sku_count(self):
        """获取SKU数量"""
        return self.sku_set.count()
        
    def generate_sku_combinations(self):
        """生成所有可能的SKU组合"""
        # 简单的组合生成逻辑
        pass
```

### **SKU (Stock Keeping Unit) 模块**
```python
# models/sku_models.py
class SKU(BaseModel):
    """库存保持单元 - 具体的可销售产品"""
    spu = models.ForeignKey('SPU', on_delete=models.CASCADE)
    name = models.CharField('SKU名称', max_length=200)
    code = models.CharField('SKU编码', max_length=100, unique=True)
    
    # 价格信息
    base_price = models.DecimalField('基础价格', max_digits=10, decimal_places=2)
    cost_price = models.DecimalField('成本价格', max_digits=10, decimal_places=2)
    
    # 库存信息
    stock = models.PositiveIntegerField('库存数量', default=0)
    min_stock = models.PositiveIntegerField('最小库存', default=0)
    
    # SKU特定属性值
    attribute_values = models.ManyToManyField(
        'AttributeValue',
        through='SKUAttributeValue',
        verbose_name='属性值'
    )
    
    class Meta:
        verbose_name = 'SKU产品'
        verbose_name_plural = 'SKU产品管理'
        
    def get_attribute_display(self):
        """获取属性显示字符串"""
        values = self.attribute_values.select_related('attribute')
        return ' | '.join([f"{v.attribute.name}: {v.value}" for v in values])
        
    def calculate_final_price(self):
        """计算最终价格（含规则）"""
        # 价格计算逻辑
        return self.base_price
```

### **分类管理模块**
```python
# models/category_models.py
from mptt.models import MPTTModel, TreeForeignKey

class Category(MPTTModel, BaseModel):
    """产品分类 - 树形结构"""
    name = models.CharField('分类名称', max_length=100)
    code = models.CharField('分类编码', max_length=50, unique=True)
    parent = TreeForeignKey(
        'self', 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        verbose_name='父分类'
    )
    
    # 分类属性模板
    attribute_template = models.ManyToManyField(
        'Attribute',
        blank=True,
        verbose_name='属性模板'
    )
    
    class MPTTMeta:
        order_insertion_by = ['name']
        
    class Meta:
        verbose_name = '产品分类'
        verbose_name_plural = '产品分类管理'
        
    def get_full_path(self):
        """获取完整分类路径"""
        return ' > '.join([cat.name for cat in self.get_ancestors(include_self=True)])
        
    def get_products_count(self):
        """获取该分类下的产品数量"""
        return SPU.objects.filter(category__in=self.get_descendants(include_self=True)).count()
```

### **属性管理模块**
```python
# models/attribute_models.py
class Attribute(BaseModel):
    """产品属性定义"""
    name = models.CharField('属性名称', max_length=100)
    code = models.CharField('属性编码', max_length=50, unique=True)
    
    ATTRIBUTE_TYPES = [
        ('text', '文本'),
        ('number', '数字'),
        ('select', '单选'),
        ('multi_select', '多选'),
        ('boolean', '布尔值'),
        ('date', '日期'),
    ]
    attribute_type = models.CharField('属性类型', max_length=20, choices=ATTRIBUTE_TYPES)
    
    # 属性配置
    is_required = models.BooleanField('是否必填', default=False)
    is_variant = models.BooleanField('是否规格属性', default=False)  # 用于生成SKU
    
    class Meta:
        verbose_name = '产品属性'
        verbose_name_plural = '产品属性管理'

class AttributeValue(BaseModel):
    """属性值"""
    attribute = models.ForeignKey('Attribute', on_delete=models.CASCADE)
    value = models.CharField('属性值', max_length=200)
    display_order = models.PositiveIntegerField('显示顺序', default=0)
    
    class Meta:
        verbose_name = '属性值'
        verbose_name_plural = '属性值管理'
        unique_together = ['attribute', 'value']
```

## **导入系统模块**

### **导入任务管理**
```python
# models/import_models.py
class ImportTask(BaseModel):
    """导入任务"""
    name = models.CharField('任务名称', max_length=200)
    file_path = models.CharField('文件路径', max_length=500)
    
    STATUS_CHOICES = [
        ('pending', '等待中'),
        ('processing', '处理中'),
        ('completed', '已完成'),
        ('failed', '失败'),
    ]
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # 统计信息
    total_rows = models.PositiveIntegerField('总行数', default=0)
    processed_rows = models.PositiveIntegerField('已处理行数', default=0)
    success_rows = models.PositiveIntegerField('成功行数', default=0)
    error_rows = models.PositiveIntegerField('错误行数', default=0)
    
    # AI增强配置
    use_ai_enhancement = models.BooleanField('使用AI增强', default=True)
    ai_confidence_threshold = models.FloatField('AI置信度阈值', default=0.8)
    
    class Meta:
        verbose_name = '导入任务'
        verbose_name_plural = '导入任务管理'
        
    def get_progress_percentage(self):
        """获取进度百分比"""
        if self.total_rows == 0:
            return 0
        return round((self.processed_rows / self.total_rows) * 100, 2)
```

### **导入服务层**
```python
# services/import_service.py
class ImportService:
    """导入服务 - 统一的导入处理逻辑"""
    
    def __init__(self, task_id):
        self.task = ImportTask.objects.get(id=task_id)
        self.ai_service = AIAnalysisService() if self.task.use_ai_enhancement else None
    
    def process_import(self):
        """处理导入任务"""
        try:
            self.task.status = 'processing'
            self.task.save()
            
            # 读取文件
            data = self.read_file()
            self.task.total_rows = len(data)
            self.task.save()
            
            # 逐行处理
            for row_index, row_data in enumerate(data):
                self.process_row(row_index, row_data)
                
            self.task.status = 'completed'
            
        except Exception as e:
            self.task.status = 'failed'
            self.task.error_message = str(e)
        finally:
            self.task.save()
    
    def process_row(self, row_index, row_data):
        """处理单行数据"""
        try:
            # 数据清理
            cleaned_data = self.clean_data(row_data)
            
            # AI增强处理
            if self.ai_service:
                enhanced_data = self.ai_service.enhance_data(cleaned_data)
            else:
                enhanced_data = cleaned_data
            
            # 创建产品
            self.create_product(enhanced_data)
            
            self.task.success_rows += 1
            
        except Exception as e:
            # 记录错误
            ImportError.objects.create(
                task=self.task,
                row_index=row_index,
                error_message=str(e),
                row_data=row_data
            )
            self.task.error_rows += 1
        
        self.task.processed_rows += 1
        if self.task.processed_rows % 10 == 0:  # 每10行保存一次
            self.task.save()
```

## **AI增强模块** (V3智能批量分析系统)

### **AI分析服务架构**
```python
# services/ai_analysis_service.py
class AIAnalysisService:
    """AI分析服务 - V3智能批量分析系统"""

    def __init__(self, use_rag=True, enable_learning=True):
        self.deepseek_service = DeepSeekService()
        self.rag_service = RAGKnowledgeService() if use_rag else None
        self.ai_analyzer = AIProductAnalyzer()
        self.config = {
            'use_rag': use_rag,
            'enable_learning': enable_learning,
            'batch_size': 10,
            'similarity_threshold': 0.8  # V3批量分析相似度阈值
        }

    def analyze_product_code(self, input_code: str, description: str = '',
                           context: Dict[str, Any] = None) -> Dict[str, Any]:
        """智能产品编码分析 - 支持RAG知识库和学习反馈"""
        try:
            # 1. 预处理输入数据
            processed_input = self._preprocess_input(input_code, description, context)

            # 2. 检索相关知识 (RAG)
            knowledge_context = self._retrieve_knowledge(processed_input) if self.rag_service else {}

            # 3. 调用AI模型分析
            ai_response = self.ai_analyzer.analyze_product_code(
                input_code, description, context
            )

            # 4. 计算置信度
            confidence = self._calculate_confidence(ai_response, knowledge_context)

            return {
                'success': True,
                'input_code': input_code,
                'analysis_result': ai_response,
                'confidence_score': confidence,
                'knowledge_used': bool(knowledge_context)
            }

        except Exception as e:
            logger.error(f"AI分析失败: {str(e)}")
            return {'success': False, 'error': str(e), 'input_code': input_code}

# services/import_system_v3/orchestrator_v3.py
class ImportOrchestratorV3:
    """V3导入系统主编排器 - 87.5% AI请求优化"""

    def process_batch_with_similarity_analysis(self, data_rows: List[Dict]) -> Dict:
        """
        V3智能批量分析 - 核心优化功能

        Features:
        - 相似性分析算法 (SequenceMatcher, 0.8阈值)
        - 代表产品分析策略 (每组只分析1个代表产品)
        - 批量审核队列生成 (相似产品直接进入审核)
        - 实时优化率监控 (87.5% AI请求节省)
        """
        from difflib import SequenceMatcher

        groups = []
        processed_indices = set()
        ai_requests = 0

        # 1. 相似性分析和分组
        for i, row in enumerate(data_rows):
            if i in processed_indices:
                continue

            group = {
                'representative': row,
                'representative_index': i,
                'similar_items': [],
                'similar_indices': []
            }

            # 查找相似产品
            for j, other_row in enumerate(data_rows[i+1:], i+1):
                if j in processed_indices:
                    continue

                similarity = SequenceMatcher(
                    None,
                    row.get('产品描述', ''),
                    other_row.get('产品描述', '')
                ).ratio()

                if similarity >= 0.8:  # 相似度阈值
                    group['similar_items'].append(other_row)
                    group['similar_indices'].append(j)
                    processed_indices.add(j)

            groups.append(group)
            processed_indices.add(i)

        # 2. 只对代表产品进行AI分析
        for group in groups:
            # AI分析代表产品
            ai_result = self.ai_analyzer.analyze_product_code(
                group['representative'].get('产品编码', ''),
                group['representative'].get('产品描述', '')
            )
            ai_requests += 1

            # 创建代表产品的审核记录
            self._create_review_queue_entry(group['representative'], ai_result, is_representative=True)

            # 相似产品直接进入审核队列，引用代表产品分析
            for similar_item in group['similar_items']:
                self._create_review_queue_entry(
                    similar_item,
                    ai_result,
                    is_representative=False,
                    reference_code=group['representative'].get('产品编码', '')
                )

        # 3. 计算优化效果
        total_items = len(data_rows)
        optimization_rate = ((total_items - ai_requests) / total_items) * 100

        return {
            'total_items': total_items,
            'ai_requests': ai_requests,
            'optimization_rate': optimization_rate,
            'groups_created': len(groups),
            'processing_time': time.time() - start_time
        }
```

## **服务层架构**

### **服务层组织**
```
products/services/
├── __init__.py
├── base_service.py          # 基础服务类
├── import_service.py        # 导入服务
├── ai_analysis_service.py   # AI分析服务
├── pricing_service.py       # 价格计算服务
├── inventory_service.py     # 库存管理服务
└── notification_service.py  # 通知服务
```

### **基础服务类**
```python
# services/base_service.py
class BaseService:
    """基础服务类 - 提供通用功能"""
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def log_operation(self, operation, data=None):
        """记录操作日志"""
        self.logger.info(f"执行操作: {operation}", extra={'data': data})
    
    def handle_error(self, error, context=None):
        """统一错误处理"""
        self.logger.error(f"操作失败: {error}", extra={'context': context})
        # 可以添加错误通知、监控等逻辑
    
    def validate_data(self, data, schema):
        """数据验证"""
        # 使用jsonschema或其他验证库
        pass
```

## **任务队列模块**

### **Celery任务组织**
```python
# tasks/import_tasks.py
from celery import shared_task
from .base_task import BaseTask

class ImportTask(BaseTask):
    """导入任务基类"""
    
    def on_failure(self, exc, task_id, args, kwargs, einfo):
        """任务失败处理"""
        super().on_failure(exc, task_id, args, kwargs, einfo)
        # 发送失败通知
        self.send_failure_notification(exc, task_id)

@shared_task(base=ImportTask, bind=True)
def process_async_import(self, task_id):
    """异步处理导入任务"""
    try:
        service = ImportService(task_id)
        service.process_import()
    except Exception as exc:
        self.retry(exc=exc, countdown=60, max_retries=3)

@shared_task(base=ImportTask, bind=True)
def process_import_row(self, task_id, row_index, row_data):
    """处理单行导入数据"""
    service = ImportService(task_id)
    service.process_row(row_index, row_data)
```

## **测试规范**

### **单元测试**
```python
# tests/test_spu_model.py
class SPUModelTest(TestCase):
    """SPU模型测试"""
    
    def setUp(self):
        self.category = Category.objects.create(name='测试分类', code='test')
        self.brand = Brand.objects.create(name='测试品牌', code='test')
    
    def test_spu_creation(self):
        """测试SPU创建"""
        spu = SPU.objects.create(
            name='测试产品',
            code='TEST001',
            category=self.category,
            brand=self.brand
        )
        
        self.assertEqual(spu.name, '测试产品')
        self.assertEqual(spu.code, 'TEST001')
        self.assertEqual(spu.get_sku_count(), 0)
    
    def test_sku_generation(self):
        """测试SKU生成"""
        # SKU生成逻辑测试
        pass
```

### **集成测试**
```python
# tests/test_import_integration.py
class ImportIntegrationTest(TestCase):
    """导入功能集成测试"""
    
    def test_complete_import_flow(self):
        """测试完整导入流程"""
        # 创建测试文件
        test_file = self.create_test_file()
        
        # 创建导入任务
        task = ImportTask.objects.create(
            name='测试导入',
            file_path=test_file
        )
        
        # 执行导入
        service = ImportService(task.id)
        service.process_import()
        
        # 验证结果
        task.refresh_from_db()
        self.assertEqual(task.status, 'completed')
        self.assertGreater(task.success_rows, 0)
```

## **API设计规范**

### **RESTful API**
```python
# views/api_viewsets.py
class SPUViewSet(viewsets.ModelViewSet):
    """SPU API视图集"""
    queryset = SPU.objects.all()
    serializer_class = SPUSerializer
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['category', 'brand', 'is_active']
    search_fields = ['name', 'code', 'description']
    ordering_fields = ['name', 'created_at']
    
    def get_queryset(self):
        """优化查询"""
        return super().get_queryset().select_related(
            'category', 'brand'
        ).prefetch_related('sku_set')
    
    @action(detail=True, methods=['post'])
    def generate_skus(self, request, pk=None):
        """生成SKU"""
        spu = self.get_object()
        # SKU生成逻辑
        return Response({'message': 'SKU生成成功'})
```

## **数据库优化规范**

### **索引策略**
```python
# models/base.py
class BaseModel(models.Model):
    """基础模型 - 包含通用字段和索引"""
    created_at = models.DateTimeField('创建时间', auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True, db_index=True)
    is_active = models.BooleanField('是否激活', default=True, db_index=True)

    class Meta:
        abstract = True
        indexes = [
            models.Index(fields=['created_at', 'is_active']),
            models.Index(fields=['updated_at', 'is_active']),
        ]
```

### **查询优化**
```python
# 使用select_related和prefetch_related
def get_optimized_spus():
    return SPU.objects.select_related(
        'category', 'brand'
    ).prefetch_related(
        'sku_set__attribute_values__attribute',
        'configurable_attributes'
    ).annotate(
        sku_count=Count('sku_set'),
        avg_price=Avg('sku_set__base_price')
    )
```

## **缓存策略规范**

### **模型缓存**
```python
# utils/cache_utils.py
from django.core.cache import cache
from django.conf import settings

class ModelCacheManager:
    """模型缓存管理器"""

    @staticmethod
    def get_cache_key(model_name, obj_id):
        return f"{model_name}:{obj_id}"

    @staticmethod
    def cache_model(obj, timeout=3600):
        """缓存模型实例"""
        key = ModelCacheManager.get_cache_key(
            obj._meta.label_lower, obj.pk
        )
        cache.set(key, obj, timeout)

    @staticmethod
    def get_cached_model(model_class, obj_id):
        """获取缓存的模型实例"""
        key = ModelCacheManager.get_cache_key(
            model_class._meta.label_lower, obj_id
        )
        return cache.get(key)
```

## **监控和日志规范**

### **业务日志**
```python
# utils/logging_utils.py
import logging
from django.contrib.auth.models import User

class BusinessLogger:
    """业务日志记录器"""

    def __init__(self, module_name):
        self.logger = logging.getLogger(f'business.{module_name}')

    def log_import_start(self, task_id, user_id):
        """记录导入开始"""
        self.logger.info(
            f"导入任务开始",
            extra={
                'task_id': task_id,
                'user_id': user_id,
                'action': 'import_start'
            }
        )

    def log_product_created(self, product_id, user_id):
        """记录产品创建"""
        self.logger.info(
            f"产品创建成功",
            extra={
                'product_id': product_id,
                'user_id': user_id,
                'action': 'product_created'
            }
        )
```

## **模块化引用管理规范**

### **避免重复内容的最佳实践**
```python
# ❌ 错误做法：多处重复引用
# 主模板
<script src="{% static 'admin/js/ai_correction_system.js' %}"></script>
{% include "includes/javascript_functions.html" %}

# include文件
<script src="{% static 'admin/js/product_code_parser.js' %}"></script>
<script>/* 更多JS代码 */</script>
```

```python
# ✅ 正确做法：统一引用管理
# 主模板
{% include "includes/javascript_functions.html" %}

# include文件 - 统一管理所有JS资源
<script src="{% static 'admin/js/product_code_parser.js' %}"></script>
<script src="{% static 'admin/js/ai_correction_system.js' %}"></script>
<script>/* 页面特定代码 */</script>
```

### **CSS类名冲突避免**
```css
/* ❌ 错误：重复类名导致样式冲突 */
.correction-toolbar { /* 标题工具栏 */ }
.correction-toolbar { /* 操作工具栏 - 冲突！ */ }

/* ✅ 正确：语义化类名避免冲突 */
.correction-toolbar { /* 标题工具栏 */ }
.correction-actions-toolbar { /* 操作工具栏 */ }
```

### **响应式网格布局规范**
```css
/* ❌ 错误：固定像素值导致溢出 */
.correction-grid {
    grid-template-columns: 1fr 120px 1fr; /* 固定120px可能溢出 */
}

/* ✅ 正确：响应式设计防止溢出 */
.correction-grid {
    grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
    max-width: 100%;
    overflow: hidden;
}
```

### **模块化引用检查清单**
- [ ] 确保JavaScript文件只在一个地方引用
- [ ] 检查CSS类名是否有重复定义
- [ ] 使用语义化命名避免冲突
- [ ] 网格布局使用minmax()而非固定值
- [ ] 添加overflow: hidden防止内容溢出
- [ ] 测试不同屏幕尺寸的响应式效果

---

**记住：模块化设计让代码更易维护，业务逻辑更清晰，但要避免重复引用和命名冲突**
