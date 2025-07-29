"""
角色管理模型
扩展Django Group，实现角色继承和权限模板功能
"""

from django.db import models
from django.contrib.auth.models import User, Group, Permission
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.contrib.contenttypes.models import ContentType
import json

# 导入产品模块的基础模型
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from products.models.base import BaseModel, TimestampedModel


class Role(BaseModel):
    """
    角色模型 - 扩展Django Group，支持角色继承
    
    实现角色继承机制，允许角色继承其他角色的权限
    支持角色模板和权限批量管理
    """
    
    # 关联Django Group
    group = models.OneToOneField(
        Group,
        on_delete=models.CASCADE,
        verbose_name="关联用户组",
        db_comment="关联的Django用户组",
        help_text="每个角色对应一个Django用户组"
    )
    
    # 角色继承
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children',
        verbose_name="父角色",
        db_comment="继承的父角色",
        help_text="选择要继承权限的父角色"
    )
    
    # 角色信息
    code = models.CharField(
        max_length=50,
        unique=True,
        verbose_name="角色编码",
        db_comment="角色的唯一标识码",
        help_text="英文编码，必须唯一，如：product_manager"
    )
    
    description = models.TextField(
        blank=True,
        verbose_name="角色描述",
        db_comment="角色的详细描述",
        help_text="描述角色的职责和权限范围"
    )
    
    # 角色级别
    level = models.IntegerField(
        default=1,
        verbose_name="角色级别",
        db_comment="角色的权限级别，数字越大权限越高",
        help_text="1-普通用户，5-管理员，10-超级管理员"
    )
    
    # 角色类型
    ROLE_TYPES = [
        ('business', '业务角色'),
        ('system', '系统角色'),
        ('custom', '自定义角色'),
    ]
    
    role_type = models.CharField(
        max_length=20,
        choices=ROLE_TYPES,
        default='business',
        verbose_name="角色类型",
        db_comment="角色的类型分类",
        help_text="区分不同类型的角色"
    )
    
    # 权限配置
    inherit_permissions = models.BooleanField(
        default=True,
        verbose_name="继承权限",
        db_comment="是否继承父角色的权限",
        help_text="勾选表示自动继承父角色的所有权限"
    )
    
    # 状态管理
    is_system_role = models.BooleanField(
        default=False,
        verbose_name="系统角色",
        db_comment="是否为系统内置角色",
        help_text="系统角色不能删除，只能修改权限"
    )
    
    # 元数据
    metadata = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="元数据",
        db_comment="角色的扩展元数据",
        help_text="存储角色的额外配置信息"
    )
    
    class Meta:
        verbose_name = "角色"
        verbose_name_plural = "角色管理"
        db_table_comment = "角色管理表 - 扩展Django Group，支持角色继承和权限模板"
        ordering = ['level', 'code']
        indexes = [
            models.Index(fields=['code'], name='idx_role_code'),
            models.Index(fields=['level'], name='idx_role_level'),
            models.Index(fields=['role_type'], name='idx_role_type'),
            models.Index(fields=['is_active'], name='idx_role_active'),
        ]
    
    def __str__(self):
        return f"{self.group.name} ({self.code})"
    
    def clean(self):
        """数据验证"""
        super().clean()
        
        # 验证父角色不能是自己
        if self.parent and self.parent == self:
            raise ValidationError({'parent': '父角色不能是自己'})
        
        # 验证不能设置子角色为父角色（防止循环引用）
        if self.parent and self.pk:
            descendants = self.get_descendants()
            if self.parent in descendants:
                raise ValidationError({'parent': '不能选择子角色作为父角色'})
        
        # 验证角色级别
        if self.parent and self.level >= self.parent.level:
            raise ValidationError({'level': '子角色的级别必须低于父角色'})
    
    def save(self, *args, **kwargs):
        """保存时自动处理权限继承"""
        is_new = self.pk is None
        super().save(*args, **kwargs)
        
        # 如果是新角色或权限继承设置发生变化，更新权限
        if is_new or self.inherit_permissions:
            self.update_inherited_permissions()
    
    def get_ancestors(self):
        """获取所有祖先角色"""
        ancestors = []
        current = self.parent
        while current:
            if current in ancestors:  # 防止循环引用
                break
            ancestors.append(current)
            current = current.parent
        return ancestors
    
    def get_descendants(self):
        """获取所有后代角色"""
        descendants = []
        
        def collect_descendants(role):
            for child in role.children.filter(is_active=True):
                if child not in descendants:  # 防止循环引用
                    descendants.append(child)
                    collect_descendants(child)
        
        collect_descendants(self)
        return descendants
    
    def get_all_permissions(self):
        """获取角色的所有权限（包括继承的权限）"""
        permissions = set(self.group.permissions.all())
        
        # 如果启用权限继承，添加祖先角色的权限
        if self.inherit_permissions:
            for ancestor in self.get_ancestors():
                permissions.update(ancestor.group.permissions.all())
        
        return list(permissions)
    
    def update_inherited_permissions(self):
        """更新继承的权限"""
        if not self.inherit_permissions or not self.parent:
            return
        
        # 获取父角色的所有权限
        parent_permissions = self.parent.get_all_permissions()
        
        # 添加父角色的权限到当前角色
        for permission in parent_permissions:
            self.group.permissions.add(permission)
        
        # 递归更新子角色的权限
        for child in self.children.filter(is_active=True, inherit_permissions=True):
            child.update_inherited_permissions()
    
    def add_permission(self, permission):
        """添加权限"""
        self.group.permissions.add(permission)
        
        # 如果有子角色继承权限，也为子角色添加
        for child in self.children.filter(is_active=True, inherit_permissions=True):
            child.add_permission(permission)
    
    def remove_permission(self, permission):
        """移除权限"""
        self.group.permissions.remove(permission)
        
        # 如果有子角色继承权限，也从子角色移除
        for child in self.children.filter(is_active=True, inherit_permissions=True):
            child.remove_permission(permission)
    
    def has_permission(self, permission_codename):
        """检查是否有指定权限"""
        all_permissions = self.get_all_permissions()
        return any(perm.codename == permission_codename for perm in all_permissions)
    
    def get_permission_tree(self):
        """获取权限继承树"""
        tree = {
            'role': self,
            'permissions': list(self.group.permissions.all()),
            'children': []
        }
        
        for child in self.children.filter(is_active=True):
            tree['children'].append(child.get_permission_tree())
        
        return tree
    
    def can_delete(self):
        """检查是否可以删除"""
        if self.is_system_role:
            return False, "系统角色不能删除"
        
        if self.children.filter(is_active=True).exists():
            return False, "该角色下还有子角色，无法删除"
        
        if self.group.user_set.exists():
            return False, "该角色下还有用户，无法删除"
        
        return True, "可以删除"


