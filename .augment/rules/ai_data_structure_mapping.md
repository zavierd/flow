---
type: "always_apply"
---

# AI数据结构映射规则

## 核心问题
AI总是无法确认AI解析后的数据格式，导致实际代码逻辑和JS代码中的变量使用错误。

## 解决方案
每次处理AI解析数据的逻辑代码时，都通过MCP查看数据库进行确认，同时定义变量对照规则。

## 真实数据结构映射 (基于实际数据库查询结果)

### 1. 原始数据结构 (raw_data)
```json
{
    "code": "T-H30A-20456-L/R",
    "Description": "开门高柜 (A) 2 door tall unit H.2040 D.560", 
    "Remarks": "/",
    "Ⅱ": "12,010",
    "Ⅲ": "13,150", 
    "Ⅳ": "15,130",
    "Ⅴ": "/"
}
```

### 2. AI解析结果结构 (ai_analysis) - 完整真实结构
```json
{
    "analysis_path": "representative_product_review",
    "review_reason": "代表产品需要人工审核",
    "service_status": "unknown",
    "confidence_score": 0.95,
    "dimension_check": {
        "reason": "尺寸不完整：缺少 width, height, depth",
        "confidence": {"depth": 0.0, "width": 0.0, "height": 0.0},
        "dimensions": {"depth": 0, "width": 0, "height": 0},
        "is_complete": false,
        "completeness_score": 0.0,
        "extraction_details": [],
        "missing_dimensions": ["width", "height", "depth"],
        "requires_ai_analysis": true
    },
    "ai_analysis_result": {
        "Ⅰ": "10,080",
        "Ⅱ": "12,010", 
        "Ⅲ": "13,150",
        "Ⅳ": "15,130",
        "Ⅴ": "/",
        "code": "T-H30A-20456-L/R",
        "_brand": "royana",
        "Remarks": "/",
        "Description": "开门高柜 (A) 2 door tall unit H.2040 D.560",
        "_ai_analyzed": true,
        "_ai_confidence": 0.95,
        "_original_raw_data": {
            "Ⅱ": "12,010",
            "Ⅲ": "13,150", 
            "Ⅳ": "15,130",
            "Ⅴ": "/",
            "code": "T-H30A-20456-L/R",
            "Remarks": "/",
            "Description": "开门高柜 (A) 2 door tall unit H.2040 D.560"
        },
        "_ai_analysis_result": {
            "备注": "2门高柜，A款设计",
            "宽度": 30,
            "深度": 56,
            "系列": "塔洛斯",
            "高度": 204,
            "产品描述": "塔洛斯系列开门高柜，宽度30cm，高度204cm，深度56cm，门板开启方向可选左/右",
            "产品编码": "T-H30A-20456-L/R",
            "开门方向": "L/R",
            "类型代码": "H",
            "配置代码": ""
        }
    },
    "intelligent_processing": {}
}
```

### 3. 审核队列摘要结构 (ai_summary)
```json
{
    "confidence": 0.0,
    "product_code": "T-HF60B-20456-L/R",
    "analysis_path": "similar_product_batch_review",
    "review_reason": "相似产品批量审核（参考: ）",
    "service_status": "unknown",
    "requires_attention": true,
    "dimension_completeness": 0.0
}
```

## 字段访问规则 (基于真实数据结构)

### 1. 原始数据访问
```python
# Python中访问原始数据
raw_data = row.raw_data
product_code = raw_data.get('code', '')
description = raw_data.get('Description', '')  # 注意大写D
remarks = raw_data.get('Remarks', '')
price_level_2 = raw_data.get('Ⅱ', '')
price_level_3 = raw_data.get('Ⅲ', '')
price_level_4 = raw_data.get('Ⅳ', '')
price_level_5 = raw_data.get('Ⅴ', '')
```

### 2. AI解析结果访问 (关键路径)
```python
# Python中访问AI解析结果 - 正确的嵌套路径
ai_analysis = row.ai_analysis
ai_result = ai_analysis.get('ai_analysis_result', {})
ai_processed_data = ai_result.get('_ai_analysis_result', {})

# 访问具体字段 - 使用中文字段名
product_name = ai_processed_data.get('产品描述', '')
product_code = ai_processed_data.get('产品编码', '')
series = ai_processed_data.get('系列', '')
type_code = ai_processed_data.get('类型代码', '')
width = ai_processed_data.get('宽度', 0)
height = ai_processed_data.get('高度', 0)
depth = ai_processed_data.get('深度', 0)
door_direction = ai_processed_data.get('开门方向', '')
config_code = ai_processed_data.get('配置代码', '')
remarks = ai_processed_data.get('备注', '')

# 访问置信度和元数据
confidence = ai_analysis.get('confidence_score', 0.0)
analysis_path = ai_analysis.get('analysis_path', '')
review_reason = ai_analysis.get('review_reason', '')
```

