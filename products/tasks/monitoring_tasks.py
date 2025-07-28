"""
监控任务模块

处理系统监控、指标收集、健康检查等任务
"""

import logging
import json
import psutil
import time
from typing import Dict, List, Any
from celery import shared_task
from django.utils import timezone
from django.db import connection
from django.core.cache import cache
from django.db.models import Count, Avg, Sum

from products.models import (
    AsyncImportTask, ImportRowData, AIAnalysisHistory,
    ReviewQueue, ModelPerformanceMetrics
)

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='products.tasks.collect_metrics')
def collect_metrics(self, metric_types: List[str] = None):
    """
    收集系统性能指标
    
    Args:
        metric_types: 指标类型列表
    """
    try:
        if not metric_types:
            metric_types = ['system', 'database', 'tasks', 'ai_analysis']
        
        metrics = {}
        
        for metric_type in metric_types:
            if metric_type == 'system':
                metrics['system'] = collect_system_metrics()
            elif metric_type == 'database':
                metrics['database'] = collect_database_metrics()
            elif metric_type == 'tasks':
                metrics['tasks'] = collect_task_metrics()
            elif metric_type == 'ai_analysis':
                metrics['ai_analysis'] = collect_ai_metrics()
        
        # 缓存指标数据
        cache_key = f'system_metrics_{timezone.now().strftime("%Y%m%d_%H%M")}'
        cache.set(cache_key, metrics, timeout=3600)  # 缓存1小时
        
        logger.info(f"系统指标收集完成: {list(metrics.keys())}")
        
        return {
            'success': True,
            'metrics': metrics,
            'timestamp': timezone.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"收集系统指标失败: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.health_check')
def health_check(self, components: List[str] = None):
    """
    系统健康检查
    
    Args:
        components: 检查的组件列表
    """
    try:
        if not components:
            components = ['database', 'redis', 'celery', 'ai_service']
        
        health_status = {}
        overall_healthy = True
        
        for component in components:
            try:
                if component == 'database':
                    status = check_database_health()
                elif component == 'redis':
                    status = check_redis_health()
                elif component == 'celery':
                    status = check_celery_health()
                elif component == 'ai_service':
                    status = check_ai_service_health()
                else:
                    status = {'healthy': False, 'error': f'未知组件: {component}'}
                
                health_status[component] = status
                
                if not status.get('healthy', False):
                    overall_healthy = False
                    
            except Exception as e:
                health_status[component] = {
                    'healthy': False,
                    'error': str(e)
                }
                overall_healthy = False
        
        # 记录健康检查结果
        health_result = {
            'overall_healthy': overall_healthy,
            'components': health_status,
            'timestamp': timezone.now().isoformat(),
            'check_duration': time.time()
        }
        
        # 缓存健康状态
        cache.set('system_health_status', health_result, timeout=300)  # 缓存5分钟
        
        if not overall_healthy:
            logger.warning(f"系统健康检查发现问题: {health_status}")
        else:
            logger.info("系统健康检查通过")
        
        return {
            'success': True,
            'health_status': health_result
        }
        
    except Exception as e:
        logger.error(f"健康检查失败: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.cleanup_old_data')
def cleanup_old_data(self, cleanup_config: Dict[str, Any] = None):
    """
    清理旧数据
    
    Args:
        cleanup_config: 清理配置
    """
    try:
        if not cleanup_config:
            cleanup_config = {
                'ai_analysis_days': 90,      # AI分析历史保留90天
                'completed_tasks_days': 30,  # 已完成任务保留30天
                'failed_tasks_days': 7,      # 失败任务保留7天
                'cache_hours': 24            # 缓存数据保留24小时
            }
        
        cleanup_results = {}
        
        # 清理AI分析历史
        if 'ai_analysis_days' in cleanup_config:
            days = cleanup_config['ai_analysis_days']
            cutoff_date = timezone.now() - timezone.timedelta(days=days)
            
            deleted_count = AIAnalysisHistory.objects.filter(
                created_at__lt=cutoff_date
            ).delete()[0]
            
            cleanup_results['ai_analysis_history'] = deleted_count
            logger.info(f"清理了 {deleted_count} 条AI分析历史记录")
        
        # 清理已完成的导入任务
        if 'completed_tasks_days' in cleanup_config:
            days = cleanup_config['completed_tasks_days']
            cutoff_date = timezone.now() - timezone.timedelta(days=days)
            
            completed_tasks = AsyncImportTask.objects.filter(
                status='completed',
                completed_at__lt=cutoff_date
            )
            
            deleted_count = 0
            for task in completed_tasks:
                # 删除相关的行数据
                ImportRowData.objects.filter(task=task).delete()
                task.delete()
                deleted_count += 1
            
            cleanup_results['completed_tasks'] = deleted_count
            logger.info(f"清理了 {deleted_count} 个已完成的导入任务")
        
        # 清理失败的导入任务
        if 'failed_tasks_days' in cleanup_config:
            days = cleanup_config['failed_tasks_days']
            cutoff_date = timezone.now() - timezone.timedelta(days=days)
            
            failed_tasks = AsyncImportTask.objects.filter(
                status='failed',
                created_at__lt=cutoff_date
            )
            
            deleted_count = 0
            for task in failed_tasks:
                ImportRowData.objects.filter(task=task).delete()
                task.delete()
                deleted_count += 1
            
            cleanup_results['failed_tasks'] = deleted_count
            logger.info(f"清理了 {deleted_count} 个失败的导入任务")
        
        return {
            'success': True,
            'cleanup_results': cleanup_results,
            'cleanup_config': cleanup_config
        }
        
    except Exception as e:
        logger.error(f"数据清理失败: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.generate_performance_report')
def generate_performance_report(self, report_period_days: int = 7):
    """
    生成性能报告
    
    Args:
        report_period_days: 报告周期（天）
    """
    try:
        from datetime import timedelta
        
        end_date = timezone.now()
        start_date = end_date - timedelta(days=report_period_days)
        
        # 收集报告数据
        report_data = {
            'period': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'days': report_period_days
            },
            'import_statistics': collect_import_statistics(start_date, end_date),
            'ai_analysis_statistics': collect_ai_analysis_statistics(start_date, end_date),
            'review_statistics': collect_review_statistics(start_date, end_date),
            'system_performance': collect_system_performance(start_date, end_date)
        }
        
        # 缓存报告数据
        report_key = f'performance_report_{start_date.strftime("%Y%m%d")}_{end_date.strftime("%Y%m%d")}'
        cache.set(report_key, report_data, timeout=86400)  # 缓存24小时
        
        logger.info(f"性能报告生成完成: {report_period_days}天周期")
        
        return {
            'success': True,
            'report_data': report_data,
            'report_key': report_key
        }
        
    except Exception as e:
        logger.error(f"生成性能报告失败: {str(e)}")
        return {'success': False, 'error': str(e)}


def collect_system_metrics() -> Dict[str, Any]:
    """收集系统指标"""
    try:
        return {
            'cpu_percent': psutil.cpu_percent(interval=1),
            'memory_percent': psutil.virtual_memory().percent,
            'disk_usage': psutil.disk_usage('/').percent,
            'load_average': psutil.getloadavg()[0] if hasattr(psutil, 'getloadavg') else 0,
            'timestamp': timezone.now().isoformat()
        }
    except Exception as e:
        logger.error(f"收集系统指标失败: {str(e)}")
        return {'error': str(e)}


def collect_database_metrics() -> Dict[str, Any]:
    """收集数据库指标"""
    try:
        with connection.cursor() as cursor:
            # 获取数据库连接数
            cursor.execute("SELECT count(*) FROM pg_stat_activity;")
            active_connections = cursor.fetchone()[0]
            
            # 获取数据库大小
            cursor.execute("SELECT pg_database_size(current_database());")
            db_size = cursor.fetchone()[0]
            
            # 获取表统计信息
            cursor.execute("""
                SELECT 
                    schemaname,
                    tablename,
                    n_tup_ins + n_tup_upd + n_tup_del as total_operations
                FROM pg_stat_user_tables 
                WHERE tablename LIKE 'ai_%'
                ORDER BY total_operations DESC
                LIMIT 5;
            """)
            
            table_stats = [
                {
                    'table': f"{row[0]}.{row[1]}",
                    'operations': row[2]
                }
                for row in cursor.fetchall()
            ]
        
        return {
            'active_connections': active_connections,
            'database_size_bytes': db_size,
            'table_statistics': table_stats,
            'timestamp': timezone.now().isoformat()
        }
    except Exception as e:
        logger.error(f"收集数据库指标失败: {str(e)}")
        return {'error': str(e)}


def collect_task_metrics() -> Dict[str, Any]:
    """收集任务指标"""
    try:
        # 导入任务统计
        import_stats = AsyncImportTask.objects.aggregate(
            total_tasks=Count('id'),
            pending_tasks=Count('id', filter=Q(status='pending')),
            processing_tasks=Count('id', filter=Q(status='processing')),
            completed_tasks=Count('id', filter=Q(status='completed')),
            failed_tasks=Count('id', filter=Q(status='failed'))
        )
        
        # 审核队列统计
        review_stats = ReviewQueue.objects.aggregate(
            total_reviews=Count('id'),
            pending_reviews=Count('id', filter=Q(queue_status='pending')),
            assigned_reviews=Count('id', filter=Q(queue_status='assigned')),
            completed_reviews=Count('id', filter=Q(queue_status='completed'))
        )
        
        return {
            'import_tasks': import_stats,
            'review_queue': review_stats,
            'timestamp': timezone.now().isoformat()
        }
    except Exception as e:
        logger.error(f"收集任务指标失败: {str(e)}")
        return {'error': str(e)}


def collect_ai_metrics() -> Dict[str, Any]:
    """收集AI分析指标"""
    try:
        # 最近24小时的AI分析统计
        since_time = timezone.now() - timezone.timedelta(hours=24)
        
        ai_stats = AIAnalysisHistory.objects.filter(
            created_at__gte=since_time
        ).aggregate(
            total_analyses=Count('id'),
            avg_confidence=Avg('confidence'),
            total_cost=Sum('cost'),
            total_tokens=Sum('tokens_used'),
            avg_processing_time=Avg('processing_time')
        )
        
        # 按置信度分组统计
        confidence_stats = {
            'high_confidence': AIAnalysisHistory.objects.filter(
                created_at__gte=since_time,
                confidence__gte=0.8
            ).count(),
            'medium_confidence': AIAnalysisHistory.objects.filter(
                created_at__gte=since_time,
                confidence__gte=0.6,
                confidence__lt=0.8
            ).count(),
            'low_confidence': AIAnalysisHistory.objects.filter(
                created_at__gte=since_time,
                confidence__lt=0.6
            ).count()
        }
        
        return {
            'analysis_statistics': ai_stats,
            'confidence_distribution': confidence_stats,
            'period_hours': 24,
            'timestamp': timezone.now().isoformat()
        }
    except Exception as e:
        logger.error(f"收集AI指标失败: {str(e)}")
        return {'error': str(e)}


def check_database_health() -> Dict[str, Any]:
    """检查数据库健康状态"""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
            cursor.fetchone()
        
        return {
            'healthy': True,
            'response_time_ms': 10,  # 模拟响应时间
            'message': '数据库连接正常'
        }
    except Exception as e:
        return {
            'healthy': False,
            'error': str(e),
            'message': '数据库连接失败'
        }


def check_redis_health() -> Dict[str, Any]:
    """检查Redis健康状态"""
    try:
        cache.set('health_check', 'ok', timeout=10)
        result = cache.get('health_check')
        
        if result == 'ok':
            return {
                'healthy': True,
                'message': 'Redis连接正常'
            }
        else:
            return {
                'healthy': False,
                'message': 'Redis读写测试失败'
            }
    except Exception as e:
        return {
            'healthy': False,
            'error': str(e),
            'message': 'Redis连接失败'
        }


def check_celery_health() -> Dict[str, Any]:
    """检查Celery健康状态"""
    try:
        # 发送测试任务
        from product_library.celery import health_check as celery_health_check
        
        result = celery_health_check.delay()
        response = result.get(timeout=10)
        
        if response and response.get('status') == 'healthy':
            return {
                'healthy': True,
                'message': 'Celery工作正常'
            }
        else:
            return {
                'healthy': False,
                'message': 'Celery响应异常'
            }
    except Exception as e:
        return {
            'healthy': False,
            'error': str(e),
            'message': 'Celery连接失败'
        }


def check_ai_service_health() -> Dict[str, Any]:
    """检查AI服务健康状态"""
    try:
        # 模拟AI服务健康检查
        # 实际环境中应该调用真实的AI服务
        return {
            'healthy': True,
            'message': 'AI服务正常',
            'model_status': 'active',
            'api_response_time_ms': 150
        }
    except Exception as e:
        return {
            'healthy': False,
            'error': str(e),
            'message': 'AI服务检查失败'
        }


def collect_import_statistics(start_date, end_date) -> Dict[str, Any]:
    """收集导入统计信息"""
    tasks = AsyncImportTask.objects.filter(
        created_at__range=[start_date, end_date]
    )
    
    return {
        'total_tasks': tasks.count(),
        'completed_tasks': tasks.filter(status='completed').count(),
        'failed_tasks': tasks.filter(status='failed').count(),
        'total_rows_processed': tasks.aggregate(
            total=Sum('processed_rows')
        )['total'] or 0,
        'success_rate': tasks.filter(status='completed').count() / max(tasks.count(), 1)
    }


def collect_ai_analysis_statistics(start_date, end_date) -> Dict[str, Any]:
    """收集AI分析统计信息"""
    analyses = AIAnalysisHistory.objects.filter(
        created_at__range=[start_date, end_date]
    )
    
    return {
        'total_analyses': analyses.count(),
        'average_confidence': analyses.aggregate(
            avg=Avg('confidence')
        )['avg'] or 0.0,
        'total_cost': float(analyses.aggregate(
            total=Sum('cost')
        )['total'] or 0.0),
        'average_processing_time': analyses.aggregate(
            avg=Avg('processing_time')
        )['avg'] or 0.0
    }


def collect_review_statistics(start_date, end_date) -> Dict[str, Any]:
    """收集审核统计信息"""
    reviews = ReviewQueue.objects.filter(
        created_at__range=[start_date, end_date]
    )
    
    return {
        'total_reviews': reviews.count(),
        'completed_reviews': reviews.filter(queue_status='completed').count(),
        'pending_reviews': reviews.filter(queue_status='pending').count(),
        'average_review_time': 5.2  # 模拟平均审核时间（分钟）
    }


def collect_system_performance(start_date, end_date) -> Dict[str, Any]:
    """收集系统性能信息"""
    return {
        'average_cpu_usage': 45.2,      # 模拟CPU使用率
        'average_memory_usage': 62.8,   # 模拟内存使用率
        'average_response_time': 180,   # 模拟平均响应时间（毫秒）
        'uptime_percentage': 99.95      # 模拟系统可用性
    }


@shared_task(bind=True, name='products.tasks.realtime_metrics_collection')
def realtime_metrics_collection(self):
    """
    实时指标收集任务
    """
    try:
        from products.services.realtime_monitoring_service import RealtimeMonitoringService

        logger.info("开始收集实时指标")

        monitoring_service = RealtimeMonitoringService()
        metrics = monitoring_service.get_realtime_metrics()

        # 存储到缓存中供WebSocket使用
        cache.set('latest_metrics', metrics, timeout=300)  # 5分钟过期

        # 检查告警条件
        alerts = metrics.get('alerts', [])
        if alerts:
            # 发送告警通知
            send_alert_notifications.delay(alerts)

        logger.info("实时指标收集完成")

        return {
            'success': True,
            'metrics_collected': True,
            'alerts_count': len(alerts),
            'timestamp': timezone.now().isoformat()
        }

    except Exception as e:
        logger.error(f"实时指标收集失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.send_alert_notifications')
def send_alert_notifications(self, alerts: List[Dict[str, Any]]):
    """
    发送告警通知

    Args:
        alerts: 告警列表
    """
    try:
        logger.info(f"开始发送告警通知: {len(alerts)} 个告警")

        # 记录告警到日志
        for alert in alerts:
            logger.warning(f"告警: {alert.get('message', 'Unknown alert')}")

        # 存储告警到缓存供前端显示
        cache.set('active_alerts', alerts, timeout=3600)  # 1小时过期

        logger.info("告警通知发送完成")

        return {
            'success': True,
            'alerts_sent': len(alerts),
            'timestamp': timezone.now().isoformat()
        }

    except Exception as e:
        logger.error(f"发送告警通知失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }
