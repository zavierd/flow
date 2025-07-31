"""
批量审核决策服务
支持批量审核操作、快速决策模板和智能批量处理
"""

import logging
import json
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from django.db import transaction
from django.contrib.auth.models import User
from django.utils import timezone
from django.db.models import Q, Count, Avg

from products.models import ReviewQueue, ImportRowData, LearningFeedback
from products.services.enhanced_review_service import EnhancedReviewService

logger = logging.getLogger(__name__)


@dataclass
class BatchDecision:
    """批量决策数据类"""
    decision: str  # approve, reject, modify, need_expert
    review_ids: List[int]
    corrected_data: Dict[str, Any] = None
    feedback: str = ''
    confidence_rating: int = None
    apply_template: str = None


@dataclass
class BatchOperationResult:
    """批量操作结果数据类"""
    success: bool
    total_count: int
    success_count: int
    failed_count: int
    success_ids: List[int]
    failed_items: List[Dict[str, Any]]
    processing_time: float
    summary: Dict[str, Any]
    error_message: str = ''


@dataclass
class QuickTemplate:
    """快速决策模板数据类"""
    name: str
    decision: str
    description: str
    conditions: Dict[str, Any]
    default_feedback: str
    auto_apply: bool = False


class BatchReviewService:
    """批量审核决策服务"""
    
    def __init__(self):
        self.enhanced_service = EnhancedReviewService()
        
        # 预定义快速模板
        self.quick_templates = {
            'high_confidence_approve': QuickTemplate(
                name='高置信度批准',
                decision='approve',
                description='AI置信度≥90%的任务自动批准',
                conditions={'min_confidence': 0.9, 'no_validation_issues': True},
                default_feedback='AI分析置信度高，自动批准',
                auto_apply=True
            ),
            'low_confidence_expert': QuickTemplate(
                name='低置信度专家审核',
                decision='need_expert',
                description='AI置信度<60%的任务转专家审核',
                conditions={'max_confidence': 0.6},
                default_feedback='AI分析置信度低，需要专家审核',
                auto_apply=False
            ),
            'format_error_reject': QuickTemplate(
                name='格式错误拒绝',
                decision='reject',
                description='数据格式错误的任务直接拒绝',
                conditions={'has_format_errors': True},
                default_feedback='数据格式错误，需要重新整理',
                auto_apply=False
            ),
            'dimension_mismatch_modify': QuickTemplate(
                name='尺寸不匹配修正',
                decision='modify',
                description='编码与尺寸不匹配的任务需要修正',
                conditions={'dimension_mismatch': True},
                default_feedback='编码与尺寸信息不匹配，需要修正',
                auto_apply=False
            )
        }
    
    def execute_batch_decision(self, 
                             batch_decision: BatchDecision,
                             user: User) -> BatchOperationResult:
        """
        执行批量审核决策
        
        Args:
            batch_decision: 批量决策信息
            user: 执行用户
            
        Returns:
            批量操作结果
        """
        start_time = timezone.now()
        logger.info(f"开始批量审核决策: {len(batch_decision.review_ids)} 个任务")
        
        success_ids = []
        failed_items = []
        
        try:
            with transaction.atomic():
                # 获取所有相关的审核任务
                reviews = ReviewQueue.objects.select_for_update().filter(
                    id__in=batch_decision.review_ids,
                    is_active=True
                )
                
                # 验证权限和状态
                validation_result = self._validate_batch_reviews(reviews, user)
                if not validation_result['valid']:
                    return BatchOperationResult(
                        success=False,
                        total_count=len(batch_decision.review_ids),
                        success_count=0,
                        failed_count=len(batch_decision.review_ids),
                        success_ids=[],
                        failed_items=[{
                            'review_id': rid,
                            'error': validation_result['error']
                        } for rid in batch_decision.review_ids],
                        processing_time=0,
                        summary={},
                        error_message=validation_result['error']
                    )
                
                # 应用快速模板（如果指定）
                if batch_decision.apply_template:
                    batch_decision = self._apply_quick_template(
                        batch_decision, batch_decision.apply_template
                    )
                
                # 逐个处理审核任务
                for review in reviews:
                    try:
                        result = self._process_single_review(
                            review, batch_decision, user
                        )
                        
                        if result['success']:
                            success_ids.append(review.id)
                        else:
                            failed_items.append({
                                'review_id': review.id,
                                'error': result['error']
                            })
                            
                    except Exception as e:
                        logger.error(f"处理审核任务 {review.id} 失败: {e}")
                        failed_items.append({
                            'review_id': review.id,
                            'error': str(e)
                        })
                
                # 记录批量操作
                self._record_batch_operation(
                    batch_decision, user, success_ids, failed_items
                )
                
                processing_time = (timezone.now() - start_time).total_seconds()
                
                # 生成操作摘要
                summary = self._generate_operation_summary(
                    batch_decision, success_ids, failed_items
                )
                
                return BatchOperationResult(
                    success=len(failed_items) == 0,
                    total_count=len(batch_decision.review_ids),
                    success_count=len(success_ids),
                    failed_count=len(failed_items),
                    success_ids=success_ids,
                    failed_items=failed_items,
                    processing_time=processing_time,
                    summary=summary
                )
                
        except Exception as e:
            logger.error(f"批量审核决策失败: {e}")
            processing_time = (timezone.now() - start_time).total_seconds()
            
            return BatchOperationResult(
                success=False,
                total_count=len(batch_decision.review_ids),
                success_count=0,
                failed_count=len(batch_decision.review_ids),
                success_ids=[],
                failed_items=[{
                    'review_id': rid,
                    'error': str(e)
                } for rid in batch_decision.review_ids],
                processing_time=processing_time,
                summary={},
                error_message=str(e)
            )
    
    def get_batch_suggestions(self, 
                            review_ids: List[int],
                            user: User) -> Dict[str, Any]:
        """
        获取批量操作建议
        
        Args:
            review_ids: 审核任务ID列表
            user: 当前用户
            
        Returns:
            批量操作建议
        """
        try:
            reviews = ReviewQueue.objects.filter(
                id__in=review_ids,
                is_active=True
            ).select_related('row_data')
            
            if not reviews.exists():
                return {
                    'success': False,
                    'error': '没有找到有效的审核任务'
                }
            
            # 分析任务特征
            analysis = self._analyze_batch_characteristics(reviews)
            
            # 生成建议
            suggestions = self._generate_batch_suggestions(analysis)
            
            # 检查可应用的快速模板
            applicable_templates = self._find_applicable_templates(analysis)
            
            return {
                'success': True,
                'total_count': len(review_ids),
                'analysis': analysis,
                'suggestions': suggestions,
                'applicable_templates': applicable_templates,
                'quick_actions': self._get_quick_actions(analysis)
            }
            
        except Exception as e:
            logger.error(f"获取批量建议失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def apply_smart_batch_processing(self, 
                                   review_ids: List[int],
                                   user: User,
                                   auto_approve_threshold: float = 0.9,
                                   auto_expert_threshold: float = 0.6) -> BatchOperationResult:
        """
        智能批量处理
        
        Args:
            review_ids: 审核任务ID列表
            user: 执行用户
            auto_approve_threshold: 自动批准阈值
            auto_expert_threshold: 自动转专家阈值
            
        Returns:
            批量操作结果
        """
        try:
            reviews = ReviewQueue.objects.filter(
                id__in=review_ids,
                is_active=True
            ).select_related('row_data')
            
            # 按置信度和验证结果分组
            auto_approve_ids = []
            auto_expert_ids = []
            manual_review_ids = []
            
            for review in reviews:
                ai_summary = review.ai_summary or {}
                confidence = ai_summary.get('confidence', 0)
                
                # 获取验证结果
                validation_issues = self._check_validation_issues(review)
                
                if confidence >= auto_approve_threshold and not validation_issues:
                    auto_approve_ids.append(review.id)
                elif confidence <= auto_expert_threshold:
                    auto_expert_ids.append(review.id)
                else:
                    manual_review_ids.append(review.id)
            
            results = []
            
            # 自动批准高置信度任务
            if auto_approve_ids:
                approve_decision = BatchDecision(
                    decision='approve',
                    review_ids=auto_approve_ids,
                    feedback='AI分析置信度高，自动批准',
                    confidence_rating=5
                )
                approve_result = self.execute_batch_decision(approve_decision, user)
                results.append(('auto_approve', approve_result))
            
            # 自动转专家审核低置信度任务
            if auto_expert_ids:
                expert_decision = BatchDecision(
                    decision='need_expert',
                    review_ids=auto_expert_ids,
                    feedback='AI分析置信度低，转专家审核'
                )
                expert_result = self.execute_batch_decision(expert_decision, user)
                results.append(('auto_expert', expert_result))
            
            # 合并结果
            total_success = sum(r[1].success_count for r in results)
            total_failed = sum(r[1].failed_count for r in results)
            all_success_ids = []
            all_failed_items = []
            
            for action_type, result in results:
                all_success_ids.extend(result.success_ids)
                all_failed_items.extend(result.failed_items)
            
            return BatchOperationResult(
                success=total_failed == 0,
                total_count=len(review_ids),
                success_count=total_success,
                failed_count=total_failed,
                success_ids=all_success_ids,
                failed_items=all_failed_items,
                processing_time=sum(r[1].processing_time for r in results),
                summary={
                    'auto_approved': len(auto_approve_ids),
                    'auto_expert': len(auto_expert_ids),
                    'manual_review': len(manual_review_ids),
                    'actions_taken': [r[0] for r in results]
                }
            )
            
        except Exception as e:
            logger.error(f"智能批量处理失败: {e}")
            return BatchOperationResult(
                success=False,
                total_count=len(review_ids),
                success_count=0,
                failed_count=len(review_ids),
                success_ids=[],
                failed_items=[{
                    'review_id': rid,
                    'error': str(e)
                } for rid in review_ids],
                processing_time=0,
                summary={},
                error_message=str(e)
            )
    
    def get_quick_templates(self) -> Dict[str, QuickTemplate]:
        """获取快速决策模板"""
        return self.quick_templates
    
    def create_custom_template(self, 
                             name: str,
                             decision: str,
                             description: str,
                             conditions: Dict[str, Any],
                             default_feedback: str,
                             user: User) -> Dict[str, Any]:
        """
        创建自定义模板
        
        Args:
            name: 模板名称
            decision: 决策类型
            description: 模板描述
            conditions: 应用条件
            default_feedback: 默认反馈
            user: 创建用户
            
        Returns:
            创建结果
        """
        try:
            template_key = f"custom_{name.lower().replace(' ', '_')}"
            
            custom_template = QuickTemplate(
                name=name,
                decision=decision,
                description=description,
                conditions=conditions,
                default_feedback=default_feedback,
                auto_apply=False
            )
            
            # 保存到用户的自定义模板中
            # 这里可以扩展为保存到数据库
            
            logger.info(f"用户 {user.username} 创建自定义模板: {name}")
            
            return {
                'success': True,
                'template_key': template_key,
                'template': asdict(custom_template)
            }
            
        except Exception as e:
            logger.error(f"创建自定义模板失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def _validate_batch_reviews(self, reviews, user: User) -> Dict[str, Any]:
        """验证批量审核任务"""
        try:
            invalid_reviews = []

            for review in reviews:
                # 检查权限
                if review.assigned_to and review.assigned_to != user:
                    if not user.has_perm('products.assign_reviews'):
                        invalid_reviews.append({
                            'id': review.id,
                            'error': '无权限审核此任务'
                        })
                        continue

                # 检查状态
                if review.queue_status not in ['assigned', 'in_review']:
                    invalid_reviews.append({
                        'id': review.id,
                        'error': f'任务状态不正确: {review.queue_status}'
                    })

            if invalid_reviews:
                return {
                    'valid': False,
                    'error': f'发现 {len(invalid_reviews)} 个无效任务',
                    'invalid_reviews': invalid_reviews
                }

            return {'valid': True}

        except Exception as e:
            return {
                'valid': False,
                'error': str(e)
            }

    def _apply_quick_template(self,
                            batch_decision: BatchDecision,
                            template_name: str) -> BatchDecision:
        """应用快速模板"""
        template = self.quick_templates.get(template_name)
        if not template:
            return batch_decision

        # 更新批量决策
        batch_decision.decision = template.decision
        if not batch_decision.feedback:
            batch_decision.feedback = template.default_feedback

        return batch_decision

    def _process_single_review(self,
                             review: ReviewQueue,
                             batch_decision: BatchDecision,
                             user: User) -> Dict[str, Any]:
        """处理单个审核任务"""
        try:
            # 如果任务未分配，先分配给当前用户
            if not review.assigned_to:
                review.assign_to_user(user)

            # 如果任务未开始，先开始审核
            if review.queue_status == 'assigned':
                review.start_review()

            # 使用增强审核服务提交审核
            result = self.enhanced_service.submit_review(
                review_id=review.id,
                user=user,
                decision=batch_decision.decision,
                corrected_data=batch_decision.corrected_data,
                feedback=batch_decision.feedback,
                confidence_rating=batch_decision.confidence_rating
            )

            return result

        except Exception as e:
            logger.error(f"处理单个审核任务失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def _analyze_batch_characteristics(self, reviews) -> Dict[str, Any]:
        """分析批量任务特征"""
        try:
            total_count = reviews.count()

            # 置信度分析
            confidences = []
            high_confidence_count = 0
            low_confidence_count = 0

            # 验证问题分析
            validation_issues_count = 0
            format_errors_count = 0
            dimension_mismatches_count = 0

            # 优先级分析
            priority_distribution = {}

            for review in reviews:
                ai_summary = review.ai_summary or {}
                confidence = ai_summary.get('confidence', 0)
                confidences.append(confidence)

                if confidence >= 0.9:
                    high_confidence_count += 1
                elif confidence <= 0.6:
                    low_confidence_count += 1

                # 检查验证问题
                if self._check_validation_issues(review):
                    validation_issues_count += 1

                if self._check_format_errors(review):
                    format_errors_count += 1

                if self._check_dimension_mismatch(review):
                    dimension_mismatches_count += 1

                # 优先级统计
                priority = review.priority
                priority_distribution[priority] = priority_distribution.get(priority, 0) + 1

            avg_confidence = sum(confidences) / len(confidences) if confidences else 0

            return {
                'total_count': total_count,
                'avg_confidence': avg_confidence,
                'high_confidence_count': high_confidence_count,
                'low_confidence_count': low_confidence_count,
                'validation_issues_count': validation_issues_count,
                'format_errors_count': format_errors_count,
                'dimension_mismatches_count': dimension_mismatches_count,
                'priority_distribution': priority_distribution,
                'confidence_distribution': {
                    'high': high_confidence_count,
                    'medium': total_count - high_confidence_count - low_confidence_count,
                    'low': low_confidence_count
                }
            }

        except Exception as e:
            logger.error(f"分析批量任务特征失败: {e}")
            return {}

    def _generate_batch_suggestions(self, analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """生成批量操作建议"""
        suggestions = []

        total_count = analysis.get('total_count', 0)
        high_confidence_count = analysis.get('high_confidence_count', 0)
        low_confidence_count = analysis.get('low_confidence_count', 0)
        validation_issues_count = analysis.get('validation_issues_count', 0)

        # 高置信度批准建议
        if high_confidence_count > 0:
            suggestions.append({
                'type': 'batch_approve',
                'title': f'批量批准 {high_confidence_count} 个高置信度任务',
                'description': 'AI分析置信度≥90%的任务可以批量批准',
                'count': high_confidence_count,
                'confidence': 'high',
                'template': 'high_confidence_approve'
            })

        # 低置信度专家审核建议
        if low_confidence_count > 0:
            suggestions.append({
                'type': 'batch_expert',
                'title': f'转专家审核 {low_confidence_count} 个低置信度任务',
                'description': 'AI分析置信度≤60%的任务建议转专家审核',
                'count': low_confidence_count,
                'confidence': 'low',
                'template': 'low_confidence_expert'
            })

        # 验证问题处理建议
        if validation_issues_count > 0:
            suggestions.append({
                'type': 'batch_review',
                'title': f'人工审核 {validation_issues_count} 个有验证问题的任务',
                'description': '存在数据验证问题的任务需要人工仔细审核',
                'count': validation_issues_count,
                'confidence': 'medium'
            })

        # 智能批量处理建议
        if total_count >= 10:
            suggestions.append({
                'type': 'smart_batch',
                'title': f'智能批量处理全部 {total_count} 个任务',
                'description': '根据AI置信度和验证结果自动分类处理',
                'count': total_count,
                'confidence': 'mixed'
            })

        return suggestions

    def _find_applicable_templates(self, analysis: Dict[str, Any]) -> List[str]:
        """查找可应用的快速模板"""
        applicable = []

        # 检查每个模板的条件
        for template_name, template in self.quick_templates.items():
            conditions = template.conditions

            if self._check_template_conditions(analysis, conditions):
                applicable.append(template_name)

        return applicable

    def _check_template_conditions(self,
                                 analysis: Dict[str, Any],
                                 conditions: Dict[str, Any]) -> bool:
        """检查模板应用条件"""
        try:
            # 最小置信度检查
            if 'min_confidence' in conditions:
                avg_confidence = analysis.get('avg_confidence', 0)
                if avg_confidence < conditions['min_confidence']:
                    return False

            # 最大置信度检查
            if 'max_confidence' in conditions:
                avg_confidence = analysis.get('avg_confidence', 1)
                if avg_confidence > conditions['max_confidence']:
                    return False

            # 无验证问题检查
            if conditions.get('no_validation_issues'):
                validation_issues = analysis.get('validation_issues_count', 0)
                if validation_issues > 0:
                    return False

            # 格式错误检查
            if conditions.get('has_format_errors'):
                format_errors = analysis.get('format_errors_count', 0)
                if format_errors == 0:
                    return False

            # 尺寸不匹配检查
            if conditions.get('dimension_mismatch'):
                dimension_mismatches = analysis.get('dimension_mismatches_count', 0)
                if dimension_mismatches == 0:
                    return False

            return True

        except Exception as e:
            logger.error(f"检查模板条件失败: {e}")
            return False

    def _get_quick_actions(self, analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """获取快速操作"""
        actions = []

        total_count = analysis.get('total_count', 0)

        # 全部批准
        actions.append({
            'action': 'approve_all',
            'title': '全部批准',
            'description': f'批准全部 {total_count} 个任务',
            'icon': 'check-circle',
            'color': 'success'
        })

        # 全部拒绝
        actions.append({
            'action': 'reject_all',
            'title': '全部拒绝',
            'description': f'拒绝全部 {total_count} 个任务',
            'icon': 'times-circle',
            'color': 'danger'
        })

        # 转专家审核
        actions.append({
            'action': 'expert_all',
            'title': '转专家审核',
            'description': f'将全部 {total_count} 个任务转给专家审核',
            'icon': 'user-graduate',
            'color': 'warning'
        })

        # 智能处理
        if total_count >= 5:
            actions.append({
                'action': 'smart_process',
                'title': '智能处理',
                'description': '根据AI分析结果自动分类处理',
                'icon': 'brain',
                'color': 'info'
            })

        return actions

    def _check_validation_issues(self, review: ReviewQueue) -> bool:
        """检查验证问题"""
        try:
            ai_summary = review.ai_summary or {}
            validation_summary = ai_summary.get('validation_summary', {})

            # 检查是否有关键问题
            critical_issues = validation_summary.get('critical_issues', [])
            if critical_issues:
                return True

            # 检查验证分数
            validation_score = validation_summary.get('validation_score', 1.0)
            if validation_score < 0.8:
                return True

            return False

        except Exception as e:
            logger.error(f"检查验证问题失败: {e}")
            return False

    def _check_format_errors(self, review: ReviewQueue) -> bool:
        """检查格式错误"""
        try:
            raw_data = review.row_data.raw_data

            # 检查产品编码格式
            product_code = raw_data.get('产品编码', '')
            if product_code:
                import re
                if not re.match(r'^[A-Z]+-[A-Z]+\d+-\d+-[LR]?$', product_code):
                    return True

            # 检查尺寸数值格式
            for field in ['宽度', '高度', '深度']:
                value = raw_data.get(field, '')
                if value:
                    try:
                        float_value = float(str(value))
                        if float_value <= 0:
                            return True
                    except (ValueError, TypeError):
                        return True

            return False

        except Exception as e:
            logger.error(f"检查格式错误失败: {e}")
            return False

    def _check_dimension_mismatch(self, review: ReviewQueue) -> bool:
        """检查尺寸不匹配"""
        try:
            raw_data = review.row_data.raw_data
            product_code = raw_data.get('产品编码', '')
            width = raw_data.get('宽度', '')

            if product_code and width:
                import re
                width_match = re.search(r'W(\d+)', product_code)
                if width_match:
                    code_width = int(width_match.group(1))
                    try:
                        actual_width = int(float(str(width)))
                        if abs(code_width - actual_width) > 5:  # 允许5cm误差
                            return True
                    except (ValueError, TypeError):
                        return True

            return False

        except Exception as e:
            logger.error(f"检查尺寸不匹配失败: {e}")
            return False

    def _record_batch_operation(self,
                              batch_decision: BatchDecision,
                              user: User,
                              success_ids: List[int],
                              failed_items: List[Dict[str, Any]]):
        """记录批量操作"""
        try:
            # 创建批量操作记录
            operation_data = {
                'decision': batch_decision.decision,
                'total_count': len(batch_decision.review_ids),
                'success_count': len(success_ids),
                'failed_count': len(failed_items),
                'success_ids': success_ids,
                'failed_items': failed_items,
                'feedback': batch_decision.feedback,
                'template_used': batch_decision.apply_template
            }

            # 这里可以保存到数据库或日志
            logger.info(f"批量操作记录: 用户 {user.username}, 决策 {batch_decision.decision}, "
                       f"成功 {len(success_ids)}, 失败 {len(failed_items)}")

        except Exception as e:
            logger.error(f"记录批量操作失败: {e}")

    def _generate_operation_summary(self,
                                  batch_decision: BatchDecision,
                                  success_ids: List[int],
                                  failed_items: List[Dict[str, Any]]) -> Dict[str, Any]:
        """生成操作摘要"""
        try:
            return {
                'decision': batch_decision.decision,
                'total_requested': len(batch_decision.review_ids),
                'successful': len(success_ids),
                'failed': len(failed_items),
                'success_rate': len(success_ids) / len(batch_decision.review_ids) if batch_decision.review_ids else 0,
                'template_used': batch_decision.apply_template,
                'feedback_provided': bool(batch_decision.feedback),
                'common_errors': self._analyze_common_errors(failed_items)
            }

        except Exception as e:
            logger.error(f"生成操作摘要失败: {e}")
            return {}

    def _analyze_common_errors(self, failed_items: List[Dict[str, Any]]) -> List[str]:
        """分析常见错误"""
        try:
            error_counts = {}

            for item in failed_items:
                error = item.get('error', '')
                error_counts[error] = error_counts.get(error, 0) + 1

            # 返回最常见的错误
            common_errors = sorted(error_counts.items(), key=lambda x: x[1], reverse=True)
            return [error for error, count in common_errors[:3]]

        except Exception as e:
            logger.error(f"分析常见错误失败: {e}")
            return []


# 全局实例
batch_review_service = BatchReviewService()
