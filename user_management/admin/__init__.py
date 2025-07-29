"""
用户权限管理 Admin 配置包
包含用户权限管理相关的所有Admin配置
"""

from .role_admin import RoleAdmin, UserProfileAdmin, RolePermissionTemplateAdmin, AuditLogAdmin
from .permission_admin import (
    CustomPermissionAdmin, PermissionGroupAdmin, 
    ObjectPermissionAdmin, FieldPermissionRuleAdmin
)

__all__ = [
    'RoleAdmin',
    'UserProfileAdmin', 
    'RolePermissionTemplateAdmin',
    'AuditLogAdmin',
    'CustomPermissionAdmin',
    'PermissionGroupAdmin',
    'ObjectPermissionAdmin',
    'FieldPermissionRuleAdmin',
]
