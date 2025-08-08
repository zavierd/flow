"""
人工审核视图

提供审核队列管理和审核操作的Web界面
创建日期：2025-07-28
"""

import json
import logging
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.csrf import csrf_exempt
from django.core.paginator import Paginator
from django.db.models import Q

from products.models import ReviewQueue, ImportRowData
from products.services.review_service import ReviewService
from products.services.unified_review_submission_service import UnifiedReviewSubmissionService

logger = logging.getLogger(__name__)


@login_required
@permission_required('products.view_reviewqueue', raise_exception=True)
def review_dashboard(request):
    """审核仪表板"""
    review_service = ReviewService()
    
    # 获取统计信息
    stats = review_service.get_review_statistics(user=request.user)
    global_stats = review_service.get_review_statistics()
    
    # 获取待审核队列（前10个）
    queue_data = review_service.get_review_queue(
        user=request.user,
        status='pending',
        limit=10
    )
    
    # 获取我的审核任务
    my_reviews = review_service.get_review_queue(
        user=request.user,
        assigned_only=True,
        limit=10
    )
    
    context = {
        'personal_stats': stats,
        'global_stats': global_stats,
        'pending_queue': queue_data.get('items', []),
        'my_reviews': my_reviews.get('items', []),
        'page_title': '审核仪表板'
    }
    
    return render(request, 'review/dashboard.html', context)


@login_required
@permission_required('products.view_reviewqueue', raise_exception=True)
def review_queue_list(request):
    """审核队列列表"""
    # 获取过滤参数
    priority = request.GET.get('priority')
    status = request.GET.get('status')
    assigned_only = request.GET.get('assigned_only') == '1'
    search = request.GET.get('search', '').strip()
    
    # 分页参数
    page = int(request.GET.get('page', 1))
    per_page = int(request.GET.get('per_page', 20))
    offset = (page - 1) * per_page
    
    review_service = ReviewService()
    
    # 获取审核队列
    queue_data = review_service.get_review_queue(
        user=request.user,
        priority=priority,
        status=status,
        assigned_only=assigned_only,
        limit=per_page,
        offset=offset
    )
    
    # 如果有搜索条件，进行额外过滤
    if search and queue_data['success']:
        filtered_items = []
        for item in queue_data['items']:
            # 搜索任务名称、产品编码等
            if (search.lower() in item['task_name'].lower() or
                search.lower() in str(item['raw_data'].get('产品编码', '')).lower() or
                search.lower() in str(item['raw_data'].get('产品描述', '')).lower()):
                filtered_items.append(item)
        
        queue_data['items'] = filtered_items
        queue_data['total_count'] = len(filtered_items)
    
    # 构建分页信息
    total_pages = (queue_data['total_count'] + per_page - 1) // per_page
    has_previous = page > 1
    has_next = page < total_pages
    
    context = {
        'queue_items': queue_data.get('items', []),
        'total_count': queue_data.get('total_count', 0),
        'current_page': page,
        'total_pages': total_pages,
        'has_previous': has_previous,
        'has_next': has_next,
        'previous_page': page - 1 if has_previous else None,
        'next_page': page + 1 if has_next else None,
        'filters': {
            'priority': priority,
            'status': status,
            'assigned_only': assigned_only,
            'search': search
        },
        'page_title': '审核队列'
    }
    
    return render(request, 'review/queue_list.html', context)


