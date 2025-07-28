"""
学习任务模块

处理模型训练、规则优化、反馈收集等学习相关任务
"""

import logging
import json
from typing import Dict, List, Any
from celery import shared_task
from django.utils import timezone
from django.db.models import Avg, Count, Q

from products.models import (
    CodeMappingRule, LearningFeedback, AIAnalysisHistory,
    ModelPerformanceMetrics, KnowledgeEntry
)

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='products.tasks.train_model')
def train_model(self, model_type: str = 'code_matching', training_config: Dict[str, Any] = None):
    """
    训练AI模型
    
    Args:
        model_type: 模型类型
        training_config: 训练配置
    """
    try:
        logger.info(f"开始训练模型: {model_type}")
        
        # 收集训练数据
        training_data = collect_training_data(model_type)
        
        if not training_data:
            return {'success': False, 'error': '没有足够的训练数据'}
        
        # 模拟模型训练过程
        training_result = simulate_model_training(training_data, training_config or {})
        
        # 记录模型性能指标
        metrics = ModelPerformanceMetrics.objects.create(
            model_version=f"{model_type}_v{timezone.now().strftime('%Y%m%d_%H%M%S')}",
            knowledge_base_version='1.0',
            accuracy=training_result['accuracy'],
            precision=training_result['precision'],
            recall=training_result['recall'],
            f1_score=training_result['f1_score'],
            retrieval_accuracy=training_result.get('retrieval_accuracy', 0.85),
            generation_quality=training_result.get('generation_quality', 0.88),
            context_relevance=training_result.get('context_relevance', 0.82),
            test_dataset_size=len(training_data),
            test_config=training_config or {}
        )
        
        logger.info(f"模型训练完成: {metrics.model_version}, 准确率: {metrics.accuracy:.3f}")
        
        return {
            'success': True,
            'model_version': metrics.model_version,
            'performance': {
                'accuracy': metrics.accuracy,
                'precision': metrics.precision,
                'recall': metrics.recall,
                'f1_score': metrics.f1_score
            }
        }
        
    except Exception as e:
        logger.error(f"模型训练失败: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.optimize_rules')
def optimize_rules(self, optimization_type: str = 'confidence_based'):
    """
    优化匹配规则
    
    Args:
        optimization_type: 优化类型
    """
    try:
        logger.info(f"开始优化规则: {optimization_type}")
        
        optimized_count = 0
        
        if optimization_type == 'confidence_based':
            # 基于置信度优化
            optimized_count = optimize_by_confidence()
            
        elif optimization_type == 'usage_based':
            # 基于使用频率优化
            optimized_count = optimize_by_usage()
            
        elif optimization_type == 'feedback_based':
            # 基于用户反馈优化
            optimized_count = optimize_by_feedback()
        
        logger.info(f"规则优化完成: 优化了 {optimized_count} 条规则")
        
        return {
            'success': True,
            'optimization_type': optimization_type,
            'optimized_count': optimized_count
        }
        
    except Exception as e:
        logger.error(f"规则优化失败: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.collect_feedback')
def collect_feedback(self, time_range_hours: int = 24):
    """
    收集用户反馈并更新规则
    
    Args:
        time_range_hours: 收集时间范围（小时）
    """
    try:
        from django.utils import timezone
        from datetime import timedelta
        
        # 获取指定时间范围内的反馈
        since_time = timezone.now() - timedelta(hours=time_range_hours)
        
        feedbacks = LearningFeedback.objects.filter(
            created_at__gte=since_time,
            processed=False
        )
        
        processed_count = 0
        
        for feedback in feedbacks:
            try:
                # 处理反馈
                process_single_feedback(feedback)
                
                # 标记为已处理
                feedback.mark_processed()
                processed_count += 1
                
            except Exception as e:
                logger.error(f"处理反馈失败: {feedback.id}, 错误: {str(e)}")
        
        logger.info(f"反馈收集完成: 处理了 {processed_count} 条反馈")
        
        return {
            'success': True,
            'processed_count': processed_count,
            'time_range_hours': time_range_hours
        }
        
    except Exception as e:
        logger.error(f"收集反馈失败: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.update_model_metrics')
def update_model_metrics(self, model_version: str = None):
    """
    更新模型性能指标
    
    Args:
        model_version: 模型版本
    """
    try:
        # 如果没有指定版本，使用最新版本
        if not model_version:
            latest_metrics = ModelPerformanceMetrics.objects.order_by('-test_date').first()
            if not latest_metrics:
                return {'success': False, 'error': '没有找到模型版本'}
            model_version = latest_metrics.model_version
        
        # 计算实时性能指标
        recent_analyses = AIAnalysisHistory.objects.filter(
            created_at__gte=timezone.now() - timezone.timedelta(days=7)
        )
        
        if not recent_analyses.exists():
            return {'success': False, 'error': '没有足够的分析数据'}
        
        # 计算准确率（基于用户反馈）
        correct_analyses = recent_analyses.filter(user_feedback='correct').count()
        total_feedback = recent_analyses.exclude(user_feedback__isnull=True).count()
        
        accuracy = correct_analyses / total_feedback if total_feedback > 0 else 0.0
        
        # 计算平均置信度
        avg_confidence = recent_analyses.aggregate(
            avg_confidence=Avg('confidence')
        )['avg_confidence'] or 0.0
        
        # 更新或创建性能指标
        metrics, created = ModelPerformanceMetrics.objects.update_or_create(
            model_version=model_version,
            knowledge_base_version='1.0',
            defaults={
                'accuracy': accuracy,
                'precision': accuracy * 0.95,  # 模拟精确率
                'recall': accuracy * 0.92,     # 模拟召回率
                'f1_score': accuracy * 0.93,   # 模拟F1分数
                'retrieval_accuracy': avg_confidence,
                'generation_quality': avg_confidence * 0.9,
                'context_relevance': avg_confidence * 0.85,
                'test_dataset_size': recent_analyses.count(),
                'test_date': timezone.now()
            }
        )
        
        logger.info(f"模型指标已更新: {model_version}, 准确率: {accuracy:.3f}")
        
        return {
            'success': True,
            'model_version': model_version,
            'metrics': {
                'accuracy': metrics.accuracy,
                'precision': metrics.precision,
                'recall': metrics.recall,
                'f1_score': metrics.f1_score
            }
        }
        
    except Exception as e:
        logger.error(f"更新模型指标失败: {str(e)}")
        return {'success': False, 'error': str(e)}


def collect_training_data(model_type: str) -> List[Dict[str, Any]]:
    """
    收集训练数据
    
    Args:
        model_type: 模型类型
        
    Returns:
        训练数据列表
    """
    training_data = []
    
    try:
        if model_type == 'code_matching':
            # 收集代码匹配的训练数据
            
            # 1. 从高质量的映射规则收集
            high_quality_rules = CodeMappingRule.objects.filter(
                confidence__gte=0.8,
                success_rate__gte=0.8,
                usage_count__gte=5
            )
            
            for rule in high_quality_rules:
                training_data.append({
                    'input': rule.original_code,
                    'output': rule.standardized_code,
                    'context': {
                        'brand': rule.brand,
                        'category': rule.category
                    },
                    'confidence': rule.confidence,
                    'source': 'mapping_rule'
                })
            
            # 2. 从AI分析历史收集
            successful_analyses = AIAnalysisHistory.objects.filter(
                user_feedback='correct',
                confidence__gte=0.7
            )
            
            for analysis in successful_analyses:
                training_data.append({
                    'input': analysis.input_code,
                    'output': analysis.ai_response.get('suggested_mapping', {}),
                    'context': analysis.context_data,
                    'confidence': analysis.confidence,
                    'source': 'ai_analysis'
                })
        
        logger.info(f"收集到 {len(training_data)} 条训练数据")
        
    except Exception as e:
        logger.error(f"收集训练数据失败: {str(e)}")
    
    return training_data


def simulate_model_training(training_data: List[Dict[str, Any]], config: Dict[str, Any]) -> Dict[str, float]:
    """
    模拟模型训练过程
    
    Args:
        training_data: 训练数据
        config: 训练配置
        
    Returns:
        训练结果指标
    """
    # 模拟训练过程，实际环境中应该调用真实的训练服务
    
    data_size = len(training_data)
    
    # 基于数据质量和数量计算模拟指标
    base_accuracy = 0.75
    
    # 数据量影响
    if data_size > 1000:
        base_accuracy += 0.1
    elif data_size > 500:
        base_accuracy += 0.05
    
    # 数据质量影响（基于平均置信度）
    avg_confidence = sum(item.get('confidence', 0.5) for item in training_data) / data_size
    base_accuracy += (avg_confidence - 0.5) * 0.2
    
    # 确保指标在合理范围内
    accuracy = min(max(base_accuracy, 0.6), 0.95)
    precision = accuracy * 0.95
    recall = accuracy * 0.92
    f1_score = 2 * (precision * recall) / (precision + recall)
    
    return {
        'accuracy': round(accuracy, 3),
        'precision': round(precision, 3),
        'recall': round(recall, 3),
        'f1_score': round(f1_score, 3),
        'retrieval_accuracy': round(accuracy * 0.9, 3),
        'generation_quality': round(accuracy * 0.88, 3),
        'context_relevance': round(accuracy * 0.85, 3)
    }


def optimize_by_confidence():
    """基于置信度优化规则"""
    # 降低低置信度规则的权重
    low_confidence_rules = CodeMappingRule.objects.filter(
        confidence__lt=0.6,
        usage_count__gte=10
    )
    
    count = 0
    for rule in low_confidence_rules:
        rule.confidence *= 0.9  # 降低10%
        rule.save()
        count += 1
    
    return count


def optimize_by_usage():
    """基于使用频率优化规则"""
    # 提升高使用频率规则的置信度
    high_usage_rules = CodeMappingRule.objects.filter(
        usage_count__gte=50,
        success_rate__gte=0.8
    )
    
    count = 0
    for rule in high_usage_rules:
        rule.confidence = min(rule.confidence * 1.05, 0.95)  # 提升5%，最高95%
        rule.save()
        count += 1
    
    return count


def optimize_by_feedback():
    """基于用户反馈优化规则"""
    # 处理负面反馈
    negative_feedbacks = LearningFeedback.objects.filter(
        feedback_type='negative',
        processed=False
    )
    
    count = 0
    for feedback in negative_feedbacks:
        rule = feedback.mapping_rule
        rule.confidence *= 0.8  # 降低20%
        rule.save()
        count += 1
    
    return count


def process_single_feedback(feedback: LearningFeedback):
    """
    处理单个反馈
    
    Args:
        feedback: 反馈对象
    """
    rule = feedback.mapping_rule
    
    if feedback.feedback_type == 'positive':
        # 正面反馈，提升置信度
        rule.confidence = min(rule.confidence * 1.02, 0.95)
        
    elif feedback.feedback_type == 'negative':
        # 负面反馈，降低置信度
        rule.confidence *= 0.95
        
    elif feedback.feedback_type == 'correction':
        # 纠正反馈，根据建议修正创建新规则
        if feedback.suggested_correction:
            CodeMappingRule.objects.create(
                original_code=rule.original_code,
                standardized_code=feedback.suggested_correction.get('standardized_code', rule.standardized_code),
                brand=rule.brand,
                category=feedback.suggested_correction.get('category', rule.category),
                confidence=0.8,  # 基于用户纠正的初始置信度
                source='manual'
            )
    
    rule.save()
