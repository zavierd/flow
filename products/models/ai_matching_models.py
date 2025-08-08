"""
AI驱动智能匹配系统数据模型 - 兼容性文件

这个文件提供向后兼容的导入接口，确保现有代码无需修改即可正常运行。
实际的模型定义已经拆分到 ai_matching/ 目录下的各个文件中。

重构完成后的文件结构：
- ai_matching/base_models.py - 基础类和常量
- ai_matching/import_models.py - 导入相关模型
- ai_matching/knowledge_models.py - 知识库相关模型  
- ai_matching/review_models.py - 审核相关模型
- ai_matching/analysis_models.py - AI分析相关模型（待迁移）
- ai_matching/learning_models.py - 学习相关模型（待迁移）
"""

# 导入所有已拆分的模型，保持向后兼容
from .ai_matching import *

# 为了完全向后兼容，显式导入所有模型类
from .ai_matching import (
    # 导入相关模型
    AsyncImportTask,
    ImportRowData,
    
    # 知识库相关模型
    KnowledgeBase,
    KnowledgeEntry,
    
    # 审核相关模型
    ReviewQueue,
    
    # 基础组件
    TASK_STATUS_CHOICES,
    IMPORT_TYPE_CHOICES,
    ROW_STATUS_CHOICES,
    PRIORITY_CHOICES,
    QUEUE_STATUS_CHOICES,
    SOURCE_TYPE_CHOICES,
    ANALYSIS_TYPE_CHOICES,
    FEEDBACK_TYPE_CHOICES,
    USER_FEEDBACK_CHOICES,
    RULE_SOURCE_CHOICES,
    RULE_TYPE_CHOICES,
    MAPPING_TYPE_CHOICES,
    AIMatchingMixin,
    UsageTrackingMixin,
    ConfidenceTrackingMixin,
)

# 待迁移的模型 - 临时从备份文件导入
# 这些模型将在后续步骤中迁移
try:
    # 从备份文件导入尚未迁移的模型
    import importlib.util
    import sys
    from pathlib import Path

    # 查找最新的备份文件
    backup_files = list(Path('products/models').glob('ai_matching_models_backup_*.py'))
    if backup_files:
        latest_backup = max(backup_files, key=lambda x: x.stat().st_mtime)

        # 动态导入备份文件
        spec = importlib.util.spec_from_file_location("backup_models", latest_backup)
        backup_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(backup_module)

        # 导入尚未迁移的模型
        AIAnalysisHistory = backup_module.AIAnalysisHistory
        ModelPerformanceMetrics = backup_module.ModelPerformanceMetrics
        CodeMappingRule = backup_module.CodeMappingRule
        LearningFeedback = backup_module.LearningFeedback
        DimensionExtractionRule = backup_module.DimensionExtractionRule
        BrandMappingRule = backup_module.BrandMappingRule

        # 添加到全局命名空间
        globals().update({
            'AIAnalysisHistory': AIAnalysisHistory,
            'ModelPerformanceMetrics': ModelPerformanceMetrics,
            'CodeMappingRule': CodeMappingRule,
            'LearningFeedback': LearningFeedback,
            'DimensionExtractionRule': DimensionExtractionRule,
            'BrandMappingRule': BrandMappingRule,
        })

except Exception as e:
    # 如果导入失败，记录错误但不中断系统运行
    import logging
    logger = logging.getLogger(__name__)
    logger.warning(f"部分模型尚未迁移: {e}")

    # 创建占位符类以避免导入错误
    class PlaceholderModel:
        class Meta:
            abstract = True
        def __str__(self):
            return "占位符模型 - 待迁移"

    AIAnalysisHistory = PlaceholderModel
    ModelPerformanceMetrics = PlaceholderModel
    CodeMappingRule = PlaceholderModel
    LearningFeedback = PlaceholderModel
    DimensionExtractionRule = PlaceholderModel
    BrandMappingRule = PlaceholderModel

# 保持原有的模块级别属性和方法
__all__ = [
    # 已迁移的模型
    'AsyncImportTask', 'ImportRowData',
    'KnowledgeBase', 'KnowledgeEntry', 
    'ReviewQueue',
    
    # 待迁移的模型（临时从备份导入）
    'AIAnalysisHistory', 'ModelPerformanceMetrics',
    'CodeMappingRule', 'LearningFeedback',
    'DimensionExtractionRule', 'BrandMappingRule',
    
    # 基础组件
    'TASK_STATUS_CHOICES', 'IMPORT_TYPE_CHOICES', 'ROW_STATUS_CHOICES',
    'PRIORITY_CHOICES', 'QUEUE_STATUS_CHOICES', 'SOURCE_TYPE_CHOICES',
    'ANALYSIS_TYPE_CHOICES', 'FEEDBACK_TYPE_CHOICES', 'USER_FEEDBACK_CHOICES',
    'RULE_SOURCE_CHOICES', 'RULE_TYPE_CHOICES', 'MAPPING_TYPE_CHOICES',
    'AIMatchingMixin', 'UsageTrackingMixin', 'ConfidenceTrackingMixin',
]

# 重构进度跟踪
REFACTOR_STATUS = {
    'completed_modules': [
        'base_models',
        'import_models', 
        'knowledge_models',
        'review_models'
    ],
    'pending_modules': [
        'analysis_models',
        'learning_models'
    ],
    'completion_percentage': 60,
    'last_updated': '2025-08-08'
}

def get_refactor_status():
    """获取重构状态信息"""
    return REFACTOR_STATUS

def is_model_migrated(model_name):
    """检查指定模型是否已迁移"""
    migrated_models = [
        'AsyncImportTask', 'ImportRowData',
        'KnowledgeBase', 'KnowledgeEntry',
        'ReviewQueue'
    ]
    return model_name in migrated_models

# 兼容性检查函数
def check_compatibility():
    """检查模型兼容性"""
    try:
        # 测试所有已迁移模型的导入
        models_to_test = [
            AsyncImportTask,
            ImportRowData, 
            KnowledgeBase,
            KnowledgeEntry,
            ReviewQueue
        ]
        
        for model in models_to_test:
            # 检查模型的基本属性
            assert hasattr(model, '_meta'), f"{model.__name__} 缺少 _meta 属性"
            assert hasattr(model, 'objects'), f"{model.__name__} 缺少 objects 管理器"
        
        return True, "所有已迁移模型兼容性检查通过"
        
    except Exception as e:
        return False, f"兼容性检查失败: {e}"

# 迁移辅助函数
def get_migration_mapping():
    """获取模型迁移映射"""
    return {
        'AsyncImportTask': 'ai_matching.import_models',
        'ImportRowData': 'ai_matching.import_models',
        'KnowledgeBase': 'ai_matching.knowledge_models',
        'KnowledgeEntry': 'ai_matching.knowledge_models',
        'ReviewQueue': 'ai_matching.review_models',
        # 待迁移
        'AIAnalysisHistory': 'ai_matching.analysis_models',
        'ModelPerformanceMetrics': 'ai_matching.analysis_models',
        'CodeMappingRule': 'ai_matching.learning_models',
        'LearningFeedback': 'ai_matching.learning_models',
        'DimensionExtractionRule': 'ai_matching.learning_models',
        'BrandMappingRule': 'ai_matching.learning_models',
    }

# 在模块加载时进行兼容性检查
if __name__ != '__main__':
    # 只在非直接执行时进行检查
    try:
        success, message = check_compatibility()
        if not success:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"AI匹配模型兼容性检查失败: {message}")
    except Exception:
        # 静默处理检查错误，避免影响系统启动
        pass
