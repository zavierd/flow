"""
为产品模型设置细粒度权限的管理命令
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from user_management.models import FieldPermissionRule, CustomPermission
from products.models import SPU, SKU, Category, Brand
from django.db import transaction


class Command(BaseCommand):
    help = '为产品模型设置细粒度权限控制'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='重置所有权限配置'
        )
    
    def handle(self, *args, **options):
        if options['reset']:
            self.reset_permissions()
        
        self.setup_product_permissions()
        self.stdout.write(self.style.SUCCESS('产品权限设置完成！'))
    
    def reset_permissions(self):
        """重置权限配置"""
        self.stdout.write('重置权限配置...')
        
        # 删除自定义权限
        CustomPermission.objects.filter(
            permission__content_type__app_label='products'
        ).delete()
        
        # 删除字段权限规则
        FieldPermissionRule.objects.filter(
            content_type__app_label='products'
        ).delete()
        
        self.stdout.write('权限配置已重置')
    
    def setup_product_permissions(self):
        """设置产品权限"""
        self.stdout.write('设置产品模型权限...')
        
        with transaction.atomic():
            # 设置SPU权限
            self.setup_spu_permissions()
            
            # 设置SKU权限
            self.setup_sku_permissions()
            
            # 设置分类权限
            self.setup_category_permissions()
            
            # 设置品牌权限
            self.setup_brand_permissions()
    
    def setup_spu_permissions(self):
        """设置SPU权限"""
        self.stdout.write('设置SPU权限...')
        
        spu_ct = ContentType.objects.get_for_model(SPU)
        
        # 创建自定义权限
        custom_permissions = [
            {
                'codename': 'view_spu_pricing',
                'name': '查看SPU价格信息',
                'category': 'view',
                'level': 2,
                'business_description': '允许查看SPU的价格相关信息',
                'is_sensitive': True,
            },
            {
                'codename': 'manage_spu_pricing',
                'name': '管理SPU价格信息',
                'category': 'manage',
                'level': 3,
                'business_description': '允许修改SPU的价格信息',
                'requires_approval': True,
                'is_sensitive': True,
            },
            {
                'codename': 'view_spu_internal',
                'name': '查看SPU内部信息',
                'category': 'view',
                'level': 3,
                'business_description': '允许查看SPU的内部备注和敏感信息',
                'is_sensitive': True,
            }
        ]
        
        for perm_data in custom_permissions:
            custom_perm, created = CustomPermission.create_custom_permission(
                codename=perm_data['codename'],
                name=perm_data['name'],
                content_type=spu_ct,
                **{k: v for k, v in perm_data.items() if k not in ['codename', 'name']}
            )
            
            if created:
                self.stdout.write(f'✓ 创建SPU自定义权限: {perm_data["name"]}')
        
        # 创建字段权限规则
        field_rules = [
            {
                'field_name': 'price',
                'permission_type': 'view',
                'required_permissions': ['view_spu_pricing'],
                'priority': 10,
                'rule_config': {
                    'description': 'SPU价格查看权限',
                    'sensitive_level': 'high',
                    'mask_pattern': '***'
                }
            },
            {
                'field_name': 'price',
                'permission_type': 'edit',
                'required_permissions': ['manage_spu_pricing'],
                'priority': 10,
                'rule_config': {
                    'description': 'SPU价格编辑权限',
                    'sensitive_level': 'critical',
                    'requires_approval': True
                }
            },
            {
                'field_name': 'internal_notes',
                'permission_type': 'view',
                'required_permissions': ['view_spu_internal'],
                'priority': 5,
                'rule_config': {
                    'description': 'SPU内部备注查看权限',
                    'sensitive_level': 'medium'
                }
            }
        ]
        
        for rule_data in field_rules:
            required_perms = rule_data.pop('required_permissions', [])
            
            rule, created = FieldPermissionRule.objects.get_or_create(
                content_type=spu_ct,
                field_name=rule_data['field_name'],
                permission_type=rule_data['permission_type'],
                defaults=rule_data
            )
            
            if created:
                # 添加所需权限
                for perm_codename in required_perms:
                    try:
                        permission = Permission.objects.get(
                            codename=perm_codename,
                            content_type=spu_ct
                        )
                        rule.required_permissions.add(permission)
                    except Permission.DoesNotExist:
                        self.stdout.write(
                            self.style.WARNING(f'权限 {perm_codename} 不存在')
                        )
                
                self.stdout.write(f'✓ 创建SPU字段权限规则: {rule_data["field_name"]}.{rule_data["permission_type"]}')
    
    def setup_sku_permissions(self):
        """设置SKU权限"""
        self.stdout.write('设置SKU权限...')
        
        sku_ct = ContentType.objects.get_for_model(SKU)
        
        # 创建自定义权限
        custom_permissions = [
            {
                'codename': 'view_sku_cost',
                'name': '查看SKU成本信息',
                'category': 'view',
                'level': 3,
                'business_description': '允许查看SKU的成本信息',
                'is_sensitive': True,
            },
            {
                'codename': 'manage_sku_inventory',
                'name': '管理SKU库存',
                'category': 'manage',
                'level': 2,
                'business_description': '允许管理SKU的库存信息',
            }
        ]
        
        for perm_data in custom_permissions:
            custom_perm, created = CustomPermission.create_custom_permission(
                codename=perm_data['codename'],
                name=perm_data['name'],
                content_type=sku_ct,
                **{k: v for k, v in perm_data.items() if k not in ['codename', 'name']}
            )
            
            if created:
                self.stdout.write(f'✓ 创建SKU自定义权限: {perm_data["name"]}')
        
        # 创建字段权限规则
        field_rules = [
            {
                'field_name': 'cost',
                'permission_type': 'view',
                'required_permissions': ['view_sku_cost'],
                'priority': 10,
                'rule_config': {
                    'description': 'SKU成本查看权限',
                    'sensitive_level': 'critical',
                    'mask_pattern': '***'
                }
            },
            {
                'field_name': 'stock_quantity',
                'permission_type': 'edit',
                'required_permissions': ['manage_sku_inventory'],
                'priority': 5,
                'rule_config': {
                    'description': 'SKU库存编辑权限',
                    'sensitive_level': 'medium'
                }
            }
        ]
        
        for rule_data in field_rules:
            required_perms = rule_data.pop('required_permissions', [])
            
            rule, created = FieldPermissionRule.objects.get_or_create(
                content_type=sku_ct,
                field_name=rule_data['field_name'],
                permission_type=rule_data['permission_type'],
                defaults=rule_data
            )
            
            if created:
                # 添加所需权限
                for perm_codename in required_perms:
                    try:
                        permission = Permission.objects.get(
                            codename=perm_codename,
                            content_type=sku_ct
                        )
                        rule.required_permissions.add(permission)
                    except Permission.DoesNotExist:
                        self.stdout.write(
                            self.style.WARNING(f'权限 {perm_codename} 不存在')
                        )
                
                self.stdout.write(f'✓ 创建SKU字段权限规则: {rule_data["field_name"]}.{rule_data["permission_type"]}')
    
    def setup_category_permissions(self):
        """设置分类权限"""
        self.stdout.write('设置分类权限...')
        
        category_ct = ContentType.objects.get_for_model(Category)
        
        # 创建自定义权限
        custom_permissions = [
            {
                'codename': 'manage_category_structure',
                'name': '管理分类结构',
                'category': 'manage',
                'level': 4,
                'business_description': '允许修改分类的层级结构',
                'requires_approval': True,
            }
        ]
        
        for perm_data in custom_permissions:
            custom_perm, created = CustomPermission.create_custom_permission(
                codename=perm_data['codename'],
                name=perm_data['name'],
                content_type=category_ct,
                **{k: v for k, v in perm_data.items() if k not in ['codename', 'name']}
            )
            
            if created:
                self.stdout.write(f'✓ 创建分类自定义权限: {perm_data["name"]}')
    
    def setup_brand_permissions(self):
        """设置品牌权限"""
        self.stdout.write('设置品牌权限...')
        
        brand_ct = ContentType.objects.get_for_model(Brand)
        
        # 创建自定义权限
        custom_permissions = [
            {
                'codename': 'manage_brand_settings',
                'name': '管理品牌设置',
                'category': 'manage',
                'level': 3,
                'business_description': '允许管理品牌的配置和设置',
            }
        ]
        
        for perm_data in custom_permissions:
            custom_perm, created = CustomPermission.create_custom_permission(
                codename=perm_data['codename'],
                name=perm_data['name'],
                content_type=brand_ct,
                **{k: v for k, v in perm_data.items() if k not in ['codename', 'name']}
            )
            
            if created:
                self.stdout.write(f'✓ 创建品牌自定义权限: {perm_data["name"]}')
    
    def display_permission_summary(self):
        """显示权限配置摘要"""
        self.stdout.write('\n=== 权限配置摘要 ===')
        
        # 统计自定义权限
        custom_perms = CustomPermission.objects.filter(
            permission__content_type__app_label='products'
        )
        self.stdout.write(f'自定义权限数量: {custom_perms.count()}')
        
        # 统计字段权限规则
        field_rules = FieldPermissionRule.objects.filter(
            content_type__app_label='products'
        )
        self.stdout.write(f'字段权限规则数量: {field_rules.count()}')
        
        # 按模型分组显示
        for model_name in ['SPU', 'SKU', 'Category', 'Brand']:
            model_perms = custom_perms.filter(
                permission__content_type__model=model_name.lower()
            )
            model_rules = field_rules.filter(
                content_type__model=model_name.lower()
            )
            
            self.stdout.write(f'{model_name}: {model_perms.count()} 个权限, {model_rules.count()} 个字段规则')
