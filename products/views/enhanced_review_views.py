"""
增强的审核视图
提供智能任务分配、批量操作、审核质量跟踪等高级功能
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

from products.models import ReviewQueue
from products.services.enhanced_review_service import EnhancedReviewService

logger = logging.getLogger(__name__)


@login_required
@permission_required('products.view_reviewqueue', raise_exception=True)
def enhanced_dashboard(request):
    """增强的审核仪表板"""
    try:
        enhanced_service = EnhancedReviewService()
        
        # 获取个人仪表板数据
        dashboard_data = enhanced_service.get_reviewer_dashboard(request.user)
        
        if not dashboard_data['success']:
            messages.error(request, f'获取仪表板数据失败: {dashboard_data["error"]}')
            return redirect('review:dashboard')
        
        # 获取可用审核员信息（如果有权限）
        available_reviewers = []
        if request.user.has_perm('products.assign_reviews'):
            available_reviewers = enhanced_service.get_available_reviewers()
        
        context = {
            'dashboard_data': dashboard_data,
            'available_reviewers': available_reviewers,
            'can_assign': request.user.has_perm('products.assign_reviews'),
            'page_title': '增强审核仪表板'
        }
        
        return render(request, 'review/enhanced_dashboard.html', context)
        
    except Exception as e:
        logger.error(f"增强仪表板加载失败: {str(e)}")
        messages.error(request, f'仪表板加载失败: {str(e)}')
        return redirect('review:dashboard')


@login_required
@require_POST
@permission_required('products.change_reviewqueue', raise_exception=True)
def claim_task(request):
    """认领任务"""
    try:
        review_id = request.POST.get('review_id')
        auto_claim_count = int(request.POST.get('auto_claim_count', 1))
        
        enhanced_service = EnhancedReviewService()
        
        if review_id:
            # 认领指定任务
            result = enhanced_service.claim_review_task(
                user=request.user,
                review_id=int(review_id)
            )
        else:
            # 自动认领适合的任务
            result = enhanced_service.claim_review_task(
                user=request.user,
                auto_claim_count=auto_claim_count
            )
        
        if result['success']:
            messages.success(request, result['message'])
        else:
            messages.error(request, result['error'])
        
        return redirect('review:enhanced_dashboard')
        
    except Exception as e:
        logger.error(f"认领任务失败: {str(e)}")
        messages.error(request, f'认领任务失败: {str(e)}')
        return redirect('review:enhanced_dashboard')


@login_required
@require_POST
@permission_required('products.assign_reviews', raise_exception=True)
def smart_assign(request):
    """智能分配任务"""
    try:
        review_id = int(request.POST.get('review_id'))
        preferred_reviewer_id = request.POST.get('preferred_reviewer_id')
        auto_start = request.POST.get('auto_start') == '1'
        
        enhanced_service = EnhancedReviewService()
        
        preferred_reviewer = None
        if preferred_reviewer_id:
            preferred_reviewer = User.objects.get(id=int(preferred_reviewer_id))
        
        result = enhanced_service.smart_assign_review(
            review_id=review_id,
            preferred_reviewer=preferred_reviewer,
            auto_start=auto_start
        )
        
        if result['success']:
            messages.success(request, result['message'])
        else:
            messages.error(request, result['error'])
        
        return redirect('review:queue_list')
        
    except Exception as e:
        logger.error(f"智能分配失败: {str(e)}")
        messages.error(request, f'智能分配失败: {str(e)}')
        return redirect('review:queue_list')


@login_required
@require_POST
@permission_required('products.assign_reviews', raise_exception=True)
def batch_assign(request):
    """批量分配任务"""
    try:
        review_ids_str = request.POST.get('review_ids', '')
        assignment_strategy = request.POST.get('assignment_strategy', 'balanced')
        
        if not review_ids_str:
            messages.error(request, '请选择要分配的任务')
            return redirect('review:queue_list')
        
        # 解析任务ID列表
        try:
            review_ids = [int(id_str.strip()) for id_str in review_ids_str.split(',') if id_str.strip()]
        except ValueError:
            messages.error(request, '任务ID格式错误')
            return redirect('review:queue_list')
        
        enhanced_service = EnhancedReviewService()
        
        result = enhanced_service.batch_assign_reviews(
            review_ids=review_ids,
            assignment_strategy=assignment_strategy
        )
        
        if result['success']:
            messages.success(request, result['message'])
        else:
            messages.error(request, result.get('message', result.get('error', '批量分配失败')))
        
        return redirect('review:queue_list')
        
    except Exception as e:
        logger.error(f"批量分配失败: {str(e)}")
        messages.error(request, f'批量分配失败: {str(e)}')
        return redirect('review:queue_list')


# API接口
@login_required
@require_http_methods(["GET"])
def api_available_reviewers(request):
    """获取可用审核员API"""
    try:
        if not request.user.has_perm('products.assign_reviews'):
            return JsonResponse({
                'success': False,
                'error': '无权限查看审核员信息'
            }, status=403)
        
        priority = request.GET.get('priority')
        required_skills = request.GET.getlist('required_skills')
        
        enhanced_service = EnhancedReviewService()
        
        reviewers = enhanced_service.get_available_reviewers(
            priority=priority,
            required_skills=required_skills
        )
        
        return JsonResponse({
            'success': True,
            'reviewers': reviewers
        })
        
    except Exception as e:
        logger.error(f"API获取可用审核员失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_http_methods(["GET"])
def api_reviewer_dashboard(request):
    """审核员仪表板API"""
    try:
        enhanced_service = EnhancedReviewService()
        
        dashboard_data = enhanced_service.get_reviewer_dashboard(request.user)
        
        return JsonResponse(dashboard_data)
        
    except Exception as e:
        logger.error(f"API获取仪表板数据失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_POST
@csrf_exempt
def api_claim_task(request):
    """认领任务API"""
    try:
        data = json.loads(request.body)
        
        review_id = data.get('review_id')
        auto_claim_count = data.get('auto_claim_count', 1)
        
        enhanced_service = EnhancedReviewService()
        
        if review_id:
            result = enhanced_service.claim_review_task(
                user=request.user,
                review_id=review_id
            )
        else:
            result = enhanced_service.claim_review_task(
                user=request.user,
                auto_claim_count=auto_claim_count
            )
        
        return JsonResponse(result)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON数据'
        }, status=400)
    except Exception as e:
        logger.error(f"API认领任务失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_POST
@csrf_exempt
def api_smart_assign(request):
    """智能分配API"""
    try:
        if not request.user.has_perm('products.assign_reviews'):
            return JsonResponse({
                'success': False,
                'error': '无权限分配任务'
            }, status=403)
        
        data = json.loads(request.body)
        
        review_id = data.get('review_id')
        preferred_reviewer_id = data.get('preferred_reviewer_id')
        auto_start = data.get('auto_start', False)
        
        if not review_id:
            return JsonResponse({
                'success': False,
                'error': '缺少review_id参数'
            }, status=400)
        
        enhanced_service = EnhancedReviewService()
        
        preferred_reviewer = None
        if preferred_reviewer_id:
            try:
                preferred_reviewer = User.objects.get(id=preferred_reviewer_id)
            except User.DoesNotExist:
                return JsonResponse({
                    'success': False,
                    'error': '指定的审核员不存在'
                }, status=400)
        
        result = enhanced_service.smart_assign_review(
            review_id=review_id,
            preferred_reviewer=preferred_reviewer,
            auto_start=auto_start
        )
        
        return JsonResponse(result)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON数据'
        }, status=400)
    except Exception as e:
        logger.error(f"API智能分配失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_POST
@csrf_exempt
def api_batch_assign(request):
    """批量分配API"""
    try:
        if not request.user.has_perm('products.assign_reviews'):
            return JsonResponse({
                'success': False,
                'error': '无权限分配任务'
            }, status=403)
        
        data = json.loads(request.body)
        
        review_ids = data.get('review_ids', [])
        assignment_strategy = data.get('assignment_strategy', 'balanced')
        
        if not review_ids:
            return JsonResponse({
                'success': False,
                'error': '缺少review_ids参数'
            }, status=400)
        
        enhanced_service = EnhancedReviewService()
        
        result = enhanced_service.batch_assign_reviews(
            review_ids=review_ids,
            assignment_strategy=assignment_strategy
        )
        
        return JsonResponse(result)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON数据'
        }, status=400)
    except Exception as e:
        logger.error(f"API批量分配失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_http_methods(["GET"])
def api_quality_metrics(request):
    """质量指标API"""
    try:
        enhanced_service = EnhancedReviewService()
        
        # 获取个人质量指标
        dashboard_data = enhanced_service.get_reviewer_dashboard(request.user)
        
        if dashboard_data['success']:
            quality_metrics = dashboard_data['quality_metrics']
            
            return JsonResponse({
                'success': True,
                'quality_metrics': quality_metrics
            })
        else:
            return JsonResponse({
                'success': False,
                'error': dashboard_data['error']
            }, status=500)
        
    except Exception as e:
        logger.error(f"API获取质量指标失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
