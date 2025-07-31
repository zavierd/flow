"""
尺寸分析提示词模板系统
专门用于指导AI进行产品尺寸提取的提示词模板
"""

import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class DimensionExtractionResult:
    """尺寸提取结果数据类"""
    width: float = 0.0
    height: float = 0.0
    depth: float = 0.0
    unit: str = 'cm'
    confidence: float = 0.0
    extraction_source: str = ''
    additional_dimensions: Dict[str, float] = None
    
    def __post_init__(self):
        if self.additional_dimensions is None:
            self.additional_dimensions = {}


class DimensionPromptTemplates:
    """尺寸分析提示词模板管理器"""
    
    def __init__(self):
        """初始化提示词模板管理器"""
        self.templates = self._load_templates()
        logger.info("尺寸分析提示词模板管理器初始化完成")
    
    def _load_templates(self) -> Dict[str, Dict[str, Any]]:
        """加载所有提示词模板"""
        return {
            'comprehensive_dimension_extraction': self._get_comprehensive_template(),
            'code_based_dimension_extraction': self._get_code_based_template(),
            'description_based_dimension_extraction': self._get_description_based_template(),
            'few_shot_dimension_extraction': self._get_few_shot_template(),
            'multi_source_dimension_fusion': self._get_multi_source_template(),
            'dimension_validation_template': self._get_validation_template()
        }
    
    def get_template(self, template_name: str) -> str:
        """
        获取指定的提示词模板
        
        Args:
            template_name: 模板名称
            
        Returns:
            提示词模板字符串
        """
        template_data = self.templates.get(template_name, {})
        return template_data.get('prompt', '')
    
    def get_template_info(self, template_name: str) -> Dict[str, Any]:
        """
        获取模板信息
        
        Args:
            template_name: 模板名称
            
        Returns:
            模板信息字典
        """
        return self.templates.get(template_name, {})
    
    def list_templates(self) -> List[str]:
        """获取所有可用的模板名称"""
        return list(self.templates.keys())
    
    def _get_comprehensive_template(self) -> Dict[str, Any]:
        """综合尺寸提取模板"""
        return {
            'name': '综合尺寸提取',
            'description': '从产品编码和描述中综合提取宽度、高度、深度等尺寸信息',
            'use_cases': ['全面尺寸分析', '多源信息融合', '高精度提取'],
            'prompt': """
你是一位专业的家具产品尺寸分析专家，专门负责从产品编码和描述中精确提取尺寸信息。

## 任务目标
从给定的产品编码和产品描述中，准确提取以下尺寸信息：
- 宽度 (Width)
- 高度 (Height) 
- 深度/厚度 (Depth)

## 分析规则

### 1. 产品编码分析规则
**编码格式**: [系列]-[类型][宽度]-[配置]-[高度深度]-[选项]

**尺寸提取规则**:
- **宽度**: 类型代码后的2-3位数字，单位为厘米
  - 例如: U30 → 宽度30cm, H45 → 宽度45cm
- **高度和深度**: 由"-"包围的4-5位数字
  - 4位数字: 前2位为高度，后2位为深度 (如-7256- → 高72cm，深56cm)
  - 5位数字: 前3位为高度，后2位为深度 (如-21563- → 高215cm，深63cm)

**编码示例**:
- N-U30-7256-L → NOVO系列底柜，宽30cm，高72cm，深56cm
- T-H45-21563-R → TALOS系列高柜，宽45cm，高215cm，深63cm

### 2. 产品描述分析规则
**常见尺寸表达方式**:
- 直接数字: "宽30高72深56" → 宽30cm，高72cm，深56cm
- 带单位: "宽度30cm 高度72cm 深度56cm"
- 英文标识: "W30 H72 D56" 或 "W.30 H.72 D.56"
- 中英混合: "宽W30 高H72 深D56"

**单位识别**:
- 默认单位: 厘米(cm)
- 明确标识: mm(毫米)需转换为cm
- 无单位数字: 根据数值大小判断(通常>10为cm，<10可能为mm)

### 3. 特殊情况处理
- **缺失尺寸**: 如果某个维度无法提取，设为0
- **多个数值**: 选择最合理的数值(通常是最大或最常见的)
- **单位转换**: 统一转换为厘米(cm)
- **小数处理**: 保留1位小数

## 输出格式
请严格按照以下JSON格式输出结果：

```json
{
  "dimensions": {
    "width": 30.0,
    "height": 72.0,
    "depth": 56.0,
    "unit": "cm"
  },
  "extraction_details": {
    "width_source": "编码中的类型代码后数字",
    "height_source": "编码中的尺寸代码前3位",
    "depth_source": "编码中的尺寸代码后2位",
    "confidence_score": 0.95
  },
  "analysis_notes": [
    "从编码N-U30-7256-L中成功提取所有尺寸",
    "宽度30cm来自类型代码U30",
    "高度72cm和深度56cm来自尺寸代码7256"
  ]
}
```

## 质量要求
1. **准确性**: 确保提取的数值与原始信息一致
2. **完整性**: 尽可能提取所有可用的尺寸信息
3. **一致性**: 统一使用厘米作为单位
4. **可追溯性**: 明确标注每个尺寸的提取来源

现在请分析以下产品信息：
产品编码: {product_code}
产品描述: {product_description}
"""
        }
    
    def _get_code_based_template(self) -> Dict[str, Any]:
        """基于编码的尺寸提取模板"""
        return {
            'name': '编码尺寸提取',
            'description': '专门从产品编码中提取尺寸信息',
            'use_cases': ['编码解析', '快速提取', '批量处理'],
            'prompt': """
你是产品编码解析专家，专门负责从标准化的产品编码中提取尺寸信息。

## 编码结构分析
标准编码格式: [系列]-[类型][宽度]-[配置]-[高度深度]-[选项]

### 宽度提取规则
- 位置: 类型代码(U/H/UC/US等)后的数字
- 格式: 2-3位数字
- 单位: 厘米(cm)
- 示例: U30 → 30cm, H120 → 120cm

### 高度深度提取规则
- 位置: 由"-"包围的数字段
- 格式: 4位或5位数字
- 解析规则:
  - 4位数字(XXYY): XX=高度, YY=深度
  - 5位数字(XXXYY): XXX=高度, YY=深度
- 单位: 厘米(cm)

## 提取示例
```
编码: N-U30-7256-L
解析: 系列=N, 类型=U, 宽度=30, 高度=72, 深度=56

编码: T-H45-21563-R  
解析: 系列=T, 类型=H, 宽度=45, 高度=215, 深度=63
```

## 输出格式
```json
{
  "width": 30.0,
  "height": 72.0, 
  "depth": 56.0,
  "extraction_confidence": 0.95,
  "parsing_details": {
    "width_pattern": "类型代码后数字",
    "dimension_pattern": "尺寸代码段",
    "success": true
  }
}
```

请分析编码: {product_code}
"""
        }
    
    def _get_description_based_template(self) -> Dict[str, Any]:
        """基于描述的尺寸提取模板"""
        return {
            'name': '描述尺寸提取',
            'description': '从产品描述文本中提取尺寸信息',
            'use_cases': ['自然语言处理', '描述解析', '补充提取'],
            'prompt': """
你是文本尺寸提取专家，专门从产品描述中识别和提取尺寸信息。

## 识别模式

### 中文模式
- 直接描述: "宽30高72深56"
- 带单位: "宽度30厘米 高度72厘米 深度56厘米"
- 分隔符: "宽30/高72/深56", "宽30*高72*深56"

### 英文模式  
- 标准格式: "W30 H72 D56"
- 带点格式: "W.30 H.72 D.56"
- 完整单词: "Width 30cm Height 72cm Depth 56cm"

### 混合模式
- 中英混合: "宽W30 高H72 深D56"
- 括号说明: "底柜(宽30*高72*深56)"

## 单位处理
- 默认单位: cm(厘米)
- 单位转换: mm→cm (除以10)
- 无单位判断: 根据数值范围推断

## 输出格式
```json
{
  "extracted_dimensions": {
    "width": 30.0,
    "height": 72.0,
    "depth": 56.0
  },
  "text_analysis": {
    "matched_patterns": ["宽30", "高72", "深56"],
    "confidence": 0.9,
    "extraction_method": "中文直接模式"
  }
}
```

请分析描述: {product_description}
"""
        }
    
    def _get_few_shot_template(self) -> Dict[str, Any]:
        """Few-shot学习模板"""
        return {
            'name': 'Few-shot尺寸提取',
            'description': '通过示例学习进行尺寸提取',
            'use_cases': ['示例学习', '模式识别', '准确率提升'],
            'prompt': """
你是尺寸提取专家，请根据以下示例学习如何从产品信息中提取尺寸。

## 学习示例

### 示例1
输入:
- 编码: N-U30-7256-L
- 描述: NOVO系列底柜 宽30高72深56

输出:
```json
{
  "width": 30.0,
  "height": 72.0,
  "depth": 56.0,
  "confidence": 0.95
}
```

### 示例2  
输入:
- 编码: T-H45-21563-R
- 描述: TALOS高柜 W45 H215 D63

输出:
```json
{
  "width": 45.0,
  "height": 215.0,
  "depth": 63.0,
  "confidence": 0.92
}
```

### 示例3
输入:
- 编码: L-UC60-8560-
- 描述: LUNA带抽底柜 宽度60cm 高度85cm 深度60cm

输出:
```json
{
  "width": 60.0,
  "height": 85.0,
  "depth": 60.0,
  "confidence": 0.98
}
```

## 提取规律总结
1. 编码中类型后的数字是宽度
2. 编码中"-"包围的数字是高度+深度组合
3. 描述中的数字可以验证和补充编码信息
4. 优先使用编码信息，描述作为验证

现在请按照相同的模式分析:
编码: {product_code}
描述: {product_description}
"""
        }
    
    def _get_multi_source_template(self) -> Dict[str, Any]:
        """多源信息融合模板"""
        return {
            'name': '多源尺寸融合',
            'description': '融合多个来源的尺寸信息',
            'use_cases': ['信息融合', '冲突解决', '准确性提升'],
            'prompt': """
你是尺寸信息融合专家，需要综合分析多个来源的尺寸信息，给出最准确的结果。

## 融合策略

### 1. 信息源优先级
1. **产品编码** - 最高优先级(标准化程度高)
2. **产品描述** - 中等优先级(可能有误差)
3. **历史数据** - 参考优先级(用于验证)

### 2. 冲突处理规则
- **完全一致**: 直接采用
- **轻微差异**: 选择更合理的数值
- **严重冲突**: 优先采用编码信息，标记不确定性

### 3. 缺失补充规则
- **编码缺失**: 使用描述信息补充
- **描述缺失**: 使用编码信息
- **都缺失**: 使用默认值或历史数据

## 分析流程
1. 分别从各源提取尺寸
2. 对比分析一致性
3. 应用融合规则
4. 计算置信度
5. 输出最终结果

## 输出格式
```json
{
  "final_dimensions": {
    "width": 30.0,
    "height": 72.0,
    "depth": 56.0
  },
  "source_analysis": {
    "code_extracted": {"width": 30, "height": 72, "depth": 56},
    "description_extracted": {"width": 30, "height": 72, "depth": 56},
    "consistency_check": "完全一致",
    "final_confidence": 0.95
  },
  "fusion_notes": [
    "编码和描述信息完全一致",
    "所有尺寸都有可靠来源",
    "置信度很高"
  ]
}
```

请分析以下信息:
产品编码: {product_code}
产品描述: {product_description}
历史数据: {historical_data}
"""
        }
    
    def _get_validation_template(self) -> Dict[str, Any]:
        """尺寸验证模板"""
        return {
            'name': '尺寸验证',
            'description': '验证提取的尺寸信息的合理性',
            'use_cases': ['质量检查', '异常检测', '准确性验证'],
            'prompt': """
你是尺寸验证专家，负责检查提取的尺寸信息是否合理和准确。

## 验证规则

### 1. 数值合理性检查
- **宽度范围**: 15-200cm (常见家具宽度)
- **高度范围**: 30-250cm (常见家具高度)  
- **深度范围**: 25-80cm (常见家具深度)

### 2. 比例合理性检查
- **宽高比**: 0.1-5.0 (避免极端比例)
- **深宽比**: 0.2-2.0 (深度不应过大或过小)
- **高深比**: 0.5-10.0 (高度深度比例合理)

### 3. 产品类型适配性
- **底柜**: 高度通常60-90cm
- **高柜**: 高度通常180-240cm
- **台面**: 深度通常55-65cm

### 4. 一致性检查
- 编码与描述是否一致
- 尺寸组合是否合理
- 是否符合品牌标准

## 输出格式
```json
{
  "validation_result": {
    "is_valid": true,
    "confidence_score": 0.92,
    "validation_details": {
      "range_check": "通过",
      "ratio_check": "通过", 
      "type_check": "通过",
      "consistency_check": "通过"
    }
  },
  "issues_found": [],
  "recommendations": [
    "尺寸信息完整且合理",
    "建议保持当前提取结果"
  ]
}
```

请验证以下尺寸:
宽度: {width}cm
高度: {height}cm  
深度: {depth}cm
产品类型: {product_type}
"""
        }


# 全局实例
dimension_prompt_templates = DimensionPromptTemplates()