### 3. Django Admin预处理 (解决下划线字段访问问题)
```python
# 在Admin类的changeform_view中预处理
def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
    extra_context = extra_context or {}

    if object_id:
        obj = self.get_object(request, unquote(object_id))
        if obj:
            # 预处理AI分析结果，提取下划线开头的字段
            ai_processed_data = {}
            if obj.ai_analysis and 'ai_analysis_result' in obj.ai_analysis:
                ai_result = obj.ai_analysis['ai_analysis_result']
                if '_ai_analysis_result' in ai_result:
                    ai_processed_data = ai_result['_ai_analysis_result']

            extra_context.update({
                'ai_processed_data': ai_processed_data,  # 预处理后的AI数据
                'original_data': obj.raw_data,           # 原始数据
                'ai_confidence': obj.ai_analysis.get('confidence_score', 0.0),
                'analysis_path': obj.ai_analysis.get('analysis_path', ''),
            })

    return super().changeform_view(request, object_id, form_url, extra_context)
```

### 4. JavaScript中访问 (模板中使用预处理数据)
```javascript
// HTML表单字段名 -> 中文字段名映射
const fieldMapping = {
    'product-name': '产品描述',      // 注意：产品名称对应AI解析的"产品描述"字段
    'product-code': '产品编码',
    'product-series': '系列',
    'type-code': '类型代码',
    'door-direction': '开门方向',
    'config-code': '配置代码',
    'remarks': '备注',
    'product-width': '宽度',
    'product-height': '高度',
    'product-depth': '深度'
};

// 收集表单数据
const correctedData = {};
document.querySelectorAll('.correction-input').forEach(input => {
    const htmlFieldName = input.name;
    const chineseFieldName = fieldMapping[htmlFieldName] || htmlFieldName;
    const value = input.value;

    correctedData[chineseFieldName] = value;
});
```

### 5. 模板中显示AI数据
```html
<!-- 使用预处理后的数据，避免下划线字段访问问题 -->
<div class="ai-value">{{ ai_processed_data.产品描述|default:"-" }}</div>
<div class="ai-value">{{ ai_processed_data.产品编码|default:"-" }}</div>
<div class="ai-value">{{ ai_processed_data.宽度|default:0 }}</div>
<div class="ai-value">{{ ai_processed_data.高度|default:0 }}</div>
<div class="ai-value">{{ ai_processed_data.深度|default:0 }}</div>

<!-- 原始数据访问 -->
<div class="original-value">{{ original_data.Description|default:"-" }}</div>
<div class="original-value">{{ original_data.code|default:"-" }}</div>
<div class="original-value">{{ original_data.Remarks|default:"-" }}</div>
```

## 重要注意事项

1. **Django模板限制**: 不能直接访问以下划线开头的字段，必须在Admin类中预处理
2. **字段名大小写**: 原始数据中的`Description`是大写D，`Remarks`也是大写R
3. **嵌套结构**: AI解析结果在`ai_analysis.ai_analysis_result._ai_analysis_result`中
4. **空值处理**: 始终使用`.get()`方法并提供默认值
5. **数据类型**: 尺寸字段是数字类型(int)，不是字符串
6. **字段映射**: 产品名称在AI解析中叫"产品描述"，不是"产品名称"
7. **置信度字段**: 在`ai_analysis.confidence_score`中，不是`ai_confidence`

## 验证方法

每次修改相关代码前，必须执行：
```sql
-- 查看真实数据结构
SELECT
    id,
    raw_data,
    ai_analysis->'ai_analysis_result'->'_ai_analysis_result' as ai_processed_data,
    ai_analysis->'confidence_score' as confidence,
    ai_summary
FROM ai_import_row_data
WHERE ai_analysis IS NOT NULL
  AND ai_analysis->'ai_analysis_result'->'_ai_analysis_result' IS NOT NULL
LIMIT 1;
```

## 数据流完整路径

1. **Excel原始数据** → `raw_data` (JSON)
2. **AI分析处理** → `ai_analysis.ai_analysis_result._ai_analysis_result` (JSON)
3. **Admin预处理** → `ai_processed_data` (模板变量)
4. **HTML表单** → 连字符字段名 (`product-name`, `product-code`)
5. **JavaScript收集** → 中文字段名 (`产品描述`, `产品编码`)
6. **后端处理** → 数据库模型字段 (`name`, `code`)

## 常见错误避免

❌ **错误做法**:
```python
# 错误：直接访问下划线字段
ai_data = obj.ai_analysis['_ai_analysis_result']  # 会失败

# 错误：字段名大小写错误
description = raw_data.get('description')  # 应该是 'Description'

# 错误：错误的嵌套路径
ai_data = obj.ai_analysis['ai_analysis_result']  # 缺少 '_ai_analysis_result'
```

✅ **正确做法**:
```python
# 正确：完整的嵌套路径
ai_result = obj.ai_analysis.get('ai_analysis_result', {})
ai_data = ai_result.get('_ai_analysis_result', {})

# 正确：字段名大小写
description = raw_data.get('Description', '')

# 正确：在Admin中预处理
extra_context['ai_processed_data'] = ai_data
```
