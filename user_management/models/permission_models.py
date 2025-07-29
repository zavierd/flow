"""
权限管理模型
扩展Django Permission，实现自定义权限和权限分组
"""

from django.db import models
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError

# 导入产品模块的基础模型
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from products.models.base import BaseModel, TimestampedModel


class PermissionGroup(BaseModel):
    """
    权限分组模型
    将相关权限组织到一起，便于管理和分配
    """
    
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="权限组名称",
        db_comment="权限组的名称",
        help_text="权限组的显示名称"
    )
    
    code = models.CharField(
        max_length=50,
        unique=True,
        verbose_name="权限组编码",
        db_comment="权限组的唯一标识码",
        help_text="英文编码，必须唯一"
    )
    
    description = models.TextField(
        blank=True,
        verbose_name="权限组描述",
        db_comment="权限组的详细描述",
        help_text="描述权限组的用途和包含的权限"
    )
    
    # 权限组类型
    GROUP_TYPES = [
        ('module', '模块权限'),
        ('function', '功能权限'),
        ('data', '数据权限'),
        ('system', '系统权限'),
    ]
    
    group_type = models.CharField(
        max_length=20,
        choices=GROUP_TYPES,
        default='module',
        verbose_name="权限组类型",
        db_comment="权限组的类型分类"
    )
    
    # 权限列表
    permissions = models.ManyToManyField(
        Permission,
        blank=True,
        verbose_name="权限列表",
        db_comment="权限组包含的权限列表",
        help_text="选择要包含在此权限组中的权限"
    )
    
    # 排序和显示
    order = models.IntegerField(
        default=0,
        verbose_name="排序",
        db_comment="权限组的显示排序",
        help_text="数字越小越靠前"
    )
    
    icon = models.CharField(
        max_length=50,
        blank=True,
        default='fas fa-shield-alt',
        verbose_name="图标",
        db_comment="权限组的显示图标",
        help_text="FontAwesome图标类名"
    )
    
    color = models.CharField(
        max_length=20,
        blank=True,
        default='primary',
        verbose_name="颜色",
        db_comment="权限组的显示颜色",
        help_text="Bootstrap颜色类名"
    )
    
    class Meta:
        verbose_name = "权限分组"
        verbose_name_plural = "权限分组管理"
        db_table_comment = "权限分组表 - 将相关权限组织到一起"
        ordering = ['order', 'name']
        indexes = [
            models.Index(fields=['code'], name='idx_permgroup_code'),
            models.Index(fields=['group_type'], name='idx_permgroup_type'),
            models.Index(fields=['order'], name='idx_permgroup_order'),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.code})"
    
    def get_permission_count(self):
        """获取权限组包含的权限数量"""
        return self.permissions.count()
    
    def get_permissions_by_app(self):
        """按应用分组获取权限"""
        permissions_by_app = {}
        for permission in self.permissions.all():
            app_label = permission.content_type.app_label
            if app_label not in permissions_by_app:
                permissions_by_app[app_label] = []
            permissions_by_app[app_label].append(permission)
        return permissions_by_app


