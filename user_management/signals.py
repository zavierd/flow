"""
用户权限管理信号处理器
自动记录权限相关操作的审计日志
"""

from django.db.models.signals import post_save, post_delete, m2m_changed
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.contrib.auth.models import User, Group, Permission
from django.dispatch import receiver
from django.utils import timezone
from django.contrib.sessions.models import Session

from .models import Role, UserProfile, AuditLog, ObjectPermission, CustomPermission
from .permissions import ObjectPermissionManager


@receiver(post_save, sender=User)
def log_user_changes(sender, instance, created, **kwargs):
    """记录用户创建和修改"""
    if created:
        AuditLog.log_action(
            action_type='create_user',
            operator=getattr(instance, '_audit_operator', None),
            target_user=instance,
            description=f'创建用户: {instance.username}',
            details={
                'username': instance.username,
                'email': instance.email,
                'is_staff': instance.is_staff,
                'is_active': instance.is_active,
                'date_joined': instance.date_joined.isoformat(),
            }
        )
    else:
        # 检查是否有重要字段变更
        if hasattr(instance, '_state') and instance._state.adding is False:
            changes = get_user_changes(instance)
            if changes:
                AuditLog.log_action(
                    action_type='update_user',
                    operator=getattr(instance, '_audit_operator', None),
                    target_user=instance,
                    description=f'更新用户: {instance.username}',
                    details={
                        'username': instance.username,
                        'changes': changes,
                    }
                )


@receiver(post_delete, sender=User)
def log_user_deletion(sender, instance, **kwargs):
    """记录用户删除"""
    AuditLog.log_action(
        action_type='delete_user',
        operator=getattr(instance, '_audit_operator', None),
        description=f'删除用户: {instance.username}',
        details={
            'username': instance.username,
            'email': instance.email,
            'was_staff': instance.is_staff,
            'was_active': instance.is_active,
        }
    )


@receiver(post_save, sender=Role)
def log_role_changes(sender, instance, created, **kwargs):
    """记录角色创建和修改"""
    if created:
        AuditLog.log_action(
            action_type='create_role',
            operator=getattr(instance, '_audit_operator', None),
            target_role=instance,
            description=f'创建角色: {instance.group.name}',
            details={
                'role_name': instance.group.name,
                'role_code': instance.code,
                'level': instance.level,
                'parent': instance.parent.group.name if instance.parent else None,
                'role_type': instance.role_type,
            }
        )
    else:
        # 检查角色变更
        if hasattr(instance, '_state') and instance._state.adding is False:
            changes = get_role_changes(instance)
            if changes:
                AuditLog.log_action(
                    action_type='update_role',
                    operator=getattr(instance, '_audit_operator', None),
                    target_role=instance,
                    description=f'更新角色: {instance.group.name}',
                    details={
                        'role_name': instance.group.name,
                        'changes': changes,
                    }
                )


@receiver(post_delete, sender=Role)
def log_role_deletion(sender, instance, **kwargs):
    """记录角色删除"""
    AuditLog.log_action(
        action_type='delete_role',
        operator=getattr(instance, '_audit_operator', None),
        description=f'删除角色: {instance.group.name}',
        details={
            'role_name': instance.group.name,
            'role_code': instance.code,
            'level': instance.level,
            'had_users': instance.group.user_set.count(),
        }
    )


@receiver(m2m_changed, sender=Group.permissions.through)
def log_group_permission_changes(sender, instance, action, pk_set, **kwargs):
    """记录用户组权限变更"""
    if action in ['post_add', 'post_remove'] and pk_set:
        permissions = Permission.objects.filter(pk__in=pk_set)
        permission_names = [p.name for p in permissions]
        
        # 检查是否是角色相关的组
        try:
            role = Role.objects.get(group=instance)
            target_role = role
        except Role.DoesNotExist:
            role = None
            target_role = None
        
        action_type = 'assign_permission' if action == 'post_add' else 'remove_permission'
        description = f'{"分配" if action == "post_add" else "移除"}权限: {instance.name}'
        
        AuditLog.log_action(
            action_type=action_type,
            operator=getattr(instance, '_audit_operator', None),
            target_role=target_role,
            description=description,
            details={
                'group_name': instance.name,
                'permissions': permission_names,
                'permission_count': len(permission_names),
                'is_role_group': role is not None,
            }
        )


