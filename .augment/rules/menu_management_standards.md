---
type: "always_apply"
---

# Flow 菜单管理规范

## **核心理念**
- **动态菜单系统**：基于数据库的动态菜单管理，支持实时更新
- **权限集成**：菜单与Django权限系统深度集成
- **SimpleUI兼容**：完全兼容SimpleUI的菜单配置规范
- **MPTT树结构**：使用Modified Preorder Tree Traversal实现高效的树形菜单

## **菜单架构设计**

### **数据模型结构**
```python
# menus/models/menu_models.py
class Menu(MPTTModel, BaseModel, OrderedModel):
    """
    菜单模型 - 支持无限级菜单结构
    """
    name = models.CharField(max_length=100, verbose_name="菜单名称")
    code = models.CharField(max_length=50, unique=True, verbose_name="菜单编码")
    url = models.CharField(max_length=200, blank=True, verbose_name="菜单链接")
    icon = models.CharField(max_length=50, default='fas fa-circle', verbose_name="菜单图标")
    parent = TreeForeignKey('self', on_delete=models.CASCADE, null=True, blank=True)
    is_external = models.BooleanField(default=False, verbose_name="是否外部链接")
    target = models.CharField(max_length=20, choices=[('_self', '当前窗口'), ('_blank', '新窗口')], default='_self')
    permissions = models.ManyToManyField(Permission, blank=True, verbose_name="所需权限")
    groups = models.ManyToManyField(Group, blank=True, verbose_name="允许访问的用户组")
```

### **菜单分类标准**
```python
# 标准菜单分类配置
MENU_CATEGORIES = {
    'product_management': {
        'name': '产品管理',
        'icon': 'fas fa-box',
        'order': 10,
        'description': '产品相关的所有管理功能'
    },
    'review_management': {
        'name': '审核管理', 
        'icon': 'fas fa-check-circle',
        'order': 20,
        'description': '产品审核和AI分析相关功能'
    },
    'import_management': {
        'name': '导入管理',
        'icon': 'fas fa-upload', 
        'order': 30,
        'description': '数据导入和批量处理功能'
    },
    'system_tools': {
        'name': '系统工具',
        'icon': 'fas fa-tools',
        'order': 70,
        'description': '系统维护和管理工具'
    },
    'user_management': {
        'name': '用户管理',
        'icon': 'fas fa-users',
        'order': 80,
        'description': '用户和权限管理'
    },
    'system_management': {
        'name': '系统管理',
        'icon': 'fas fa-cogs',
        'order': 90,
        'description': '系统配置和设置'
    }
}
```

## **菜单创建规范**

### **自动菜单创建**
```python
# menus/create_all_model_menus.py
def create_all_model_menus():
    """为所有Django模型创建动态菜单"""
    
    # 1. 创建应用分组菜单
    for app_label, app_config in APP_GROUPS.items():
        menu, created = Menu.objects.get_or_create(
            name=app_config['name'],
            defaults={
                'url': app_config['url'],
                'icon': app_config['icon'],
                'order': app_config['order'],
                'is_active': True,
                'parent': None,
                'code': f"{app_label}_app"
            }
        )
    
    # 2. 创建模型菜单
    for model, admin_class in admin.site._registry.items():
        app_label = model._meta.app_label
        model_name = model._meta.model_name
        verbose_name = model._meta.verbose_name_plural
        
        # 构建URL和图标
        url = f"/admin/{app_label}/{model_name}/"
        icon = MODEL_ICONS.get(model_name, 'fas fa-circle')
        
        # 创建菜单项
        menu, created = Menu.objects.get_or_create(
            name=verbose_name,
            parent=parent_menu,
            defaults={
                'url': url,
                'icon': icon,
                'order': i * 10,
                'is_active': True,
                'code': f"{app_label}_{model_name}"
            }
        )
```

### **手动菜单创建**
```python
# 创建自定义菜单项的标准方法
def create_custom_menu(name, code, url, icon, parent_code=None, order=None):
    """
    创建自定义菜单项
    
    Args:
        name: 菜单显示名称
        code: 菜单唯一编码
        url: 菜单链接地址
        icon: FontAwesome图标类名
        parent_code: 父菜单编码
        order: 排序顺序
    """
    parent = None
    if parent_code:
        parent = Menu.objects.filter(code=parent_code).first()
    
    menu, created = Menu.objects.get_or_create(
        code=code,
        defaults={
            'name': name,
            'url': url,
            'icon': icon,
            'parent': parent,
            'order': order or 999,
            'is_active': True
        }
    )
    
    if created:
        print(f"✅ 创建菜单: {name}")
    else:
        # 更新现有菜单
        menu.name = name
        menu.url = url
        menu.icon = icon
        menu.parent = parent
        if order:
            menu.order = order
        menu.save()
        print(f"📝 更新菜单: {name}")
    
    return menu
```

