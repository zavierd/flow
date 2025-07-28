#!/usr/bin/env python3
"""
测试Celery配置
"""

import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
os.environ.setdefault('DB_HOST', 'localhost')
django.setup()

from product_library.celery import app

def test_celery_config():
    print("🧪 Celery配置检查")
    print("=" * 50)
    
    print(f"Broker URL: {app.conf.broker_url}")
    print(f"Result Backend: {app.conf.result_backend}")
    print(f"Task Serializer: {app.conf.task_serializer}")
    print(f"Accept Content: {app.conf.accept_content}")
    print(f"Timezone: {app.conf.timezone}")
    
    print("\n📮 队列路由配置:")
    for task_pattern, route_config in app.conf.task_routes.items():
        print(f"  {task_pattern} -> {route_config}")
    
    print("\n🔧 Worker配置:")
    print(f"  Prefetch Multiplier: {app.conf.worker_prefetch_multiplier}")
    print(f"  Task Acks Late: {app.conf.task_acks_late}")
    print(f"  Task Soft Time Limit: {app.conf.task_soft_time_limit}")
    print(f"  Task Time Limit: {app.conf.task_time_limit}")
    
    print("\n✅ Celery配置检查完成")

def test_task_discovery():
    print("\n🔍 任务发现测试")
    print("=" * 50)
    
    # 获取已注册的任务
    registered_tasks = list(app.tasks.keys())
    
    print(f"已注册任务数量: {len(registered_tasks)}")
    
    # 按模块分组显示
    task_groups = {}
    for task_name in registered_tasks:
        if '.' in task_name:
            module = task_name.split('.')[0]
            if module not in task_groups:
                task_groups[module] = []
            task_groups[module].append(task_name)
    
    for module, tasks in task_groups.items():
        print(f"\n📦 {module} 模块:")
        for task in tasks:
            print(f"  - {task}")

def test_basic_task():
    print("\n🧪 基础任务测试")
    print("=" * 50)
    
    try:
        # 测试debug任务
        from product_library.celery import debug_task
        
        print("发送debug任务...")
        result = debug_task.delay()
        print(f"任务ID: {result.id}")
        print(f"任务状态: {result.status}")
        
        # 尝试获取结果（短时间超时）
        try:
            task_result = result.get(timeout=5)
            print(f"任务结果: {task_result}")
        except Exception as e:
            print(f"任务执行超时或失败: {str(e)}")
            print("这是正常的，因为Worker可能还没启动")
        
    except Exception as e:
        print(f"基础任务测试失败: {str(e)}")

if __name__ == "__main__":
    test_celery_config()
    test_task_discovery()
    test_basic_task()
