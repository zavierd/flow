# AI数据结构映射规则

## 核心问题
Django模板无法直接访问下划线开头的字段，需要在Admin中预处理AI解析数据。

## 解决方案
在Admin的`changeform_view`中预处理数据：
```python
def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
    extra_context = extra_context or {}
    if object_id:
        obj = self.get_object(request, object_id)
        if obj and hasattr(obj, '_ai_analysis_result'):
            extra_context['ai_processed_data'] = obj._ai_analysis_result
    return super().changeform_view(request, object_id, form_url, extra_context)
```

## 数据结构示例

### 原始数据
```json
{
    "code": "T-H30A-20456-L/R",
    "Description": "开门高柜 (A) 2 door tall unit H.2040 D.560"
}
```

### AI解析结果
```json
{
    "宽度": 30,
    "深度": 56,
    "高度": 204,
    "产品描述": "塔洛斯系列开门高柜..."
}
```

## 模板使用
```html
<!-- AI解析数据 -->
<div>{{ ai_processed_data.产品描述|default:"-" }}</div>
<div>{{ ai_processed_data.宽度|default:0 }}</div>

<!-- 原始数据 -->
<div>{{ original_data.Description|default:"-" }}</div>
```

## 注意事项
- Django模板无法直接访问下划线开头的字段
- 原始数据字段名区分大小写（如`Description`）
- AI数据需要在Admin中预处理后才能在模板中使用