class UserProfile(TimestampedModel):
    """
    用户扩展信息模型
    扩展Django User模型，添加业务相关字段
    """
    
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        verbose_name="关联用户",
        db_comment="关联的Django用户"
    )
    
    # 基本信息
    employee_id = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        verbose_name="员工编号",
        db_comment="员工的唯一编号",
        help_text="公司内部员工编号"
    )
    
    department = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="部门",
        db_comment="用户所属部门",
        help_text="用户的工作部门"
    )
    
    position = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="职位",
        db_comment="用户的职位",
        help_text="用户在公司的职位"
    )
    
    # 联系信息
    phone = models.CharField(
        max_length=20,
        blank=True,
        verbose_name="电话",
        db_comment="用户的联系电话"
    )
    
    # 状态信息
    STATUS_CHOICES = [
        ('active', '正常'),
        ('inactive', '停用'),
        ('locked', '锁定'),
        ('pending', '待激活'),
    ]
    
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='active',
        verbose_name="用户状态",
        db_comment="用户的当前状态"
    )
    
    # 时间信息
    last_login_ip = models.GenericIPAddressField(
        null=True,
        blank=True,
        verbose_name="最后登录IP",
        db_comment="用户最后一次登录的IP地址"
    )
    
    password_changed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="密码修改时间",
        db_comment="用户最后一次修改密码的时间"
    )
    
    # 扩展信息
    preferences = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="用户偏好",
        db_comment="用户的个性化设置",
        help_text="存储用户的界面偏好、语言设置等"
    )
    
    class Meta:
        verbose_name = "用户扩展信息"
        verbose_name_plural = "用户扩展信息"
        db_table_comment = "用户扩展信息表 - 扩展Django User模型"
        indexes = [
            models.Index(fields=['employee_id'], name='idx_userprofile_empid'),
            models.Index(fields=['status'], name='idx_userprofile_status'),
            models.Index(fields=['department'], name='idx_userprofile_dept'),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.position}"
    
    def get_roles(self):
        """获取用户的所有角色"""
        return Role.objects.filter(group__user=self.user, is_active=True)
    
    def has_role(self, role_code):
        """检查用户是否有指定角色"""
        return self.get_roles().filter(code=role_code).exists()
    
    def get_all_permissions(self):
        """获取用户的所有权限（包括角色继承的权限）"""
        permissions = set()
        
        # 添加用户直接权限
        permissions.update(self.user.user_permissions.all())
        
        # 添加角色权限
        for role in self.get_roles():
            permissions.update(role.get_all_permissions())
        
        return list(permissions)


