"""
批量审核视图
支持批量审核决策、快速模板和智能批量处理
"""

import json
import logging
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.csrf import csrf_exempt
from django.core.paginator import Paginator

from products.models import ReviewQueue
from products.services.batch_review_service import (
    batch_review_service, BatchDecision, BatchOperationResult
)

logger = logging.getLogger(__name__)


@login_required
@permission_required('products.change_reviewqueue', raise_exception=True)
def batch_review_interface(request):
    """批量审核界面"""
    try:
        # 获取待审核任务
        pending_reviews = ReviewQueue.objects.filter(
            queue_status__in=['pending', 'assigned'],
            is_active=True
        ).select_related('row_data', 'row_data__task').order_by('-priority', 'created_at')
        
        # 分页
        paginator = Paginator(pending_reviews, 50)
        page_number = request.GET.get('page', 1)
        page_obj = paginator.get_page(page_number)
        
        # 获取快速模板
        quick_templates = batch_review_service.get_quick_templates()
        
        # 获取过滤参数
        priority_filter = request.GET.get('priority', '')
        confidence_filter = request.GET.get('confidence', '')
        
        context = {
            'page_obj': page_obj,
            'pending_reviews': page_obj.object_list,
            'quick_templates': quick_templates,
            'priority_filter': priority_filter,
            'confidence_filter': confidence_filter,
            'total_pending': pending_reviews.count(),
            'page_title': '批量审核管理'
        }
        
        return render(request, 'review/batch_interface.html', context)
        
    except Exception as e:
        logger.error(f"批量审核界面加载失败: {str(e)}")
        messages.error(request, f'界面加载失败: {str(e)}')
        return redirect('products:review:enhanced_interface')


@login_required
@require_POST
@permission_required('products.change_reviewqueue', raise_exception=True)
def execute_batch_decision(request):
    """执行批量审核决策"""
    try:
        # 获取表单数据
        review_ids_str = request.POST.get('review_ids', '')
        decision = request.POST.get('decision', '')
        feedback = request.POST.get('feedback', '')
        confidence_rating = request.POST.get('confidence_rating')
        apply_template = request.POST.get('apply_template', '')
        
        # 解析审核ID列表
        if not review_ids_str:
            messages.error(request, '请选择要处理的审核任务')
            return redirect('products:review:batch_interface')
        
        try:
            review_ids = [int(id.strip()) for id in review_ids_str.split(',') if id.strip()]
        except ValueError:
            messages.error(request, '审核任务ID格式错误')
            return redirect('products:review:batch_interface')
        
        if not review_ids:
            messages.error(request, '请选择要处理的审核任务')
            return redirect('products:review:batch_interface')
        
        # 验证决策类型
        if decision not in ['approve', 'reject', 'modify', 'need_expert']:
            messages.error(request, '请选择有效的审核决策')
            return redirect('products:review:batch_interface')
        
        # 处理修正数据
        corrected_data = {}
        if decision == 'modify':
            for key in request.POST:
                if key.startswith('corrected_'):
                    field_name = key.replace('corrected_', '')
                    corrected_data[field_name] = request.POST[key]
        
        # 创建批量决策
        batch_decision = BatchDecision(
            decision=decision,
            review_ids=review_ids,
            corrected_data=corrected_data if corrected_data else None,
            feedback=feedback,
            confidence_rating=int(confidence_rating) if confidence_rating else None,
            apply_template=apply_template if apply_template else None
        )
        
        # 执行批量决策
        result = batch_review_service.execute_batch_decision(batch_decision, request.user)
        
        # 处理结果
        if result.success:
            messages.success(request, 
                f'批量审核完成！成功处理 {result.success_count} 个任务，'
                f'失败 {result.failed_count} 个任务。'
            )
        else:
            messages.error(request, 
                f'批量审核失败：{result.error_message}。'
                f'成功 {result.success_count} 个，失败 {result.failed_count} 个。'
            )
        
        # 如果有失败的任务，显示详细信息
        if result.failed_items:
            failed_details = []
            for item in result.failed_items[:5]:  # 只显示前5个错误
                failed_details.append(f"任务 {item['review_id']}: {item['error']}")
            
            if len(result.failed_items) > 5:
                failed_details.append(f"... 还有 {len(result.failed_items) - 5} 个失败任务")
            
            messages.warning(request, f"失败详情：{'; '.join(failed_details)}")
        
        return redirect('products:review:batch_interface')
        
    except Exception as e:
        logger.error(f"执行批量审核决策失败: {str(e)}")
        messages.error(request, f'批量审核失败: {str(e)}')
        return redirect('products:review:batch_interface')


