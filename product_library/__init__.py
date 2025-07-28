"""
Django应用初始化文件
加载Celery配置
"""

# 导入Celery应用，确保Django启动时加载
from .celery import app as celery_app

__all__ = ('celery_app',)