## **菜单更新规范**

### **批量更新菜单**
```python
def update_menu_batch(updates):
    """
    批量更新菜单
    
    Args:
        updates: 更新配置列表
        [
            {
                'code': 'menu_code',
                'name': '新名称',
                'url': '新URL',
                'icon': '新图标',
                'order': 新顺序
            }
        ]
    """
    for update in updates:
        try:
            menu = Menu.objects.get(code=update['code'])
            
            # 更新字段
            if 'name' in update:
                menu.name = update['name']
            if 'url' in update:
                menu.url = update['url']
            if 'icon' in update:
                menu.icon = update['icon']
            if 'order' in update:
                menu.order = update['order']
            if 'is_active' in update:
                menu.is_active = update['is_active']
            
            menu.save()
            print(f"✅ 更新菜单: {menu.name}")
            
        except Menu.DoesNotExist:
            print(f"❌ 菜单不存在: {update['code']}")
```

### **菜单顺序调整**
```python
def reorder_menus(parent_code=None, menu_orders=None):
    """
    重新排序菜单
    
    Args:
        parent_code: 父菜单编码，None表示顶级菜单
        menu_orders: 菜单顺序配置 {'menu_code': order}
    """
    if parent_code:
        parent = Menu.objects.get(code=parent_code)
        menus = parent.get_children()
    else:
        menus = Menu.objects.filter(parent=None)
    
    if menu_orders:
        # 按指定顺序更新
        for menu in menus:
            if menu.code in menu_orders:
                menu.order = menu_orders[menu.code]
                menu.save()
    else:
        # 自动重新排序
        for i, menu in enumerate(menus.order_by('order'), 1):
            menu.order = i * 10
            menu.save()
    
    print(f"✅ 菜单顺序调整完成")
```

## **权限管理规范**

### **菜单权限配置**
```python
def set_menu_permissions(menu_code, permission_codes=None, group_names=None):
    """
    设置菜单权限
    
    Args:
        menu_code: 菜单编码
        permission_codes: 权限编码列表
        group_names: 用户组名称列表
    """
    try:
        menu = Menu.objects.get(code=menu_code)
        
        # 设置权限
        if permission_codes:
            permissions = Permission.objects.filter(codename__in=permission_codes)
            menu.permissions.set(permissions)
        
        # 设置用户组
        if group_names:
            groups = Group.objects.filter(name__in=group_names)
            menu.groups.set(groups)
        
        menu.save()
        print(f"✅ 设置菜单权限: {menu.name}")
        
    except Menu.DoesNotExist:
        print(f"❌ 菜单不存在: {menu_code}")
```

### **权限检查方法**
```python
# 在Menu模型中添加权限检查方法
def has_permission(self, user):
    """检查用户是否有访问该菜单的权限"""
    if not user.is_authenticated:
        return False
    
    # 超级用户直接通过
    if user.is_superuser:
        return True
    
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
```

## **SimpleUI集成规范**

### **动态菜单生成**
```python
# menus/simpleui_integration.py
def get_dynamic_menu_config(user=None):
    """
    生成SimpleUI动态菜单配置
    
    Args:
        user: 当前用户，用于权限检查
    
    Returns:
        dict: SimpleUI菜单配置
    """
    dynamic_menus = []
    
    # 获取顶级菜单
    root_menus = Menu.objects.filter(
        parent=None, 
        is_active=True
    ).order_by('order')
    
    for menu in root_menus:
        # 权限检查
        if user and user.is_authenticated:
            if not menu.has_permission(user):
                continue
        
        menu_item = {
            'name': menu.name,
            'icon': menu.icon or 'fas fa-circle',
            'url': menu.url or '#',
        }
        
        # 获取子菜单
        children = menu.get_children().filter(is_active=True).order_by('order')
        if children.exists():
            models = []
            for child in children:
                # 权限检查
                if user and user.is_authenticated:
                    if not child.has_permission(user):
                        continue
                
                child_item = {
                    'name': child.name,
                    'icon': child.icon or 'fas fa-circle',
                    'url': child.url or '#',
                }
                models.append(child_item)
            
            if models:
                menu_item['models'] = models
        
        dynamic_menus.append(menu_item)
    
    return {
        'system_keep': False,
        'dynamic': True,
        'menus': dynamic_menus
    }
```

