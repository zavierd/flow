"""
菜单管理模块 - 主Admin文件
导入所有菜单相关Admin配置
"""

from .admin.menu_admin import MenuAdmin, MenuPermissionAdmin

# Admin配置已通过装饰器自动注册
__all__ = [
    'MenuAdmin',
    'MenuPermissionAdmin',
]
