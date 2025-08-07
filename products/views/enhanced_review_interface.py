"""
增强的人工审核界面
结合AI分析结果、审核员认领系统和智能推荐的完整审核工作流程
"""

import json
import logging
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db.models import Q, Count, Avg

from products.models import (
    ReviewQueue, ImportRowData, AIAnalysisHistory, 
    LearningFeedback, AsyncImportTask
)
from products.services.enhanced_review_service import EnhancedReviewService
from products.services.unified_review_submission_service import UnifiedReviewSubmissionService

logger = logging.getLogger(__name__)


@login_required
@permission_required('products.view_reviewqueue', raise_exception=True)
def enhanced_review_interface(request):
    """增强的审核界面主页"""
    try:
        enhanced_service = EnhancedReviewService()
        
        # 获取个人仪表板数据
        dashboard_data = enhanced_service.get_reviewer_dashboard(request.user)
        
        if not dashboard_data['success']:
            messages.error(request, f'获取仪表板数据失败: {dashboard_data["error"]}')
            return redirect('review:dashboard')
        
        # 获取智能推荐任务
        recommended_tasks = enhanced_service._find_suitable_tasks_for_reviewer(
            user=request.user,
            max_count=5
        )
        
        # 获取推荐任务的详细信息
        recommended_reviews = []
        if recommended_tasks:
            recommended_reviews = ReviewQueue.objects.filter(
                id__in=recommended_tasks,
                is_active=True
            ).select_related('row_data', 'row_data__task')[:5]
        
        # 获取最近的AI分析历史
        recent_ai_analysis = AIAnalysisHistory.objects.filter(
            created_at__gte=timezone.now() - timedelta(hours=24)
        ).order_by('-created_at')[:10]
        
        # 获取团队统计
        team_stats = self._get_team_statistics()
        
        context = {
            'dashboard_data': dashboard_data,
            'recommended_reviews': recommended_reviews,
            'recent_ai_analysis': recent_ai_analysis,
            'team_stats': team_stats,
            'can_assign': request.user.has_perm('products.assign_reviews'),
            'page_title': '智能审核工作台'
        }
        
        return render(request, 'review/enhanced_interface.html', context)
        
    except Exception as e:
        logger.error(f"增强审核界面加载失败: {str(e)}")
        messages.error(request, f'界面加载失败: {str(e)}')
        return redirect('review:dashboard')


@login_required
@permission_required('products.change_reviewqueue', raise_exception=True)
def enhanced_review_detail(request, review_id):
    """增强的审核详情页面"""
    try:
        review = get_object_or_404(
            ReviewQueue.objects.select_related(
                'row_data', 'row_data__task', 'assigned_to'
            ),
            id=review_id,
            is_active=True
        )
        
        # 检查权限
        if review.assigned_to and review.assigned_to != request.user:
            if not request.user.has_perm('products.assign_reviews'):
                messages.error(request, '无权限查看此审核任务')
                return redirect('review:enhanced_interface')
        
        # 获取原始数据
        row_data = review.row_data
        raw_data = row_data.raw_data
        
        # 获取AI分析结果
        ai_analysis = row_data.ai_analysis or {}
        
        # 执行增强AI分析（如果需要）
        enhanced_analysis = None
        if raw_data.get('产品编码') and raw_data.get('产品描述'):
            try:
                enhanced_analysis = enhanced_ai_analyzer.analyze_product_enhanced(
                    product_code=raw_data.get('产品编码', ''),
                    product_description=raw_data.get('产品描述', ''),
                    context={'review_id': review_id}
                )
            except Exception as e:
                logger.warning(f"增强AI分析失败: {e}")
        
        # 获取尺寸分析结果
        dimension_analysis = None
        if raw_data.get('产品编码'):
            try:
                dimension_analysis = ai_dimension_analyzer.analyze_dimensions_comprehensive(
                    product_code=raw_data.get('产品编码', ''),
                    product_description=raw_data.get('产品描述', '')
                )
            except Exception as e:
                logger.warning(f"尺寸分析失败: {e}")
        
        # 获取相关的AI分析历史
        ai_history = AIAnalysisHistory.objects.filter(
            input_code=raw_data.get('产品编码', ''),
            created_at__lte=review.created_at
        ).order_by('-created_at')[:5]
        
        # 获取相似案例
        similar_cases = self._find_similar_cases(raw_data, limit=3)
        
        # 获取学习反馈
        learning_feedback = LearningFeedback.objects.filter(
            user=request.user,
            is_active=True
        ).order_by('-created_at')[:5]
        
        # 构建上下文信息
        context_info = {
            'task_info': {
                'name': row_data.task.name,
                'total_rows': row_data.task.total_rows,
                'processed_rows': row_data.task.processed_rows,
                'success_rate': row_data.task.success_rate
            },
            'data_quality': {
                'completeness': self._calculate_data_completeness(raw_data),
                'consistency': self._check_data_consistency(raw_data),
                'format_validity': self._validate_data_format(raw_data)
            }
        }
        
        context = {
            'review': review,
            'row_data': row_data,
            'raw_data': raw_data,
            'ai_analysis': ai_analysis,
            'enhanced_analysis': enhanced_analysis,
            'dimension_analysis': dimension_analysis,
            'ai_history': ai_history,
            'similar_cases': similar_cases,
            'learning_feedback': learning_feedback,
            'context_info': context_info,
            'ai_summary': review.ai_summary,
            'page_title': f'智能审核 - 第{row_data.row_number}行数据'
        }
        
        return render(request, 'review/enhanced_detail.html', context)
        
    except Exception as e:
        logger.error(f"获取增强审核详情失败: {str(e)}")
        messages.error(request, f'获取审核详情失败: {str(e)}')
        return redirect('review:enhanced_interface')