@receiver(m2m_changed, sender=User.groups.through)
def log_user_group_changes(sender, instance, action, pk_set, **kwargs):
    """记录用户组分配变更"""
    if action in ['post_add', 'post_remove'] and pk_set:
        groups = Group.objects.filter(pk__in=pk_set)
        group_names = [g.name for g in groups]
        
        # 检查是否包含角色组
        roles = Role.objects.filter(group__in=groups)
        role_names = [r.group.name for r in roles]
        
        action_type = 'assign_user_group' if action == 'post_add' else 'remove_user_group'
        description = f'{"分配" if action == "post_add" else "移除"}用户组: {instance.username}'
        
        AuditLog.log_action(
            action_type=action_type,
            operator=getattr(instance, '_audit_operator', None),
            target_user=instance,
            description=description,
            details={
                'username': instance.username,
                'groups': group_names,
                'roles': role_names,
                'group_count': len(group_names),
                'role_count': len(role_names),
            }
        )


@receiver(post_save, sender=ObjectPermission)
def log_object_permission_changes(sender, instance, created, **kwargs):
    """记录对象权限变更"""
    target_obj = instance.get_object()
    obj_repr = str(target_obj) if target_obj else f"{instance.content_type.model}#{instance.object_id}"
    
    if created:
        AuditLog.log_action(
            action_type='assign_object_permission',
            operator=getattr(instance, '_audit_operator', instance.granted_by),
            target_user=instance.user,
            description=f'分配对象权限: {instance.user.username} -> {obj_repr}',
            details={
                'username': instance.user.username,
                'permission': instance.permission.name,
                'object_type': instance.content_type.model,
                'object_id': instance.object_id,
                'object_repr': obj_repr,
                'expires_at': instance.expires_at.isoformat() if instance.expires_at else None,
            }
        )
    else:
        # 检查状态变更
        if hasattr(instance, '_state') and instance._state.adding is False:
            changes = get_object_permission_changes(instance)
            if changes:
                AuditLog.log_action(
                    action_type='update_object_permission',
                    operator=getattr(instance, '_audit_operator', None),
                    target_user=instance.user,
                    description=f'更新对象权限: {instance.user.username} -> {obj_repr}',
                    details={
                        'username': instance.user.username,
                        'permission': instance.permission.name,
                        'object_repr': obj_repr,
                        'changes': changes,
                    }
                )


@receiver(post_delete, sender=ObjectPermission)
def log_object_permission_deletion(sender, instance, **kwargs):
    """记录对象权限删除"""
    target_obj = instance.get_object()
    obj_repr = str(target_obj) if target_obj else f"{instance.content_type.model}#{instance.object_id}"
    
    AuditLog.log_action(
        action_type='remove_object_permission',
        operator=getattr(instance, '_audit_operator', None),
        target_user=instance.user,
        description=f'移除对象权限: {instance.user.username} -> {obj_repr}',
        details={
            'username': instance.user.username,
            'permission': instance.permission.name,
            'object_type': instance.content_type.model,
            'object_id': instance.object_id,
            'object_repr': obj_repr,
        }
    )


@receiver(user_logged_in)
def log_user_login(sender, request, user, **kwargs):
    """记录用户登录"""
    AuditLog.log_action(
        action_type='user_login',
        operator=user,
        target_user=user,
        description=f'用户登录: {user.username}',
        details={
            'username': user.username,
            'login_time': timezone.now().isoformat(),
        },
        ip_address=get_client_ip(request),
        user_agent=request.META.get('HTTP_USER_AGENT', '')
    )


