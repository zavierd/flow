"""
增强的审核员任务认领和处理服务
提供智能任务分配、批量操作、审核质量跟踪等高级功能
"""

import logging
from typing import Dict, List, Any, Optional, Tuple, Set
from django.db import transaction, models
from django.utils import timezone
from django.contrib.auth.models import User
from django.db.models import Q, Count, Avg, F, Case, When
from django.core.cache import cache
from datetime import timedelta

from products.models import (
    ReviewQueue, ImportRowData, AIAnalysisHistory, 
    LearningFeedback, AsyncImportTask
)
from .review_service import ReviewService

logger = logging.getLogger(__name__)


class EnhancedReviewService(ReviewService):
    """增强的审核服务类"""
    
    def __init__(self):
        super().__init__()
        self.cache_timeout = 300  # 5分钟缓存
        
        # 智能分配配置
        self.assignment_config = {
            'max_concurrent_reviews': 5,      # 每个审核员最大并发审核数
            'skill_matching_weight': 0.3,     # 技能匹配权重
            'workload_balance_weight': 0.4,   # 工作负载平衡权重
            'priority_weight': 0.3,           # 优先级权重
            'auto_assignment_enabled': True,  # 是否启用自动分配
        }
        
        # 质量跟踪配置
        self.quality_config = {
            'accuracy_threshold': 0.85,       # 准确率阈值
            'speed_threshold': 10,            # 速度阈值（分钟）
            'consistency_threshold': 0.9,     # 一致性阈值
        }
    
    def get_available_reviewers(self, 
                              priority: str = None,
                              required_skills: List[str] = None) -> List[Dict[str, Any]]:
        """
        获取可用的审核员列表
        
        Args:
            priority: 任务优先级
            required_skills: 需要的技能
            
        Returns:
            可用审核员列表
        """
        try:
            # 获取有审核权限的用户
            reviewers = User.objects.filter(
                is_active=True,
                user_permissions__codename='change_reviewqueue'
            ).distinct()
            
            reviewer_info = []
            
            for reviewer in reviewers:
                # 获取当前工作负载
                current_workload = ReviewQueue.objects.filter(
                    assigned_to=reviewer,
                    queue_status__in=['assigned', 'in_review'],
                    is_active=True
                ).count()
                
                # 检查是否可以接受新任务
                can_accept = current_workload < self.assignment_config['max_concurrent_reviews']
                
                # 获取审核员统计信息
                stats = self._get_reviewer_stats(reviewer)
                
                # 计算技能匹配度
                skill_match_score = self._calculate_skill_match(reviewer, required_skills)
                
                reviewer_info.append({
                    'user_id': reviewer.id,
                    'username': reviewer.username,
                    'full_name': reviewer.get_full_name() or reviewer.username,
                    'current_workload': current_workload,
                    'max_workload': self.assignment_config['max_concurrent_reviews'],
                    'can_accept': can_accept,
                    'skill_match_score': skill_match_score,
                    'stats': stats,
                    'availability_score': self._calculate_availability_score(
                        current_workload, stats, skill_match_score
                    )
                })
            
            # 按可用性分数排序
            reviewer_info.sort(key=lambda x: x['availability_score'], reverse=True)
            
            return reviewer_info
            
        except Exception as e:
            logger.error(f"获取可用审核员失败: {str(e)}")
            return []
    
    def smart_assign_review(self, 
                          review_id: int,
                          preferred_reviewer: User = None,
                          auto_start: bool = False) -> Dict[str, Any]:
        """
        智能分配审核任务
        
        Args:
            review_id: 审核ID
            preferred_reviewer: 首选审核员
            auto_start: 是否自动开始审核
            
        Returns:
            分配结果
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
                
                # 如果指定了首选审核员，检查其可用性
                if preferred_reviewer:
                    availability = self._check_reviewer_availability(preferred_reviewer)
                    if availability['can_accept']:
                        selected_reviewer = preferred_reviewer
                    else:
                        return {
                            'success': False,
                            'error': f'首选审核员不可用: {availability["reason"]}'
                        }
                else:
                    # 智能选择最佳审核员
                    selected_reviewer = self._select_best_reviewer(review)
                    if not selected_reviewer:
                        return {
                            'success': False,
                            'error': '没有可用的审核员'
                        }
                
                # 分配任务
                review.assign_to_user(selected_reviewer)
                
                # 如果启用自动开始，直接开始审核
                if auto_start:
                    review.start_review()
                
                # 记录分配日志
                self._log_assignment(review, selected_reviewer, auto_start)
                
                logger.info(f"智能分配审核任务: {review_id} -> {selected_reviewer.username}")
                
                return {
                    'success': True,
                    'message': '审核任务分配成功',
                    'review_id': review_id,
                    'assigned_to': selected_reviewer.username,
                    'auto_started': auto_start
                }
                
        except ReviewQueue.DoesNotExist:
            return {
                'success': False,
                'error': '审核任务不存在'
            }
        except Exception as e:
            logger.error(f"智能分配审核任务失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def batch_assign_reviews(self, 
                           review_ids: List[int],
                           assignment_strategy: str = 'balanced') -> Dict[str, Any]:
        """
        批量分配审核任务
        
        Args:
            review_ids: 审核ID列表
            assignment_strategy: 分配策略 ('balanced', 'skill_based', 'priority_based')
            
        Returns:
            批量分配结果
        """
        try:
            results = {
                'success': True,
                'total_tasks': len(review_ids),
                'assigned_tasks': 0,
                'failed_tasks': 0,
                'assignments': [],
                'errors': []
            }
            
            # 获取可用审核员
            available_reviewers = self.get_available_reviewers()
            if not available_reviewers:
                return {
                    'success': False,
                    'error': '没有可用的审核员'
                }
            
            # 根据策略分配任务
            if assignment_strategy == 'balanced':
                assignments = self._balanced_assignment(review_ids, available_reviewers)
            elif assignment_strategy == 'skill_based':
                assignments = self._skill_based_assignment(review_ids, available_reviewers)
            elif assignment_strategy == 'priority_based':
                assignments = self._priority_based_assignment(review_ids, available_reviewers)
            else:
                assignments = self._balanced_assignment(review_ids, available_reviewers)
            
            # 执行分配
            for review_id, reviewer_id in assignments.items():
                try:
                    reviewer = User.objects.get(id=reviewer_id)
                    result = self.smart_assign_review(review_id, reviewer)
                    
                    if result['success']:
                        results['assigned_tasks'] += 1
                        results['assignments'].append({
                            'review_id': review_id,
                            'reviewer': reviewer.username,
                            'status': 'success'
                        })
                    else:
                        results['failed_tasks'] += 1
                        results['errors'].append({
                            'review_id': review_id,
                            'error': result['error']
                        })
                        
                except Exception as e:
                    results['failed_tasks'] += 1
                    results['errors'].append({
                        'review_id': review_id,
                        'error': str(e)
                    })
            
            # 更新成功状态
            if results['failed_tasks'] > 0:
                results['success'] = False
                results['message'] = f'部分分配失败: {results["assigned_tasks"]}/{results["total_tasks"]} 成功'
            else:
                results['message'] = f'全部分配成功: {results["assigned_tasks"]} 个任务'
            
            return results
            
        except Exception as e:
            logger.error(f"批量分配审核任务失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def claim_review_task(self, 
                         user: User,
                         review_id: int = None,
                         auto_claim_count: int = 1) -> Dict[str, Any]:
        """
        审核员主动认领任务
        
        Args:
            user: 审核员用户
            review_id: 指定的审核ID（可选）
            auto_claim_count: 自动认领数量
            
        Returns:
            认领结果
        """
        try:
            # 检查审核员可用性
            availability = self._check_reviewer_availability(user)
            if not availability['can_accept']:
                return {
                    'success': False,
                    'error': f'无法认领任务: {availability["reason"]}'
                }
            
            claimed_tasks = []
            
            if review_id:
                # 认领指定任务
                result = self.smart_assign_review(review_id, user, auto_start=True)
                if result['success']:
                    claimed_tasks.append(review_id)
                else:
                    return result
            else:
                # 自动认领适合的任务
                suitable_tasks = self._find_suitable_tasks_for_reviewer(
                    user, auto_claim_count
                )
                
                for task_id in suitable_tasks:
                    result = self.smart_assign_review(task_id, user, auto_start=True)
                    if result['success']:
                        claimed_tasks.append(task_id)
                    else:
                        logger.warning(f"认领任务 {task_id} 失败: {result['error']}")
            
            if claimed_tasks:
                return {
                    'success': True,
                    'message': f'成功认领 {len(claimed_tasks)} 个任务',
                    'claimed_tasks': claimed_tasks,
                    'total_claimed': len(claimed_tasks)
                }
            else:
                return {
                    'success': False,
                    'error': '没有找到适合的任务或认领失败'
                }
                
        except Exception as e:
            logger.error(f"认领审核任务失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_reviewer_dashboard(self, user: User) -> Dict[str, Any]:
        """
        获取审核员个人仪表板数据
        
        Args:
            user: 审核员用户
            
        Returns:
            仪表板数据
        """
        try:
            # 基础统计
            base_stats = self.get_review_statistics(user)
            
            # 当前任务状态
            current_tasks = ReviewQueue.objects.filter(
                assigned_to=user,
                queue_status__in=['assigned', 'in_review'],
                is_active=True
            ).select_related('row_data', 'row_data__task')
            
            # 今日完成任务
            today = timezone.now().date()
            today_completed = ReviewQueue.objects.filter(
                assigned_to=user,
                queue_status='completed',
                updated_at__date=today,
                is_active=True
            ).count()
            
            # 质量指标
            quality_metrics = self._calculate_reviewer_quality_metrics(user)
            
            # 可认领任务数量
            available_tasks = ReviewQueue.objects.filter(
                queue_status='pending',
                is_active=True
            ).count()
            
            # 构建任务列表
            task_list = []
            for task in current_tasks:
                task_list.append({
                    'id': task.id,
                    'row_number': task.row_data.row_number,
                    'task_name': task.row_data.task.name,
                    'priority': task.priority,
                    'status': task.queue_status,
                    'assigned_at': task.assigned_at.isoformat() if task.assigned_at else None,
                    'estimated_time': task.estimated_time,
                    'product_code': task.row_data.raw_data.get('产品编码', ''),
                    'ai_confidence': task.row_data.ai_confidence or 0.0
                })
            
            return {
                'success': True,
                'basic_stats': base_stats,
                'current_tasks': task_list,
                'current_workload': len(task_list),
                'max_workload': self.assignment_config['max_concurrent_reviews'],
                'today_completed': today_completed,
                'available_tasks': available_tasks,
                'quality_metrics': quality_metrics,
                'can_claim_more': len(task_list) < self.assignment_config['max_concurrent_reviews']
            }
            
        except Exception as e:
            logger.error(f"获取审核员仪表板失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _get_reviewer_stats(self, reviewer: User) -> Dict[str, Any]:
        """获取审核员统计信息"""
        try:
            # 缓存键
            cache_key = f"reviewer_stats_{reviewer.id}"
            cached_stats = cache.get(cache_key)
            if cached_stats:
                return cached_stats
            
            # 计算统计信息
            total_reviews = ReviewQueue.objects.filter(
                assigned_to=reviewer,
                queue_status='completed',
                is_active=True
            ).count()
            
            # 最近30天的审核数量
            thirty_days_ago = timezone.now() - timedelta(days=30)
            recent_reviews = ReviewQueue.objects.filter(
                assigned_to=reviewer,
                queue_status='completed',
                updated_at__gte=thirty_days_ago,
                is_active=True
            ).count()
            
            # 平均处理时间（模拟）
            avg_time = ReviewQueue.objects.filter(
                assigned_to=reviewer,
                queue_status='completed',
                is_active=True
            ).aggregate(avg_time=Avg('estimated_time'))['avg_time'] or 0
            
            # 准确率（基于学习反馈）
            accuracy = self._calculate_reviewer_accuracy(reviewer)
            
            stats = {
                'total_reviews': total_reviews,
                'recent_reviews': recent_reviews,
                'avg_processing_time': round(avg_time, 2),
                'accuracy_rate': accuracy,
                'experience_level': self._determine_experience_level(total_reviews)
            }
            
            # 缓存5分钟
            cache.set(cache_key, stats, self.cache_timeout)
            
            return stats
            
        except Exception as e:
            logger.error(f"获取审核员统计失败: {str(e)}")
            return {
                'total_reviews': 0,
                'recent_reviews': 0,
                'avg_processing_time': 0,
                'accuracy_rate': 0.0,
                'experience_level': 'beginner'
            }
    
    def _calculate_skill_match(self, reviewer: User, required_skills: List[str]) -> float:
        """计算技能匹配度"""
        if not required_skills:
            return 1.0
        
        # 简化实现：基于审核历史判断技能
        # 实际应用中可以维护审核员技能档案
        try:
            # 获取审核员处理过的产品类型
            handled_types = set()
            reviews = ReviewQueue.objects.filter(
                assigned_to=reviewer,
                queue_status='completed',
                is_active=True
            ).select_related('row_data')[:100]  # 最近100个审核
            
            for review in reviews:
                product_type = review.row_data.raw_data.get('产品类型', '')
                if product_type:
                    handled_types.add(product_type.lower())
            
            # 计算匹配度
            if not handled_types:
                return 0.5  # 新手默认中等匹配度
            
            matched_skills = sum(1 for skill in required_skills 
                               if skill.lower() in handled_types)
            
            return matched_skills / len(required_skills) if required_skills else 1.0
            
        except Exception as e:
            logger.error(f"计算技能匹配度失败: {str(e)}")
            return 0.5
    
    def _calculate_availability_score(self, 
                                    current_workload: int, 
                                    stats: Dict[str, Any], 
                                    skill_match: float) -> float:
        """计算可用性分数"""
        try:
            # 工作负载分数（负载越低分数越高）
            max_workload = self.assignment_config['max_concurrent_reviews']
            workload_score = (max_workload - current_workload) / max_workload
            
            # 经验分数
            experience_scores = {
                'beginner': 0.6,
                'intermediate': 0.8,
                'expert': 1.0
            }
            experience_score = experience_scores.get(stats.get('experience_level', 'beginner'), 0.6)
            
            # 准确率分数
            accuracy_score = stats.get('accuracy_rate', 0.5)
            
            # 综合分数
            availability_score = (
                workload_score * self.assignment_config['workload_balance_weight'] +
                skill_match * self.assignment_config['skill_matching_weight'] +
                (experience_score * 0.3 + accuracy_score * 0.7) * 0.3
            )
            
            return round(availability_score, 3)
            
        except Exception as e:
            logger.error(f"计算可用性分数失败: {str(e)}")
            return 0.0

    def _check_reviewer_availability(self, reviewer: User) -> Dict[str, Any]:
        """检查审核员可用性"""
        try:
            current_workload = ReviewQueue.objects.filter(
                assigned_to=reviewer,
                queue_status__in=['assigned', 'in_review'],
                is_active=True
            ).count()

            max_workload = self.assignment_config['max_concurrent_reviews']
            can_accept = current_workload < max_workload

            if not can_accept:
                reason = f'工作负载已满 ({current_workload}/{max_workload})'
            else:
                reason = '可以接受新任务'

            return {
                'can_accept': can_accept,
                'current_workload': current_workload,
                'max_workload': max_workload,
                'reason': reason
            }

        except Exception as e:
            logger.error(f"检查审核员可用性失败: {str(e)}")
            return {
                'can_accept': False,
                'reason': f'检查失败: {str(e)}'
            }

    def _select_best_reviewer(self, review: ReviewQueue) -> Optional[User]:
        """选择最佳审核员"""
        try:
            # 获取任务相关信息
            product_type = review.row_data.raw_data.get('产品类型', '')
            required_skills = [product_type] if product_type else []

            # 获取可用审核员
            available_reviewers = self.get_available_reviewers(
                priority=review.priority,
                required_skills=required_skills
            )

            # 选择可用性分数最高的审核员
            for reviewer_info in available_reviewers:
                if reviewer_info['can_accept']:
                    return User.objects.get(id=reviewer_info['user_id'])

            return None

        except Exception as e:
            logger.error(f"选择最佳审核员失败: {str(e)}")
            return None

    def _balanced_assignment(self,
                           review_ids: List[int],
                           available_reviewers: List[Dict[str, Any]]) -> Dict[int, int]:
        """平衡分配策略"""
        assignments = {}
        reviewer_loads = {r['user_id']: r['current_workload'] for r in available_reviewers}

        for review_id in review_ids:
            # 选择负载最轻的审核员
            best_reviewer = min(
                (r for r in available_reviewers if reviewer_loads[r['user_id']] < r['max_workload']),
                key=lambda x: reviewer_loads[x['user_id']],
                default=None
            )

            if best_reviewer:
                assignments[review_id] = best_reviewer['user_id']
                reviewer_loads[best_reviewer['user_id']] += 1

        return assignments

    def _skill_based_assignment(self,
                              review_ids: List[int],
                              available_reviewers: List[Dict[str, Any]]) -> Dict[int, int]:
        """基于技能的分配策略"""
        assignments = {}

        for review_id in review_ids:
            try:
                review = ReviewQueue.objects.get(id=review_id)
                product_type = review.row_data.raw_data.get('产品类型', '')
                required_skills = [product_type] if product_type else []

                # 选择技能匹配度最高的可用审核员
                best_reviewer = max(
                    (r for r in available_reviewers if r['can_accept']),
                    key=lambda x: self._calculate_skill_match(
                        User.objects.get(id=x['user_id']), required_skills
                    ),
                    default=None
                )

                if best_reviewer:
                    assignments[review_id] = best_reviewer['user_id']
                    # 更新可用性状态
                    best_reviewer['current_workload'] += 1
                    best_reviewer['can_accept'] = (
                        best_reviewer['current_workload'] < best_reviewer['max_workload']
                    )

            except Exception as e:
                logger.error(f"技能分配失败 {review_id}: {str(e)}")
                continue

        return assignments

    def _priority_based_assignment(self,
                                 review_ids: List[int],
                                 available_reviewers: List[Dict[str, Any]]) -> Dict[int, int]:
        """基于优先级的分配策略"""
        assignments = {}

        # 按优先级排序任务
        reviews = ReviewQueue.objects.filter(id__in=review_ids).order_by(
            Case(
                When(priority='urgent', then=1),
                When(priority='high', then=2),
                When(priority='normal', then=3),
                When(priority='low', then=4),
                default=3
            ),
            'created_at'
        )

        for review in reviews:
            # 为高优先级任务选择最有经验的审核员
            if review.priority in ['urgent', 'high']:
                best_reviewer = max(
                    (r for r in available_reviewers if r['can_accept']),
                    key=lambda x: x['stats']['total_reviews'],
                    default=None
                )
            else:
                # 普通任务使用平衡分配
                best_reviewer = min(
                    (r for r in available_reviewers if r['can_accept']),
                    key=lambda x: x['current_workload'],
                    default=None
                )

            if best_reviewer:
                assignments[review.id] = best_reviewer['user_id']
                # 更新可用性状态
                best_reviewer['current_workload'] += 1
                best_reviewer['can_accept'] = (
                    best_reviewer['current_workload'] < best_reviewer['max_workload']
                )

        return assignments

    def _find_suitable_tasks_for_reviewer(self,
                                        user: User,
                                        max_count: int) -> List[int]:
        """为审核员找到适合的任务"""
        try:
            # 获取审核员的技能偏好（基于历史）
            reviewer_skills = self._get_reviewer_skills(user)

            # 查找待分配的任务
            pending_tasks = ReviewQueue.objects.filter(
                queue_status='pending',
                is_active=True
            ).select_related('row_data').order_by('priority', 'created_at')

            suitable_tasks = []

            for task in pending_tasks:
                if len(suitable_tasks) >= max_count:
                    break

                # 检查技能匹配
                product_type = task.row_data.raw_data.get('产品类型', '')
                if product_type and product_type.lower() in reviewer_skills:
                    suitable_tasks.append(task.id)
                elif not product_type:  # 无特定技能要求的任务
                    suitable_tasks.append(task.id)

            # 如果没有找到足够的匹配任务，添加一些通用任务
            if len(suitable_tasks) < max_count:
                remaining_tasks = pending_tasks.exclude(
                    id__in=suitable_tasks
                )[:max_count - len(suitable_tasks)]

                suitable_tasks.extend([task.id for task in remaining_tasks])

            return suitable_tasks

        except Exception as e:
            logger.error(f"查找适合任务失败: {str(e)}")
            return []

    def _get_reviewer_skills(self, reviewer: User) -> Set[str]:
        """获取审核员技能集合"""
        try:
            # 基于历史审核记录分析技能
            skills = set()

            recent_reviews = ReviewQueue.objects.filter(
                assigned_to=reviewer,
                queue_status='completed',
                is_active=True
            ).select_related('row_data')[:50]  # 最近50个审核

            for review in recent_reviews:
                product_type = review.row_data.raw_data.get('产品类型', '')
                if product_type:
                    skills.add(product_type.lower())

            return skills

        except Exception as e:
            logger.error(f"获取审核员技能失败: {str(e)}")
            return set()

    def _calculate_reviewer_quality_metrics(self, reviewer: User) -> Dict[str, Any]:
        """计算审核员质量指标"""
        try:
            # 准确率
            accuracy = self._calculate_reviewer_accuracy(reviewer)

            # 处理速度
            avg_time = ReviewQueue.objects.filter(
                assigned_to=reviewer,
                queue_status='completed',
                is_active=True
            ).aggregate(avg_time=Avg('estimated_time'))['avg_time'] or 0

            # 一致性（基于相似任务的处理结果一致性）
            consistency = self._calculate_reviewer_consistency(reviewer)

            # 质量等级
            quality_grade = self._determine_quality_grade(accuracy, avg_time, consistency)

            return {
                'accuracy_rate': round(accuracy, 3),
                'avg_processing_time': round(avg_time, 2),
                'consistency_score': round(consistency, 3),
                'quality_grade': quality_grade,
                'meets_standards': (
                    accuracy >= self.quality_config['accuracy_threshold'] and
                    avg_time <= self.quality_config['speed_threshold'] and
                    consistency >= self.quality_config['consistency_threshold']
                )
            }

        except Exception as e:
            logger.error(f"计算质量指标失败: {str(e)}")
            return {
                'accuracy_rate': 0.0,
                'avg_processing_time': 0.0,
                'consistency_score': 0.0,
                'quality_grade': 'unknown',
                'meets_standards': False
            }

    def _calculate_reviewer_accuracy(self, reviewer: User) -> float:
        """计算审核员准确率"""
        try:
            # 基于学习反馈计算准确率
            feedback_count = LearningFeedback.objects.filter(
                user=reviewer,
                is_active=True
            ).count()

            if feedback_count == 0:
                return 0.8  # 新审核员默认准确率

            positive_feedback = LearningFeedback.objects.filter(
                user=reviewer,
                feedback_type='positive',
                is_active=True
            ).count()

            return positive_feedback / feedback_count if feedback_count > 0 else 0.0

        except Exception as e:
            logger.error(f"计算准确率失败: {str(e)}")
            return 0.0

    def _calculate_reviewer_consistency(self, reviewer: User) -> float:
        """计算审核员一致性"""
        try:
            # 简化实现：基于相同产品类型的审核决策一致性
            # 实际应用中可以更复杂的一致性算法

            recent_reviews = ReviewQueue.objects.filter(
                assigned_to=reviewer,
                queue_status='completed',
                is_active=True
            ).select_related('row_data')[:100]

            if len(recent_reviews) < 10:
                return 0.8  # 样本不足时的默认值

            # 按产品类型分组，计算决策一致性
            type_decisions = {}
            for review in recent_reviews:
                product_type = review.row_data.raw_data.get('产品类型', 'unknown')
                if product_type not in type_decisions:
                    type_decisions[product_type] = []

                # 假设从学习反馈中获取决策信息
                # 这里简化为基于AI置信度的决策模拟
                ai_confidence = review.row_data.ai_confidence or 0.5
                decision = 'approve' if ai_confidence > 0.7 else 'review'
                type_decisions[product_type].append(decision)

            # 计算每种类型的一致性
            consistency_scores = []
            for decisions in type_decisions.values():
                if len(decisions) >= 3:  # 至少3个样本
                    most_common = max(set(decisions), key=decisions.count)
                    consistency = decisions.count(most_common) / len(decisions)
                    consistency_scores.append(consistency)

            return sum(consistency_scores) / len(consistency_scores) if consistency_scores else 0.8

        except Exception as e:
            logger.error(f"计算一致性失败: {str(e)}")
            return 0.0

    def _determine_experience_level(self, total_reviews: int) -> str:
        """确定经验等级"""
        if total_reviews < 50:
            return 'beginner'
        elif total_reviews < 200:
            return 'intermediate'
        else:
            return 'expert'

    def _determine_quality_grade(self, accuracy: float, avg_time: float, consistency: float) -> str:
        """确定质量等级"""
        if (accuracy >= 0.95 and avg_time <= 5 and consistency >= 0.95):
            return 'excellent'
        elif (accuracy >= 0.9 and avg_time <= 8 and consistency >= 0.9):
            return 'good'
        elif (accuracy >= 0.8 and avg_time <= 12 and consistency >= 0.8):
            return 'satisfactory'
        else:
            return 'needs_improvement'

    def _log_assignment(self, review: ReviewQueue, reviewer: User, auto_started: bool):
        """记录分配日志"""
        try:
            logger.info(
                f"审核任务分配: ID={review.id}, "
                f"审核员={reviewer.username}, "
                f"优先级={review.priority}, "
                f"自动开始={auto_started}"
            )
        except Exception as e:
            logger.error(f"记录分配日志失败: {str(e)}")
