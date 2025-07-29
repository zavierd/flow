"""
用户权限管理 Admin 配置
"""

from django.contrib import admin
from .models import (
    Role, UserProfile, RolePermissionTemplate, AuditLog,
    CustomPermission, PermissionGroup, ObjectPermission, FieldPermissionRule
)

# 导入Admin配置
from .admin import (
    RoleAdmin, UserProfileAdmin, RolePermissionTemplateAdmin, AuditLogAdmin,
    CustomPermissionAdmin, PermissionGroupAdmin, ObjectPermissionAdmin, FieldPermissionRuleAdmin
)

# Admin配置已在各自的模块中注册，这里不需要重复注册
