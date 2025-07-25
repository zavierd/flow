"""
Products views package
"""

# 导入系统状态视图
from .system_status_view import system_status_view, system_status_api

__all__ = [
    'system_status_view',
    'system_status_api',
]
