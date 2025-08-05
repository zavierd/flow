"""
产品导入系统 3.0 - 重构优化版
支持品牌选择和AI智能分析的新一代导入系统

V3.1 重构特性:
- 模块化架构设计
- 87.5% AI请求优化
- 增强代码可维护性
- 职责单一原则
"""

# 主编排器
from .orchestrator_v3 import ImportOrchestratorV3

# 核心组件
from .brand_analyzer import BrandAnalyzer
from .ai_product_analyzer import AIProductAnalyzer
from .data_transformer import DataTransformer

# 重构后的模块化组件
from .similarity_analyzer import SimilarityAnalyzer
from .product_analysis_strategy import ProductAnalysisStrategy
from .review_queue_manager import ReviewQueueManager
from .attribute_extractor_enhanced import AttributeExtractorEnhanced
from .result_generator import ResultGenerator

__all__ = [
    # 主要接口
    'ImportOrchestratorV3',
    
    # 核心组件
    'BrandAnalyzer', 
    'AIProductAnalyzer',
    'DataTransformer',
    
    # 模块化组件 (V3.1新增)
    'SimilarityAnalyzer',
    'ProductAnalysisStrategy',
    'ReviewQueueManager',
    'AttributeExtractorEnhanced',
    'ResultGenerator'
]
