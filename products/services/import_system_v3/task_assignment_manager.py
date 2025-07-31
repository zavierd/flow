"""
任务自动分配和优先级管理系统
实现智能的审核任务分配和优先级管理
"""

import logging
from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta
from django.contrib.auth.models import User
from django.db.models import Count, Q, Avg
from django.utils import timezone
from django.core.cache import cache

logger = logging.getLogger(__name__)


class TaskAssignmentManager:
    """任务分配管理器"""
    
    def __init__(self):
        """初始化任务分配管理器"""
        # 优先级权重配置
        self.priority_weights = {
            'urgent': 100,
            'high': 75,
            'normal': 50,
            'low': 25
        }
        
        # 分配策略配置
        self.assignment_config = {
            'max_concurrent_tasks': 5,      # 每个审核员最大并发任务数
            'skill_bonus_weight': 0.3,      # 技能匹配奖励权重
            'workload_penalty_weight': 0.4, # 工作负载惩罚权重
            'performance_bonus_weight': 0.3, # 绩效奖励权重
            'auto_assign_threshold': 0.7,   # 自动分配阈值
        }
        
        # 缓存配置
        self.cache_timeout = 300  # 5分钟缓存
        
        logger.info("任务分配管理器初始化完成")
    
    def auto_assign_pending_tasks(self, max_assignments: int = 10) -> Dict[str, Any]:
        """
        自动分配待处理任务
        
        Args:
            max_assignments: 最大分配任务数
            
        Returns:
            分配结果统计
        """
        from products.models import ReviewQueue
        
        logger.info(f"开始自动分配任务，最大分配数: {max_assignments}")
        
        # 获取待分配的任务（按优先级排序）
        pending_tasks = ReviewQueue.objects.filter(
            queue_status='pending'
        ).order_by(
            self._get_priority_order_expression(),
            'created_at'
        )[:max_assignments * 2]  # 获取更多候选任务
        
        if not pending_tasks.exists():
            logger.info("没有待分配的任务")
            return {
                'assigned_count': 0,
                'total_pending': 0,
                'assignments': []
            }
        
        # 获取可用的审核员
        available_reviewers = self._get_available_reviewers()
        
        if not available_reviewers:
            logger.warning("没有可用的审核员")
            return {
                'assigned_count': 0,
                'total_pending': pending_tasks.count(),
                'assignments': [],
                'error': '没有可用的审核员'
            }
        
        # 执行任务分配
        assignments = []
        assigned_count = 0
        
        for task in pending_tasks:
            if assigned_count >= max_assignments:
                break
            
            # 为任务找到最佳审核员
            best_reviewer = self._find_best_reviewer(task, available_reviewers)
            
            if best_reviewer:
                try:
                    # 执行分配
                    task.assign_to_user(best_reviewer['user'])
                    
                    assignments.append({
                        'task_id': task.id,
                        'reviewer_id': best_reviewer['user'].id,
                        'reviewer_name': best_reviewer['user'].get_full_name() or best_reviewer['user'].username,
                        'priority': task.priority,
                        'assignment_score': best_reviewer['score'],
                        'assignment_reason': best_reviewer['reason']
                    })
                    
                    assigned_count += 1
                    
                    # 更新审核员的工作负载缓存
                    self._update_reviewer_workload_cache(best_reviewer['user'])
                    
                    logger.info(f"任务 {task.id} 分配给 {best_reviewer['user'].username}")
                    
                except Exception as e:
                    logger.error(f"分配任务 {task.id} 失败: {e}")
                    continue
        
        result = {
            'assigned_count': assigned_count,
            'total_pending': pending_tasks.count(),
            'assignments': assignments
        }
        
        logger.info(f"自动分配完成: 分配了 {assigned_count} 个任务")
        return result
    
    def calculate_task_priority(self, task_data: Dict[str, Any]) -> str:
        """
        计算任务优先级
        
        Args:
            task_data: 任务数据，包含AI分析结果和尺寸检查结果
            
        Returns:
            优先级字符串
        """
        priority_score = 0
        
        # 1. 基于尺寸完整性
        dimension_check = task_data.get('_dimension_check', {})
        completeness_score = dimension_check.get('completeness_score', 1.0)
        
        if completeness_score == 0.0:
            priority_score += 40  # 完全缺失尺寸
        elif completeness_score < 0.5:
            priority_score += 30  # 大部分缺失
        elif completeness_score < 0.8:
            priority_score += 20  # 部分缺失
        
        # 2. 基于AI分析状态
        service_status = task_data.get('_service_status', '')
        if service_status == 'ai_force_required_but_unavailable':
            priority_score += 35  # AI不可用但需要AI分析
        elif service_status == 'ai_unavailable':
            priority_score += 25  # AI不可用
        elif service_status == 'client_init_failed':
            priority_score += 20  # 客户端初始化失败
        
        # 3. 基于模式匹配结果
        pattern_match = task_data.get('_pattern_match', {})
        if pattern_match:
            match_score = pattern_match.get('match_score', 0.0)
            if match_score < 0.5:
                priority_score += 15  # 低匹配度
        else:
            priority_score += 10  # 无模式匹配
        
        # 4. 基于产品编码复杂性
        product_code = task_data.get('产品编码', '')
        if len(product_code) > 20:
            priority_score += 10  # 复杂编码
        elif len(product_code) < 5:
            priority_score += 15  # 异常短编码
        
        # 5. 基于错误信息
        if task_data.get('_error'):
            priority_score += 25  # 有错误信息
        
        # 转换为优先级等级
        if priority_score >= 80:
            return 'urgent'
        elif priority_score >= 60:
            return 'high'
        elif priority_score >= 30:
            return 'normal'
        else:
            return 'low'
    
    def _get_available_reviewers(self) -> List[Dict[str, Any]]:
        """获取可用的审核员列表"""
        from products.models import ReviewQueue
        
        # 获取有审核权限的用户
        reviewers = User.objects.filter(
            Q(is_staff=True) | Q(groups__name__icontains='reviewer'),
            is_active=True
        ).distinct()
        
        available_reviewers = []
        
        for reviewer in reviewers:
            # 检查当前工作负载
            current_workload = ReviewQueue.objects.filter(
                assigned_to=reviewer,
                queue_status__in=['assigned', 'in_review']
            ).count()
            
            if current_workload < self.assignment_config['max_concurrent_tasks']:
                reviewer_info = {
                    'user': reviewer,
                    'current_workload': current_workload,
                    'capacity': self.assignment_config['max_concurrent_tasks'] - current_workload,
                    'skills': self._get_reviewer_skills(reviewer),
                    'performance': self._get_reviewer_performance(reviewer)
                }
                available_reviewers.append(reviewer_info)
        
        logger.debug(f"找到 {len(available_reviewers)} 个可用审核员")
        return available_reviewers
    
    def _find_best_reviewer(self, task, available_reviewers: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        为任务找到最佳审核员
        
        Args:
            task: 审核任务
            available_reviewers: 可用审核员列表
            
        Returns:
            最佳审核员信息
        """
        if not available_reviewers:
            return None
        
        best_reviewer = None
        best_score = -1
        
        for reviewer_info in available_reviewers:
            score = self._calculate_assignment_score(task, reviewer_info)
            
            if score > best_score and score >= self.assignment_config['auto_assign_threshold']:
                best_score = score
                best_reviewer = reviewer_info.copy()
                best_reviewer['score'] = score
                best_reviewer['reason'] = self._generate_assignment_reason(task, reviewer_info, score)
        
        return best_reviewer
    
    def _calculate_assignment_score(self, task, reviewer_info: Dict[str, Any]) -> float:
        """
        计算分配评分
        
        Args:
            task: 审核任务
            reviewer_info: 审核员信息
            
        Returns:
            分配评分 (0-1)
        """
        score = 0.0
        
        # 1. 工作负载评分（负载越低分数越高）
        workload_ratio = reviewer_info['current_workload'] / self.assignment_config['max_concurrent_tasks']
        workload_score = 1.0 - workload_ratio
        score += workload_score * self.assignment_config['workload_penalty_weight']
        
        # 2. 技能匹配评分
        skill_score = self._calculate_skill_match(task, reviewer_info['skills'])
        score += skill_score * self.assignment_config['skill_bonus_weight']
        
        # 3. 绩效评分
        performance_score = reviewer_info['performance']
        score += performance_score * self.assignment_config['performance_bonus_weight']
        
        return min(score, 1.0)  # 确保不超过1.0
    
    def _calculate_skill_match(self, task, reviewer_skills: Dict[str, Any]) -> float:
        """计算技能匹配度"""
        # 基础技能匹配
        base_score = 0.5
        
        # 根据任务特征调整分数
        ai_summary = task.ai_summary or {}
        
        # 如果是ROYANA品牌且审核员有ROYANA经验
        if 'royana' in str(ai_summary).lower() and reviewer_skills.get('royana_experience', False):
            base_score += 0.3
        
        # 如果是复杂尺寸问题且审核员有尺寸分析经验
        if task.priority in ['high', 'urgent'] and reviewer_skills.get('dimension_analysis', False):
            base_score += 0.2
        
        return min(base_score, 1.0)
    
    def _get_reviewer_skills(self, reviewer: User) -> Dict[str, Any]:
        """获取审核员技能信息"""
        # 这里可以从用户配置文件或技能表中获取
        # 暂时使用简单的逻辑
        skills = {
            'royana_experience': False,
            'dimension_analysis': False,
            'ai_analysis_review': True  # 默认都有AI分析审核技能
        }
        
        # 基于用户名或组织判断技能（示例逻辑）
        if 'royana' in reviewer.username.lower() or reviewer.groups.filter(name__icontains='royana').exists():
            skills['royana_experience'] = True
        
        if reviewer.is_superuser or reviewer.groups.filter(name__icontains='senior').exists():
            skills['dimension_analysis'] = True
        
        return skills
    
    def _get_reviewer_performance(self, reviewer: User) -> float:
        """获取审核员绩效评分"""
        from products.models import ReviewQueue
        
        # 从缓存获取
        cache_key = f"reviewer_performance_{reviewer.id}"
        performance = cache.get(cache_key)
        
        if performance is not None:
            return performance
        
        # 计算最近30天的绩效
        thirty_days_ago = timezone.now() - timedelta(days=30)
        
        completed_reviews = ReviewQueue.objects.filter(
            assigned_to=reviewer,
            queue_status='completed',
            updated_at__gte=thirty_days_ago
        )
        
        if not completed_reviews.exists():
            performance = 0.7  # 默认绩效
        else:
            # 计算平均处理时间和完成率
            total_reviews = completed_reviews.count()
            avg_time = completed_reviews.aggregate(
                avg_time=Avg('estimated_time')
            )['avg_time'] or 5
            
            # 简单的绩效计算（可以根据实际需求调整）
            if avg_time <= 3:
                performance = 0.9
            elif avg_time <= 5:
                performance = 0.8
            elif avg_time <= 10:
                performance = 0.7
            else:
                performance = 0.6
        
        # 缓存结果
        cache.set(cache_key, performance, self.cache_timeout)
        
        return performance

    def _get_priority_order_expression(self):
        """获取优先级排序表达式"""
        from django.db.models import Case, When, IntegerField

        return Case(
            When(priority='urgent', then=4),
            When(priority='high', then=3),
            When(priority='normal', then=2),
            When(priority='low', then=1),
            default=2,
            output_field=IntegerField()
        )

    def _update_reviewer_workload_cache(self, reviewer: User):
        """更新审核员工作负载缓存"""
        cache_key = f"reviewer_workload_{reviewer.id}"
        cache.delete(cache_key)  # 删除缓存，下次查询时重新计算

    def _generate_assignment_reason(self, task, reviewer_info: Dict[str, Any], score: float) -> str:
        """生成分配原因"""
        reasons = []

        if reviewer_info['current_workload'] == 0:
            reasons.append("当前无任务")
        elif reviewer_info['current_workload'] < 2:
            reasons.append("工作负载较低")

        if reviewer_info['performance'] > 0.8:
            reasons.append("绩效优秀")

        skills = reviewer_info['skills']
        if task.ai_summary and 'royana' in str(task.ai_summary).lower() and skills.get('royana_experience'):
            reasons.append("ROYANA经验丰富")

        if task.priority in ['high', 'urgent'] and skills.get('dimension_analysis'):
            reasons.append("具备复杂分析能力")

        if not reasons:
            reasons.append("综合评分最高")

        return f"分配评分: {score:.2f} - " + "、".join(reasons)

    def get_assignment_statistics(self) -> Dict[str, Any]:
        """获取分配统计信息"""
        from products.models import ReviewQueue

        stats = {}

        # 队列状态统计
        queue_stats = ReviewQueue.objects.values('queue_status').annotate(
            count=Count('id')
        )

        stats['queue_status'] = {item['queue_status']: item['count'] for item in queue_stats}

        # 优先级统计
        priority_stats = ReviewQueue.objects.filter(
            queue_status__in=['pending', 'assigned', 'in_review']
        ).values('priority').annotate(
            count=Count('id')
        )

        stats['priority_distribution'] = {item['priority']: item['count'] for item in priority_stats}

        # 审核员工作负载统计
        reviewer_stats = ReviewQueue.objects.filter(
            queue_status__in=['assigned', 'in_review'],
            assigned_to__isnull=False
        ).values(
            'assigned_to__username'
        ).annotate(
            count=Count('id')
        )

        stats['reviewer_workload'] = {
            item['assigned_to__username']: item['count']
            for item in reviewer_stats
        }

        return stats

    def reassign_overdue_tasks(self, overdue_hours: int = 24) -> Dict[str, Any]:
        """重新分配超时任务"""
        from products.models import ReviewQueue

        cutoff_time = timezone.now() - timedelta(hours=overdue_hours)

        overdue_tasks = ReviewQueue.objects.filter(
            queue_status='assigned',
            assigned_at__lt=cutoff_time
        )

        reassigned_count = 0
        reassignments = []

        for task in overdue_tasks:
            # 将任务重置为待分配状态
            old_assignee = task.assigned_to
            task.assigned_to = None
            task.assigned_at = None
            task.queue_status = 'pending'
            task.save()

            reassignments.append({
                'task_id': task.id,
                'old_assignee': old_assignee.username if old_assignee else None,
                'overdue_hours': (timezone.now() - task.assigned_at).total_seconds() / 3600 if task.assigned_at else 0
            })

            reassigned_count += 1

            logger.info(f"重新分配超时任务 {task.id}，原分配给 {old_assignee}")

        # 自动重新分配这些任务
        if reassigned_count > 0:
            auto_result = self.auto_assign_pending_tasks(max_assignments=reassigned_count)

            return {
                'reassigned_count': reassigned_count,
                'reassignments': reassignments,
                'auto_assignment_result': auto_result
            }

        return {
            'reassigned_count': 0,
            'reassignments': [],
            'message': '没有超时任务需要重新分配'
        }


# 全局任务分配管理器实例
_assignment_manager = None

def get_assignment_manager() -> TaskAssignmentManager:
    """获取任务分配管理器实例"""
    global _assignment_manager
    if _assignment_manager is None:
        _assignment_manager = TaskAssignmentManager()
    return _assignment_manager