@login_required
@require_POST
@permission_required('products.change_reviewqueue', raise_exception=True)
def enhanced_submit_review(request, review_id):
    """增强的审核提交"""
    try:
        # 获取表单数据
        decision = request.POST.get('decision')
        feedback = request.POST.get('feedback', '')
        confidence_rating = request.POST.get('confidence_rating')
        ai_feedback = request.POST.get('ai_feedback', '')
        
        # 验证决定
        if not decision or decision not in ['approve', 'reject', 'modify', 'need_expert']:
            messages.error(request, '请选择有效的审核决定')
            return redirect('review:enhanced_detail', review_id=review_id)
        
        # 处理修正数据
        corrected_data = {}
        if decision == 'modify':
            for key in request.POST:
                if key.startswith('corrected_'):
                    field_name = key.replace('corrected_', '')
                    corrected_data[field_name] = request.POST[key]
        
        # 获取AI分析反馈
        ai_analysis_feedback = {
            'accuracy_rating': request.POST.get('ai_accuracy_rating'),
            'usefulness_rating': request.POST.get('ai_usefulness_rating'),
            'improvement_suggestions': request.POST.get('ai_improvement_suggestions', ''),
            'dimension_accuracy': request.POST.get('dimension_accuracy_rating'),
        }
        
        # 准备统一服务的数据格式
        data = {
            'decision': decision,
            'feedback': feedback,
            'confidence_rating': confidence_rating,
            'corrected_data': corrected_data,
            'ai_feedback': ai_feedback
        }

        # 使用统一审核服务
        unified_service = UnifiedReviewSubmissionService()
        result = unified_service.submit_review(
            review_id=review_id,
            user=request.user,
            submission_type='enhanced',
            data=data,
            request=request
        )

        if result['success']:
            # 记录AI分析反馈 (保持原有功能)
            try:
                from products.models import LearningFeedback

                # 创建学习反馈记录
                LearningFeedback.objects.create(
                    review_id=review_id,
                    user=request.user,
                    feedback_type='ai_analysis',
                    feedback_data={
                        'ai_analysis_feedback': ai_analysis_feedback,
                        'general_feedback': ai_feedback
                    }
                )
            except Exception as e:
                logger.warning(f"记录AI反馈失败: {e}")

            messages.success(request, result.get('message', '审核提交成功'))

            # 根据决定跳转到不同页面
            if decision == 'need_expert':
                messages.info(request, '任务已标记为需要专家审核')

            return redirect('review:enhanced_interface')
        else:
            messages.error(request, result.get('error', '审核提交失败'))
            return redirect('review:enhanced_detail', review_id=review_id)
        
    except Exception as e:
        logger.error(f"增强审核提交失败: {str(e)}")
        messages.error(request, f'审核提交失败: {str(e)}')
        return redirect('review:enhanced_detail', review_id=review_id)