class CustomPermission(TimestampedModel):
    """
    自定义权限模型
    扩展Django Permission，支持业务级权限定义
    """
    
    # 关联Django Permission
    permission = models.OneToOneField(
        Permission,
        on_delete=models.CASCADE,
        verbose_name="关联权限",
        db_comment="关联的Django权限对象"
    )
    
    # 权限分类
    PERMISSION_CATEGORIES = [
        ('view', '查看权限'),
        ('add', '新增权限'),
        ('change', '修改权限'),
        ('delete', '删除权限'),
        ('export', '导出权限'),
        ('import', '导入权限'),
        ('approve', '审批权限'),
        ('manage', '管理权限'),
        ('system', '系统权限'),
        ('custom', '自定义权限'),
    ]
    
    category = models.CharField(
        max_length=20,
        choices=PERMISSION_CATEGORIES,
        verbose_name="权限分类",
        db_comment="权限的功能分类"
    )
    
    # 权限级别
    PERMISSION_LEVELS = [
        (1, '基础权限'),
        (2, '业务权限'),
        (3, '管理权限'),
        (4, '系统权限'),
        (5, '超级权限'),
    ]
    
    level = models.IntegerField(
        choices=PERMISSION_LEVELS,
        default=1,
        verbose_name="权限级别",
        db_comment="权限的重要性级别"
    )
    
    # 权限描述
    business_description = models.TextField(
        blank=True,
        verbose_name="业务描述",
        db_comment="权限的业务含义描述",
        help_text="从业务角度描述这个权限的作用"
    )
    
    usage_notes = models.TextField(
        blank=True,
        verbose_name="使用说明",
        db_comment="权限的使用说明和注意事项",
        help_text="说明如何正确使用这个权限"
    )
    
    # 权限约束
    requires_approval = models.BooleanField(
        default=False,
        verbose_name="需要审批",
        db_comment="分配此权限是否需要审批",
        help_text="勾选表示分配此权限需要管理员审批"
    )
    
    is_sensitive = models.BooleanField(
        default=False,
        verbose_name="敏感权限",
        db_comment="是否为敏感权限",
        help_text="敏感权限的分配和使用会被特别记录"
    )
    
    # 权限依赖
    depends_on = models.ManyToManyField(
        'self',
        blank=True,
        symmetrical=False,
        verbose_name="依赖权限",
        db_comment="此权限依赖的其他权限",
        help_text="选择使用此权限前必须具备的其他权限"
    )
    
    # 互斥权限
    conflicts_with = models.ManyToManyField(
        'self',
        blank=True,
        symmetrical=True,
        related_name='conflicted_by',
        verbose_name="互斥权限",
        db_comment="与此权限互斥的其他权限",
        help_text="选择与此权限不能同时拥有的权限"
    )
    
    # 权限元数据
    metadata = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="权限元数据",
        db_comment="权限的扩展元数据",
        help_text="存储权限的额外配置信息"
    )
    
    class Meta:
        verbose_name = "自定义权限"
        verbose_name_plural = "自定义权限管理"
        db_table_comment = "自定义权限表 - 扩展Django Permission"
        ordering = ['level', 'category', 'permission__name']
        indexes = [
            models.Index(fields=['category'], name='idx_custperm_category'),
            models.Index(fields=['level'], name='idx_custperm_level'),
            models.Index(fields=['is_sensitive'], name='idx_custperm_sensitive'),
        ]
    
    def __str__(self):
        return f"{self.permission.name} ({self.get_category_display()})"
    
    def clean(self):
        """数据验证"""
        super().clean()
        
        # 验证权限依赖不能包含自己
        if self.pk:
            if self in self.depends_on.all():
                raise ValidationError({'depends_on': '权限不能依赖自己'})
            
            if self in self.conflicts_with.all():
                raise ValidationError({'conflicts_with': '权限不能与自己互斥'})
    
    def check_dependencies(self, user_permissions):
        """检查权限依赖是否满足"""
        dependencies = self.depends_on.all()
        if not dependencies:
            return True, []
        
        missing_deps = []
        for dep in dependencies:
            if dep.permission not in user_permissions:
                missing_deps.append(dep)
        
        return len(missing_deps) == 0, missing_deps
    
    def check_conflicts(self, user_permissions):
        """检查权限冲突"""
        conflicts = self.conflicts_with.all()
        if not conflicts:
            return True, []
        
        conflicting_perms = []
        for conflict in conflicts:
            if conflict.permission in user_permissions:
                conflicting_perms.append(conflict)
        
        return len(conflicting_perms) == 0, conflicting_perms
    
    def can_assign_to_user(self, user):
        """检查是否可以将权限分配给用户"""
        user_permissions = user.get_all_permissions()
        
        # 检查依赖
        deps_ok, missing_deps = self.check_dependencies(user_permissions)
        if not deps_ok:
            return False, f"缺少依赖权限: {', '.join([str(dep) for dep in missing_deps])}"
        
        # 检查冲突
        conflicts_ok, conflicting_perms = self.check_conflicts(user_permissions)
        if not conflicts_ok:
            return False, f"存在冲突权限: {', '.join([str(perm) for perm in conflicting_perms])}"
        
        return True, "可以分配"
    
    @classmethod
    def create_custom_permission(cls, codename, name, content_type, **kwargs):
        """创建自定义权限"""
        # 创建Django权限
        permission, created = Permission.objects.get_or_create(
            codename=codename,
            content_type=content_type,
            defaults={'name': name}
        )
        
        if created:
            # 创建自定义权限扩展
            custom_permission = cls.objects.create(
                permission=permission,
                category=kwargs.get('category', 'custom'),
                level=kwargs.get('level', 1),
                business_description=kwargs.get('business_description', ''),
                usage_notes=kwargs.get('usage_notes', ''),
                requires_approval=kwargs.get('requires_approval', False),
                is_sensitive=kwargs.get('is_sensitive', False),
                metadata=kwargs.get('metadata', {}),
            )
            return custom_permission, True
        else:
            # 权限已存在，尝试获取自定义权限
            try:
                custom_permission = cls.objects.get(permission=permission)
                return custom_permission, False
            except cls.DoesNotExist:
                # 创建自定义权限扩展
                custom_permission = cls.objects.create(
                    permission=permission,
                    category=kwargs.get('category', 'custom'),
                    level=kwargs.get('level', 1),
                    business_description=kwargs.get('business_description', ''),
                    usage_notes=kwargs.get('usage_notes', ''),
                    requires_approval=kwargs.get('requires_approval', False),
                    is_sensitive=kwargs.get('is_sensitive', False),
                    metadata=kwargs.get('metadata', {}),
                )
                return custom_permission, True