class RolePermissionTemplate(TimestampedModel):
    """
    角色权限模板
    预定义的权限组合，便于快速分配权限
    """
    
    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="模板名称",
        db_comment="权限模板的名称"
    )
    
    code = models.CharField(
        max_length=50,
        unique=True,
        verbose_name="模板编码",
        db_comment="权限模板的唯一标识码"
    )
    
    description = models.TextField(
        blank=True,
        verbose_name="模板描述",
        db_comment="权限模板的详细描述"
    )
    
    permissions = models.ManyToManyField(
        Permission,
        verbose_name="权限列表",
        db_comment="模板包含的权限列表"
    )
    
    # 模板类型
    TEMPLATE_TYPES = [
        ('basic', '基础模板'),
        ('business', '业务模板'),
        ('system', '系统模板'),
    ]
    
    template_type = models.CharField(
        max_length=20,
        choices=TEMPLATE_TYPES,
        default='business',
        verbose_name="模板类型",
        db_comment="权限模板的类型"
    )
    
    is_system_template = models.BooleanField(
        default=False,
        verbose_name="系统模板",
        db_comment="是否为系统内置模板"
    )
    
    class Meta:
        verbose_name = "权限模板"
        verbose_name_plural = "权限模板管理"
        db_table_comment = "权限模板表 - 预定义的权限组合"
        ordering = ['template_type', 'name']
    
    def __str__(self):
        return f"{self.name} ({self.code})"
    
    def apply_to_role(self, role):
        """将模板权限应用到角色"""
        for permission in self.permissions.all():
            role.add_permission(permission)
    
    def get_permission_count(self):
        """获取模板包含的权限数量"""
        return self.permissions.count()


class AuditLog(models.Model):
    """
    审计日志模型
    记录用户权限相关的操作日志
    """
    
    # 操作信息
    ACTION_TYPES = [
        ('create_user', '创建用户'),
        ('update_user', '更新用户'),
        ('delete_user', '删除用户'),
        ('create_role', '创建角色'),
        ('update_role', '更新角色'),
        ('delete_role', '删除角色'),
        ('assign_role', '分配角色'),
        ('remove_role', '移除角色'),
        ('grant_permission', '授予权限'),
        ('revoke_permission', '撤销权限'),
        ('login', '用户登录'),
        ('logout', '用户登出'),
        ('password_change', '修改密码'),
    ]
    
    action_type = models.CharField(
        max_length=20,
        choices=ACTION_TYPES,
        verbose_name="操作类型",
        db_comment="执行的操作类型"
    )
    
    # 操作者信息
    operator = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='audit_logs_as_operator',
        verbose_name="操作者",
        db_comment="执行操作的用户"
    )
    
    # 目标信息
    target_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs_as_target',
        verbose_name="目标用户",
        db_comment="操作的目标用户"
    )
    
    target_role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="目标角色",
        db_comment="操作的目标角色"
    )
    
    # 操作详情
    description = models.TextField(
        verbose_name="操作描述",
        db_comment="操作的详细描述"
    )
    
    details = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="操作详情",
        db_comment="操作的详细数据",
        help_text="存储操作前后的数据变化"
    )
    
    # 环境信息
    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        verbose_name="IP地址",
        db_comment="操作者的IP地址"
    )
    
    user_agent = models.TextField(
        blank=True,
        verbose_name="用户代理",
        db_comment="操作者的浏览器信息"
    )
    
    # 时间信息
    timestamp = models.DateTimeField(
        default=timezone.now,
        verbose_name="操作时间",
        db_comment="操作发生的时间"
    )
    
    class Meta:
        verbose_name = "审计日志"
        verbose_name_plural = "审计日志"
        db_table_comment = "审计日志表 - 记录用户权限相关操作"
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['action_type'], name='idx_audit_action'),
            models.Index(fields=['operator'], name='idx_audit_operator'),
            models.Index(fields=['timestamp'], name='idx_audit_time'),
            models.Index(fields=['target_user'], name='idx_audit_target'),
        ]
    
    def __str__(self):
        return f"{self.operator} - {self.get_action_type_display()} - {self.timestamp}"
    
    @classmethod
    def log_action(cls, action_type, operator, description, **kwargs):
        """记录操作日志"""
        return cls.objects.create(
            action_type=action_type,
            operator=operator,
            description=description,
            target_user=kwargs.get('target_user'),
            target_role=kwargs.get('target_role'),
            details=kwargs.get('details', {}),
            ip_address=kwargs.get('ip_address'),
            user_agent=kwargs.get('user_agent'),
        )
