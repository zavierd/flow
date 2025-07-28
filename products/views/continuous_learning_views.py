"""
持续学习视图

提供持续学习系统的Web界面和API接口
创建日期：2025-07-28
"""

import json
import logging
from django.shortcuts import render
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.core.cache import cache

from products.services.continuous_learning_service import ContinuousLearningService
from products.tasks.continuous_learning_tasks import (
    execute_learning_cycle,
    evaluate_model_performance,
    update_knowledge_base_from_feedback
)
from products.models import LearningFeedback, ModelPerformanceMetrics

logger = logging.getLogger(__name__)


@staff_member_required
def learning_dashboard(request):
    """持续学习仪表板页面"""
    context = {
        'page_title': '持续学习仪表板',
    }
    
    return render(request, 'continuous_learning/dashboard.html', context)


@staff_member_required
def learning_reports(request):
    """学习报告页面"""
    context = {
        'page_title': '学习报告',
    }
    
    return render(request, 'continuous_learning/reports.html', context)


@staff_member_required
def feedback_management(request):
    """反馈管理页面"""
    context = {
        'page_title': '反馈管理',
    }
    
    return render(request, 'continuous_learning/feedback.html', context)


# API接口
@staff_member_required
@require_http_methods(["GET"])
def api_learning_status(request):
    """获取学习系统状态API"""
    try:
        # 获取反馈统计
        total_feedback = LearningFeedback.objects.count()
        unprocessed_feedback = LearningFeedback.objects.filter(processed=False).count()
        
        # 获取最新性能记录
        latest_performance = ModelPerformanceMetrics.objects.order_by('-test_date').first()
        
        # 获取缓存状态
        last_execution = cache.get('last_learning_cycle_execution')
        latest_notification = cache.get('latest_learning_notification')
        
        status_data = {
            'feedback_stats': {
                'total': total_feedback,
                'unprocessed': unprocessed_feedback,
                'processed': total_feedback - unprocessed_feedback,
                'processing_rate': ((total_feedback - unprocessed_feedback) / total_feedback * 100) if total_feedback > 0 else 0
            },
            'performance_stats': {
                'has_data': latest_performance is not None,
                'latest_test_date': latest_performance.test_date.isoformat() if latest_performance else None,
                'accuracy': latest_performance.accuracy if latest_performance else 0,
                'precision': latest_performance.precision if latest_performance else 0,
                'recall': latest_performance.recall if latest_performance else 0,
                'f1_score': latest_performance.f1_score if latest_performance else 0
            },
            'system_stats': {
                'last_learning_cycle': last_execution.isoformat() if last_execution else None,
                'has_recent_notification': latest_notification is not None,
                'system_health': 'healthy'  # 简化的健康状态
            }
        }
        
        return JsonResponse({
            'success': True,
            'data': status_data
        })
        
    except Exception as e:
        logger.error(f"获取学习系统状态失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def api_execute_learning_cycle(request):
    """执行学习周期API"""
    try:
        data = json.loads(request.body) if request.body else {}
        
        hours = data.get('hours', 24)
        auto_apply = data.get('auto_apply', True)
        async_execution = data.get('async', True)
        
        # 参数验证
        if not isinstance(hours, int) or hours < 1 or hours > 168:
            return JsonResponse({
                'success': False,
                'error': '时间范围必须在1-168小时之间'
            }, status=400)
        
        if async_execution:
            # 异步执行
            task = execute_learning_cycle.delay(hours, auto_apply)
            
            return JsonResponse({
                'success': True,
                'task_id': task.id,
                'message': '学习周期任务已提交',
                'async': True
            })
        else:
            # 同步执行
            learning_service = ContinuousLearningService()
            result = learning_service.execute_learning_cycle(hours, auto_apply)
            
            return JsonResponse({
                'success': result['success'],
                'data': result if result['success'] else None,
                'error': result.get('error') if not result['success'] else None,
                'async': False
            })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON格式'
        }, status=400)
    except Exception as e:
        logger.error(f"执行学习周期失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def api_evaluate_performance(request):
    """评估模型性能API"""
    try:
        data = json.loads(request.body) if request.body else {}
        
        days = data.get('days', 7)
        async_execution = data.get('async', True)
        
        # 参数验证
        if not isinstance(days, int) or days < 1 or days > 30:
            return JsonResponse({
                'success': False,
                'error': '测试天数必须在1-30天之间'
            }, status=400)
        
        if async_execution:
            # 异步执行
            task = evaluate_model_performance.delay(days)
            
            return JsonResponse({
                'success': True,
                'task_id': task.id,
                'message': '性能评估任务已提交',
                'async': True
            })
        else:
            # 同步执行
            learning_service = ContinuousLearningService()
            result = learning_service.evaluate_model_performance(days=days)
            
            return JsonResponse({
                'success': result['success'],
                'data': result if result['success'] else None,
                'error': result.get('error') if not result['success'] else None,
                'async': False
            })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON格式'
        }, status=400)
    except Exception as e:
        logger.error(f"评估模型性能失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["GET"])
def api_learning_data(request):
    """获取学习数据API"""
    try:
        hours = int(request.GET.get('hours', 24))
        feedback_types = request.GET.get('feedback_types', '').split(',') if request.GET.get('feedback_types') else None
        
        # 参数验证
        if hours < 1 or hours > 168:
            return JsonResponse({
                'success': False,
                'error': '时间范围必须在1-168小时之间'
            }, status=400)
        
        learning_service = ContinuousLearningService()
        result = learning_service.collect_learning_data(hours, feedback_types)
        
        return JsonResponse({
            'success': result['success'],
            'data': result if result['success'] else None,
            'error': result.get('error') if not result['success'] else None
        })
        
    except ValueError:
        return JsonResponse({
            'success': False,
            'error': '无效的参数格式'
        }, status=400)
    except Exception as e:
        logger.error(f"获取学习数据失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["GET"])
def api_performance_history(request):
    """获取性能历史API"""
    try:
        days = int(request.GET.get('days', 30))
        
        # 参数验证
        if days < 1 or days > 365:
            return JsonResponse({
                'success': False,
                'error': '历史天数必须在1-365天之间'
            }, status=400)
        
        # 获取历史性能记录
        end_date = timezone.now()
        start_date = end_date - timezone.timedelta(days=days)
        
        performance_records = ModelPerformanceMetrics.objects.filter(
            test_date__range=(start_date, end_date)
        ).order_by('test_date')
        
        history_data = []
        for record in performance_records:
            history_data.append({
                'test_date': record.test_date.isoformat(),
                'accuracy': record.accuracy,
                'precision': record.precision,
                'recall': record.recall,
                'f1_score': record.f1_score,
                'test_samples_count': record.test_samples_count,
                'model_version': record.model_version
            })
        
        return JsonResponse({
            'success': True,
            'data': {
                'history': history_data,
                'time_range': {
                    'start': start_date.isoformat(),
                    'end': end_date.isoformat(),
                    'days': days
                },
                'total_records': len(history_data)
            }
        })
        
    except ValueError:
        return JsonResponse({
            'success': False,
            'error': '无效的参数格式'
        }, status=400)
    except Exception as e:
        logger.error(f"获取性能历史失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["GET"])
def api_feedback_analytics(request):
    """获取反馈分析API"""
    try:
        days = int(request.GET.get('days', 7))
        
        # 参数验证
        if days < 1 or days > 90:
            return JsonResponse({
                'success': False,
                'error': '分析天数必须在1-90天之间'
            }, status=400)
        
        # 获取反馈数据
        end_date = timezone.now()
        start_date = end_date - timezone.timedelta(days=days)
        
        feedbacks = LearningFeedback.objects.filter(
            created_at__range=(start_date, end_date)
        )
        
        # 统计分析
        total_feedback = feedbacks.count()
        feedback_by_type = {}
        feedback_by_user = {}
        processed_count = 0
        
        for feedback in feedbacks:
            # 按类型统计
            feedback_type = feedback.feedback_type
            feedback_by_type[feedback_type] = feedback_by_type.get(feedback_type, 0) + 1
            
            # 按用户统计
            username = feedback.user.username
            feedback_by_user[username] = feedback_by_user.get(username, 0) + 1
            
            # 处理状态统计
            if feedback.processed:
                processed_count += 1
        
        analytics_data = {
            'summary': {
                'total_feedback': total_feedback,
                'processed_feedback': processed_count,
                'unprocessed_feedback': total_feedback - processed_count,
                'processing_rate': (processed_count / total_feedback * 100) if total_feedback > 0 else 0
            },
            'feedback_by_type': feedback_by_type,
            'feedback_by_user': dict(sorted(feedback_by_user.items(), key=lambda x: x[1], reverse=True)[:10]),  # 前10名用户
            'time_range': {
                'start': start_date.isoformat(),
                'end': end_date.isoformat(),
                'days': days
            }
        }
        
        return JsonResponse({
            'success': True,
            'data': analytics_data
        })
        
    except ValueError:
        return JsonResponse({
            'success': False,
            'error': '无效的参数格式'
        }, status=400)
    except Exception as e:
        logger.error(f"获取反馈分析失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["GET"])
def api_export_learning_report(request):
    """导出学习报告API"""
    try:
        hours = int(request.GET.get('hours', 24))
        format_type = request.GET.get('format', 'json')  # json, csv
        
        # 参数验证
        if hours < 1 or hours > 168:
            return JsonResponse({
                'success': False,
                'error': '时间范围必须在1-168小时之间'
            }, status=400)
        
        learning_service = ContinuousLearningService()
        
        # 收集数据并生成报告
        learning_data = learning_service.collect_learning_data(hours)
        if not learning_data['success']:
            return JsonResponse({
                'success': False,
                'error': f"数据收集失败: {learning_data.get('error')}"
            }, status=500)
        
        patterns = learning_service.analyze_feedback_patterns(learning_data)
        if not patterns['success']:
            return JsonResponse({
                'success': False,
                'error': f"模式分析失败: {patterns.get('error')}"
            }, status=500)
        
        performance = learning_service.evaluate_model_performance()
        if not performance['success']:
            return JsonResponse({
                'success': False,
                'error': f"性能评估失败: {performance.get('error')}"
            }, status=500)
        
        report = learning_service.generate_learning_report(learning_data, patterns, performance)
        if not report['success']:
            return JsonResponse({
                'success': False,
                'error': f"报告生成失败: {report.get('error')}"
            }, status=500)
        
        report_data = report['report']
        
        if format_type == 'json':
            # JSON格式导出
            response = JsonResponse(report_data, json_dumps_params={'indent': 2})
            response['Content-Disposition'] = f'attachment; filename="learning_report_{timezone.now().strftime("%Y%m%d_%H%M%S")}.json"'
            
            return response
            
        elif format_type == 'csv':
            # CSV格式导出（简化版）
            import csv
            from io import StringIO
            
            output = StringIO()
            writer = csv.writer(output)
            
            # 写入CSV头部
            writer.writerow(['Metric', 'Value', 'Description'])
            
            # 写入摘要数据
            summary = report_data.get('summary', {})
            performance_metrics = summary.get('performance_metrics', {})
            
            for metric, value in performance_metrics.items():
                if isinstance(value, (int, float)):
                    writer.writerow([metric, f"{value:.4f}", f"Performance metric: {metric}"])
                else:
                    writer.writerow([metric, str(value), f"Performance metric: {metric}"])
            
            response = HttpResponse(output.getvalue(), content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="learning_report_{timezone.now().strftime("%Y%m%d_%H%M%S")}.csv"'
            
            return response
            
        else:
            return JsonResponse({
                'success': False,
                'error': f'不支持的导出格式: {format_type}'
            }, status=400)
            
    except ValueError:
        return JsonResponse({
            'success': False,
            'error': '无效的参数格式'
        }, status=400)
    except Exception as e:
        logger.error(f"导出学习报告失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
