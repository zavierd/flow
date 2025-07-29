"""
菜单管理模块 - 主模型文件
导入所有菜单相关模型
"""

from .models.menu_models import Menu, MenuPermission

__all__ = [
    'Menu',
    'MenuPermission',
]
