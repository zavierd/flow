"""
持续学习任务

实现基于反馈的持续学习异步任务
创建日期：2025-07-28
"""

import logging
from typing import Dict, List, Any
from celery import shared_task
from django.utils import timezone
from django.core.cache import cache

from products.services.continuous_learning_service import ContinuousLearningService
from products.models import LearningFeedback, ModelPerformanceMetrics

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='products.tasks.execute_learning_cycle')
def execute_learning_cycle(self, 
                          hours: int = 24,
                          auto_apply: bool = True,
                          force_execution: bool = False):
    """
    执行持续学习周期
    
    Args:
        hours: 学习数据收集时间范围（小时）
        auto_apply: 是否自动应用学习结果
        force_execution: 是否强制执行（忽略频率限制）
    """
    try:
        # 检查执行频率限制
        if not force_execution:
            last_execution = cache.get('last_learning_cycle_execution')
            if last_execution:
                time_since_last = timezone.now() - last_execution
                if time_since_last.total_seconds() < hours * 3600:
                    logger.info(f"学习周期执行过于频繁，跳过执行")
                    return {
                        'success': True,
                        'skipped': True,
                        'reason': 'frequency_limit',
                        'next_execution': last_execution + timezone.timedelta(hours=hours)
                    }
        
        logger.info(f"开始执行持续学习周期: {hours}小时范围")
        
        # 初始化学习服务
        learning_service = ContinuousLearningService()
        
        # 执行学习周期
        result = learning_service.execute_learning_cycle(hours, auto_apply)
        
        if result['success']:
            # 记录执行时间
            cache.set('last_learning_cycle_execution', timezone.now(), timeout=86400)
            
            # 发送学习完成通知
            send_learning_completion_notification.delay(result)
            
            logger.info(f"持续学习周期执行成功: {result['cycle_id']}")
        else:
            logger.error(f"持续学习周期执行失败: {result.get('error', 'Unknown error')}")
        
        return result
        
    except Exception as e:
        logger.error(f"执行持续学习周期失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.process_feedback_batch')
def process_feedback_batch(self, feedback_ids: List[int]):
    """
    批量处理反馈
    
    Args:
        feedback_ids: 反馈ID列表
    """
    try:
        logger.info(f"开始批量处理反馈: {len(feedback_ids)} 条")
        
        processed_count = 0
        failed_count = 0
        
        for feedback_id in feedback_ids:
            try:
                feedback = LearningFeedback.objects.get(id=feedback_id)
                
                if not feedback.processed:
                    # 处理单个反馈
                    process_result = process_single_feedback_enhanced(feedback)
                    
                    if process_result['success']:
                        feedback.mark_processed()
                        processed_count += 1
                    else:
                        failed_count += 1
                        logger.error(f"处理反馈失败: {feedback_id}, 错误: {process_result.get('error')}")
                
            except LearningFeedback.DoesNotExist:
                logger.warning(f"反馈不存在: {feedback_id}")
                failed_count += 1
            except Exception as e:
                logger.error(f"处理反馈异常: {feedback_id}, 错误: {str(e)}")
                failed_count += 1
        
        logger.info(f"批量反馈处理完成: 成功{processed_count}, 失败{failed_count}")
        
        return {
            'success': True,
            'processed_count': processed_count,
            'failed_count': failed_count,
            'total_count': len(feedback_ids)
        }
        
    except Exception as e:
        logger.error(f"批量处理反馈失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.evaluate_model_performance')
def evaluate_model_performance(self, 
                             test_days: int = 7,
                             save_results: bool = True):
    """
    评估模型性能
    
    Args:
        test_days: 测试数据时间范围（天）
        save_results: 是否保存评估结果
    """
    try:
        logger.info(f"开始评估模型性能: {test_days}天测试数据")
        
        learning_service = ContinuousLearningService()
        
        # 执行性能评估
        evaluation_result = learning_service.evaluate_model_performance(days=test_days)
        
        if evaluation_result['success']:
            metrics = evaluation_result['metrics']
            
            # 检查性能阈值
            performance_alerts = check_performance_thresholds(metrics)
            
            if performance_alerts:
                # 发送性能告警
                send_performance_alerts.delay(performance_alerts, metrics)
            
            logger.info(f"模型性能评估完成: 准确率 {metrics.get('accuracy', 0):.2%}")
            
            return {
                'success': True,
                'metrics': metrics,
                'alerts': performance_alerts,
                'test_samples': evaluation_result.get('test_data_size', 0)
            }
        else:
            logger.error(f"模型性能评估失败: {evaluation_result.get('error')}")
            return evaluation_result
        
    except Exception as e:
        logger.error(f"评估模型性能失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.update_knowledge_base_from_feedback')
def update_knowledge_base_from_feedback(self, 
                                      hours: int = 24,
                                      min_confidence: float = 0.8):
    """
    基于反馈更新知识库
    
    Args:
        hours: 反馈收集时间范围（小时）
        min_confidence: 最小置信度阈值
    """
    try:
        logger.info(f"开始基于反馈更新知识库: {hours}小时范围")
        
        learning_service = ContinuousLearningService()
        
        # 收集学习数据
        learning_data = learning_service.collect_learning_data(hours)
        
        if not learning_data['success']:
            return learning_data
        
        # 分析反馈模式
        patterns = learning_service.analyze_feedback_patterns(learning_data)
        
        if not patterns['success']:
            return patterns
        
        # 过滤高置信度的改进机会
        improvements = patterns['patterns'].get('improvement_opportunities', [])
        high_confidence_improvements = [
            imp for imp in improvements 
            if imp.get('confidence', 0) >= min_confidence
        ]
        
        if not high_confidence_improvements:
            logger.info("没有找到高置信度的改进机会")
            return {
                'success': True,
                'updates_applied': 0,
                'message': '没有符合条件的改进机会'
            }
        
        # 更新知识库
        update_result = learning_service.update_knowledge_base(
            {'improvement_opportunities': high_confidence_improvements},
            auto_apply=True
        )
        
        logger.info(f"知识库更新完成: {update_result.get('updates_applied', 0)} 个更新")
        
        return update_result
        
    except Exception as e:
        logger.error(f"基于反馈更新知识库失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.send_learning_completion_notification')
def send_learning_completion_notification(self, learning_result: Dict[str, Any]):
    """
    发送学习完成通知
    
    Args:
        learning_result: 学习结果
    """
    try:
        logger.info("发送学习完成通知")
        
        # 这里可以添加多种通知方式
        # 1. 邮件通知
        # 2. 系统消息
        # 3. WebSocket推送
        # 4. 第三方通知（钉钉、企业微信等）
        
        # 构建通知内容
        notification_data = {
            'type': 'learning_completion',
            'cycle_id': learning_result.get('cycle_id'),
            'timestamp': timezone.now().isoformat(),
            'summary': {
                'data_collected': learning_result.get('results', {}).get('data_collected', {}),
                'patterns_analyzed': learning_result.get('results', {}).get('patterns_analyzed', 0),
                'knowledge_updates': learning_result.get('results', {}).get('knowledge_base_updates', {}),
                'performance_metrics': learning_result.get('results', {}).get('performance_metrics', {})
            }
        }
        
        # 缓存通知供前端获取
        cache.set(
            f"learning_notification_{learning_result.get('cycle_id')}", 
            notification_data, 
            timeout=86400
        )
        
        logger.info(f"学习完成通知已发送: {learning_result.get('cycle_id')}")
        
        return {
            'success': True,
            'notification_sent': True
        }
        
    except Exception as e:
        logger.error(f"发送学习完成通知失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.send_performance_alerts')
def send_performance_alerts(self, alerts: List[Dict[str, Any]], metrics: Dict[str, Any]):
    """
    发送性能告警
    
    Args:
        alerts: 告警列表
        metrics: 性能指标
    """
    try:
        logger.info(f"发送性能告警: {len(alerts)} 个告警")
        
        for alert in alerts:
            logger.warning(f"性能告警: {alert['message']}")
        
        # 构建告警数据
        alert_data = {
            'type': 'performance_alert',
            'timestamp': timezone.now().isoformat(),
            'alerts': alerts,
            'current_metrics': metrics,
            'severity': 'high' if any(alert['severity'] == 'critical' for alert in alerts) else 'medium'
        }
        
        # 缓存告警供监控系统使用
        cache.set('latest_performance_alerts', alert_data, timeout=3600)
        
        return {
            'success': True,
            'alerts_sent': len(alerts)
        }
        
    except Exception as e:
        logger.error(f"发送性能告警失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


def process_single_feedback_enhanced(feedback: LearningFeedback) -> Dict[str, Any]:
    """
    增强版单个反馈处理
    
    Args:
        feedback: 反馈对象
        
    Returns:
        处理结果
    """
    try:
        if not feedback.mapping_rule:
            return {
                'success': False,
                'error': '反馈缺少关联的映射规则'
            }
        
        rule = feedback.mapping_rule
        original_confidence = rule.confidence
        
        # 根据反馈类型调整规则
        if feedback.feedback_type == 'positive':
            # 正面反馈，适度提升置信度
            rule.confidence = min(rule.confidence * 1.05, 0.95)
            
        elif feedback.feedback_type == 'negative':
            # 负面反馈，降低置信度
            rule.confidence *= 0.9
            
        elif feedback.feedback_type == 'correction':
            # 纠正反馈，创建新规则或更新现有规则
            if feedback.suggested_correction:
                correction_data = feedback.suggested_correction
                
                # 创建基于纠正的新规则
                from products.models import CodeMappingRule
                CodeMappingRule.objects.create(
                    original_code=rule.original_code,
                    standardized_code=correction_data.get('standardized_code', rule.standardized_code),
                    brand=rule.brand,
                    category=correction_data.get('category', rule.category),
                    confidence=0.85,  # 基于用户纠正的高置信度
                    source='user_correction',
                    created_by=feedback.user
                )
                
                # 降低原规则的置信度
                rule.confidence *= 0.7
        
        elif feedback.feedback_type == 'suggestion':
            # 建议反馈，记录但不立即应用
            logger.info(f"收到建议反馈: {feedback.comments}")
        
        # 保存规则更新
        rule.save()
        
        logger.info(f"反馈处理完成: {feedback.id}, 置信度 {original_confidence:.3f} -> {rule.confidence:.3f}")
        
        return {
            'success': True,
            'rule_id': rule.id,
            'confidence_change': rule.confidence - original_confidence
        }
        
    except Exception as e:
        logger.error(f"处理单个反馈失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


def check_performance_thresholds(metrics: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    检查性能阈值
    
    Args:
        metrics: 性能指标
        
    Returns:
        告警列表
    """
    alerts = []
    
    # 定义阈值
    thresholds = {
        'accuracy': {'warning': 0.8, 'critical': 0.7},
        'precision': {'warning': 0.8, 'critical': 0.7},
        'recall': {'warning': 0.8, 'critical': 0.7},
        'f1_score': {'warning': 0.8, 'critical': 0.7}
    }
    
    for metric_name, threshold in thresholds.items():
        value = metrics.get(metric_name, 0)
        
        if value < threshold['critical']:
            alerts.append({
                'metric': metric_name,
                'value': value,
                'threshold': threshold['critical'],
                'severity': 'critical',
                'message': f'{metric_name}严重低于阈值: {value:.2%} < {threshold["critical"]:.2%}'
            })
        elif value < threshold['warning']:
            alerts.append({
                'metric': metric_name,
                'value': value,
                'threshold': threshold['warning'],
                'severity': 'warning',
                'message': f'{metric_name}低于警告阈值: {value:.2%} < {threshold["warning"]:.2%}'
            })
    
    return alerts
