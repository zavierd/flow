"""
持续学习服务

实现基于人工审核结果和用户反馈的持续学习机制
创建日期：2025-07-28
"""

import logging
import json
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from django.utils import timezone
from django.db import transaction
from django.db.models import Count, Avg, Q
from django.core.cache import cache

from products.models import (
    LearningFeedback, AIAnalysisHistory, ReviewQueue, 
    KnowledgeBase, KnowledgeEntry, CodeMappingRule,
    ModelPerformanceMetrics
)

logger = logging.getLogger(__name__)


class ContinuousLearningService:
    """持续学习服务类"""
    
    def __init__(self):
        self.learning_config = {
            'min_feedback_count': 5,        # 最少反馈数量
            'confidence_threshold': 0.7,    # 置信度阈值
            'learning_rate': 0.1,           # 学习率
            'max_iterations': 100,          # 最大迭代次数
            'validation_split': 0.2,        # 验证集比例
            'enable_auto_update': True,     # 启用自动更新
            'batch_size': 50,               # 批处理大小
        }
        
        self.performance_cache_timeout = 3600  # 1小时缓存
        
        logger.info("持续学习服务初始化完成")
    
    def collect_learning_data(self, 
                            hours: int = 24,
                            feedback_types: List[str] = None) -> Dict[str, Any]:
        """
        收集学习数据
        
        Args:
            hours: 收集时间范围（小时）
            feedback_types: 反馈类型过滤
            
        Returns:
            学习数据集合
        """
        try:
            end_time = timezone.now()
            start_time = end_time - timedelta(hours=hours)
            
            # 收集人工审核反馈
            review_feedback = self._collect_review_feedback(start_time, end_time)
            
            # 收集用户反馈
            user_feedback = self._collect_user_feedback(start_time, end_time, feedback_types)
            
            # 收集AI分析历史
            ai_history = self._collect_ai_history(start_time, end_time)
            
            # 统计信息
            stats = {
                'review_feedback_count': len(review_feedback),
                'user_feedback_count': len(user_feedback),
                'ai_history_count': len(ai_history),
                'time_range': {
                    'start': start_time.isoformat(),
                    'end': end_time.isoformat(),
                    'hours': hours
                }
            }
            
            return {
                'success': True,
                'data': {
                    'review_feedback': review_feedback,
                    'user_feedback': user_feedback,
                    'ai_history': ai_history
                },
                'stats': stats
            }
            
        except Exception as e:
            logger.error(f"收集学习数据失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def analyze_feedback_patterns(self, learning_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        分析反馈模式
        
        Args:
            learning_data: 学习数据
            
        Returns:
            模式分析结果
        """
        try:
            review_feedback = learning_data['data']['review_feedback']
            user_feedback = learning_data['data']['user_feedback']
            
            # 分析审核决定模式
            review_patterns = self._analyze_review_patterns(review_feedback)
            
            # 分析用户反馈模式
            user_patterns = self._analyze_user_patterns(user_feedback)
            
            # 识别常见错误模式
            error_patterns = self._identify_error_patterns(review_feedback, user_feedback)
            
            # 识别改进机会
            improvement_opportunities = self._identify_improvements(review_patterns, user_patterns)
            
            return {
                'success': True,
                'patterns': {
                    'review_patterns': review_patterns,
                    'user_patterns': user_patterns,
                    'error_patterns': error_patterns,
                    'improvement_opportunities': improvement_opportunities
                }
            }
            
        except Exception as e:
            logger.error(f"分析反馈模式失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def update_knowledge_base(self, 
                            patterns: Dict[str, Any],
                            auto_apply: bool = True) -> Dict[str, Any]:
        """
        更新知识库
        
        Args:
            patterns: 分析得到的模式
            auto_apply: 是否自动应用更新
            
        Returns:
            更新结果
        """
        try:
            updates_applied = 0
            new_entries_created = 0
            rules_updated = 0
            
            with transaction.atomic():
                # 获取或创建默认知识库
                kb, created = KnowledgeBase.objects.get_or_create(
                    name='continuous_learning_kb',
                    defaults={
                        'description': '持续学习知识库',
                        'version': '1.0'
                    }
                )
                
                # 处理改进机会
                improvements = patterns.get('improvement_opportunities', [])
                
                for improvement in improvements:
                    if improvement['confidence'] >= self.learning_config['confidence_threshold']:
                        if auto_apply:
                            # 创建新的知识条目
                            entry = KnowledgeEntry.objects.create(
                                knowledge_base=kb,
                                source_type='continuous_learning',
                                input_pattern=improvement['input_pattern'],
                                output_mapping=improvement['suggested_mapping'],
                                context_data=improvement.get('context', {}),
                                confidence_score=improvement['confidence'],
                                human_verified=improvement.get('human_verified', False)
                            )
                            
                            new_entries_created += 1
                            logger.info(f"创建新知识条目: {entry.id}")
                        
                        updates_applied += 1
                
                # 更新映射规则
                error_patterns = patterns.get('error_patterns', [])
                
                for error_pattern in error_patterns:
                    if error_pattern['frequency'] >= self.learning_config['min_feedback_count']:
                        # 查找相关的映射规则
                        rules = CodeMappingRule.objects.filter(
                            original_code=error_pattern['input_code']
                        )
                        
                        for rule in rules:
                            if error_pattern['type'] == 'low_confidence':
                                # 降低置信度
                                rule.confidence *= 0.9
                            elif error_pattern['type'] == 'incorrect_mapping':
                                # 标记为需要审核
                                rule.confidence *= 0.8
                            
                            rule.save()
                            rules_updated += 1
                
                # 更新知识库统计
                kb.total_entries = kb.entries.count()
                kb.last_updated = timezone.now()
                kb.save()
            
            logger.info(f"知识库更新完成: 新增{new_entries_created}条目, 更新{rules_updated}规则")
            
            return {
                'success': True,
                'updates_applied': updates_applied,
                'new_entries_created': new_entries_created,
                'rules_updated': rules_updated,
                'knowledge_base_id': kb.id
            }
            
        except Exception as e:
            logger.error(f"更新知识库失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def evaluate_model_performance(self, 
                                 test_data: List[Dict[str, Any]] = None,
                                 days: int = 7) -> Dict[str, Any]:
        """
        评估模型性能
        
        Args:
            test_data: 测试数据
            days: 评估时间范围（天）
            
        Returns:
            性能评估结果
        """
        try:
            # 如果没有提供测试数据，从历史数据中获取
            if not test_data:
                test_data = self._prepare_test_data(days)
            
            if not test_data:
                return {
                    'success': False,
                    'error': '没有可用的测试数据'
                }
            
            # 计算性能指标
            metrics = self._calculate_performance_metrics(test_data)
            
            # 与历史性能比较
            historical_comparison = self._compare_with_historical_performance(metrics)
            
            # 保存性能指标
            performance_record = self._save_performance_metrics(metrics)
            
            return {
                'success': True,
                'metrics': metrics,
                'historical_comparison': historical_comparison,
                'performance_record_id': performance_record.id if performance_record else None,
                'test_data_size': len(test_data)
            }
            
        except Exception as e:
            logger.error(f"评估模型性能失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def generate_learning_report(self, 
                               learning_data: Dict[str, Any],
                               patterns: Dict[str, Any],
                               performance: Dict[str, Any]) -> Dict[str, Any]:
        """
        生成学习报告
        
        Args:
            learning_data: 学习数据
            patterns: 分析模式
            performance: 性能评估
            
        Returns:
            学习报告
        """
        try:
            report = {
                'report_id': f"learning_report_{timezone.now().strftime('%Y%m%d_%H%M%S')}",
                'generated_at': timezone.now().isoformat(),
                'summary': {
                    'data_collected': learning_data.get('stats', {}),
                    'patterns_identified': len(patterns.get('patterns', {}).get('improvement_opportunities', [])),
                    'performance_metrics': performance.get('metrics', {}),
                    'recommendations': self._generate_recommendations(patterns, performance)
                },
                'detailed_analysis': {
                    'feedback_analysis': patterns.get('patterns', {}),
                    'performance_trends': performance.get('historical_comparison', {}),
                    'learning_effectiveness': self._assess_learning_effectiveness(patterns, performance)
                },
                'next_steps': self._suggest_next_steps(patterns, performance)
            }
            
            # 缓存报告
            cache_key = f"learning_report_{report['report_id']}"
            cache.set(cache_key, report, timeout=self.performance_cache_timeout)
            
            logger.info(f"学习报告生成完成: {report['report_id']}")
            
            return {
                'success': True,
                'report': report
            }
            
        except Exception as e:
            logger.error(f"生成学习报告失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _collect_review_feedback(self, start_time, end_time) -> List[Dict[str, Any]]:
        """收集审核反馈"""
        reviews = ReviewQueue.objects.filter(
            queue_status='completed',
            updated_at__range=(start_time, end_time)
        ).select_related('row_data', 'assigned_to')
        
        feedback_data = []
        for review in reviews:
            if review.row_data.ai_analysis and review.row_data.final_mapping:
                feedback_data.append({
                    'review_id': review.id,
                    'input_code': review.row_data.raw_data.get('产品编码', ''),
                    'ai_mapping': review.row_data.ai_analysis.get('suggested_mapping', {}),
                    'final_mapping': review.row_data.final_mapping,
                    'ai_confidence': review.row_data.ai_confidence or 0.0,
                    'reviewer': review.assigned_to.username if review.assigned_to else None,
                    'decision': self._infer_decision(review.row_data),
                    'timestamp': review.updated_at.isoformat()
                })
        
        return feedback_data
    
    def _collect_user_feedback(self, start_time, end_time, feedback_types) -> List[Dict[str, Any]]:
        """收集用户反馈"""
        query = LearningFeedback.objects.filter(
            created_at__range=(start_time, end_time)
        )
        
        if feedback_types:
            query = query.filter(feedback_type__in=feedback_types)
        
        feedbacks = query.select_related('mapping_rule', 'user')
        
        feedback_data = []
        for feedback in feedbacks:
            feedback_data.append({
                'feedback_id': feedback.id,
                'feedback_type': feedback.feedback_type,
                'mapping_rule_id': feedback.mapping_rule.id if feedback.mapping_rule else None,
                'user': feedback.user.username,
                'comments': feedback.comments,
                'suggested_correction': feedback.suggested_correction,
                'processed': feedback.processed,
                'timestamp': feedback.created_at.isoformat()
            })
        
        return feedback_data
    
    def _collect_ai_history(self, start_time, end_time) -> List[Dict[str, Any]]:
        """收集AI分析历史"""
        analyses = AIAnalysisHistory.objects.filter(
            created_at__range=(start_time, end_time)
        )
        
        history_data = []
        for analysis in analyses:
            history_data.append({
                'analysis_id': analysis.id,
                'input_code': analysis.input_code,
                'confidence': analysis.confidence,
                'processing_time': analysis.processing_time,
                'model_used': analysis.model_used,
                'ai_response': analysis.ai_response,
                'timestamp': analysis.created_at.isoformat()
            })
        
        return history_data

    def _analyze_review_patterns(self, review_feedback: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析审核模式"""
        if not review_feedback:
            return {}

        # 统计审核决定分布
        decisions = [item['decision'] for item in review_feedback]
        decision_counts = {
            'approve': decisions.count('approve'),
            'modify': decisions.count('modify'),
            'reject': decisions.count('reject')
        }

        # 分析置信度与决定的关系
        confidence_analysis = {}
        for decision in ['approve', 'modify', 'reject']:
            decision_items = [item for item in review_feedback if item['decision'] == decision]
            if decision_items:
                confidences = [item['ai_confidence'] for item in decision_items]
                confidence_analysis[decision] = {
                    'avg_confidence': sum(confidences) / len(confidences),
                    'min_confidence': min(confidences),
                    'max_confidence': max(confidences),
                    'count': len(confidences)
                }

        # 识别低置信度但被批准的案例
        low_confidence_approved = [
            item for item in review_feedback
            if item['decision'] == 'approve' and item['ai_confidence'] < 0.7
        ]

        return {
            'decision_distribution': decision_counts,
            'confidence_analysis': confidence_analysis,
            'low_confidence_approved': len(low_confidence_approved),
            'total_reviews': len(review_feedback)
        }

    def _analyze_user_patterns(self, user_feedback: List[Dict[str, Any]]) -> Dict[str, Any]:
        """分析用户反馈模式"""
        if not user_feedback:
            return {}

        # 统计反馈类型分布
        feedback_types = [item['feedback_type'] for item in user_feedback]
        type_counts = {}
        for feedback_type in set(feedback_types):
            type_counts[feedback_type] = feedback_types.count(feedback_type)

        # 分析用户活跃度
        users = [item['user'] for item in user_feedback]
        user_activity = {}
        for user in set(users):
            user_activity[user] = users.count(user)

        # 分析建议修正的模式
        corrections = [
            item['suggested_correction'] for item in user_feedback
            if item['suggested_correction']
        ]

        return {
            'feedback_type_distribution': type_counts,
            'user_activity': user_activity,
            'correction_suggestions': len(corrections),
            'total_feedback': len(user_feedback)
        }

    def _identify_error_patterns(self,
                               review_feedback: List[Dict[str, Any]],
                               user_feedback: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """识别错误模式"""
        error_patterns = []

        # 从审核反馈中识别错误模式
        rejected_items = [item for item in review_feedback if item['decision'] == 'reject']
        modified_items = [item for item in review_feedback if item['decision'] == 'modify']

        # 分析被拒绝的项目
        for item in rejected_items:
            error_patterns.append({
                'type': 'rejected_analysis',
                'input_code': item['input_code'],
                'ai_confidence': item['ai_confidence'],
                'frequency': 1,
                'source': 'review'
            })

        # 分析需要修改的项目
        for item in modified_items:
            error_patterns.append({
                'type': 'incorrect_mapping',
                'input_code': item['input_code'],
                'ai_confidence': item['ai_confidence'],
                'frequency': 1,
                'source': 'review'
            })

        # 从用户反馈中识别错误模式
        negative_feedback = [item for item in user_feedback if item['feedback_type'] == 'negative']

        for item in negative_feedback:
            error_patterns.append({
                'type': 'user_negative',
                'feedback_id': item['feedback_id'],
                'frequency': 1,
                'source': 'user_feedback'
            })

        # 合并相同的错误模式
        merged_patterns = self._merge_error_patterns(error_patterns)

        return merged_patterns

    def _identify_improvements(self,
                             review_patterns: Dict[str, Any],
                             user_patterns: Dict[str, Any]) -> List[Dict[str, Any]]:
        """识别改进机会"""
        improvements = []

        # 基于审核模式的改进
        if review_patterns.get('low_confidence_approved', 0) > 0:
            improvements.append({
                'type': 'confidence_calibration',
                'description': '存在低置信度但被批准的案例，需要调整置信度计算',
                'confidence': 0.8,
                'priority': 'high',
                'suggested_action': 'recalibrate_confidence_thresholds'
            })

        # 基于用户反馈的改进
        correction_count = user_patterns.get('correction_suggestions', 0)
        if correction_count > 5:
            improvements.append({
                'type': 'mapping_improvement',
                'description': f'用户提供了{correction_count}个修正建议，可以用于改进映射规则',
                'confidence': 0.9,
                'priority': 'medium',
                'suggested_action': 'incorporate_user_corrections'
            })

        return improvements

    def _merge_error_patterns(self, error_patterns: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """合并相同的错误模式"""
        pattern_map = {}

        for pattern in error_patterns:
            key = f"{pattern['type']}_{pattern.get('input_code', pattern.get('feedback_id', 'unknown'))}"

            if key in pattern_map:
                pattern_map[key]['frequency'] += 1
            else:
                pattern_map[key] = pattern

        return list(pattern_map.values())

    def _infer_decision(self, row_data) -> str:
        """推断审核决定"""
        if not row_data.final_mapping:
            return 'reject'

        ai_mapping = row_data.ai_analysis.get('suggested_mapping', {}) if row_data.ai_analysis else {}
        final_mapping = row_data.final_mapping

        # 简单比较映射是否相同
        if ai_mapping == final_mapping:
            return 'approve'
        elif final_mapping:
            return 'modify'
        else:
            return 'reject'

    def _prepare_test_data(self, days: int) -> List[Dict[str, Any]]:
        """准备测试数据"""
        end_time = timezone.now()
        start_time = end_time - timedelta(days=days)

        # 获取已完成审核的数据作为测试集
        completed_reviews = ReviewQueue.objects.filter(
            queue_status='completed',
            updated_at__range=(start_time, end_time)
        ).select_related('row_data')[:100]  # 限制数量

        test_data = []
        for review in completed_reviews:
            if review.row_data.ai_analysis and review.row_data.final_mapping:
                test_data.append({
                    'input_code': review.row_data.raw_data.get('产品编码', ''),
                    'expected_mapping': review.row_data.final_mapping,
                    'ai_mapping': review.row_data.ai_analysis.get('suggested_mapping', {}),
                    'ai_confidence': review.row_data.ai_confidence or 0.0
                })

        return test_data

    def _calculate_performance_metrics(self, test_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """计算性能指标"""
        if not test_data:
            return {}

        total_samples = len(test_data)
        correct_predictions = 0
        confidence_sum = 0

        for item in test_data:
            ai_mapping = item['ai_mapping']
            expected_mapping = item['expected_mapping']

            # 简单的准确性检查
            if ai_mapping == expected_mapping:
                correct_predictions += 1

            confidence_sum += item['ai_confidence']

        accuracy = correct_predictions / total_samples if total_samples > 0 else 0
        avg_confidence = confidence_sum / total_samples if total_samples > 0 else 0

        # 计算置信度校准
        high_confidence_items = [item for item in test_data if item['ai_confidence'] >= 0.8]
        high_confidence_accuracy = 0
        if high_confidence_items:
            high_confidence_correct = sum(
                1 for item in high_confidence_items
                if item['ai_mapping'] == item['expected_mapping']
            )
            high_confidence_accuracy = high_confidence_correct / len(high_confidence_items)

        return {
            'accuracy': accuracy,
            'precision': accuracy,  # 简化计算
            'recall': accuracy,     # 简化计算
            'f1_score': accuracy,   # 简化计算
            'average_confidence': avg_confidence,
            'high_confidence_accuracy': high_confidence_accuracy,
            'total_samples': total_samples,
            'correct_predictions': correct_predictions
        }

    def _compare_with_historical_performance(self, current_metrics: Dict[str, Any]) -> Dict[str, Any]:
        """与历史性能比较"""
        try:
            # 获取最近的性能记录
            latest_record = ModelPerformanceMetrics.objects.order_by('-test_date').first()

            if not latest_record:
                return {
                    'has_historical_data': False,
                    'message': '没有历史性能数据'
                }

            # 计算变化
            changes = {}
            for metric in ['accuracy', 'precision', 'recall', 'f1_score']:
                current_value = current_metrics.get(metric, 0)
                historical_value = getattr(latest_record, metric, 0)

                change = current_value - historical_value
                change_percent = (change / historical_value * 100) if historical_value > 0 else 0

                changes[metric] = {
                    'current': current_value,
                    'historical': historical_value,
                    'change': change,
                    'change_percent': change_percent,
                    'improved': change > 0
                }

            return {
                'has_historical_data': True,
                'latest_test_date': latest_record.test_date.isoformat(),
                'changes': changes,
                'overall_improvement': sum(1 for change in changes.values() if change['improved']) >= 2
            }

        except Exception as e:
            logger.error(f"比较历史性能失败: {str(e)}")
            return {
                'has_historical_data': False,
                'error': str(e)
            }

    def _save_performance_metrics(self, metrics: Dict[str, Any]) -> Optional[Any]:
        """保存性能指标"""
        try:
            record = ModelPerformanceMetrics.objects.create(
                model_version='continuous_learning_v1',
                knowledge_base_version='1.0',
                accuracy=metrics.get('accuracy', 0),
                precision=metrics.get('precision', 0),
                recall=metrics.get('recall', 0),
                f1_score=metrics.get('f1_score', 0),
                retrieval_accuracy=metrics.get('high_confidence_accuracy', 0),
                generation_quality=metrics.get('average_confidence', 0),
                test_date=timezone.now(),
                test_samples_count=metrics.get('total_samples', 0),
                notes=f"持续学习评估 - {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )

            logger.info(f"性能指标已保存: {record.id}")
            return record

        except Exception as e:
            logger.error(f"保存性能指标失败: {str(e)}")
            return None

    def _generate_recommendations(self,
                                patterns: Dict[str, Any],
                                performance: Dict[str, Any]) -> List[Dict[str, Any]]:
        """生成改进建议"""
        recommendations = []

        # 基于性能指标的建议
        metrics = performance.get('metrics', {})
        accuracy = metrics.get('accuracy', 0)

        if accuracy < 0.8:
            recommendations.append({
                'type': 'performance_improvement',
                'priority': 'high',
                'title': '提升模型准确性',
                'description': f'当前准确率为{accuracy:.2%}，建议增加训练数据或调整模型参数',
                'suggested_actions': [
                    '收集更多高质量的训练数据',
                    '调整模型超参数',
                    '增加特征工程'
                ]
            })

        # 基于反馈模式的建议
        improvement_opportunities = patterns.get('patterns', {}).get('improvement_opportunities', [])

        if improvement_opportunities:
            recommendations.append({
                'type': 'feedback_integration',
                'priority': 'medium',
                'title': '整合用户反馈',
                'description': f'发现{len(improvement_opportunities)}个改进机会，建议整合到模型中',
                'suggested_actions': [
                    '分析用户反馈模式',
                    '更新知识库条目',
                    '调整映射规则'
                ]
            })

        # 基于历史比较的建议
        historical_comparison = performance.get('historical_comparison', {})
        if historical_comparison.get('has_historical_data') and not historical_comparison.get('overall_improvement'):
            recommendations.append({
                'type': 'performance_regression',
                'priority': 'high',
                'title': '性能回归检查',
                'description': '模型性能相比历史记录有所下降，需要检查原因',
                'suggested_actions': [
                    '检查数据质量变化',
                    '验证模型配置',
                    '回滚到稳定版本'
                ]
            })

        return recommendations

    def _assess_learning_effectiveness(self,
                                     patterns: Dict[str, Any],
                                     performance: Dict[str, Any]) -> Dict[str, Any]:
        """评估学习效果"""
        effectiveness = {
            'overall_score': 0.0,
            'feedback_utilization': 0.0,
            'performance_improvement': 0.0,
            'knowledge_growth': 0.0
        }

        # 评估反馈利用率
        review_patterns = patterns.get('patterns', {}).get('review_patterns', {})
        total_reviews = review_patterns.get('total_reviews', 0)

        if total_reviews > 0:
            # 基于审核决定分布评估
            decision_dist = review_patterns.get('decision_distribution', {})
            approve_rate = decision_dist.get('approve', 0) / total_reviews
            effectiveness['feedback_utilization'] = min(approve_rate * 1.2, 1.0)

        # 评估性能改进
        historical_comparison = performance.get('historical_comparison', {})
        if historical_comparison.get('has_historical_data'):
            changes = historical_comparison.get('changes', {})
            improved_metrics = sum(1 for change in changes.values() if change.get('improved', False))
            total_metrics = len(changes)

            if total_metrics > 0:
                effectiveness['performance_improvement'] = improved_metrics / total_metrics

        # 评估知识增长
        improvement_opportunities = patterns.get('patterns', {}).get('improvement_opportunities', [])
        if improvement_opportunities:
            high_confidence_improvements = sum(
                1 for opp in improvement_opportunities
                if opp.get('confidence', 0) >= 0.8
            )
            effectiveness['knowledge_growth'] = min(high_confidence_improvements / 10, 1.0)

        # 计算总体分数
        effectiveness['overall_score'] = (
            effectiveness['feedback_utilization'] * 0.4 +
            effectiveness['performance_improvement'] * 0.4 +
            effectiveness['knowledge_growth'] * 0.2
        )

        return effectiveness

    def _suggest_next_steps(self,
                          patterns: Dict[str, Any],
                          performance: Dict[str, Any]) -> List[Dict[str, Any]]:
        """建议下一步行动"""
        next_steps = []

        # 基于学习效果建议下一步
        effectiveness = self._assess_learning_effectiveness(patterns, performance)
        overall_score = effectiveness['overall_score']

        if overall_score < 0.6:
            next_steps.append({
                'action': 'increase_feedback_collection',
                'priority': 'high',
                'description': '增加反馈收集频率和质量',
                'timeline': '1-2周',
                'expected_outcome': '提升学习效果和模型性能'
            })

        if effectiveness['performance_improvement'] < 0.5:
            next_steps.append({
                'action': 'model_retraining',
                'priority': 'medium',
                'description': '使用最新数据重新训练模型',
                'timeline': '2-3周',
                'expected_outcome': '改善模型准确性和泛化能力'
            })

        if effectiveness['knowledge_growth'] < 0.3:
            next_steps.append({
                'action': 'knowledge_base_expansion',
                'priority': 'medium',
                'description': '扩展知识库内容和覆盖范围',
                'timeline': '1-2周',
                'expected_outcome': '提升知识库的完整性和准确性'
            })

        # 总是建议定期评估
        next_steps.append({
            'action': 'schedule_regular_evaluation',
            'priority': 'low',
            'description': '建立定期的模型评估和学习机制',
            'timeline': '持续进行',
            'expected_outcome': '确保模型持续改进和优化'
        })

        return next_steps

    def execute_learning_cycle(self,
                             hours: int = 24,
                             auto_apply: bool = True) -> Dict[str, Any]:
        """
        执行完整的学习周期

        Args:
            hours: 学习数据收集时间范围
            auto_apply: 是否自动应用学习结果

        Returns:
            学习周期执行结果
        """
        try:
            logger.info(f"开始执行学习周期，时间范围: {hours}小时")

            # 步骤1: 收集学习数据
            learning_data = self.collect_learning_data(hours)
            if not learning_data['success']:
                return learning_data

            # 步骤2: 分析反馈模式
            patterns = self.analyze_feedback_patterns(learning_data)
            if not patterns['success']:
                return patterns

            # 步骤3: 更新知识库
            kb_update = self.update_knowledge_base(patterns['patterns'], auto_apply)
            if not kb_update['success']:
                return kb_update

            # 步骤4: 评估模型性能
            performance = self.evaluate_model_performance()
            if not performance['success']:
                return performance

            # 步骤5: 生成学习报告
            report = self.generate_learning_report(learning_data, patterns, performance)
            if not report['success']:
                return report

            logger.info("学习周期执行完成")

            return {
                'success': True,
                'cycle_id': f"learning_cycle_{timezone.now().strftime('%Y%m%d_%H%M%S')}",
                'results': {
                    'data_collected': learning_data['stats'],
                    'patterns_analyzed': len(patterns['patterns'].get('improvement_opportunities', [])),
                    'knowledge_base_updates': kb_update,
                    'performance_metrics': performance['metrics'],
                    'report_id': report['report']['report_id']
                },
                'next_cycle_recommended': timezone.now() + timedelta(hours=hours)
            }

        except Exception as e:
            logger.error(f"执行学习周期失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