@receiver(user_logged_out)
def log_user_logout(sender, request, user, **kwargs):
    """记录用户登出"""
    if user:  # user可能为None
        AuditLog.log_action(
            action_type='user_logout',
            operator=user,
            target_user=user,
            description=f'用户登出: {user.username}',
            details={
                'username': user.username,
                'logout_time': timezone.now().isoformat(),
            },
            ip_address=get_client_ip(request),
            user_agent=request.META.get('HTTP_USER_AGENT', '')
        )


@receiver(user_login_failed)
def log_user_login_failed(sender, credentials, request, **kwargs):
    """记录用户登录失败"""
    username = credentials.get('username', 'unknown')
    
    AuditLog.log_action(
        action_type='user_login_failed',
        operator=None,
        description=f'登录失败: {username}',
        details={
            'username': username,
            'failure_time': timezone.now().isoformat(),
            'credentials_provided': list(credentials.keys()),
        },
        ip_address=get_client_ip(request),
        user_agent=request.META.get('HTTP_USER_AGENT', '')
    )


def get_user_changes(instance):
    """获取用户变更信息"""
    changes = {}
    
    # 检查重要字段的变更
    important_fields = [
        'username', 'email', 'first_name', 'last_name',
        'is_staff', 'is_active', 'is_superuser'
    ]
    
    if hasattr(instance, '_original_values'):
        for field in important_fields:
            old_value = instance._original_values.get(field)
            new_value = getattr(instance, field)
            if old_value != new_value:
                changes[field] = {
                    'old': old_value,
                    'new': new_value
                }
    
    return changes


def get_role_changes(instance):
    """获取角色变更信息"""
    changes = {}
    
    # 检查重要字段的变更
    important_fields = [
        'level', 'parent', 'role_type', 'is_active', 'inherit_permissions'
    ]
    
    if hasattr(instance, '_original_values'):
        for field in important_fields:
            old_value = instance._original_values.get(field)
            new_value = getattr(instance, field)
            
            # 特殊处理parent字段
            if field == 'parent':
                old_value = old_value.group.name if old_value else None
                new_value = new_value.group.name if new_value else None
            
            if old_value != new_value:
                changes[field] = {
                    'old': old_value,
                    'new': new_value
                }
    
    return changes


def get_object_permission_changes(instance):
    """获取对象权限变更信息"""
    changes = {}
    
    # 检查重要字段的变更
    important_fields = ['is_active', 'expires_at']
    
    if hasattr(instance, '_original_values'):
        for field in important_fields:
            old_value = instance._original_values.get(field)
            new_value = getattr(instance, field)
            
            # 特殊处理日期字段
            if field == 'expires_at':
                old_value = old_value.isoformat() if old_value else None
                new_value = new_value.isoformat() if new_value else None
            
            if old_value != new_value:
                changes[field] = {
                    'old': old_value,
                    'new': new_value
                }
    
    return changes


def get_client_ip(request):
    """获取客户端IP地址"""
    if not request:
        return ''
    
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR', '')
    return ip


# 为模型添加原始值跟踪
def add_original_values_tracking():
    """为模型添加原始值跟踪"""
    
    def save_original_values(sender, instance, **kwargs):
        """保存原始值"""
        if instance.pk:
            try:
                original = sender.objects.get(pk=instance.pk)
                instance._original_values = {}
                for field in instance._meta.fields:
                    instance._original_values[field.name] = getattr(original, field.name)
            except sender.DoesNotExist:
                pass
    
    # 为需要跟踪的模型添加信号
    from django.db.models.signals import pre_save
    
    models_to_track = [User, Role, ObjectPermission]
    for model in models_to_track:
        pre_save.connect(save_original_values, sender=model)


# 初始化原始值跟踪
add_original_values_tracking()
