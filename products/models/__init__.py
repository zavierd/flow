"""
Products Models 模块
将原本臃肿的models.py文件拆分为多个专门的模块
遵循Django模块化开发规范，每个模块不超过500行代码
"""

# 导入基础模型和混入类
from .base import *
from .mixins import *

# 导入各个业务域的模型
from .category_models import Category
from .brand_models import Brand
from .attribute_models import Attribute, AttributeValue
from .spu_models import SPU, SPUAttribute, SPUDimensionTemplate
from .sku_models import SKU, SKUConfiguration, SKUAttributeValue, ProductImage
from .pricing_models import ProductsPricingRule, ProductsDimension
from .import_models import ImportTask, ImportTemplate, ImportError

# 导入AI匹配系统模型
from .ai_matching_models import (
    AsyncImportTask, ImportRowData, KnowledgeBase, KnowledgeEntry,
    ReviewQueue, AIAnalysisHistory, CodeMappingRule, LearningFeedback,
    ModelPerformanceMetrics, DimensionExtractionRule, BrandMappingRule
)

# 导入产品编码模式识别模型
from .code_pattern_models import ProductCodePattern, ProductCodeExample

# 确保所有模型都可以从 products.models 直接导入
__all__ = [
    # 分类相关
    'Category',
    
    # 品牌相关
    'Brand',
    
    # 属性相关
    'Attribute',
    'AttributeValue',
    
    # SPU相关
    'SPU',
    'SPUAttribute', 
    'SPUDimensionTemplate',
    
    # SKU相关
    'SKU',
    'SKUConfiguration',
    'SKUAttributeValue',
    'ProductImage',
    
    # 定价相关
    'ProductsPricingRule',
    'ProductsDimension',
    
    # 导入相关
    'ImportTask',
    'ImportTemplate',
    'ImportError',

    # AI匹配系统相关
    'AsyncImportTask',
    'ImportRowData',
    'KnowledgeBase',
    'KnowledgeEntry',
    'ReviewQueue',
    'AIAnalysisHistory',
    'CodeMappingRule',
    'LearningFeedback',
    'ModelPerformanceMetrics',
    'DimensionExtractionRule',
    'BrandMappingRule',

    # 产品编码模式识别相关
    'ProductCodePattern',
    'ProductCodeExample',
]