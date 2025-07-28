"""
AI匹配系统异步任务模块

包含导入任务、AI分析任务、学习任务和监控任务
"""

# 导入任务
from .import_tasks import (
    process_async_import,
    process_import_row,
    finalize_import_task,
    cleanup_failed_import
)

# AI分析任务
from .ai_tasks import (
    analyze_with_ai,
    batch_analyze_rows,
    update_knowledge_base,
    generate_ai_summary,
    enhanced_ai_analysis,
    batch_ai_analysis
)

# 学习任务
from .learning_tasks import (
    train_model,
    optimize_rules,
    collect_feedback,
    update_model_metrics
)

# 监控任务
from .monitoring_tasks import (
    collect_metrics,
    health_check,
    cleanup_old_data,
    generate_performance_report
)

# RAG知识库任务
from .rag_tasks import (
    build_knowledge_base,
    maintain_knowledge_base,
    update_knowledge_entry,
    rebuild_vector_index,
    knowledge_base_health_check
)

__all__ = [
    # 导入任务
    'process_async_import',
    'process_import_row', 
    'finalize_import_task',
    'cleanup_failed_import',
    
    # AI分析任务
    'analyze_with_ai',
    'batch_analyze_rows',
    'update_knowledge_base',
    'generate_ai_summary',
    'enhanced_ai_analysis',
    'batch_ai_analysis',
    
    # 学习任务
    'train_model',
    'optimize_rules',
    'collect_feedback',
    'update_model_metrics',
    
    # 监控任务
    'collect_metrics',
    'health_check',
    'cleanup_old_data',
    'generate_performance_report',

    # RAG知识库任务
    'build_knowledge_base',
    'maintain_knowledge_base',
    'update_knowledge_entry',
    'rebuild_vector_index',
    'knowledge_base_health_check',
]
