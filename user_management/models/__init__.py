"""
用户权限管理模块 - 模型包
包含用户权限管理相关的所有模型定义
"""

from .role_models import Role, UserProfile, RolePermissionTemplate, AuditLog
from .permission_models import CustomPermission, PermissionGroup, ObjectPermission, FieldPermissionRule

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