## **菜单维护规范**

### **MPTT树结构维护**
```python
def rebuild_menu_tree():
    """重建菜单树结构"""
    from menus.models import Menu
    
    print("开始重建菜单树结构...")
    Menu.objects.rebuild()
    print("菜单树结构重建完成!")
    
    # 验证树结构
    invalid_nodes = []
    for menu in Menu.objects.all():
        if not menu._mptt_is_tracking:
            invalid_nodes.append(menu)
    
    if invalid_nodes:
        print(f"发现 {len(invalid_nodes)} 个无效节点")
        for node in invalid_nodes:
            print(f"  - {node.name} (ID: {node.id})")
    else:
        print("树结构验证通过!")
```

### **菜单清理规范**
```python
def cleanup_invalid_menus():
    """清理无效菜单"""
    
    # 1. 清理无效URL的菜单
    invalid_url_menus = Menu.objects.filter(
        url__isnull=False
    ).exclude(url='')
    
    cleaned_count = 0
    for menu in invalid_url_menus:
        # 检查URL是否有效
        if not is_valid_url(menu.url):
            print(f"发现无效URL菜单: {menu.name} -> {menu.url}")
            # 可以选择删除或标记为无效
            # menu.is_active = False
            # menu.save()
            cleaned_count += 1
    
    # 2. 清理重复菜单
    duplicate_menus = Menu.objects.values('code').annotate(
        count=Count('id')
    ).filter(count__gt=1)
    
    for dup in duplicate_menus:
        menus = Menu.objects.filter(code=dup['code']).order_by('id')
        # 保留第一个，删除其他
        for menu in menus[1:]:
            print(f"删除重复菜单: {menu.name} (ID: {menu.id})")
            menu.delete()
            cleaned_count += 1
    
    print(f"清理完成，共处理 {cleaned_count} 个菜单项")

def is_valid_url(url):
    """检查URL是否有效"""
    try:
        from django.urls import resolve
        resolve(url)
        return True
    except:
        return False
```

## **菜单配置最佳实践**

### **命名规范**
- **菜单名称**：使用中文，简洁明确，如"产品管理"、"用户设置"
- **菜单编码**：使用英文下划线格式，如"product_management"、"user_settings"
- **图标选择**：使用FontAwesome图标，语义化命名

### **URL规范**
- **Admin页面**：`/admin/app_name/model_name/`
- **自定义页面**：`/admin/tools/tool_name/`
- **外部链接**：完整URL，设置`is_external=True`

### **权限配置**
- **公开菜单**：不设置权限和用户组限制
- **管理菜单**：设置相应的Django权限
- **敏感功能**：限制特定用户组访问

### **性能优化**
- 使用`select_related`和`prefetch_related`优化查询
- 合理使用菜单缓存
- 定期清理无效菜单项

## **常用菜单操作脚本**

### **快速创建系统工具菜单**
```python
# scripts/create_system_tools_menu.py
def create_system_tools_menu():
    """创建标准的系统工具菜单"""

    # 创建主菜单
    system_tools = create_custom_menu(
        name='系统工具',
        code='system_tools_app',
        url='',
        icon='fas fa-tools',
        order=70
    )

    # 创建子菜单
    tools = [
        {
            'name': '系统状态监控',
            'code': 'system_status_monitor',
            'url': '/admin/tools/system-status/',
            'icon': 'fas fa-heartbeat',
            'order': 10
        },
        {
            'name': '价格计算器',
            'code': 'pricing_calculator',
            'url': '/admin/tools/pricing-calculator/',
            'icon': 'fas fa-calculator',
            'order': 20
        },
        {
            'name': '数据清理工具',
            'code': 'data_cleaner',
            'url': '/admin/tools/data-cleaner/',
            'icon': 'fas fa-broom',
            'order': 30
        },
        {
            'name': '数据导入工具',
            'code': 'data_import',
            'url': '/admin/tools/data-import/',
            'icon': 'fas fa-upload',
            'order': 40
        }
    ]

    for tool in tools:
        create_custom_menu(
            name=tool['name'],
            code=tool['code'],
            url=tool['url'],
            icon=tool['icon'],
            parent_code='system_tools_app',
            order=tool['order']
        )

    # 重建树结构
    rebuild_menu_tree()
    print("✅ 系统工具菜单创建完成!")
```

