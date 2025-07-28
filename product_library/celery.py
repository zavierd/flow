"""
Celery配置文件 - AI匹配系统异步任务队列

配置了专用的任务队列、路由规则、优先级管理和监控功能
创建日期：2025-07-28
"""

import os
from celery import Celery
from django.conf import settings

# 设置Django设置模块
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')

# 创建Celery应用实例
app = Celery('product_library')

# 从Django设置中加载配置
app.config_from_object('django.conf:settings', namespace='CELERY')

# Celery配置
app.conf.update(
    # Broker配置
    broker_url=os.getenv('CELERY_BROKER_URL', 'redis://localhost:6379/1'),
    result_backend=os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6379/2'),
    
    # 任务序列化
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='Asia/Shanghai',
    enable_utc=True,
    
    # 任务路由配置 - AI匹配系统专用队列
    task_routes={
        # 导入任务队列
        'products.tasks.import_tasks.*': {'queue': 'import_queue'},
        'products.tasks.process_async_import': {'queue': 'import_queue'},
        'products.tasks.process_import_row': {'queue': 'import_queue'},
        
        # AI分析任务队列
        'products.tasks.ai_tasks.*': {'queue': 'ai_queue'},
        'products.tasks.analyze_with_ai': {'queue': 'ai_queue'},
        'products.tasks.update_knowledge_base': {'queue': 'ai_queue'},
        
        # 学习任务队列
        'products.tasks.learning_tasks.*': {'queue': 'learning_queue'},
        'products.tasks.train_model': {'queue': 'learning_queue'},
        'products.tasks.optimize_rules': {'queue': 'learning_queue'},
        
        # 监控任务队列
        'products.tasks.monitoring_tasks.*': {'queue': 'monitoring_queue'},
        'products.tasks.collect_metrics': {'queue': 'monitoring_queue'},
        'products.tasks.health_check': {'queue': 'monitoring_queue'},
        
        # 默认队列
        'products.tasks.*': {'queue': 'default'},

        # Celery内置任务
        'product_library.celery.debug_task': {'queue': 'default'},
        'celery.health_check': {'queue': 'monitoring_queue'},
    },
    
    # 队列优先级配置
    task_queue_max_priority=10,
    task_default_priority=5,
    worker_prefetch_multiplier=1,
    
    # 任务重试配置
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_default_retry_delay=60,  # 60秒后重试
    task_max_retries=3,
    
    # 任务超时配置
    task_soft_time_limit=300,  # 5分钟软超时
    task_time_limit=600,       # 10分钟硬超时
    
    # 结果过期时间
    result_expires=3600,  # 1小时后过期
    
    # Worker配置
    worker_max_tasks_per_child=1000,
    worker_disable_rate_limits=False,
    
    # 监控配置
    worker_send_task_events=True,
    task_send_sent_event=True,
    
    # 队列配置
    task_create_missing_queues=True,
    
    # Beat调度器配置
    beat_scheduler='django_celery_beat.schedulers:DatabaseScheduler',
)

# 队列定义
app.conf.task_queues = {
    'default': {
        'exchange': 'default',
        'exchange_type': 'direct',
        'routing_key': 'default',
    },
    'import_queue': {
        'exchange': 'import',
        'exchange_type': 'direct',
        'routing_key': 'import',
        'queue_arguments': {'x-max-priority': 10},
    },
    'ai_queue': {
        'exchange': 'ai',
        'exchange_type': 'direct',
        'routing_key': 'ai',
        'queue_arguments': {'x-max-priority': 10},
    },
    'learning_queue': {
        'exchange': 'learning',
        'exchange_type': 'direct',
        'routing_key': 'learning',
        'queue_arguments': {'x-max-priority': 5},
    },
    'monitoring_queue': {
        'exchange': 'monitoring',
        'exchange_type': 'direct',
        'routing_key': 'monitoring',
        'queue_arguments': {'x-max-priority': 3},
    },
}

# 自动发现任务
app.autodiscover_tasks()

# 调试信息
@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')

# 健康检查任务
@app.task(bind=True, name='celery.health_check')
def health_check(self):
    """Celery健康检查任务"""
    return {
        'status': 'healthy',
        'worker_id': self.request.id,
        'timestamp': self.request.eta or 'now'
    }

# 任务失败处理
@app.task(bind=True, name='celery.task_failure_handler')
def task_failure_handler(self, task_id, error, traceback):
    """任务失败处理器"""
    print(f'Task {task_id} failed: {error}')
    # 这里可以添加失败通知逻辑
    return {'task_id': task_id, 'error': str(error)}

# Celery信号处理
from celery.signals import task_prerun, task_postrun, task_failure

@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **kwds):
    """任务开始前的处理"""
    print(f'Task {task_id} started: {task.name}')

@task_postrun.connect
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **kwds):
    """任务完成后的处理"""
    print(f'Task {task_id} finished: {state}')

@task_failure.connect
def task_failure_handler_signal(sender=None, task_id=None, exception=None, traceback=None, einfo=None, **kwds):
    """任务失败信号处理"""
    print(f'Task {task_id} failed: {exception}')
    # 可以在这里添加错误报告逻辑