@login_required
@permission_required('products.change_reviewqueue', raise_exception=True)
def review_detail(request, review_id):
    """审核详情页面"""
    try:
        review = get_object_or_404(
            ReviewQueue.objects.select_related(
                'row_data', 'row_data__task', 'assigned_to'
            ),
            id=review_id,
            is_active=True
        )

        # 检查权限：管理员可以查看所有任务，普通用户只能查看分配给自己的或未分配的任务
        if not request.user.is_superuser and review.assigned_to and review.assigned_to != request.user:
            messages.error(request, '无权限查看此审核任务')
            return redirect('products:review:queue_list')

        # 🔧 为主数据提供增强的上下文数据
        ai_analysis = review.row_data.ai_analysis or {}

        # 如果是主数据且AI分析结果为空，提供基础的数据展示
        if review.data_type == 'master' and not ai_analysis.get('ai_analysis_result'):
            # 从原始数据构建基础的AI分析展示
            raw_data = review.row_data.raw_data
            ai_analysis['ai_analysis_result'] = {
                '_ai_analysis_result': {
                    '产品编码': raw_data.get('code', ''),
                    '产品描述': raw_data.get('Description', ''),
                    '备注': raw_data.get('Remarks', ''),
                    '价格等级II': raw_data.get('Ⅱ', ''),
                    '价格等级III': raw_data.get('Ⅲ', ''),
                    '价格等级IV': raw_data.get('Ⅳ', ''),
                    '价格等级V': raw_data.get('Ⅴ', ''),
                },
                '_ai_analyzed': False,
                '_ai_confidence': 0.0,
                '_original_raw_data': raw_data
            }

            # 如果是主数据，添加子数据信息
            child_count = review.child_reviews.filter(is_active=True).count()
            if child_count > 0:
                ai_analysis['master_data_info'] = {
                    'child_count': child_count,
                    'is_master': True,
                    'similarity_group_id': review.similarity_group_id
                }

        context = {
            'review': review,
            'row_data': review.row_data,
            'raw_data': review.row_data.raw_data,
            'ai_analysis': ai_analysis,
            'ai_summary': review.ai_summary,
            'page_title': f'审核第{review.row_data.row_number}行数据'
        }

        # 添加AI历史记录
        from products.models import AIAnalysisHistory
        ai_history = AIAnalysisHistory.objects.filter(
            input_code=review.row_data.raw_data.get('产品编码', ''),
            created_at__lte=review.created_at
        ).order_by('-created_at').first()

        context['ai_history'] = ai_history

        return render(request, 'review/detail.html', context)

    except Exception as e:
        logger.error(f"获取审核详情失败: {str(e)}")
        messages.error(request, f'获取审核详情失败: {str(e)}')
        return redirect('products:review:queue_list')


@login_required
@require_POST
@permission_required('products.change_reviewqueue', raise_exception=True)
def assign_review(request, review_id):
    """分配审核任务"""
    review_service = ReviewService()
    
    result = review_service.assign_review(review_id, request.user)
    
    if result['success']:
        messages.success(request, result['message'])
    else:
        messages.error(request, result['error'])
    
    return redirect('products:review:detail', review_id=review_id)


@login_required
@require_POST
@permission_required('products.change_reviewqueue', raise_exception=True)
def start_review(request, review_id):
    """开始审核"""
    review_service = ReviewService()
    
    result = review_service.start_review(review_id, request.user)
    
    if result['success']:
        messages.success(request, result['message'])
    else:
        messages.error(request, result['error'])
    
    return redirect('products:review:detail', review_id=review_id)


@login_required
@require_POST
@permission_required('products.change_reviewqueue', raise_exception=True)
def submit_review(request, review_id):
    """提交审核结果 - 重构版本"""
    try:
        # 获取表单数据
        decision = request.POST.get('decision')
        feedback = request.POST.get('feedback', '')
        confidence_rating = request.POST.get('confidence_rating')

        # 处理修正数据
        corrected_data = {}
        if decision == 'modify':
            # 获取修正后的字段
            for key in request.POST:
                if key.startswith('corrected_'):
                    field_name = key.replace('corrected_', '')
                    corrected_data[field_name] = request.POST[key]

        # 准备统一服务的数据格式
        data = {
            'decision': decision,
            'feedback': feedback,
            'confidence_rating': confidence_rating,
            'corrected_data': corrected_data
        }

        # 使用统一审核服务
        unified_service = UnifiedReviewSubmissionService()
        result = unified_service.submit_review(
            review_id=review_id,
            user=request.user,
            submission_type='basic',
            data=data,
            request=request
        )

        # 处理重定向响应
        if result.get('redirect_url'):
            return redirect(result['redirect_url'])
        elif result['success']:
            return redirect('products:review:queue_list')
        else:
            return redirect('products:review:detail', review_id=review_id)

    except Exception as e:
        logger.error(f"提交审核失败: {str(e)}")
        messages.error(request, f'提交审核失败: {str(e)}')
        return redirect('products:review:detail', review_id=review_id)