### **菜单导入导出工具**
```python
# scripts/menu_import_export.py
import json
from django.core.serializers import serialize
from django.core.management.base import BaseCommand

def export_menus_to_json(filename='menus_export.json'):
    """导出菜单配置到JSON文件"""
    menus = Menu.objects.all().order_by('tree_id', 'lft')

    menu_data = []
    for menu in menus:
        menu_dict = {
            'name': menu.name,
            'code': menu.code,
            'url': menu.url,
            'icon': menu.icon,
            'parent_code': menu.parent.code if menu.parent else None,
            'order': menu.order,
            'is_active': menu.is_active,
            'is_external': menu.is_external,
            'target': menu.target,
            'permissions': [p.codename for p in menu.permissions.all()],
            'groups': [g.name for g in menu.groups.all()]
        }
        menu_data.append(menu_dict)

    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(menu_data, f, ensure_ascii=False, indent=2)

    print(f"✅ 菜单配置已导出到: {filename}")

def import_menus_from_json(filename='menus_export.json'):
    """从JSON文件导入菜单配置"""
    with open(filename, 'r', encoding='utf-8') as f:
        menu_data = json.load(f)

    # 先创建所有父菜单
    for menu_dict in menu_data:
        if not menu_dict['parent_code']:
            create_menu_from_dict(menu_dict)

    # 再创建子菜单
    for menu_dict in menu_data:
        if menu_dict['parent_code']:
            create_menu_from_dict(menu_dict)

    rebuild_menu_tree()
    print(f"✅ 菜单配置已从 {filename} 导入完成!")

def create_menu_from_dict(menu_dict):
    """从字典创建菜单"""
    parent = None
    if menu_dict['parent_code']:
        parent = Menu.objects.filter(code=menu_dict['parent_code']).first()

    menu, created = Menu.objects.get_or_create(
        code=menu_dict['code'],
        defaults={
            'name': menu_dict['name'],
            'url': menu_dict['url'],
            'icon': menu_dict['icon'],
            'parent': parent,
            'order': menu_dict['order'],
            'is_active': menu_dict['is_active'],
            'is_external': menu_dict['is_external'],
            'target': menu_dict['target']
        }
    )

    # 设置权限和用户组
    if menu_dict['permissions']:
        permissions = Permission.objects.filter(codename__in=menu_dict['permissions'])
        menu.permissions.set(permissions)

    if menu_dict['groups']:
        groups = Group.objects.filter(name__in=menu_dict['groups'])
        menu.groups.set(groups)

    return menu
```

## **菜单调试和监控**

### **菜单状态检查**
```python
def check_menu_health():
    """检查菜单系统健康状态"""
    issues = []

    # 1. 检查重复编码
    duplicate_codes = Menu.objects.values('code').annotate(
        count=Count('id')
    ).filter(count__gt=1)

    if duplicate_codes:
        issues.append(f"发现 {len(duplicate_codes)} 个重复编码")

    # 2. 检查无效URL
    invalid_urls = []
    for menu in Menu.objects.exclude(url=''):
        if not is_valid_url(menu.url):
            invalid_urls.append(menu)

    if invalid_urls:
        issues.append(f"发现 {len(invalid_urls)} 个无效URL")

    # 3. 检查孤儿菜单
    orphan_menus = []
    for menu in Menu.objects.exclude(parent=None):
        if not menu.parent:
            orphan_menus.append(menu)

    if orphan_menus:
        issues.append(f"发现 {len(orphan_menus)} 个孤儿菜单")

    # 4. 检查MPTT树完整性
    try:
        Menu.objects.rebuild()
    except Exception as e:
        issues.append(f"MPTT树结构异常: {str(e)}")

    if issues:
        print("❌ 菜单系统存在问题:")
        for issue in issues:
            print(f"  - {issue}")
    else:
        print("✅ 菜单系统健康状态良好!")

    return len(issues) == 0
```

