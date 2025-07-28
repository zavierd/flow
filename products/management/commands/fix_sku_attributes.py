"""
修复SKU属性的管理命令
使用统一编码解析器重新解析和更新SKU属性
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from products.models import SKU, SKUAttributeValue, Attribute, AttributeValue
from products.utils.unified_code_parser import extract_attributes_from_sku_code
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = '修复SKU属性 - 使用统一编码解析器重新解析SKU编码并更新属性'

    def add_arguments(self, parser):
        parser.add_argument(
            '--sku-code',
            type=str,
            help='指定要修复的SKU编码，不指定则修复所有SKU'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='只显示将要修复的内容，不实际执行'
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='强制更新所有属性，即使已存在'
        )

    def handle(self, *args, **options):
        sku_code = options.get('sku_code')
        dry_run = options.get('dry_run', False)
        force = options.get('force', False)

        self.stdout.write(
            self.style.SUCCESS('🔧 开始修复SKU属性...')
        )

        if dry_run:
            self.stdout.write(
                self.style.WARNING('⚠️  DRY RUN模式 - 只显示将要修复的内容')
            )

        # 获取要处理的SKU
        if sku_code:
            skus = SKU.objects.filter(code=sku_code)
            if not skus.exists():
                self.stdout.write(
                    self.style.ERROR(f'❌ 未找到SKU编码: {sku_code}')
                )
                return
        else:
            skus = SKU.objects.all()

        total_skus = skus.count()
        self.stdout.write(f'📊 总共需要处理 {total_skus} 个SKU')

        fixed_count = 0
        error_count = 0

        for i, sku in enumerate(skus, 1):
            self.stdout.write(f'\n🔍 处理SKU {i}/{total_skus}: {sku.code}')
            
            try:
                if self.fix_sku_attributes(sku, dry_run, force):
                    fixed_count += 1
                    self.stdout.write(
                        self.style.SUCCESS(f'✅ 修复成功: {sku.code}')
                    )
                else:
                    self.stdout.write(
                        self.style.WARNING(f'⚠️  无需修复: {sku.code}')
                    )
            except Exception as e:
                error_count += 1
                self.stdout.write(
                    self.style.ERROR(f'❌ 修复失败: {sku.code} - {str(e)}')
                )

        # 输出统计信息
        self.stdout.write('\n' + '='*50)
        self.stdout.write(f'📈 修复统计:')
        self.stdout.write(f'   总处理: {total_skus}')
        self.stdout.write(f'   修复成功: {fixed_count}')
        self.stdout.write(f'   修复失败: {error_count}')
        self.stdout.write(f'   无需修复: {total_skus - fixed_count - error_count}')

        if not dry_run:
            self.stdout.write(
                self.style.SUCCESS('🎉 SKU属性修复完成!')
            )
        else:
            self.stdout.write(
                self.style.WARNING('ℹ️  DRY RUN完成，使用 --no-dry-run 执行实际修复')
            )

    def fix_sku_attributes(self, sku: SKU, dry_run: bool = False, force: bool = False) -> bool:
        """
        修复单个SKU的属性
        
        Args:
            sku: SKU对象
            dry_run: 是否为试运行
            force: 是否强制更新
            
        Returns:
            bool: 是否进行了修复
        """
        if not sku.code:
            self.stdout.write(f'   ⚠️  SKU无编码，跳过: {sku.name}')
            return False

        # 从编码中解析属性
        code_attributes = extract_attributes_from_sku_code(sku.code)
        
        if not any(code_attributes.values()):
            self.stdout.write(f'   ⚠️  无法从编码解析属性: {sku.code}')
            return False

        self.stdout.write(f'   📋 解析到的属性:')
        for attr_name, attr_value in code_attributes.items():
            if attr_value is not None:
                self.stdout.write(f'      {attr_name}: {attr_value}')

        if dry_run:
            return True

        # 实际更新属性
        updated = False
        
        with transaction.atomic():
            for attr_name, attr_value in code_attributes.items():
                if attr_value is not None and attr_value != '' and attr_value != '-':
                    if self.update_sku_attribute(sku, attr_name, attr_value, force):
                        updated = True

        return updated

    def update_sku_attribute(self, sku: SKU, attr_name: str, attr_value, force: bool = False) -> bool:
        """
        更新SKU的单个属性
        
        Args:
            sku: SKU对象
            attr_name: 属性名称
            attr_value: 属性值
            force: 是否强制更新
            
        Returns:
            bool: 是否进行了更新
        """
        try:
            # 获取或创建属性
            attribute, created = Attribute.objects.get_or_create(
                name=attr_name,
                defaults={
                    'code': self.generate_attribute_code(attr_name),
                    'type': self.determine_attribute_type(attr_value),
                    'is_required': False,
                    'is_filterable': attr_name in ['宽度', '高度', '深度', '柜体类型', '门板方向']
                }
            )

            # 检查是否已存在属性值
            existing_attr_value = sku.sku_attribute_values.filter(
                attribute=attribute
            ).first()

            if existing_attr_value and not force:
                current_value = existing_attr_value.attribute_value.value if existing_attr_value.attribute_value else existing_attr_value.custom_value
                if str(current_value) == str(attr_value):
                    return False  # 值相同，无需更新
                
                if current_value and str(current_value) != '0':
                    self.stdout.write(f'      ⚠️  属性已存在且有值: {attr_name}={current_value}, 新值={attr_value}')
                    return False  # 已有非零值，不强制更新

            # 获取或创建属性值
            attribute_value, created = AttributeValue.objects.get_or_create(
                attribute=attribute,
                value=str(attr_value),
                defaults={'display_name': str(attr_value)}
            )

            # 更新或创建SKU属性值关联
            sku_attr_value, created = SKUAttributeValue.objects.update_or_create(
                sku=sku,
                attribute=attribute,
                defaults={'attribute_value': attribute_value}
            )

            action = '创建' if created else '更新'
            self.stdout.write(f'      ✅ {action}属性: {attr_name}={attr_value}')
            return True

        except Exception as e:
            self.stdout.write(f'      ❌ 更新属性失败: {attr_name}={attr_value} - {str(e)}')
            return False

    def generate_attribute_code(self, attr_name: str) -> str:
        """生成属性编码"""
        code_mapping = {
            '宽度': 'WIDTH',
            '高度': 'HEIGHT',
            '深度': 'DEPTH',
            '柜体类型': 'CABINET_TYPE',
            '门板方向': 'DOOR_DIRECTION',
            '产品系列': 'SERIES',
            '板材等级': 'MATERIAL_LEVEL',
            '配置代码': 'CONFIG_CODE',
        }
        return code_mapping.get(attr_name, attr_name.upper().replace(' ', '_'))

    def determine_attribute_type(self, value) -> str:
        """判断属性类型"""
        if isinstance(value, (int, float)):
            return 'number'
        elif isinstance(value, str):
            if value in ['左开', '右开', '左开/右开', '双开', '-']:
                return 'select'
            elif len(value) < 50:
                return 'select'
            else:
                return 'text'
        else:
            return 'text'