class ObjectPermission(TimestampedModel):
    """
    对象级权限模型
    为特定用户分配特定对象的权限
    """

    user = models.ForeignKey(
        'auth.User',
        on_delete=models.CASCADE,
        verbose_name="用户",
        db_comment="拥有权限的用户"
    )

    permission = models.ForeignKey(
        Permission,
        on_delete=models.CASCADE,
        verbose_name="权限",
        db_comment="分配的权限"
    )

    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        verbose_name="内容类型",
        db_comment="权限对象的内容类型"
    )

    object_id = models.PositiveIntegerField(
        verbose_name="对象ID",
        db_comment="权限对象的ID"
    )

    # 权限约束
    granted_by = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='granted_permissions',
        verbose_name="授权者",
        db_comment="授予此权限的用户"
    )

    granted_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="授权时间",
        db_comment="权限授予的时间"
    )

    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="过期时间",
        db_comment="权限过期时间，为空表示永不过期"
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="是否激活",
        db_comment="权限是否激活"
    )

    # 权限元数据
    metadata = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="权限元数据",
        db_comment="权限的额外信息",
        help_text="存储权限的额外配置信息"
    )

    class Meta:
        verbose_name = "对象权限"
        verbose_name_plural = "对象权限管理"
        db_table_comment = "对象权限表 - 管理用户对特定对象的权限"
        unique_together = [
            ['user', 'permission', 'content_type', 'object_id']
        ]
        indexes = [
            models.Index(fields=['user', 'content_type'], name='idx_objperm_user_ct'),
            models.Index(fields=['content_type', 'object_id'], name='idx_objperm_ct_obj'),
            models.Index(fields=['is_active'], name='idx_objperm_active'),
            models.Index(fields=['expires_at'], name='idx_objperm_expires'),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.permission.name} - {self.content_type.model}#{self.object_id}"

    def is_expired(self):
        """检查权限是否过期"""
        if not self.expires_at:
            return False

        from django.utils import timezone
        return timezone.now() > self.expires_at

    def is_valid(self):
        """检查权限是否有效"""
        return self.is_active and not self.is_expired()

    def get_object(self):
        """获取权限对象"""
        try:
            model_class = self.content_type.model_class()
            return model_class.objects.get(pk=self.object_id)
        except (AttributeError, model_class.DoesNotExist):
            return None


class FieldPermissionRule(BaseModel):
    """
    字段权限规则模型
    定义模型字段的访问权限规则
    """

    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        verbose_name="内容类型",
        db_comment="应用权限规则的模型类型"
    )

    field_name = models.CharField(
        max_length=100,
        verbose_name="字段名称",
        db_comment="应用权限规则的字段名称"
    )

    # 权限类型
    PERMISSION_TYPES = [
        ('view', '查看权限'),
        ('edit', '编辑权限'),
        ('create', '创建权限'),
    ]

    permission_type = models.CharField(
        max_length=20,
        choices=PERMISSION_TYPES,
        verbose_name="权限类型",
        db_comment="字段权限的类型"
    )

    # 权限要求
    required_permissions = models.ManyToManyField(
        Permission,
        blank=True,
        verbose_name="所需权限",
        db_comment="访问字段所需的权限",
        help_text="用户必须拥有这些权限之一才能访问字段"
    )

    required_roles = models.ManyToManyField(
        'user_management.Role',
        blank=True,
        verbose_name="所需角色",
        db_comment="访问字段所需的角色",
        help_text="用户必须拥有这些角色之一才能访问字段"
    )

    # 规则配置
    rule_config = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="规则配置",
        db_comment="字段权限规则的详细配置",
        help_text="存储复杂的权限规则配置"
    )

    # 优先级
    priority = models.IntegerField(
        default=0,
        verbose_name="优先级",
        db_comment="规则的优先级，数字越大优先级越高"
    )

    class Meta:
        verbose_name = "字段权限规则"
        verbose_name_plural = "字段权限规则管理"
        db_table_comment = "字段权限规则表 - 定义模型字段的访问权限"
        unique_together = [
            ['content_type', 'field_name', 'permission_type']
        ]
        ordering = ['-priority', 'field_name']
        indexes = [
            models.Index(fields=['content_type', 'field_name'], name='idx_fieldperm_ct_field'),
            models.Index(fields=['permission_type'], name='idx_fieldperm_type'),
            models.Index(fields=['priority'], name='idx_fieldperm_priority'),
        ]

    def __str__(self):
        return f"{self.content_type.model}.{self.field_name} - {self.get_permission_type_display()}"

    def check_permission(self, user):
        """检查用户是否满足字段权限要求"""
        # 检查角色要求
        if self.required_roles.exists():
            from .role_models import UserProfile
            try:
                user_profile = UserProfile.objects.get(user=user)
                user_roles = user_profile.get_roles()
                if not self.required_roles.filter(id__in=user_roles).exists():
                    return False
            except UserProfile.DoesNotExist:
                return False

        # 检查权限要求
        if self.required_permissions.exists():
            user_permissions = user.get_all_permissions()
            required_perms = set(
                f"{perm.content_type.app_label}.{perm.codename}"
                for perm in self.required_permissions.all()
            )
            if not required_perms.intersection(user_permissions):
                return False

        return True