### **菜单使用统计**
```python
def get_menu_usage_stats():
    """获取菜单使用统计"""
    stats = {
        'total_menus': Menu.objects.count(),
        'active_menus': Menu.objects.filter(is_active=True).count(),
        'top_level_menus': Menu.objects.filter(parent=None).count(),
        'external_menus': Menu.objects.filter(is_external=True).count(),
        'menus_with_permissions': Menu.objects.filter(permissions__isnull=False).distinct().count(),
        'menus_with_groups': Menu.objects.filter(groups__isnull=False).distinct().count(),
    }

    # 按应用分组统计
    app_stats = {}
    for menu in Menu.objects.all():
        if '_' in menu.code:
            app = menu.code.split('_')[0]
            app_stats[app] = app_stats.get(app, 0) + 1

    stats['by_app'] = app_stats

    print("📊 菜单使用统计:")
    for key, value in stats.items():
        if key != 'by_app':
            print(f"  {key}: {value}")

    print("  按应用分组:")
    for app, count in app_stats.items():
        print(f"    {app}: {count}")

    return stats
```

## **菜单测试规范**

### **单元测试示例**
```python
# tests/test_menu_models.py
from django.test import TestCase
from django.contrib.auth.models import User, Group, Permission
from menus.models import Menu

class MenuModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('testuser', 'test@example.com', 'password')
        self.group = Group.objects.create(name='test_group')
        self.permission = Permission.objects.create(
            codename='test_permission',
            name='Test Permission'
        )

    def test_menu_creation(self):
        """测试菜单创建"""
        menu = Menu.objects.create(
            name='测试菜单',
            code='test_menu',
            url='/test/',
            icon='fas fa-test'
        )

        self.assertEqual(menu.name, '测试菜单')
        self.assertEqual(menu.code, 'test_menu')
        self.assertTrue(menu.is_active)

    def test_menu_hierarchy(self):
        """测试菜单层级关系"""
        parent = Menu.objects.create(
            name='父菜单',
            code='parent_menu'
        )

        child = Menu.objects.create(
            name='子菜单',
            code='child_menu',
            parent=parent
        )

        self.assertEqual(child.parent, parent)
        self.assertIn(child, parent.get_children())

    def test_menu_permissions(self):
        """测试菜单权限"""
        menu = Menu.objects.create(
            name='权限菜单',
            code='permission_menu'
        )

        menu.permissions.add(self.permission)
        menu.groups.add(self.group)

        # 测试无权限用户
        self.assertFalse(menu.has_permission(self.user))

        # 添加用户到组
        self.user.groups.add(self.group)
        self.user.user_permissions.add(self.permission)

        # 测试有权限用户
        self.assertTrue(menu.has_permission(self.user))
```

## **故障排除指南**

### **常见问题解决**

1. **菜单不显示**
   - 检查`is_active`状态
   - 验证用户权限
   - 确认MPTT树结构完整性

2. **菜单顺序错乱**
   - 运行`Menu.objects.rebuild()`
   - 检查`order`字段值
   - 重新设置菜单顺序

3. **权限问题**
   - 验证用户组配置
   - 检查权限分配
   - 确认权限继承关系

4. **URL无效**
   - 检查URL配置
   - 验证视图函数存在
   - 确认路由映射正确

### **紧急修复脚本**
```python
def emergency_menu_fix():
    """紧急菜单修复脚本"""
    print("🚨 开始紧急菜单修复...")

    # 1. 重建MPTT树
    Menu.objects.rebuild()
    print("✅ MPTT树结构已重建")

    # 2. 修复无效父菜单引用
    invalid_parents = Menu.objects.filter(
        parent__isnull=False,
        parent__is_active=False
    )
    for menu in invalid_parents:
        menu.parent = None
        menu.save()
    print(f"✅ 修复了 {invalid_parents.count()} 个无效父菜单引用")

    # 3. 激活所有主要菜单
    main_menus = Menu.objects.filter(parent=None)
    main_menus.update(is_active=True)
    print(f"✅ 激活了 {main_menus.count()} 个主菜单")

    # 4. 清理重复菜单
    cleanup_invalid_menus()

    print("🎉 紧急修复完成!")
```

---

**遵循这些规范和工具，确保菜单系统的稳定性、可维护性和良好的用户体验。定期运行健康检查和维护脚本，保持菜单系统的最佳状态。**
