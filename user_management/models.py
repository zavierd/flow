"""
用户权限管理模块 - 主模型文件
导入所有用户权限管理相关模型
"""

from .models.role_models import Role, UserProfile, RolePermissionTemplate, AuditLog
from .models.permission_models import CustomPermission, PermissionGroup, ObjectPermission, FieldPermissionRule

__all__ = [
    'Role',
    'UserProfile',
    'RolePermissionTemplate',
    'AuditLog',
    'CustomPermission',
    'PermissionGroup',
    'ObjectPermission',
    'FieldPermissionRule',
]