@login_required
@require_POST
@permission_required('products.change_reviewqueue', raise_exception=True)
def quick_claim_and_start(request):
    """快速认领并开始审核"""
    try:
        enhanced_service = EnhancedReviewService()
        
        # 自动认领一个适合的任务
        result = enhanced_service.claim_review_task(
            user=request.user,
            auto_claim_count=1
        )
        
        if result['success'] and result['claimed_tasks']:
            # 直接跳转到审核详情页面
            review_id = result['claimed_tasks'][0]
            return redirect('review:enhanced_detail', review_id=review_id)
        else:
            messages.warning(request, result.get('error', '没有找到适合的任务'))
            return redirect('review:enhanced_interface')
        
    except Exception as e:
        logger.error(f"快速认领失败: {str(e)}")
        messages.error(request, f'快速认领失败: {str(e)}')
        return redirect('review:enhanced_interface')


@login_required
@require_http_methods(["GET"])
def api_enhanced_dashboard_data(request):
    """获取增强仪表板数据API"""
    try:
        enhanced_service = EnhancedReviewService()
        
        # 获取仪表板数据
        dashboard_data = enhanced_service.get_reviewer_dashboard(request.user)
        
        # 获取推荐任务
        recommended_tasks = enhanced_service._find_suitable_tasks_for_reviewer(
            user=request.user,
            max_count=5
        )
        
        # 获取团队统计
        team_stats = self._get_team_statistics()
        
        return JsonResponse({
            'success': True,
            'dashboard_data': dashboard_data,
            'recommended_task_count': len(recommended_tasks),
            'team_stats': team_stats
        })
        
    except Exception as e:
        logger.error(f"API获取仪表板数据失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_POST
@csrf_exempt
def api_enhanced_ai_analysis(request, review_id):
    """获取增强AI分析API"""
    try:
        review = get_object_or_404(ReviewQueue, id=review_id, is_active=True)
        
        # 检查权限
        if review.assigned_to and review.assigned_to != request.user:
            if not request.user.has_perm('products.assign_reviews'):
                return JsonResponse({
                    'success': False,
                    'error': '无权限访问此任务'
                }, status=403)
        
        raw_data = review.row_data.raw_data
        
        # 执行增强AI分析
        enhanced_analysis = enhanced_ai_analyzer.analyze_product_enhanced(
            product_code=raw_data.get('产品编码', ''),
            product_description=raw_data.get('产品描述', ''),
            context={'review_id': review_id, 'api_request': True}
        )
        
        # 执行尺寸分析
        dimension_analysis = ai_dimension_analyzer.analyze_dimensions_comprehensive(
            product_code=raw_data.get('产品编码', ''),
            product_description=raw_data.get('产品描述', '')
        )
        
        return JsonResponse({
            'success': True,
            'enhanced_analysis': {
                'final_result': enhanced_analysis.final_result,
                'confidence': enhanced_analysis.confidence,
                'total_rounds': enhanced_analysis.total_rounds,
                'validation_summary': enhanced_analysis.validation_summary,
                'improvement_suggestions': enhanced_analysis.improvement_suggestions,
                'processing_time': enhanced_analysis.processing_time
            },
            'dimension_analysis': {
                'width': dimension_analysis.width,
                'height': dimension_analysis.height,
                'depth': dimension_analysis.depth,
                'confidence': dimension_analysis.confidence,
                'extraction_source': dimension_analysis.extraction_source
            }
        })
        
    except Exception as e:
        logger.error(f"API增强AI分析失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


def _get_team_statistics(self):
    """获取团队统计信息"""
    try:
        from django.utils import timezone
        from datetime import timedelta
        
        today = timezone.now().date()
        week_ago = today - timedelta(days=7)
        
        # 团队审核统计
        team_stats = {
            'total_reviewers': User.objects.filter(
                user_permissions__codename='change_reviewqueue',
                is_active=True
            ).count(),
            'active_reviewers': ReviewQueue.objects.filter(
                assigned_to__isnull=False,
                queue_status__in=['assigned', 'in_review'],
                is_active=True
            ).values('assigned_to').distinct().count(),
            'pending_tasks': ReviewQueue.objects.filter(
                queue_status='pending',
                is_active=True
            ).count(),
            'completed_this_week': ReviewQueue.objects.filter(
                queue_status='completed',
                updated_at__date__gte=week_ago,
                is_active=True
            ).count(),
            'avg_processing_time': ReviewQueue.objects.filter(
                queue_status='completed',
                updated_at__date__gte=week_ago,
                is_active=True
            ).aggregate(avg_time=Avg('estimated_time'))['avg_time'] or 0
        }
        
        return team_stats

    except Exception as e:
        logger.error(f"获取团队统计失败: {str(e)}")
        return {}


def _find_similar_cases(self, raw_data, limit=3):
    """查找相似案例"""
    try:
        product_code = raw_data.get('产品编码', '')
        product_description = raw_data.get('产品描述', '')

        if not product_code:
            return []

        # 基于产品编码模式查找相似案例
        similar_reviews = ReviewQueue.objects.filter(
            queue_status='completed',
            is_active=True
        ).filter(
            Q(row_data__raw_data__产品编码__icontains=product_code[:5]) |
            Q(row_data__raw_data__产品描述__icontains=product_description[:10])
        ).exclude(
            row_data__raw_data__产品编码=product_code
        ).select_related('row_data', 'assigned_to').order_by('-updated_at')[:limit]

        return similar_reviews

    except Exception as e:
        logger.error(f"查找相似案例失败: {str(e)}")
        return []


def _calculate_data_completeness(self, raw_data):
    """计算数据完整性"""
    try:
        required_fields = ['产品编码', '产品描述', '宽度', '高度', '深度']
        total_fields = len(required_fields)
        complete_fields = sum(1 for field in required_fields if raw_data.get(field))

        return {
            'score': complete_fields / total_fields,
            'complete_fields': complete_fields,
            'total_fields': total_fields,
            'missing_fields': [field for field in required_fields if not raw_data.get(field)]
        }

    except Exception as e:
        logger.error(f"计算数据完整性失败: {str(e)}")
        return {'score': 0, 'complete_fields': 0, 'total_fields': 0, 'missing_fields': []}


def _check_data_consistency(self, raw_data):
    """检查数据一致性"""
    try:
        issues = []

        # 检查编码与尺寸的一致性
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
                        issues.append(f'编码宽度({code_width})与实际宽度({actual_width})不一致')
                except (ValueError, TypeError):
                    issues.append('宽度数值格式错误')

        # 检查描述与编码的一致性
        description = raw_data.get('产品描述', '')
        if product_code and description:
            # 简单的品牌一致性检查
            if 'ROYANA' in product_code.upper() and 'ROYANA' not in description.upper():
                issues.append('产品编码与描述中的品牌信息不一致')

        return {
            'is_consistent': len(issues) == 0,
            'issues': issues,
            'score': max(0, 1 - len(issues) * 0.2)  # 每个问题扣0.2分
        }

    except Exception as e:
        logger.error(f"检查数据一致性失败: {str(e)}")
        return {'is_consistent': False, 'issues': [str(e)], 'score': 0}


def _validate_data_format(self, raw_data):
    """验证数据格式"""
    try:
        import re

        format_issues = []

        # 验证产品编码格式
        product_code = raw_data.get('产品编码', '')
        if product_code:
            if not re.match(r'^[A-Z]+-[A-Z]+\d+-\d+-[LR]?$', product_code):
                format_issues.append('产品编码格式不符合标准')

        # 验证尺寸格式
        for dim_field in ['宽度', '高度', '深度']:
            value = raw_data.get(dim_field, '')
            if value:
                try:
                    float_value = float(str(value))
                    if float_value <= 0:
                        format_issues.append(f'{dim_field}数值必须大于0')
                except (ValueError, TypeError):
                    format_issues.append(f'{dim_field}数值格式错误')

        return {
            'is_valid': len(format_issues) == 0,
            'issues': format_issues,
            'score': max(0, 1 - len(format_issues) * 0.25)  # 每个问题扣0.25分
        }

    except Exception as e:
        logger.error(f"验证数据格式失败: {str(e)}")
        return {'is_valid': False, 'issues': [str(e)], 'score': 0}


def _record_ai_feedback(self, review_id, user, ai_feedback, general_feedback):
    """记录AI分析反馈"""
    try:
        from products.models import LearningFeedback

        # 创建学习反馈记录
        feedback_data = {
            'review_id': review_id,
            'ai_accuracy_rating': ai_feedback.get('accuracy_rating'),
            'ai_usefulness_rating': ai_feedback.get('usefulness_rating'),
            'improvement_suggestions': ai_feedback.get('improvement_suggestions', ''),
            'dimension_accuracy': ai_feedback.get('dimension_accuracy'),
            'general_feedback': general_feedback
        }

        LearningFeedback.objects.create(
            user=user,
            feedback_type='ai_analysis',
            feedback_data=feedback_data,
            is_active=True
        )

        logger.info(f"AI反馈记录成功: 用户{user.username}, 审核{review_id}")

    except Exception as e:
        logger.error(f"记录AI反馈失败: {str(e)}")


# 添加必要的导入
from django.utils import timezone
from datetime import timedelta
