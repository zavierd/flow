"""
权限控制混入类
为现有模型提供细粒度权限控制功能
"""

from django.db import models
from django.contrib.contenttypes.models import ContentType
from .permissions import FieldPermissionMixin, DataFilterPermissionMixin, PermissionManager


class EnhancedPermissionMixin(FieldPermissionMixin, DataFilterPermissionMixin):
    """
    增强权限混入类
    为模型添加完整的细粒度权限控制功能
    """
    
    class Meta:
        abstract = True
    
    def get_permission_context(self, user):
        """获取用户的权限上下文"""
        from .models import UserProfile
        
        context = {
            'user': user,
            'is_superuser': user.is_superuser,
            'groups': list(user.groups.values_list('name', flat=True)),
            'permissions': list(user.get_all_permissions()),
        }
        
        # 添加用户扩展信息
        try:
            profile = UserProfile.objects.get(user=user)
            context.update({
                'department': profile.department,
                'position': profile.position,
                'employee_id': profile.employee_id,
                'roles': [role.code for role in profile.get_roles()],
            })
        except UserProfile.DoesNotExist:
            pass
        
        return context
    
    def check_business_rules(self, user, action, field_name=None):
        """检查业务规则权限"""
        # 这里可以实现复杂的业务规则
        # 例如：只能查看自己部门的数据、只能在工作时间操作等
        
        context = self.get_permission_context(user)
        
        # 示例：部门数据隔离
        if hasattr(self, 'department') and context.get('department'):
            if action in ['view', 'change'] and self.department != context['department']:
                return False
        
        # 示例：敏感字段权限
        sensitive_fields = getattr(self, 'SENSITIVE_FIELDS', [])
        if field_name in sensitive_fields:
            required_roles = getattr(self, 'SENSITIVE_FIELD_ROLES', {})
            if field_name in required_roles:
                user_roles = context.get('roles', [])
                if not any(role in user_roles for role in required_roles[field_name]):
                    return False
        
        return True
    
    def has_field_permission(self, user, field_name, action='view'):
        """增强的字段权限检查"""
        # 首先检查基础权限
        if not super().has_field_permission(user, field_name, action):
            return False
        
        # 然后检查业务规则
        return self.check_business_rules(user, action, field_name)
    
    def get_filtered_data(self, user, include_sensitive=False):
        """获取过滤后的数据"""
        data = {}
        
        # 获取所有字段
        for field in self._meta.fields:
            field_name = field.name
            
            # 检查字段权限
            if self.has_field_permission(user, field_name, 'view'):
                value = getattr(self, field_name)
                
                # 敏感字段处理
                if not include_sensitive and field_name in getattr(self, 'SENSITIVE_FIELDS', []):
                    value = self.mask_sensitive_data(field_name, value)
                
                data[field_name] = value
        
        return data
    
    def mask_sensitive_data(self, field_name, value):
        """敏感数据脱敏"""
        if value is None:
            return None
        
        # 根据字段类型进行脱敏
        if 'price' in field_name.lower() or 'cost' in field_name.lower():
            return '***'
        elif 'phone' in field_name.lower():
            return str(value)[:3] + '****' + str(value)[-4:] if len(str(value)) > 7 else '***'
        elif 'email' in field_name.lower():
            email_str = str(value)
            if '@' in email_str:
                local, domain = email_str.split('@', 1)
                return local[:2] + '***@' + domain
        
        return '***'


class AuditableMixin(models.Model):
    """
    可审计混入类
    记录数据变更的审计信息
    """
    
    created_by = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_created',
        verbose_name="创建者",
        db_comment="创建此记录的用户"
    )
    
    updated_by = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_updated',
        verbose_name="更新者",
        db_comment="最后更新此记录的用户"
    )
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="创建时间",
        db_comment="记录创建时间"
    )
    
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="更新时间",
        db_comment="记录最后更新时间"
    )
    
    class Meta:
        abstract = True
    
    def save(self, *args, **kwargs):
        """保存时记录审计信息"""
        user = kwargs.pop('user', None)
        
        if user:
            if not self.pk:  # 新建记录
                self.created_by = user
            self.updated_by = user
        
        super().save(*args, **kwargs)
        
        # 记录审计日志
        if user:
            self.log_audit_event(user, 'create' if not self.pk else 'update')
    
    def log_audit_event(self, user, action):
        """记录审计事件"""
        from .models import AuditLog
        
        AuditLog.log_action(
            action_type=f'{action}_{self._meta.model_name}',
            operator=user,
            description=f'{action.title()} {self._meta.verbose_name}: {str(self)}',
            details={
                'model': self._meta.label,
                'object_id': self.pk,
                'object_repr': str(self),
            }
        )


class DataOwnershipMixin(models.Model):
    """
    数据所有权混入类
    实现基于所有者的数据访问控制
    """
    
    owner = models.ForeignKey(
        'auth.User',
        on_delete=models.CASCADE,
        related_name='%(class)s_owned',
        verbose_name="所有者",
        db_comment="数据的所有者"
    )
    
    shared_with = models.ManyToManyField(
        'auth.User',
        blank=True,
        related_name='%(class)s_shared',
        verbose_name="共享给",
        db_comment="数据共享给的用户"
    )
    
    is_public = models.BooleanField(
        default=False,
        verbose_name="是否公开",
        db_comment="是否为公开数据"
    )
    
    class Meta:
        abstract = True
    
    def can_access(self, user):
        """检查用户是否可以访问此数据"""
        # 超级用户可以访问所有数据
        if user.is_superuser:
            return True
        
        # 所有者可以访问
        if self.owner == user:
            return True
        
        # 公开数据可以访问
        if self.is_public:
            return True
        
        # 共享用户可以访问
        if self.shared_with.filter(id=user.id).exists():
            return True
        
        return False
    
    def can_edit(self, user):
        """检查用户是否可以编辑此数据"""
        # 超级用户可以编辑所有数据
        if user.is_superuser:
            return True
        
        # 所有者可以编辑
        if self.owner == user:
            return True
        
        return False
    
    @classmethod
    def filter_for_user(cls, queryset, user, action='view'):
        """根据所有权过滤查询集"""
        if user.is_superuser:
            return queryset
        
        if action == 'view':
            return queryset.filter(
                models.Q(owner=user) |
                models.Q(shared_with=user) |
                models.Q(is_public=True)
            ).distinct()
        elif action in ['change', 'delete']:
            return queryset.filter(owner=user)
        
        return queryset.none()


class DepartmentIsolationMixin(models.Model):
    """
    部门隔离混入类
    实现基于部门的数据隔离
    """
    
    department = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="所属部门",
        db_comment="数据所属的部门"
    )
    
    cross_department_access = models.BooleanField(
        default=False,
        verbose_name="跨部门访问",
        db_comment="是否允许跨部门访问"
    )
    
    class Meta:
        abstract = True
    
    def can_access_by_department(self, user):
        """基于部门检查访问权限"""
        from .models import UserProfile
        
        try:
            user_profile = UserProfile.objects.get(user=user)
            user_department = user_profile.department
        except UserProfile.DoesNotExist:
            return False
        
        # 如果允许跨部门访问
        if self.cross_department_access:
            return True
        
        # 检查部门匹配
        return self.department == user_department
    
    @classmethod
    def filter_by_department(cls, queryset, user):
        """根据部门过滤查询集"""
        from .models import UserProfile
        
        try:
            user_profile = UserProfile.objects.get(user=user)
            user_department = user_profile.department
        except UserProfile.DoesNotExist:
            return queryset.none()
        
        return queryset.filter(
            models.Q(department=user_department) |
            models.Q(cross_department_access=True)
        )
