"""
菜单管理模型
基于django-mptt实现树形菜单结构，支持权限控制和动态渲染
"""

from django.db import models
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User, Group, Permission
from django.utils import timezone
from mptt.models import MPTTModel, TreeForeignKey

# 导入产品模块的基础模型
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from products.models.base import BaseModel, TimestampedModel, ActiveModel, OrderedModel


class Menu(MPTTModel, BaseModel, OrderedModel):
    """
    菜单模型 - 支持无限级菜单结构
    
    使用MPTT(Modified Preorder Tree Traversal)实现高效的树形结构查询
    支持动态菜单管理，与用户权限系统集成
    """
    
    name = models.CharField(
        max_length=100,
        verbose_name="菜单名称",
        db_comment="菜单的显示名称，如：产品管理、用户管理等",
        help_text="菜单的显示名称，建议简洁明确"
    )
    
    code = models.CharField(
        max_length=50,
        unique=True,
        verbose_name="菜单编码",
        db_comment="菜单的唯一标识码，用于系统内部识别",
        help_text="英文编码，必须唯一，如：product_management"
    )
    
    url = models.CharField(
        max_length=200,
        blank=True,
        default='',
        verbose_name="菜单链接",
        db_comment="菜单对应的URL地址",
        help_text="菜单链接地址，可以是相对路径或绝对路径"
    )
    
    icon = models.CharField(
        max_length=50,
        blank=True,
        default='fas fa-circle',
        verbose_name="菜单图标",
        db_comment="菜单显示的图标，使用FontAwesome图标类名",
        help_text="FontAwesome图标类名，如：fas fa-home"
    )
    
    parent = TreeForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children',
        db_index=True,
        verbose_name="父菜单",
        db_comment="上级菜单，为空表示顶级菜单",
        help_text="选择上级菜单，留空表示顶级菜单"
    )
    
    is_external = models.BooleanField(
        default=False,
        verbose_name="是否外部链接",
        db_comment="标识是否为外部链接",
        help_text="勾选表示该菜单链接到外部网站"
    )
    
    target = models.CharField(
        max_length=20,
        choices=[
            ('_self', '当前窗口'),
            ('_blank', '新窗口'),
        ],
        default='_self',
        verbose_name="打开方式",
        db_comment="链接的打开方式",
        help_text="选择链接的打开方式"
    )
    
    permissions = models.ManyToManyField(
        Permission,
        blank=True,
        verbose_name="所需权限",
        db_comment="访问该菜单所需的权限",
        help_text="选择访问该菜单所需的权限，留空表示无需权限"
    )
    
    groups = models.ManyToManyField(
        Group,
        blank=True,
        verbose_name="允许访问的用户组",
        db_comment="允许访问该菜单的用户组",
        help_text="选择允许访问该菜单的用户组，留空表示所有用户组都可访问"
    )
    
    class MPTTMeta:
        order_insertion_by = ['order', 'name']
    
    class Meta:
        verbose_name = "菜单"
        verbose_name_plural = "菜单管理"
        db_table_comment = "菜单管理表 - 管理系统的多级菜单结构，支持权限控制"
        ordering = ['tree_id', 'lft']
        indexes = [
            models.Index(fields=['code'], name='idx_menu_code'),
            models.Index(fields=['is_active'], name='idx_menu_active'),
            models.Index(fields=['parent'], name='idx_menu_parent'),
            models.Index(fields=['order'], name='idx_menu_order'),
        ]
    
    def __str__(self):
        return self.name
    
    def clean(self):
        """数据验证"""
        super().clean()
        
        # 验证父菜单不能是自己
        if self.parent and self.parent == self:
            raise ValidationError({'parent': '父菜单不能是自己'})
        
        # 验证不能设置子级菜单为父菜单（防止循环引用）
        if self.parent and self.pk:
            descendants = self.get_descendants(include_self=True)
            if self.parent in descendants:
                raise ValidationError({'parent': '不能选择子级菜单作为父菜单'})
        
        # 验证URL格式（如果是外部链接）
        if self.is_external and self.url:
            try:
                URLValidator()(self.url)
            except ValidationError:
                raise ValidationError({'url': '外部链接URL格式不正确'})
    
    def get_breadcrumb(self):
        """获取面包屑导航"""
        ancestors = self.get_ancestors(include_self=True)
        return [{'name': menu.name, 'code': menu.code, 'url': menu.url} for menu in ancestors]
    
    def has_permission(self, user, permission_type='view', request=None):
        """检查用户是否有权限访问该菜单"""
        if not self.is_active:
            return False

        # 超级用户拥有所有权限
        if user.is_superuser:
            return True

        # 检查MenuPermission权限（优先级最高）
        menu_permissions = MenuPermission.get_user_menu_permissions(user, self)

        # 检查是否有明确的拒绝权限
        for perm in menu_permissions:
            if perm.is_denied and perm.permission_type == permission_type:
                if perm.is_valid() and perm.check_conditions(request):
                    return False

        # 检查是否有允许权限
        has_allow_permission = False
        has_matching_permission_type = False

        for perm in menu_permissions:
            if perm.permission_type == permission_type:
                has_matching_permission_type = True
                if not perm.is_denied and perm.is_valid() and perm.check_conditions(request):
                    has_allow_permission = True
                    break

        # 如果有MenuPermission配置且有匹配的权限类型，以其为准
        if menu_permissions and has_matching_permission_type:
            return has_allow_permission

        # 如果没有MenuPermission配置或没有匹配的权限类型，回退到传统权限检查
        return self._check_legacy_permissions(user)

    def _check_legacy_permissions(self, user):
        """检查传统的权限配置"""
        # 检查用户组权限
        if self.groups.exists():
            user_groups = user.groups.all()
            if not self.groups.filter(id__in=user_groups).exists():
                return False

        # 检查具体权限
        if self.permissions.exists():
            user_permissions = user.get_all_permissions()
            required_permissions = set(
                f"{perm.content_type.app_label}.{perm.codename}"
                for perm in self.permissions.all()
            )
            if not required_permissions.issubset(user_permissions):
                return False

        return True
    
    def get_children_for_user(self, user, permission_type='view', request=None):
        """获取用户有权限访问的子菜单"""
        children = self.get_children().filter(is_active=True)
        return [child for child in children if child.has_permission(user, permission_type, request)]

    def get_permission_summary(self, user):
        """获取用户对此菜单的权限摘要"""
        permissions = {
            'view': self.has_permission(user, 'view'),
            'access': self.has_permission(user, 'access'),
            'manage': self.has_permission(user, 'manage'),
            'admin': self.has_permission(user, 'admin'),
        }

        # 获取权限来源
        menu_permissions = MenuPermission.get_user_menu_permissions(user, self)
        sources = []
        for perm in menu_permissions:
            if not perm.is_denied and perm.is_valid():
                if perm.user:
                    sources.append(f"用户:{perm.user.username}")
                elif perm.role:
                    sources.append(f"角色:{perm.role.group.name}")
                elif perm.group:
                    sources.append(f"组:{perm.group.name}")

        return {
            'permissions': permissions,
            'sources': sources,
            'has_any_permission': any(permissions.values())
        }
    
    def can_delete(self):
        """检查是否可以删除"""
        # 检查是否有子菜单
        if self.get_children().exists():
            return False, "该菜单下还有子菜单，无法删除"
        
        return True, "可以删除"


