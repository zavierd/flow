"""
人工审核服务

提供审核队列管理、审核流程控制和审核结果处理
创建日期：2025-07-28
"""

import logging
from typing import Dict, List, Any, Optional
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.models import User
from django.db.models import Q, Count, Avg

from products.models import (
    ReviewQueue, ImportRowData, AIAnalysisHistory, 
    LearningFeedback, AsyncImportTask
)

logger = logging.getLogger(__name__)


class ReviewService:
    """人工审核服务类"""
    
    def __init__(self):
        self.logger = logger
        
    def get_review_queue(self, 
                        user: User = None,
                        priority: str = None,
                        status: str = None,
                        assigned_only: bool = False,
                        limit: int = 20,
                        offset: int = 0) -> Dict[str, Any]:
        """
        获取审核队列
        
        Args:
            user: 当前用户
            priority: 优先级过滤
            status: 状态过滤
            assigned_only: 只显示分配给当前用户的
            limit: 限制数量
            offset: 偏移量
            
        Returns:
            审核队列数据
        """
        try:
            queryset = ReviewQueue.objects.select_related(
                'row_data', 'row_data__task', 'assigned_to'
            ).filter(is_active=True)
            
            # 应用过滤条件
            if priority:
                queryset = queryset.filter(priority=priority)
            
            if status:
                queryset = queryset.filter(queue_status=status)
            
            if assigned_only and user:
                queryset = queryset.filter(assigned_to=user)
            
            # 排序：优先级 > 创建时间
            queryset = queryset.order_by(
                '-priority', 'created_at'
            )
            
            # 分页
            total_count = queryset.count()
            items = queryset[offset:offset + limit]
            
            # 转换为字典格式
            queue_items = []
            for item in items:
                queue_items.append({
                    'id': item.id,
                    'row_number': item.row_data.row_number,
                    'task_name': item.row_data.task.name,
                    'priority': item.priority,
                    'queue_status': item.queue_status,
                    'assigned_to': item.assigned_to.username if item.assigned_to else None,
                    'assigned_at': item.assigned_at.isoformat() if item.assigned_at else None,
                    'created_at': item.created_at.isoformat(),
                    'estimated_time': item.estimated_time,
                    'raw_data': item.row_data.raw_data,
                    'ai_summary': item.ai_summary,
                    'suggested_action': item.suggested_action,
                    'ai_confidence': item.row_data.ai_confidence or 0.0,
                    'ai_reasoning': item.row_data.ai_reasoning or ''
                })
            
            return {
                'success': True,
                'items': queue_items,
                'total_count': total_count,
                'has_more': offset + limit < total_count,
                'next_offset': offset + limit if offset + limit < total_count else None
            }
            
        except Exception as e:
            logger.error(f"获取审核队列失败: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'items': [],
                'total_count': 0
            }
    
    def assign_review(self, review_id: int, user: User) -> Dict[str, Any]:
        """
        分配审核任务
        
        Args:
            review_id: 审核ID
            user: 分配给的用户
            
        Returns:
            操作结果
        """
        try:
            with transaction.atomic():
                review = ReviewQueue.objects.select_for_update().get(
                    id=review_id, is_active=True
                )
                
                if review.queue_status != 'pending':
                    return {
                        'success': False,
                        'error': f'审核任务状态不正确: {review.queue_status}'
                    }
                
                # 分配给用户
                review.assign_to_user(user)
                
                logger.info(f"审核任务已分配: {review_id} -> {user.username}")
                
                return {
                    'success': True,
                    'message': '审核任务分配成功',
                    'review_id': review_id,
                    'assigned_to': user.username
                }
                
        except ReviewQueue.DoesNotExist:
            return {
                'success': False,
                'error': '审核任务不存在'
            }
        except Exception as e:
            logger.error(f"分配审核任务失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def start_review(self, review_id: int, user: User) -> Dict[str, Any]:
        """
        开始审核
        
        Args:
            review_id: 审核ID
            user: 审核用户
            
        Returns:
            操作结果
        """
        try:
            with transaction.atomic():
                review = ReviewQueue.objects.select_for_update().get(
                    id=review_id, is_active=True
                )
                
                # 检查权限
                if review.assigned_to != user:
                    return {
                        'success': False,
                        'error': '无权限审核此任务'
                    }
                
                if review.queue_status != 'assigned':
                    return {
                        'success': False,
                        'error': f'审核任务状态不正确: {review.queue_status}'
                    }
                
                # 开始审核
                review.start_review()
                
                logger.info(f"开始审核: {review_id} by {user.username}")
                
                return {
                    'success': True,
                    'message': '审核已开始',
                    'review_id': review_id
                }
                
        except ReviewQueue.DoesNotExist:
            return {
                'success': False,
                'error': '审核任务不存在'
            }
        except Exception as e:
            logger.error(f"开始审核失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def submit_review(self, 
                     review_id: int,
                     user: User,
                     decision: str,
                     corrected_data: Dict[str, Any] = None,
                     feedback: str = '',
                     confidence_rating: float = None) -> Dict[str, Any]:
        """
        提交审核结果
        
        Args:
            review_id: 审核ID
            user: 审核用户
            decision: 审核决定 (approve/reject/modify)
            corrected_data: 修正后的数据
            feedback: 审核反馈
            confidence_rating: 对AI分析的置信度评分
            
        Returns:
            操作结果
        """
        try:
            with transaction.atomic():
                review = ReviewQueue.objects.select_for_update().get(
                    id=review_id, is_active=True
                )
                
                # 检查权限
                if review.assigned_to != user:
                    return {
                        'success': False,
                        'error': '无权限审核此任务'
                    }
                
                if review.queue_status != 'in_review':
                    return {
                        'success': False,
                        'error': f'审核任务状态不正确: {review.queue_status}'
                    }
                
                # 更新行数据状态
                row_data = review.row_data
                
                if decision == 'approve':
                    # 批准：使用AI建议的映射
                    row_data.status = 'approved'
                    row_data.final_mapping = row_data.ai_analysis.get('suggested_mapping', {})
                    
                elif decision == 'modify':
                    # 修改：使用人工修正的数据
                    row_data.status = 'modified'
                    row_data.final_mapping = corrected_data or {}
                    
                elif decision == 'reject':
                    # 拒绝：标记为需要重新处理
                    row_data.status = 'rejected'
                    row_data.final_mapping = {}
                
                # 保存审核信息
                row_data.reviewed_by = user
                row_data.reviewed_at = timezone.now()
                row_data.review_feedback = feedback
                row_data.save()
                
                # 完成审核
                review.complete_review()
                
                # 记录学习反馈
                self._record_learning_feedback(
                    review, user, decision, corrected_data, 
                    feedback, confidence_rating
                )
                
                logger.info(f"审核完成: {review_id} by {user.username}, 决定: {decision}")
                
                return {
                    'success': True,
                    'message': '审核提交成功',
                    'review_id': review_id,
                    'decision': decision
                }
                
        except ReviewQueue.DoesNotExist:
            return {
                'success': False,
                'error': '审核任务不存在'
            }
        except Exception as e:
            logger.error(f"提交审核失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_review_statistics(self, user: User = None) -> Dict[str, Any]:
        """
        获取审核统计信息
        
        Args:
            user: 用户（可选，获取个人统计）
            
        Returns:
            统计信息
        """
        try:
            base_queryset = ReviewQueue.objects.filter(is_active=True)
            
            if user:
                base_queryset = base_queryset.filter(assigned_to=user)
            
            # 基础统计
            total_reviews = base_queryset.count()
            pending_reviews = base_queryset.filter(queue_status='pending').count()
            in_progress_reviews = base_queryset.filter(queue_status='in_review').count()
            completed_reviews = base_queryset.filter(queue_status='completed').count()
            
            # 优先级分布
            priority_stats = base_queryset.values('priority').annotate(
                count=Count('id')
            ).order_by('priority')
            
            # 平均处理时间（模拟）
            avg_processing_time = base_queryset.aggregate(
                avg_time=Avg('estimated_time')
            )['avg_time'] or 0
            
            return {
                'success': True,
                'total_reviews': total_reviews,
                'pending_reviews': pending_reviews,
                'in_progress_reviews': in_progress_reviews,
                'completed_reviews': completed_reviews,
                'completion_rate': (completed_reviews / total_reviews * 100) if total_reviews > 0 else 0,
                'priority_distribution': {
                    item['priority']: item['count'] for item in priority_stats
                },
                'average_processing_time': round(avg_processing_time, 2)
            }
            
        except Exception as e:
            logger.error(f"获取审核统计失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _record_learning_feedback(self,
                                 review: ReviewQueue,
                                 user: User,
                                 decision: str,
                                 corrected_data: Dict[str, Any],
                                 feedback: str,
                                 confidence_rating: float):
        """记录学习反馈"""
        try:
            # 获取相关的AI分析历史
            ai_analysis = AIAnalysisHistory.objects.filter(
                input_code=review.row_data.raw_data.get('产品编码', ''),
                created_at__lte=review.created_at
            ).order_by('-created_at').first()
            
            # 创建学习反馈记录
            LearningFeedback.objects.create(
                ai_analysis=ai_analysis,
                reviewer=user,
                feedback_type='human_review',
                original_confidence=review.row_data.ai_confidence or 0.0,
                human_confidence=confidence_rating or 0.0,
                is_correct=(decision == 'approve'),
                corrected_mapping=corrected_data or {},
                feedback_notes=feedback,
                improvement_suggestions=self._generate_improvement_suggestions(
                    decision, review.ai_summary, corrected_data
                )
            )
            
        except Exception as e:
            logger.error(f"记录学习反馈失败: {str(e)}")
    
    def _generate_improvement_suggestions(self,
                                        decision: str,
                                        ai_summary: Dict[str, Any],
                                        corrected_data: Dict[str, Any]) -> List[str]:
        """生成改进建议"""
        suggestions = []
        
        if decision == 'reject':
            suggestions.append('AI分析结果完全不正确，需要改进模型')
        elif decision == 'modify':
            suggestions.append('AI分析部分正确，但需要人工修正')
            if corrected_data:
                suggestions.append(f'主要修正字段: {", ".join(corrected_data.keys())}')
        else:
            suggestions.append('AI分析结果正确，可以增强模型置信度')
        
        return suggestions