@login_required
@require_POST
@permission_required('products.change_reviewqueue', raise_exception=True)
def smart_batch_processing(request):
    """智能批量处理"""
    try:
        # 获取参数
        review_ids_str = request.POST.get('review_ids', '')
        auto_approve_threshold = float(request.POST.get('auto_approve_threshold', 0.9))
        auto_expert_threshold = float(request.POST.get('auto_expert_threshold', 0.6))
        
        # 解析审核ID列表
        if not review_ids_str:
            messages.error(request, '请选择要处理的审核任务')
            return redirect('products:review:batch_interface')
        
        try:
            review_ids = [int(id.strip()) for id in review_ids_str.split(',') if id.strip()]
        except ValueError:
            messages.error(request, '审核任务ID格式错误')
            return redirect('products:review:batch_interface')
        
        # 执行智能批量处理
        result = batch_review_service.apply_smart_batch_processing(
            review_ids=review_ids,
            user=request.user,
            auto_approve_threshold=auto_approve_threshold,
            auto_expert_threshold=auto_expert_threshold
        )
        
        # 处理结果
        if result.success:
            summary = result.summary
            messages.success(request, 
                f'智能批量处理完成！'
                f'自动批准 {summary.get("auto_approved", 0)} 个，'
                f'转专家审核 {summary.get("auto_expert", 0)} 个，'
                f'需人工审核 {summary.get("manual_review", 0)} 个。'
            )
        else:
            messages.error(request, f'智能批量处理失败：{result.error_message}')
        
        return redirect('products:review:batch_interface')
        
    except Exception as e:
        logger.error(f"智能批量处理失败: {str(e)}")
        messages.error(request, f'智能批量处理失败: {str(e)}')
        return redirect('products:review:batch_interface')


@login_required
@require_http_methods(["GET"])
def api_batch_suggestions(request):
    """获取批量操作建议API"""
    try:
        # 获取审核ID列表
        review_ids_str = request.GET.get('review_ids', '')
        if not review_ids_str:
            return JsonResponse({
                'success': False,
                'error': '请提供审核任务ID列表'
            }, status=400)
        
        try:
            review_ids = [int(id.strip()) for id in review_ids_str.split(',') if id.strip()]
        except ValueError:
            return JsonResponse({
                'success': False,
                'error': '审核任务ID格式错误'
            }, status=400)
        
        # 获取批量建议
        suggestions = batch_review_service.get_batch_suggestions(review_ids, request.user)
        
        return JsonResponse(suggestions)
        
    except Exception as e:
        logger.error(f"API获取批量建议失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_http_methods(["GET"])
def api_quick_templates(request):
    """获取快速模板API"""
    try:
        templates = batch_review_service.get_quick_templates()
        
        # 转换为JSON可序列化格式
        templates_data = {}
        for key, template in templates.items():
            templates_data[key] = {
                'name': template.name,
                'decision': template.decision,
                'description': template.description,
                'conditions': template.conditions,
                'default_feedback': template.default_feedback,
                'auto_apply': template.auto_apply
            }
        
        return JsonResponse({
            'success': True,
            'templates': templates_data
        })
        
    except Exception as e:
        logger.error(f"API获取快速模板失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_POST
@csrf_exempt
def api_create_custom_template(request):
    """创建自定义模板API"""
    try:
        data = json.loads(request.body)
        
        # 验证必需字段
        required_fields = ['name', 'decision', 'description', 'conditions', 'default_feedback']
        for field in required_fields:
            if field not in data:
                return JsonResponse({
                    'success': False,
                    'error': f'缺少必需字段: {field}'
                }, status=400)
        
        # 创建自定义模板
        result = batch_review_service.create_custom_template(
            name=data['name'],
            decision=data['decision'],
            description=data['description'],
            conditions=data['conditions'],
            default_feedback=data['default_feedback'],
            user=request.user
        )
        
        return JsonResponse(result)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '请求数据格式错误'
        }, status=400)
    except Exception as e:
        logger.error(f"API创建自定义模板失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@login_required
@require_http_methods(["GET"])
def api_batch_analysis(request):
    """批量任务分析API"""
    try:
        # 获取审核ID列表
        review_ids_str = request.GET.get('review_ids', '')
        if not review_ids_str:
            return JsonResponse({
                'success': False,
                'error': '请提供审核任务ID列表'
            }, status=400)
        
        try:
            review_ids = [int(id.strip()) for id in review_ids_str.split(',') if id.strip()]
        except ValueError:
            return JsonResponse({
                'success': False,
                'error': '审核任务ID格式错误'
            }, status=400)
        
        # 获取审核任务
        reviews = ReviewQueue.objects.filter(
            id__in=review_ids,
            is_active=True
        ).select_related('row_data')
        
        if not reviews.exists():
            return JsonResponse({
                'success': False,
                'error': '没有找到有效的审核任务'
            }, status=404)
        
        # 分析任务特征
        analysis = batch_review_service._analyze_batch_characteristics(reviews)
        
        return JsonResponse({
            'success': True,
            'analysis': analysis
        })
        
    except Exception as e:
        logger.error(f"API批量任务分析失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
