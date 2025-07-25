# 品牌提示词管理系统

## 📋 概述

品牌提示词管理系统是一个专门用于管理不同品牌AI分析提示词的模块化系统。它支持多品牌、多系列的产品编码分析，为每个品牌提供定制化的AI分析规则。

## 🏗️ 系统架构

```
brand_prompts/
├── __init__.py              # 模块入口
├── prompt_manager.py        # 提示词管理器核心
├── royana_prompts.py        # ROYANA品牌提示词
├── novo_prompts.py          # NOVO系列提示词
├── talos_prompts.py         # TALOS系列提示词
├── luna_prompts.py          # LUNA系列提示词
├── hera_prompts.py          # HERA系列提示词
└── README.md               # 本文档
```

## 🎯 支持的品牌

| 品牌代码 | 品牌名称 | 特色 | 系列数量 |
|---------|---------|------|---------|
| `royana` | 罗亚纳整木定制 | 完整的五系列支持 | 5个系列 |
| `novo` | 诺沃系列 | 简约现代设计 | 1个系列 |
| `talos` | 塔洛斯系列 | 高端精工品质 | 1个系列 |
| `luna` | 月亮女神系列 | 智能化功能（自弹、电动） | 1个系列 |
| `hera` | 赫拉系列 | 奢华定制服务 | 1个系列 |

## 🚀 使用方法

### 基本使用

```python
from products.services.import_system_v3.brand_prompts.prompt_manager import prompt_manager

# 获取品牌提示词模板
template = prompt_manager.get_prompt_template('royana')

# 获取品牌信息
brand_info = prompt_manager.get_brand_info('novo')

# 获取所有可用品牌
brands = prompt_manager.get_available_brands()
```

### 在AI分析器中使用

```python
from products.services.import_system_v3.ai_product_analyzer import AIProductAnalyzer

# 创建特定品牌的分析器
analyzer = AIProductAnalyzer('novo')

# 分析产品（自动使用对应品牌的提示词）
result = analyzer.analyze_single_product({
    'Description': 'NOVO系列底柜',
    'code': 'N-U30-7256-L/R'
})
```

## 📝 提示词文件结构

每个品牌的提示词文件都遵循统一的结构：

```python
BRAND_PROMPTS = {
    "brand_name": "品牌中文名称",
    "brand_code": "品牌代码",
    "description": "品牌描述",
    
    # 产品系列列表
    "series_list": ["系列1", "系列2"],
    
    # 系列代码映射
    "series_mapping": {
        "N": "NOVO",
        "T": "TALOS"
    },
    
    # 柜体类型映射
    "cabinet_types": {
        "U": "底柜",
        "H": "高柜"
    },
    
    # 解析规则
    "parsing_rules": {
        "series_position": "编码位置说明",
        "width_extraction": "宽度提取规则"
    },
    
    # 特殊规则
    "special_rules": [
        "规则1",
        "规则2"
    ],
    
    # 主要提示词模板
    "main_template": """
    完整的AI分析提示词内容...
    """
}
```

## 🔧 添加新品牌

### 1. 创建品牌提示词文件

在 `brand_prompts/` 目录下创建新文件，如 `new_brand_prompts.py`：

```python
"""
新品牌提示词配置
"""

NEW_BRAND_PROMPTS = {
    "brand_name": "新品牌名称",
    "brand_code": "new_brand",
    "description": "品牌描述",
    
    # ... 其他配置
    
    "main_template": """
    新品牌的AI分析提示词...
    """
}
```

### 2. 更新模块导入

在 `__init__.py` 中添加导入：

```python
from .new_brand_prompts import NEW_BRAND_PROMPTS

__all__ = [
    # ... 现有导入
    'NEW_BRAND_PROMPTS'
]
```

### 3. 更新管理器

在 `prompt_manager.py` 的 `_load_all_prompts` 方法中添加：

```python
from .new_brand_prompts import NEW_BRAND_PROMPTS

self._prompts_cache = {
    # ... 现有品牌
    'new_brand': NEW_BRAND_PROMPTS,
}
```

## 🛠️ 维护指南

### 提示词优化

1. **定期评估**：根据AI分析结果的准确性调整提示词
2. **A/B测试**：对比不同版本的提示词效果
3. **用户反馈**：收集用户对分析结果的反馈

### 版本管理

1. **备份原版本**：修改前备份现有提示词
2. **渐进式更新**：小幅度调整，避免大幅变动
3. **测试验证**：每次修改后进行完整测试

### 性能监控

```python
# 验证提示词完整性
is_valid = prompt_manager.validate_prompt_template('royana')

# 重新加载提示词（开发调试用）
prompt_manager.reload_prompts()
```

## 📊 测试和验证

系统提供了完整的测试功能：

```python
# 测试所有品牌的提示词
python test_brand_prompts.py
```

测试内容包括：
- ✅ 提示词管理器初始化
- ✅ 品牌信息获取
- ✅ 提示词模板验证
- ✅ AI分析器集成
- ✅ 品牌特色功能验证

## 🎨 品牌特色

### ROYANA（罗亚纳整木定制）
- **定位**：综合品牌，支持所有系列
- **特色**：完整的产品线覆盖
- **提示词长度**：1792字符（最详细）

### NOVO（诺沃系列）
- **定位**：经典产品线
- **特色**：简约现代设计，实用功能导向
- **关键词**：简约、现代、实用

### TALOS（塔洛斯系列）
- **定位**：高端产品线
- **特色**：精工品质，创新设计
- **关键词**：高端、精工、创新

### LUNA（月亮女神系列）
- **定位**：智能化产品线
- **特色**：现代科技，可能包含自弹、电动功能
- **关键词**：智能、自弹、电动、月亮女神

### HERA（赫拉系列）
- **定位**：奢华定制产品线
- **特色**：女神般优雅，至尊品质
- **关键词**：奢华、定制、女神、至尊

## 🔄 更新日志

- **v1.0.0** (2025-07-24): 初始版本，支持5个品牌
- 完整的模块化架构
- 统一的提示词管理接口
- 品牌特色化提示词模板

## 📞 技术支持

如需添加新品牌或修改现有提示词，请参考本文档或联系开发团队。