class MenuPermission(TimestampedModel):
    """
    菜单权限关联模型
    用于更细粒度的菜单权限控制，与用户权限系统深度集成
    """

    menu = models.ForeignKey(
        Menu,
        on_delete=models.CASCADE,
        verbose_name="菜单",
        db_comment="关联的菜单"
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name="用户",
        db_comment="具有权限的用户"
    )

    group = models.ForeignKey(
        Group,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name="用户组",
        db_comment="具有权限的用户组"
    )

    # 集成用户权限系统的角色
    role = models.ForeignKey(
        'user_management.Role',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name="角色",
        db_comment="具有权限的角色",
        help_text="选择具有此菜单权限的角色"
    )

    permission_type = models.CharField(
        max_length=20,
        choices=[
            ('view', '查看'),
            ('access', '访问'),
            ('manage', '管理'),
            ('admin', '管理员'),
        ],
        default='view',
        verbose_name="权限类型",
        db_comment="权限的类型"
    )

    is_denied = models.BooleanField(
        default=False,
        verbose_name="是否拒绝",
        db_comment="是否拒绝访问，用于权限覆盖",
        help_text="勾选表示拒绝访问，优先级高于允许权限"
    )

    # 权限条件
    conditions = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="权限条件",
        db_comment="权限生效的条件配置",
        help_text="JSON格式的权限条件，如时间限制、IP限制等"
    )

    # 权限优先级
    priority = models.IntegerField(
        default=0,
        verbose_name="优先级",
        db_comment="权限的优先级，数字越大优先级越高",
        help_text="用于解决权限冲突，数字越大优先级越高"
    )

    # 有效期
    valid_from = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="生效时间",
        db_comment="权限的生效时间",
        help_text="留空表示立即生效"
    )

    valid_until = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="失效时间",
        db_comment="权限的失效时间",
        help_text="留空表示永不失效"
    )

    # 权限来源
    SOURCE_CHOICES = [
        ('manual', '手动分配'),
        ('role', '角色继承'),
        ('group', '用户组'),
        ('system', '系统分配'),
    ]

    source = models.CharField(
        max_length=20,
        choices=SOURCE_CHOICES,
        default='manual',
        verbose_name="权限来源",
        db_comment="权限的分配来源"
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
        verbose_name = "菜单权限"
        verbose_name_plural = "菜单权限管理"
        db_table_comment = "菜单权限关联表 - 管理用户、用户组、角色对菜单的访问权限"
        unique_together = [
            ['menu', 'user', 'permission_type'],
            ['menu', 'group', 'permission_type'],
            ['menu', 'role', 'permission_type'],
        ]
        indexes = [
            models.Index(fields=['menu', 'user'], name='idx_menu_perm_user'),
            models.Index(fields=['menu', 'group'], name='idx_menu_perm_group'),
            models.Index(fields=['menu', 'role'], name='idx_menu_perm_role'),
            models.Index(fields=['priority'], name='idx_menu_perm_priority'),
            models.Index(fields=['valid_from', 'valid_until'], name='idx_menu_perm_validity'),
        ]
        ordering = ['-priority', 'menu__order', 'permission_type']

    def __str__(self):
        if self.user:
            target = self.user.username
        elif self.role:
            target = f"角色:{self.role.group.name}"
        elif self.group:
            target = f"组:{self.group.name}"
        else:
            target = "未知"

        action = "拒绝" if self.is_denied else "允许"
        return f"{target} - {action}{self.get_permission_type_display()} - {self.menu.name}"

    def clean(self):
        """数据验证"""
        super().clean()

        # 确保用户、用户组、角色至少选择一个
        if not self.user and not self.group and not self.role:
            raise ValidationError('必须选择用户、用户组或角色中的一个')

        # 确保只能选择一个目标
        selected_count = sum([bool(self.user), bool(self.group), bool(self.role)])
        if selected_count > 1:
            raise ValidationError('用户、用户组、角色只能选择其中一个')

        # 验证有效期
        if self.valid_from and self.valid_until and self.valid_from >= self.valid_until:
            raise ValidationError({'valid_until': '失效时间必须晚于生效时间'})

    def is_valid(self):
        """检查权限是否在有效期内"""
        from django.utils import timezone
        now = timezone.now()

        if self.valid_from and now < self.valid_from:
            return False

        if self.valid_until and now > self.valid_until:
            return False

        return True

    def check_conditions(self, request=None):
        """检查权限条件是否满足"""
        if not self.conditions:
            return True

        # IP限制检查
        if 'allowed_ips' in self.conditions and request:
            client_ip = self.get_client_ip(request)
            allowed_ips = self.conditions['allowed_ips']
            if client_ip not in allowed_ips:
                return False

        # 时间限制检查
        if 'time_restrictions' in self.conditions:
            from django.utils import timezone
            now = timezone.now()
            time_restrictions = self.conditions['time_restrictions']

            # 检查星期限制
            if 'weekdays' in time_restrictions:
                allowed_weekdays = time_restrictions['weekdays']
                current_weekday = now.weekday()  # 0=Monday, 6=Sunday
                if current_weekday not in allowed_weekdays:
                    return False

            # 检查时间段限制
            if 'hours' in time_restrictions:
                allowed_hours = time_restrictions['hours']
                current_hour = now.hour
                if current_hour not in allowed_hours:
                    return False

        return True

    def get_client_ip(self, request):
        """获取客户端IP地址"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip

    @classmethod
    def get_user_menu_permissions(cls, user, menu):
        """获取用户对特定菜单的权限"""
        permissions = []

        # 直接用户权限
        user_perms = cls.objects.filter(
            menu=menu,
            user=user,
            is_denied=False
        ).filter(
            models.Q(valid_from__isnull=True) | models.Q(valid_from__lte=timezone.now())
        ).filter(
            models.Q(valid_until__isnull=True) | models.Q(valid_until__gte=timezone.now())
        )
        permissions.extend(user_perms)

        # 用户组权限
        user_groups = user.groups.all()
        group_perms = cls.objects.filter(
            menu=menu,
            group__in=user_groups,
            is_denied=False
        ).filter(
            models.Q(valid_from__isnull=True) | models.Q(valid_from__lte=timezone.now())
        ).filter(
            models.Q(valid_until__isnull=True) | models.Q(valid_until__gte=timezone.now())
        )
        permissions.extend(group_perms)

        # 角色权限
        try:
            from user_management.models import UserProfile
            user_profile = UserProfile.objects.get(user=user)
            user_roles = user_profile.get_roles()
            role_perms = cls.objects.filter(
                menu=menu,
                role__in=user_roles,
                is_denied=False
            ).filter(
                models.Q(valid_from__isnull=True) | models.Q(valid_from__lte=timezone.now())
            ).filter(
                models.Q(valid_until__isnull=True) | models.Q(valid_until__gte=timezone.now())
            )
            permissions.extend(role_perms)
        except:
            pass

        # 检查拒绝权限
        denied_perms = cls.objects.filter(
            menu=menu,
            is_denied=True
        ).filter(
            models.Q(user=user) |
            models.Q(group__in=user_groups) |
            models.Q(role__in=user_roles if 'user_roles' in locals() else [])
        ).filter(
            models.Q(valid_from__isnull=True) | models.Q(valid_from__lte=timezone.now())
        ).filter(
            models.Q(valid_until__isnull=True) | models.Q(valid_until__gte=timezone.now())
        )

        # 按优先级排序，拒绝权限优先级最高
        all_perms = list(permissions) + list(denied_perms)
        all_perms.sort(key=lambda x: (-x.priority, x.is_denied), reverse=True)

        return all_perms


class MenuPermissionManager:
    """
    菜单权限管理器
    提供菜单权限的高级管理功能
    """

    @staticmethod
    def assign_menu_permission(target, menu, permission_type='view', is_denied=False, **kwargs):
        """
        分配菜单权限

        Args:
            target: 用户、角色或用户组对象
            menu: 菜单对象
            permission_type: 权限类型
            is_denied: 是否为拒绝权限
            **kwargs: 其他权限配置
        """
        from django.contrib.auth.models import User, Group

        # 确定目标类型
        if isinstance(target, User):
            perm_data = {'user': target}
        elif hasattr(target, 'group'):  # Role对象
            perm_data = {'role': target}
        elif isinstance(target, Group):
            perm_data = {'group': target}
        else:
            raise ValueError("目标必须是用户、角色或用户组")

        # 创建或更新权限
        perm_data.update({
            'menu': menu,
            'permission_type': permission_type,
            'is_denied': is_denied,
            **kwargs
        })

        permission, created = MenuPermission.objects.get_or_create(
            menu=menu,
            permission_type=permission_type,
            **{k: v for k, v in perm_data.items() if k in ['user', 'role', 'group']},
            defaults=perm_data
        )

        if not created:
            # 更新现有权限
            for key, value in perm_data.items():
                setattr(permission, key, value)
            permission.save()

        return permission

    @staticmethod
    def remove_menu_permission(target, menu, permission_type='view'):
        """移除菜单权限"""
        from django.contrib.auth.models import User, Group

        filter_kwargs = {'menu': menu, 'permission_type': permission_type}

        if isinstance(target, User):
            filter_kwargs['user'] = target
        elif hasattr(target, 'group'):  # Role对象
            filter_kwargs['role'] = target
        elif isinstance(target, Group):
            filter_kwargs['group'] = target
        else:
            raise ValueError("目标必须是用户、角色或用户组")

        return MenuPermission.objects.filter(**filter_kwargs).delete()

    @staticmethod
    def get_user_accessible_menus(user, permission_type='view', request=None):
        """获取用户可访问的所有菜单"""
        # 超级用户拥有所有权限
        if user.is_superuser:
            return list(Menu.objects.filter(is_active=True))

        all_menus = Menu.objects.filter(is_active=True)
        accessible_menus = []

        for menu in all_menus:
            try:
                if menu.has_permission(user, permission_type, request):
                    accessible_menus.append(menu)
            except Exception as e:
                # 权限检查失败时跳过该菜单
                if getattr(settings, 'DEBUG', False):
                    print(f"Permission check failed for menu {menu.name}: {e}")
                continue

        return accessible_menus

    @staticmethod
    def build_user_menu_tree(user, permission_type='view', request=None):
        """构建用户的菜单树"""
        accessible_menus = MenuPermissionManager.get_user_accessible_menus(
            user, permission_type, request
        )

        # 构建树形结构
        menu_dict = {menu.id: menu for menu in accessible_menus}
        root_menus = []

        for menu in accessible_menus:
            if menu.parent_id is None:
                root_menus.append(menu)
            elif menu.parent_id in menu_dict:
                parent = menu_dict[menu.parent_id]
                if not hasattr(parent, '_children'):
                    parent._children = []
                parent._children.append(menu)

        return root_menus

    @staticmethod
    def sync_role_menu_permissions(role):
        """同步角色的菜单权限"""
        # 获取角色的所有权限
        role_permissions = role.get_all_permissions()

        # 查找与菜单相关的权限
        menu_related_permissions = []
        for perm in role_permissions:
            if 'menu' in perm.lower() or 'view' in perm.lower():
                menu_related_permissions.append(perm)

        # 根据权限自动分配菜单访问权限
        # 这里可以根据具体业务逻辑实现
        pass

    @staticmethod
    def bulk_assign_permissions(targets, menus, permission_type='view', **kwargs):
        """批量分配权限"""
        permissions = []

        for target in targets:
            for menu in menus:
                try:
                    perm = MenuPermissionManager.assign_menu_permission(
                        target, menu, permission_type, **kwargs
                    )
                    permissions.append(perm)
                except Exception as e:
                    # 记录错误但继续处理
                    print(f"分配权限失败: {target} -> {menu}: {e}")

        return permissions

    @staticmethod
    def get_permission_conflicts(user):
        """检查用户的权限冲突"""
        conflicts = []

        # 获取用户的所有菜单权限
        user_permissions = MenuPermission.objects.filter(
            models.Q(user=user) |
            models.Q(group__in=user.groups.all())
        )

        # 检查同一菜单的冲突权限
        menu_perms = {}
        for perm in user_permissions:
            key = (perm.menu_id, perm.permission_type)
            if key not in menu_perms:
                menu_perms[key] = []
            menu_perms[key].append(perm)

        for (menu_id, perm_type), perms in menu_perms.items():
            if len(perms) > 1:
                # 检查是否有冲突（允许和拒绝同时存在）
                has_allow = any(not p.is_denied for p in perms)
                has_deny = any(p.is_denied for p in perms)

                if has_allow and has_deny:
                    conflicts.append({
                        'menu_id': menu_id,
                        'permission_type': perm_type,
                        'permissions': perms,
                        'type': 'allow_deny_conflict'
                    })

        return conflicts