# ===== 原始实现备份 =====
def submit_review_original(request, review_id):
    """原始的提交审核结果实现 - 备份版本"""
    try:
        # 获取表单数据
        decision = request.POST.get('decision')
        feedback = request.POST.get('feedback', '')
        confidence_rating = request.POST.get('confidence_rating')

        if not decision or decision not in ['approve', 'reject', 'modify']:
            messages.error(request, '请选择有效的审核决定')
            return redirect('products:review:detail', review_id=review_id)

        # 处理修正数据
        corrected_data = {}
        if decision == 'modify':
            # 获取修正后的字段
            for key in request.POST:
                if key.startswith('corrected_'):
                    field_name = key.replace('corrected_', '')
                    corrected_data[field_name] = request.POST[key]

        # 处理置信度评分
        try:
            confidence_rating = float(confidence_rating) if confidence_rating else None
        except (ValueError, TypeError):
            confidence_rating = None

        review_service = ReviewService()

        result = review_service.submit_review(
            review_id=review_id,
            user=request.user,
            decision=decision,
            corrected_data=corrected_data,
            feedback=feedback,
            confidence_rating=confidence_rating
        )

        if result['success']:
            messages.success(request, result['message'])
            return redirect('products:review:queue_list')
        else:
            messages.error(request, result['error'])
            return redirect('products:review:detail', review_id=review_id)

    except Exception as e:
        logger.error(f"提交审核失败: {str(e)}")
        messages.error(request, f'提交审核失败: {str(e)}')
        return redirect('products:review:detail', review_id=review_id)


# API接口
@login_required
@require_http_methods(["GET"])
def api_review_queue(request):
    """审核队列API"""
    try:
        # 获取参数
        priority = request.GET.get('priority')
        status = request.GET.get('status')
        assigned_only = request.GET.get('assigned_only') == '1'
        limit = int(request.GET.get('limit', 20))
        offset = int(request.GET.get('offset', 0))
        
        review_service = ReviewService()
        
        result = review_service.get_review_queue(
            user=request.user,
            priority=priority,
            status=status,
            assigned_only=assigned_only,
            limit=limit,
            offset=offset
        )
        
        return JsonResponse(result)
        
    except Exception as e:
        logger.error(f"API获取审核队列失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_http_methods(["GET"])
def api_review_stats(request):
    """审核统计API"""
    try:
        review_service = ReviewService()
        
        # 个人统计
        personal_stats = review_service.get_review_statistics(user=request.user)
        
        # 全局统计（如果有权限）
        global_stats = None
        if request.user.has_perm('products.view_all_reviews'):
            global_stats = review_service.get_review_statistics()
        
        return JsonResponse({
            'success': True,
            'personal_stats': personal_stats,
            'global_stats': global_stats
        })
        
    except Exception as e:
        logger.error(f"API获取审核统计失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_POST
@csrf_exempt
def api_submit_review(request, review_id):
    """提交审核API - 重构版本"""
    try:
        data = json.loads(request.body)

        # 使用统一审核服务
        unified_service = UnifiedReviewSubmissionService()
        result = unified_service.submit_review(
            review_id=review_id,
            user=request.user,
            submission_type='api',
            data=data,
            request=request
        )

        return JsonResponse(result)

    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON数据'
        }, status=400)
    except Exception as e:
        logger.error(f"API提交审核失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# ===== 原始实现备份 =====
def api_submit_review_original(request, review_id):
    """原始的提交审核API实现 - 备份版本"""
    try:
        data = json.loads(request.body)

        decision = data.get('decision')
        feedback = data.get('feedback', '')
        corrected_data = data.get('corrected_data', {})
        confidence_rating = data.get('confidence_rating')

        if not decision or decision not in ['approve', 'reject', 'modify']:
            return JsonResponse({
                'success': False,
                'error': '无效的审核决定'
            }, status=400)

        review_service = ReviewService()

        result = review_service.submit_review(
            review_id=review_id,
            user=request.user,
            decision=decision,
            corrected_data=corrected_data,
            feedback=feedback,
            confidence_rating=confidence_rating
        )

        return JsonResponse(result)

    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON数据'
        }, status=400)
    except Exception as e:
        logger.error(f"API提交审核失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
