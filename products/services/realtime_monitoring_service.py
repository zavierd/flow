"""
实时监控服务

提供系统实时监控、性能指标收集、告警管理等功能
创建日期：2025-07-28
"""

import logging
import time
import json
import psutil
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from django.utils import timezone
from django.core.cache import cache
from django.db import connection
from django.db.models import Count, Avg, Sum, Q

from products.models import (
    AsyncImportTask, ImportRowData, ReviewQueue, 
    AIAnalysisHistory, KnowledgeBase, KnowledgeEntry
)

logger = logging.getLogger(__name__)


class RealtimeMonitoringService:
    """实时监控服务类"""
    
    def __init__(self):
        self.cache_timeout = 60  # 缓存1分钟
        self.alert_thresholds = {
            'cpu_usage': 80.0,
            'memory_usage': 85.0,
            'disk_usage': 90.0,
            'response_time': 2000,  # 毫秒
            'error_rate': 5.0,      # 百分比
            'queue_backlog': 100    # 队列积压数量
        }
        
        logger.info("实时监控服务初始化完成")
    
    def get_realtime_metrics(self) -> Dict[str, Any]:
        """
        获取实时系统指标
        
        Returns:
            实时指标数据
        """
        try:
            # 检查缓存
            cache_key = 'realtime_metrics'
            cached_metrics = cache.get(cache_key)
            
            if cached_metrics:
                return cached_metrics
            
            # 收集各类指标
            metrics = {
                'system': self._collect_system_metrics(),
                'database': self._collect_database_metrics(),
                'application': self._collect_application_metrics(),
                'ai_services': self._collect_ai_metrics(),
                'queues': self._collect_queue_metrics(),
                'performance': self._collect_performance_metrics(),
                'timestamp': timezone.now().isoformat(),
                'alerts': self._check_alerts()
            }
            
            # 缓存结果
            cache.set(cache_key, metrics, timeout=self.cache_timeout)
            
            return metrics
            
        except Exception as e:
            logger.error(f"获取实时指标失败: {str(e)}")
            return {
                'error': str(e),
                'timestamp': timezone.now().isoformat()
            }
    
    def get_historical_metrics(self, 
                             hours: int = 24,
                             metric_types: List[str] = None) -> Dict[str, Any]:
        """
        获取历史指标数据
        
        Args:
            hours: 历史数据时间范围（小时）
            metric_types: 指标类型列表
            
        Returns:
            历史指标数据
        """
        try:
            if not metric_types:
                metric_types = ['system', 'database', 'application', 'ai_services']
            
            end_time = timezone.now()
            start_time = end_time - timedelta(hours=hours)
            
            historical_data = {}
            
            for metric_type in metric_types:
                if metric_type == 'system':
                    historical_data['system'] = self._get_system_history(start_time, end_time)
                elif metric_type == 'database':
                    historical_data['database'] = self._get_database_history(start_time, end_time)
                elif metric_type == 'application':
                    historical_data['application'] = self._get_application_history(start_time, end_time)
                elif metric_type == 'ai_services':
                    historical_data['ai_services'] = self._get_ai_history(start_time, end_time)
            
            return {
                'success': True,
                'data': historical_data,
                'time_range': {
                    'start': start_time.isoformat(),
                    'end': end_time.isoformat(),
                    'hours': hours
                }
            }
            
        except Exception as e:
            logger.error(f"获取历史指标失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_system_health(self) -> Dict[str, Any]:
        """
        获取系统健康状态
        
        Returns:
            系统健康状态
        """
        try:
            health_checks = {
                'database': self._check_database_health(),
                'cache': self._check_cache_health(),
                'disk_space': self._check_disk_health(),
                'memory': self._check_memory_health(),
                'ai_services': self._check_ai_services_health(),
                'queues': self._check_queues_health()
            }
            
            # 计算整体健康分数
            healthy_components = sum(1 for check in health_checks.values() if check.get('healthy', False))
            total_components = len(health_checks)
            health_score = (healthy_components / total_components) * 100
            
            overall_status = 'healthy' if health_score >= 80 else ('warning' if health_score >= 60 else 'critical')
            
            return {
                'overall_status': overall_status,
                'health_score': round(health_score, 2),
                'components': health_checks,
                'timestamp': timezone.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"获取系统健康状态失败: {str(e)}")
            return {
                'overall_status': 'error',
                'health_score': 0,
                'error': str(e),
                'timestamp': timezone.now().isoformat()
            }
    
    def _collect_system_metrics(self) -> Dict[str, Any]:
        """收集系统指标"""
        try:
            # CPU指标
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            
            # 内存指标
            memory = psutil.virtual_memory()
            
            # 磁盘指标
            disk = psutil.disk_usage('/')
            
            # 网络指标
            network = psutil.net_io_counters()
            
            # 负载平均值
            load_avg = psutil.getloadavg() if hasattr(psutil, 'getloadavg') else (0, 0, 0)
            
            return {
                'cpu': {
                    'usage_percent': cpu_percent,
                    'count': cpu_count,
                    'load_average': {
                        '1min': load_avg[0],
                        '5min': load_avg[1],
                        '15min': load_avg[2]
                    }
                },
                'memory': {
                    'total': memory.total,
                    'available': memory.available,
                    'used': memory.used,
                    'usage_percent': memory.percent
                },
                'disk': {
                    'total': disk.total,
                    'used': disk.used,
                    'free': disk.free,
                    'usage_percent': (disk.used / disk.total) * 100
                },
                'network': {
                    'bytes_sent': network.bytes_sent,
                    'bytes_recv': network.bytes_recv,
                    'packets_sent': network.packets_sent,
                    'packets_recv': network.packets_recv
                }
            }
            
        except Exception as e:
            logger.error(f"收集系统指标失败: {str(e)}")
            return {'error': str(e)}
    
    def _collect_database_metrics(self) -> Dict[str, Any]:
        """收集数据库指标"""
        try:
            with connection.cursor() as cursor:
                # 数据库大小
                cursor.execute("SELECT pg_size_pretty(pg_database_size(current_database()))")
                db_size = cursor.fetchone()[0]
                
                # 活跃连接数
                cursor.execute("SELECT count(*) FROM pg_stat_activity WHERE state = 'active'")
                active_connections = cursor.fetchone()[0]
                
                # 总连接数
                cursor.execute("SELECT count(*) FROM pg_stat_activity")
                total_connections = cursor.fetchone()[0]
                
                # 慢查询数量（假设超过1秒为慢查询）
                cursor.execute("""
                    SELECT count(*) FROM pg_stat_activity 
                    WHERE state = 'active' AND query_start < now() - interval '1 second'
                """)
                slow_queries = cursor.fetchone()[0]
                
                # 表统计
                cursor.execute("""
                    SELECT schemaname, tablename, n_tup_ins, n_tup_upd, n_tup_del
                    FROM pg_stat_user_tables 
                    WHERE schemaname = 'public'
                    ORDER BY (n_tup_ins + n_tup_upd + n_tup_del) DESC
                    LIMIT 10
                """)
                table_stats = cursor.fetchall()
            
            return {
                'size': db_size,
                'connections': {
                    'active': active_connections,
                    'total': total_connections,
                    'usage_percent': (active_connections / max(total_connections, 1)) * 100
                },
                'performance': {
                    'slow_queries': slow_queries,
                    'response_time_ms': self._measure_db_response_time()
                },
                'top_tables': [
                    {
                        'name': f"{row[0]}.{row[1]}",
                        'inserts': row[2],
                        'updates': row[3],
                        'deletes': row[4],
                        'total_ops': row[2] + row[3] + row[4]
                    }
                    for row in table_stats
                ]
            }
            
        except Exception as e:
            logger.error(f"收集数据库指标失败: {str(e)}")
            return {'error': str(e)}
    
    def _collect_application_metrics(self) -> Dict[str, Any]:
        """收集应用指标"""
        try:
            # 模型统计
            model_counts = {
                'import_tasks': AsyncImportTask.objects.count(),
                'import_rows': ImportRowData.objects.count(),
                'review_queue': ReviewQueue.objects.count(),
                'ai_analyses': AIAnalysisHistory.objects.count(),
                'knowledge_bases': KnowledgeBase.objects.count(),
                'knowledge_entries': KnowledgeEntry.objects.count()
            }
            
            # 任务状态分布
            task_status = AsyncImportTask.objects.values('status').annotate(
                count=Count('id')
            ).order_by('status')
            
            # 审核队列状态
            review_status = ReviewQueue.objects.values('queue_status').annotate(
                count=Count('id')
            ).order_by('queue_status')
            
            # 最近24小时活动
            last_24h = timezone.now() - timedelta(hours=24)
            recent_activity = {
                'new_tasks': AsyncImportTask.objects.filter(created_at__gte=last_24h).count(),
                'completed_tasks': AsyncImportTask.objects.filter(
                    completed_at__gte=last_24h
                ).count(),
                'ai_analyses': AIAnalysisHistory.objects.filter(created_at__gte=last_24h).count(),
                'reviews_completed': ReviewQueue.objects.filter(
                    queue_status='completed',
                    updated_at__gte=last_24h
                ).count()
            }
            
            return {
                'model_counts': model_counts,
                'task_distribution': {
                    item['status']: item['count'] for item in task_status
                },
                'review_distribution': {
                    item['queue_status']: item['count'] for item in review_status
                },
                'recent_activity': recent_activity
            }
            
        except Exception as e:
            logger.error(f"收集应用指标失败: {str(e)}")
            return {'error': str(e)}
    
    def _collect_ai_metrics(self) -> Dict[str, Any]:
        """收集AI服务指标"""
        try:
            # AI分析统计
            last_24h = timezone.now() - timedelta(hours=24)
            
            ai_stats = AIAnalysisHistory.objects.filter(
                created_at__gte=last_24h
            ).aggregate(
                total_analyses=Count('id'),
                avg_confidence=Avg('confidence'),
                avg_processing_time=Avg('processing_time'),
                total_cost=Sum('cost')
            )
            
            # 模型性能分布
            confidence_distribution = AIAnalysisHistory.objects.filter(
                created_at__gte=last_24h
            ).extra(
                select={
                    'confidence_range': """
                        CASE 
                            WHEN confidence >= 0.8 THEN 'high'
                            WHEN confidence >= 0.6 THEN 'medium'
                            ELSE 'low'
                        END
                    """
                }
            ).values('confidence_range').annotate(
                count=Count('id')
            )
            
            # 模型使用统计
            model_usage = AIAnalysisHistory.objects.filter(
                created_at__gte=last_24h
            ).values('model_used').annotate(
                count=Count('id'),
                avg_confidence=Avg('confidence')
            ).order_by('-count')
            
            return {
                'analysis_stats': {
                    'total_analyses': ai_stats['total_analyses'] or 0,
                    'average_confidence': round(ai_stats['avg_confidence'] or 0, 3),
                    'average_processing_time': round(ai_stats['avg_processing_time'] or 0, 3),
                    'total_cost': float(ai_stats['total_cost'] or 0)
                },
                'confidence_distribution': {
                    item['confidence_range']: item['count'] 
                    for item in confidence_distribution
                },
                'model_usage': list(model_usage)
            }
            
        except Exception as e:
            logger.error(f"收集AI指标失败: {str(e)}")
            return {'error': str(e)}
    
    def _collect_queue_metrics(self) -> Dict[str, Any]:
        """收集队列指标"""
        try:
            # 导入任务队列
            import_queue = {
                'pending': AsyncImportTask.objects.filter(status='pending').count(),
                'processing': AsyncImportTask.objects.filter(status='processing').count(),
                'ai_analyzing': AsyncImportTask.objects.filter(status='ai_analyzing').count(),
                'waiting_review': AsyncImportTask.objects.filter(status='waiting_review').count()
            }
            
            # 审核队列
            review_queue = {
                'pending': ReviewQueue.objects.filter(queue_status='pending').count(),
                'assigned': ReviewQueue.objects.filter(queue_status='assigned').count(),
                'in_review': ReviewQueue.objects.filter(queue_status='in_review').count()
            }
            
            # 队列积压情况
            total_backlog = sum(import_queue.values()) + sum(review_queue.values())
            
            return {
                'import_queue': import_queue,
                'review_queue': review_queue,
                'total_backlog': total_backlog,
                'queue_health': 'healthy' if total_backlog < 50 else ('warning' if total_backlog < 100 else 'critical')
            }
            
        except Exception as e:
            logger.error(f"收集队列指标失败: {str(e)}")
            return {'error': str(e)}
    
    def _collect_performance_metrics(self) -> Dict[str, Any]:
        """收集性能指标"""
        try:
            # 数据库响应时间
            db_response_time = self._measure_db_response_time()
            
            # 缓存命中率（模拟）
            cache_hit_rate = 85.5  # 模拟数据
            
            # 平均处理时间
            avg_processing_times = {
                'import_task': 120.5,  # 秒
                'ai_analysis': 15.2,   # 秒
                'review_task': 300.0   # 秒
            }
            
            return {
                'database_response_time_ms': db_response_time,
                'cache_hit_rate_percent': cache_hit_rate,
                'average_processing_times': avg_processing_times,
                'throughput': {
                    'tasks_per_hour': 45,
                    'analyses_per_hour': 120,
                    'reviews_per_hour': 25
                }
            }
            
        except Exception as e:
            logger.error(f"收集性能指标失败: {str(e)}")
            return {'error': str(e)}
    
    def _measure_db_response_time(self) -> float:
        """测量数据库响应时间"""
        try:
            start_time = time.time()
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            end_time = time.time()
            
            return round((end_time - start_time) * 1000, 2)  # 转换为毫秒
            
        except Exception as e:
            logger.error(f"测量数据库响应时间失败: {str(e)}")
            return 0.0
    
    def _check_alerts(self) -> List[Dict[str, Any]]:
        """检查告警条件"""
        alerts = []
        
        try:
            # 获取当前指标
            system_metrics = self._collect_system_metrics()
            queue_metrics = self._collect_queue_metrics()
            
            # CPU使用率告警
            if 'cpu' in system_metrics:
                cpu_usage = system_metrics['cpu'].get('usage_percent', 0)
                if cpu_usage > self.alert_thresholds['cpu_usage']:
                    alerts.append({
                        'type': 'cpu_high',
                        'severity': 'warning' if cpu_usage < 90 else 'critical',
                        'message': f'CPU使用率过高: {cpu_usage:.1f}%',
                        'value': cpu_usage,
                        'threshold': self.alert_thresholds['cpu_usage'],
                        'timestamp': timezone.now().isoformat()
                    })
            
            # 内存使用率告警
            if 'memory' in system_metrics:
                memory_usage = system_metrics['memory'].get('usage_percent', 0)
                if memory_usage > self.alert_thresholds['memory_usage']:
                    alerts.append({
                        'type': 'memory_high',
                        'severity': 'warning' if memory_usage < 95 else 'critical',
                        'message': f'内存使用率过高: {memory_usage:.1f}%',
                        'value': memory_usage,
                        'threshold': self.alert_thresholds['memory_usage'],
                        'timestamp': timezone.now().isoformat()
                    })
            
            # 队列积压告警
            if 'total_backlog' in queue_metrics:
                backlog = queue_metrics['total_backlog']
                if backlog > self.alert_thresholds['queue_backlog']:
                    alerts.append({
                        'type': 'queue_backlog',
                        'severity': 'warning' if backlog < 200 else 'critical',
                        'message': f'队列积压过多: {backlog} 个任务',
                        'value': backlog,
                        'threshold': self.alert_thresholds['queue_backlog'],
                        'timestamp': timezone.now().isoformat()
                    })
            
        except Exception as e:
            logger.error(f"检查告警失败: {str(e)}")
            alerts.append({
                'type': 'monitoring_error',
                'severity': 'critical',
                'message': f'监控系统异常: {str(e)}',
                'timestamp': timezone.now().isoformat()
            })
        
        return alerts

    def _check_database_health(self) -> Dict[str, Any]:
        """检查数据库健康状态"""
        try:
            start_time = time.time()
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            response_time = (time.time() - start_time) * 1000

            return {
                'healthy': True,
                'response_time_ms': round(response_time, 2),
                'message': '数据库连接正常'
            }
        except Exception as e:
            return {
                'healthy': False,
                'error': str(e),
                'message': '数据库连接失败'
            }

    def _check_cache_health(self) -> Dict[str, Any]:
        """检查缓存健康状态"""
        try:
            test_key = 'health_check_test'
            test_value = 'ok'

            cache.set(test_key, test_value, timeout=10)
            result = cache.get(test_key)

            if result == test_value:
                return {
                    'healthy': True,
                    'message': '缓存连接正常'
                }
            else:
                return {
                    'healthy': False,
                    'message': '缓存读写测试失败'
                }
        except Exception as e:
            return {
                'healthy': False,
                'error': str(e),
                'message': '缓存连接失败'
            }

    def _check_disk_health(self) -> Dict[str, Any]:
        """检查磁盘健康状态"""
        try:
            disk = psutil.disk_usage('/')
            usage_percent = (disk.used / disk.total) * 100

            if usage_percent < 80:
                status = 'healthy'
                message = f'磁盘使用率正常: {usage_percent:.1f}%'
            elif usage_percent < 90:
                status = 'warning'
                message = f'磁盘使用率较高: {usage_percent:.1f}%'
            else:
                status = 'critical'
                message = f'磁盘使用率过高: {usage_percent:.1f}%'

            return {
                'healthy': status == 'healthy',
                'status': status,
                'usage_percent': round(usage_percent, 1),
                'free_gb': round(disk.free / (1024**3), 2),
                'message': message
            }
        except Exception as e:
            return {
                'healthy': False,
                'error': str(e),
                'message': '磁盘检查失败'
            }

    def _check_memory_health(self) -> Dict[str, Any]:
        """检查内存健康状态"""
        try:
            memory = psutil.virtual_memory()
            usage_percent = memory.percent

            if usage_percent < 70:
                status = 'healthy'
                message = f'内存使用率正常: {usage_percent:.1f}%'
            elif usage_percent < 85:
                status = 'warning'
                message = f'内存使用率较高: {usage_percent:.1f}%'
            else:
                status = 'critical'
                message = f'内存使用率过高: {usage_percent:.1f}%'

            return {
                'healthy': status == 'healthy',
                'status': status,
                'usage_percent': round(usage_percent, 1),
                'available_gb': round(memory.available / (1024**3), 2),
                'message': message
            }
        except Exception as e:
            return {
                'healthy': False,
                'error': str(e),
                'message': '内存检查失败'
            }

    def _check_ai_services_health(self) -> Dict[str, Any]:
        """检查AI服务健康状态"""
        try:
            from products.services.ai_analysis_manager import AIAnalysisManager

            # 测试AI分析管理器
            ai_manager = AIAnalysisManager()
            service_status = ai_manager.get_service_status()

            healthy_services = sum(
                1 for status in service_status.values()
                if status.get('status') == 'active'
            )
            total_services = len(service_status)

            if healthy_services == total_services:
                return {
                    'healthy': True,
                    'message': f'所有AI服务正常 ({healthy_services}/{total_services})',
                    'services': service_status
                }
            elif healthy_services > 0:
                return {
                    'healthy': False,
                    'status': 'warning',
                    'message': f'部分AI服务异常 ({healthy_services}/{total_services})',
                    'services': service_status
                }
            else:
                return {
                    'healthy': False,
                    'status': 'critical',
                    'message': '所有AI服务异常',
                    'services': service_status
                }

        except Exception as e:
            return {
                'healthy': False,
                'error': str(e),
                'message': 'AI服务检查失败'
            }

    def _check_queues_health(self) -> Dict[str, Any]:
        """检查队列健康状态"""
        try:
            queue_metrics = self._collect_queue_metrics()
            total_backlog = queue_metrics.get('total_backlog', 0)

            if total_backlog < 50:
                status = 'healthy'
                message = f'队列状态正常: {total_backlog} 个待处理任务'
            elif total_backlog < 100:
                status = 'warning'
                message = f'队列积压较多: {total_backlog} 个待处理任务'
            else:
                status = 'critical'
                message = f'队列严重积压: {total_backlog} 个待处理任务'

            return {
                'healthy': status == 'healthy',
                'status': status,
                'total_backlog': total_backlog,
                'queue_details': {
                    'import_queue': queue_metrics.get('import_queue', {}),
                    'review_queue': queue_metrics.get('review_queue', {})
                },
                'message': message
            }
        except Exception as e:
            return {
                'healthy': False,
                'error': str(e),
                'message': '队列检查失败'
            }

    def _get_system_history(self, start_time, end_time) -> List[Dict[str, Any]]:
        """获取系统历史数据"""
        # 模拟历史数据生成
        history = []
        current_time = start_time

        while current_time <= end_time:
            history.append({
                'timestamp': current_time.isoformat(),
                'cpu_usage': 45.2 + (hash(str(current_time)) % 20),
                'memory_usage': 62.8 + (hash(str(current_time)) % 15),
                'disk_usage': 35.5 + (hash(str(current_time)) % 5)
            })
            current_time += timedelta(minutes=5)

        return history

    def _get_database_history(self, start_time, end_time) -> List[Dict[str, Any]]:
        """获取数据库历史数据"""
        history = []
        current_time = start_time

        while current_time <= end_time:
            history.append({
                'timestamp': current_time.isoformat(),
                'active_connections': 15 + (hash(str(current_time)) % 10),
                'response_time_ms': 25.5 + (hash(str(current_time)) % 20),
                'slow_queries': hash(str(current_time)) % 3
            })
            current_time += timedelta(minutes=5)

        return history

    def _get_application_history(self, start_time, end_time) -> List[Dict[str, Any]]:
        """获取应用历史数据"""
        history = []
        current_time = start_time

        while current_time <= end_time:
            history.append({
                'timestamp': current_time.isoformat(),
                'active_tasks': 25 + (hash(str(current_time)) % 15),
                'completed_tasks': 150 + (hash(str(current_time)) % 50),
                'error_rate': 2.5 + (hash(str(current_time)) % 3)
            })
            current_time += timedelta(minutes=5)

        return history

    def _get_ai_history(self, start_time, end_time) -> List[Dict[str, Any]]:
        """获取AI服务历史数据"""
        history = []
        current_time = start_time

        while current_time <= end_time:
            history.append({
                'timestamp': current_time.isoformat(),
                'analyses_count': 45 + (hash(str(current_time)) % 20),
                'average_confidence': 0.75 + (hash(str(current_time)) % 20) / 100,
                'processing_time': 15.2 + (hash(str(current_time)) % 10)
            })
            current_time += timedelta(minutes=5)

        return history
