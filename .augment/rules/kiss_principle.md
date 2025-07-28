---
description: 遵循KISS原则(Keep It Simple, Stupid)，保持代码简单、直观、易维护
globs: **/*.py, **/*.js, **/*.html, **/*.css
alwaysApply: true
---

# KISS原则 (Keep It Simple, Stupid)

## **核心理念**
- **简单胜过复杂**：优先选择简单、直观的解决方案
- **可读性第一**：代码应该像文档一样易读
- **避免过度设计**：不要为了未来可能的需求而增加复杂性
- **一次只做一件事**：每个函数、类、模块都应该有单一、明确的职责

## **代码实现规范**

### **函数设计**
```python
# ✅ DO: 简单、直观的函数
def calculate_price(base_price, discount_rate):
    """计算折扣后价格"""
    return base_price * (1 - discount_rate)

# ❌ DON'T: 过度复杂的函数
def calculate_price_with_complex_logic(base_price, discount_rate, user_level, 
                                     seasonal_factor, bulk_discount, loyalty_points):
    """一个函数处理太多逻辑"""
    # 50行复杂计算逻辑...
```

### **类设计**
```python
# ✅ DO: 职责单一的类
class PriceCalculator:
    """专门负责价格计算"""
    def calculate_discount_price(self, price, discount):
        return price * (1 - discount)

# ❌ DON'T: 职责混乱的类
class ProductManager:
    """既管理产品，又计算价格，还处理库存，还发送邮件..."""
    def calculate_price(self): pass
    def update_inventory(self): pass
    def send_notification(self): pass
    def generate_report(self): pass
```

### **变量命名**
```python
# ✅ DO: 简单明了的命名
user_name = "张三"
total_price = 100.0
is_active = True

# ❌ DON'T: 过度复杂的命名
user_personal_identification_name_string = "张三"
calculated_total_final_price_amount = 100.0
user_account_activation_status_boolean_flag = True
```

## **Django开发规范**

### **视图函数**
```python
# ✅ DO: 简单的视图函数
def product_list(request):
    """产品列表页面"""
    products = Product.objects.filter(is_active=True)
    return render(request, 'products/list.html', {'products': products})

# ❌ DON'T: 复杂的视图函数
def product_list_with_everything(request):
    """一个视图处理所有逻辑"""
    # 50行查询逻辑
    # 30行权限检查
    # 20行数据处理
    # 15行缓存逻辑
    # ...
```

### **模型设计**
```python
# ✅ DO: 简单的模型
class Product(models.Model):
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)

# ❌ DON'T: 过度复杂的模型
class Product(models.Model):
    # 50个字段，复杂的关系，多层继承...
```

### **模板设计**
```html
<!-- ✅ DO: 简单的模板 -->
<div class="product-card">
    <h3>{{ product.name }}</h3>
    <p>价格: {{ product.price }}</p>
</div>

<!-- ❌ DON'T: 复杂的模板逻辑 -->
<div class="product-card">
    {% if user.is_authenticated and user.profile.level > 2 and product.category.is_premium %}
        {% for discount in product.discounts.all %}
            {% if discount.is_valid and discount.user_eligible %}
                <!-- 复杂的嵌套逻辑... -->
            {% endif %}
        {% endfor %}
    {% endif %}
</div>
```

## **JavaScript/前端规范**

### **函数设计**
```javascript
// ✅ DO: 简单的函数
function showMessage(text) {
    alert(text);
}

// ❌ DON'T: 过度复杂的函数
function showMessageWithComplexLogic(text, type, duration, position, animation, callback) {
    // 100行复杂逻辑...
}
```

### **DOM操作**
```javascript
// ✅ DO: 直接的DOM操作
document.getElementById('submit-btn').addEventListener('click', function() {
    submitForm();
});

// ❌ DON'T: 过度抽象的DOM操作
const DOMManager = {
    eventHandlers: {},
    bindEvent: function(selector, event, handler, options) {
        // 复杂的事件绑定逻辑...
    }
};
```

## **数据库查询规范**

### **简单查询**
```python
# ✅ DO: 直接的查询
products = Product.objects.filter(is_active=True)
user_products = Product.objects.filter(user=request.user)

# ❌ DON'T: 过度复杂的查询构建器
class QueryBuilder:
    def __init__(self):
        self.filters = []
        self.joins = []
        self.conditions = []
    
    def add_filter(self, field, operator, value):
        # 复杂的查询构建逻辑...
```

## **错误处理规范**

### **简单的错误处理**
```python
# ✅ DO: 直接的错误处理
try:
    product = Product.objects.get(id=product_id)
except Product.DoesNotExist:
    return HttpResponse("产品不存在", status=404)

# ❌ DON'T: 过度复杂的错误处理
class ErrorHandler:
    def __init__(self):
        self.error_types = {}
        self.handlers = {}
        self.fallbacks = {}
    
    def handle_error(self, error, context, options):
        # 50行错误处理逻辑...
```

## **配置管理规范**

### **简单的配置**
```python
# ✅ DO: 直接的配置
DEBUG = True
DATABASE_URL = 'postgresql://localhost/mydb'
CACHE_TIMEOUT = 300

# ❌ DON'T: 过度复杂的配置系统
class ConfigManager:
    def __init__(self):
        self.config_sources = []
        self.processors = []
        self.validators = []
    
    def get_config(self, key, default=None, processor=None):
        # 复杂的配置获取逻辑...
```

## **测试规范**

### **简单的测试**
```python
# ✅ DO: 直接的测试
def test_product_creation():
    product = Product.objects.create(name="测试产品", price=100)
    assert product.name == "测试产品"
    assert product.price == 100

# ❌ DON'T: 过度复杂的测试框架
class TestFramework:
    def __init__(self):
        self.test_runners = []
        self.fixtures = {}
        self.mocks = {}
    
    def run_test_suite(self, suite, options):
        # 复杂的测试运行逻辑...
```

## **重构指导原则**

### **识别复杂性信号**
- **函数超过20行**：考虑拆分
- **类超过200行**：考虑拆分职责
- **嵌套超过3层**：考虑提取函数
- **参数超过5个**：考虑使用对象或字典
- **重复代码**：提取公共函数

### **简化策略**
1. **提取函数**：将复杂逻辑拆分为小函数
2. **使用内置功能**：优先使用Django/Python内置功能
3. **删除无用代码**：定期清理未使用的代码
4. **合并相似逻辑**：避免重复实现
5. **使用标准模式**：遵循Django最佳实践

## **代码审查清单**

### **简单性检查**
- [ ] 函数职责单一且明确
- [ ] 变量命名直观易懂
- [ ] 逻辑流程清晰
- [ ] 没有不必要的抽象
- [ ] 代码可以快速理解

### **可维护性检查**
- [ ] 新人能快速上手
- [ ] 修改不会影响其他功能
- [ ] 测试简单直接
- [ ] 文档简洁明了

## **常见反模式**

### **过度工程化**
```python
# ❌ DON'T: 为简单需求创建复杂架构
class AbstractFactoryPatternForSimpleCreation:
    def create_abstract_factory(self):
        return ConcreteFactoryImplementation()

# ✅ DO: 直接创建对象
def create_product(name, price):
    return Product(name=name, price=price)
```

### **过度抽象**
```python
# ❌ DON'T: 不必要的抽象层
class DataAccessLayer:
    def get_entity_by_identifier(self, entity_type, identifier):
        # 复杂的通用查询逻辑...

# ✅ DO: 直接的数据访问
def get_product_by_id(product_id):
    return Product.objects.get(id=product_id)
```

## **团队协作**

### **代码评审重点**
- **简单性**：代码是否足够简单？
- **可读性**：新人能否快速理解？
- **必要性**：每行代码都有存在的必要吗？
- **直观性**：逻辑是否符合直觉？

### **重构建议**
- **小步快跑**：每次只改进一个小问题
- **保持功能不变**：重构不改变外部行为
- **测试保护**：重构前确保有足够测试
- **团队讨论**：复杂重构需要团队讨论

---

**记住：最好的代码是简单、直观、易于理解和维护的代码。复杂性是软件开发的敌人，简单性是我们的朋友。**
