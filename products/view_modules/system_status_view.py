"""
系统状态监控视图
"""

from django.shortcuts import render
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.db import connection
from django.core.cache import cache
from django.conf import settings
# import psutil  # 暂时注释掉，避免依赖问题
import os
import time
from datetime import datetime, timedelta
from products.models import *

@staff_member_required
def system_status_view(request):
    """系统状态监控页面"""
    context = {
        'title': '系统状态监控',
        'has_permission': True,
    }
    return render(request, 'admin/products/system_status.html', context)

@staff_member_required
def system_status_api(request):
    """系统状态API"""
    try:
        # 系统基本信息
        system_info = get_system_info()
        
        # 数据库状态
        database_info = get_database_info()
        
        # 应用状态
        app_info = get_app_info()
        
        # 性能指标
        performance_info = get_performance_info()
        
        return JsonResponse({
            'success': True,
            'data': {
                'system': system_info,
                'database': database_info,
                'application': app_info,
                'performance': performance_info,
                'timestamp': datetime.now().isoformat()
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

def get_system_info():
    """获取系统信息"""
    try:
        # 暂时注释掉 psutil 相关功能，返回模拟数据
        # # CPU信息
        # cpu_percent = psutil.cpu_percent(interval=1)
        # cpu_count = psutil.cpu_count()

        # # 内存信息
        # memory = psutil.virtual_memory()
        # memory_percent = memory.percent
        # memory_total = memory.total / (1024**3)  # GB
        # memory_used = memory.used / (1024**3)   # GB

        # # 磁盘信息
        # disk = psutil.disk_usage('/')
        # disk_percent = disk.percent
        # disk_total = disk.total / (1024**3)     # GB
        # disk_used = disk.used / (1024**3)       # GB

        # 系统负载
        load_avg = os.getloadavg() if hasattr(os, 'getloadavg') else [0, 0, 0]

        return {
            'cpu': {
                'usage_percent': 0,  # 模拟数据
                'core_count': 4,     # 模拟数据
                'load_average': {
                    '1min': load_avg[0],
                    '5min': load_avg[1],
                    '15min': load_avg[2]
                }
            },
            'memory': {
                'usage_percent': 0,    # 模拟数据
                'total_gb': 8.0,       # 模拟数据
                'used_gb': 2.0,        # 模拟数据
                'available_gb': 6.0    # 模拟数据
            },
            'disk': {
                'usage_percent': 0,    # 模拟数据
                'total_gb': 100.0,     # 模拟数据
                'used_gb': 20.0,       # 模拟数据
                'free_gb': 80.0        # 模拟数据
            },
            'uptime': get_system_uptime()
        }
    except Exception as e:
        return {'error': str(e)}

def get_database_info():
    """获取数据库信息"""
    try:
        with connection.cursor() as cursor:
            # 数据库版本
            cursor.execute("SELECT version()")
            db_version = cursor.fetchone()[0]
            
            # 数据库大小
            cursor.execute("""
                SELECT pg_size_pretty(pg_database_size(current_database()))
            """)
            db_size = cursor.fetchone()[0]
            
            # 连接数
            cursor.execute("""
                SELECT count(*) FROM pg_stat_activity 
                WHERE state = 'active'
            """)
            active_connections = cursor.fetchone()[0]
            
            # 表统计
            cursor.execute("""
                SELECT 
                    schemaname,
                    tablename,
                    n_tup_ins as inserts,
                    n_tup_upd as updates,
                    n_tup_del as deletes
                FROM pg_stat_user_tables 
                WHERE schemaname = 'public'
                ORDER BY n_tup_ins + n_tup_upd + n_tup_del DESC
                LIMIT 10
            """)
            table_stats = cursor.fetchall()
            
            return {
                'version': db_version,
                'size': db_size,
                'active_connections': active_connections,
                'table_statistics': [
                    {
                        'table': f"{row[0]}.{row[1]}",
                        'inserts': row[2],
                        'updates': row[3],
                        'deletes': row[4],
                        'total_operations': row[2] + row[3] + row[4]
                    }
                    for row in table_stats
                ],
                'status': 'healthy'
            }
    except Exception as e:
        return {'error': str(e), 'status': 'error'}

def get_app_info():
    """获取应用信息"""
    try:
        # 模型统计
        model_stats = {
            'SPU': SPU.objects.count(),
            'SKU': SKU.objects.count(),
            'Category': Category.objects.count(),
            'Brand': Brand.objects.count(),
            'Attribute': Attribute.objects.count(),
            'AttributeValue': AttributeValue.objects.count(),
            'ImportTask': ImportTask.objects.count(),
        }
        
        # 最近导入任务
        recent_imports = ImportTask.objects.order_by('-created_at')[:5]
        recent_import_data = [
            {
                'id': task.id,
                'name': task.name,
                'status': task.status,
                'created_at': task.created_at.isoformat(),
                'brand_code': getattr(task, 'brand_code', 'unknown')
            }
            for task in recent_imports
        ]
        
        # 缓存状态
        cache_status = test_cache_connection()
        
        return {
            'model_counts': model_stats,
            'recent_imports': recent_import_data,
            'cache_status': cache_status,
            'django_version': getattr(settings, 'DJANGO_VERSION', 'unknown'),
            'debug_mode': settings.DEBUG,
            'status': 'healthy'
        }
    except Exception as e:
        return {'error': str(e), 'status': 'error'}

def get_performance_info():
    """获取性能信息"""
    try:
        # 数据库查询性能测试
        start_time = time.time()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        db_response_time = (time.time() - start_time) * 1000  # ms
        
        # 缓存性能测试
        start_time = time.time()
        cache.set('performance_test', 'test_value', 60)
        cache.get('performance_test')
        cache_response_time = (time.time() - start_time) * 1000  # ms
        
        # 应用响应时间（简单测试）
        start_time = time.time()
        SPU.objects.count()
        app_response_time = (time.time() - start_time) * 1000  # ms
        
        return {
            'database_response_ms': round(db_response_time, 2),
            'cache_response_ms': round(cache_response_time, 2),
            'app_response_ms': round(app_response_time, 2),
            'status': 'healthy' if all([
                db_response_time < 100,
                cache_response_time < 50,
                app_response_time < 200
            ]) else 'warning'
        }
    except Exception as e:
        return {'error': str(e), 'status': 'error'}

def get_system_uptime():
    """获取系统运行时间"""
    try:
        # 暂时注释掉 psutil 相关功能
        # boot_time = psutil.boot_time()
        # uptime_seconds = time.time() - boot_time
        # uptime_days = int(uptime_seconds // 86400)
        # uptime_hours = int((uptime_seconds % 86400) // 3600)
        # uptime_minutes = int((uptime_seconds % 3600) // 60)

        # return f"{uptime_days}天 {uptime_hours}小时 {uptime_minutes}分钟"
        return "系统监控暂时不可用"  # 临时返回值
    except:
        return "未知"

def test_cache_connection():
    """测试缓存连接"""
    try:
        cache.set('test_key', 'test_value', 60)
        result = cache.get('test_key')
        cache.delete('test_key')
        return 'healthy' if result == 'test_value' else 'error'
    except:
        return 'error'
