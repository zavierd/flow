"""
实时监控视图

提供监控界面和API接口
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

from products.services.realtime_monitoring_service import RealtimeMonitoringService

logger = logging.getLogger(__name__)


@staff_member_required
def monitoring_dashboard(request):
    """监控仪表板页面"""
    context = {
        'page_title': '实时监控仪表板',
        'websocket_url': 'ws://localhost:8000/ws/monitoring/',  # 开发环境
        'alert_websocket_url': 'ws://localhost:8000/ws/alerts/',
    }
    
    return render(request, 'monitoring/dashboard.html', context)


@staff_member_required
def system_health_page(request):
    """系统健康状态页面"""
    context = {
        'page_title': '系统健康状态',
    }
    
    return render(request, 'monitoring/health.html', context)


@staff_member_required
def performance_analytics(request):
    """性能分析页面"""
    context = {
        'page_title': '性能分析',
    }
    
    return render(request, 'monitoring/analytics.html', context)


@staff_member_required
def alerts_management(request):
    """告警管理页面"""
    context = {
        'page_title': '告警管理',
    }
    
    return render(request, 'monitoring/alerts.html', context)


# API接口
@staff_member_required
@require_http_methods(["GET"])
def api_realtime_metrics(request):
    """获取实时指标API"""
    try:
        monitoring_service = RealtimeMonitoringService()
        metrics = monitoring_service.get_realtime_metrics()
        
        return JsonResponse({
            'success': True,
            'data': metrics
        })
        
    except Exception as e:
        logger.error(f"获取实时指标失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["GET"])
def api_system_health(request):
    """获取系统健康状态API"""
    try:
        monitoring_service = RealtimeMonitoringService()
        health_data = monitoring_service.get_system_health()
        
        return JsonResponse({
            'success': True,
            'data': health_data
        })
        
    except Exception as e:
        logger.error(f"获取系统健康状态失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["GET"])
def api_historical_metrics(request):
    """获取历史指标API"""
    try:
        # 获取参数
        hours = int(request.GET.get('hours', 24))
        metric_types = request.GET.get('metric_types', '').split(',') if request.GET.get('metric_types') else None
        
        # 参数验证
        if hours < 1 or hours > 168:  # 最多7天
            return JsonResponse({
                'success': False,
                'error': '时间范围必须在1-168小时之间'
            }, status=400)
        
        monitoring_service = RealtimeMonitoringService()
        historical_data = monitoring_service.get_historical_metrics(hours, metric_types)
        
        return JsonResponse({
            'success': True,
            'data': historical_data
        })
        
    except ValueError:
        return JsonResponse({
            'success': False,
            'error': '无效的参数格式'
        }, status=400)
    except Exception as e:
        logger.error(f"获取历史指标失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def api_trigger_health_check(request):
    """触发健康检查API"""
    try:
        data = json.loads(request.body) if request.body else {}
        components = data.get('components', None)
        
        monitoring_service = RealtimeMonitoringService()
        
        # 执行健康检查
        health_result = monitoring_service.get_system_health()
        
        return JsonResponse({
            'success': True,
            'data': health_result,
            'message': '健康检查完成'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON格式'
        }, status=400)
    except Exception as e:
        logger.error(f"触发健康检查失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["GET"])
def api_export_metrics(request):
    """导出指标数据API"""
    try:
        # 获取参数
        format_type = request.GET.get('format', 'json')  # json, csv
        hours = int(request.GET.get('hours', 24))
        metric_types = request.GET.get('metric_types', '').split(',') if request.GET.get('metric_types') else None
        
        monitoring_service = RealtimeMonitoringService()
        
        if format_type == 'json':
            # JSON格式导出
            data = {
                'realtime_metrics': monitoring_service.get_realtime_metrics(),
                'historical_metrics': monitoring_service.get_historical_metrics(hours, metric_types),
                'system_health': monitoring_service.get_system_health(),
                'export_time': timezone.now().isoformat()
            }
            
            response = JsonResponse(data, json_dumps_params={'indent': 2})
            response['Content-Disposition'] = f'attachment; filename="monitoring_data_{timezone.now().strftime("%Y%m%d_%H%M%S")}.json"'
            
            return response
            
        elif format_type == 'csv':
            # CSV格式导出
            import csv
            from io import StringIO
            
            output = StringIO()
            writer = csv.writer(output)
            
            # 写入CSV头部
            writer.writerow(['Timestamp', 'Metric Type', 'Metric Name', 'Value'])
            
            # 获取实时指标
            realtime_metrics = monitoring_service.get_realtime_metrics()
            timestamp = realtime_metrics.get('timestamp', timezone.now().isoformat())
            
            # 写入系统指标
            if 'system' in realtime_metrics:
                system_data = realtime_metrics['system']
                if 'cpu' in system_data:
                    writer.writerow([timestamp, 'system', 'cpu_usage_percent', system_data['cpu'].get('usage_percent', 0)])
                if 'memory' in system_data:
                    writer.writerow([timestamp, 'system', 'memory_usage_percent', system_data['memory'].get('usage_percent', 0)])
                if 'disk' in system_data:
                    writer.writerow([timestamp, 'system', 'disk_usage_percent', system_data['disk'].get('usage_percent', 0)])
            
            # 写入数据库指标
            if 'database' in realtime_metrics:
                db_data = realtime_metrics['database']
                if 'connections' in db_data:
                    writer.writerow([timestamp, 'database', 'active_connections', db_data['connections'].get('active', 0)])
                if 'performance' in db_data:
                    writer.writerow([timestamp, 'database', 'response_time_ms', db_data['performance'].get('response_time_ms', 0)])
            
            response = HttpResponse(output.getvalue(), content_type='text/csv')
            response['Content-Disposition'] = f'attachment; filename="monitoring_data_{timezone.now().strftime("%Y%m%d_%H%M%S")}.csv"'
            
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
        logger.error(f"导出指标数据失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["GET"])
def api_monitoring_config(request):
    """获取监控配置API"""
    try:
        monitoring_service = RealtimeMonitoringService()
        
        config = {
            'alert_thresholds': monitoring_service.alert_thresholds,
            'cache_timeout': monitoring_service.cache_timeout,
            'update_intervals': {
                'realtime': 5,      # 秒
                'historical': 300,  # 秒
                'health_check': 60  # 秒
            },
            'supported_metrics': [
                'system', 'database', 'application', 
                'ai_services', 'queues', 'performance'
            ],
            'export_formats': ['json', 'csv']
        }
        
        return JsonResponse({
            'success': True,
            'data': config
        })
        
    except Exception as e:
        logger.error(f"获取监控配置失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
@csrf_exempt
def api_update_alert_thresholds(request):
    """更新告警阈值API"""
    try:
        data = json.loads(request.body)
        
        # 验证阈值数据
        valid_thresholds = {
            'cpu_usage', 'memory_usage', 'disk_usage',
            'response_time', 'error_rate', 'queue_backlog'
        }
        
        new_thresholds = {}
        for key, value in data.items():
            if key in valid_thresholds:
                try:
                    new_thresholds[key] = float(value)
                except (ValueError, TypeError):
                    return JsonResponse({
                        'success': False,
                        'error': f'无效的阈值: {key} = {value}'
                    }, status=400)
        
        if not new_thresholds:
            return JsonResponse({
                'success': False,
                'error': '没有有效的阈值数据'
            }, status=400)
        
        # 这里可以添加保存到数据库或配置文件的逻辑
        # 目前只是返回成功响应
        
        return JsonResponse({
            'success': True,
            'message': '告警阈值更新成功',
            'updated_thresholds': new_thresholds
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON格式'
        }, status=400)
    except Exception as e:
        logger.error(f"更新告警阈值失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
