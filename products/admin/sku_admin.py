"""
SKU管理 Admin 配置
包含SKU和SKU属性值的管理
"""

from django.contrib import admin
from django.forms import ModelChoiceField, ModelForm
from django.utils.html import format_html
from django.core.exceptions import ValidationError
from django.contrib import messages
from django import forms
from django.db import IntegrityError
from django.db.models import Count

from ..models import SKU, SKUConfiguration, SKUAttributeValue, Attribute, AttributeValue, ProductImage, ProductsDimension, ProductsPricingRule, SPU
from .base import BaseModelAdmin
from .filters import ActiveFilter, DateRangeFilter, SeriesFilter, WidthFilter
from .mixins import BulkActionMixin, DisplayMixin


# 按照文档要求创建SKUConfiguration的内联编辑器
class SKUConfigurationInline(admin.TabularInline):
    """
    SKU配置内联编辑器 - 符合文档FR4.4.2.1要求

    这是文档中要求的标准内联编辑器，用于管理SKU的具体配置
    """
    model = SKUConfiguration
    extra = 1
    min_num = 0
    max_num = 20

    fields = ['attribute', 'value']
    autocomplete_fields = ['attribute', 'value']

    verbose_name = "SKU配置"
    verbose_name_plural = "SKU配置"

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('attribute', 'value')


class SKUAttributeValueForm(forms.ModelForm):
    """SKU属性值表单 - 保持向后兼容性"""

    class Meta:
        model = SKUAttributeValue
        fields = ['attribute', 'attribute_value']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['attribute'].queryset = Attribute.objects.filter(is_active=True).order_by('order', 'name')
        self.fields['attribute'].empty_label = "--- 请选择属性 ---"
        
        if self.instance and self.instance.pk and self.instance.attribute:
            self.fields['attribute_value'].queryset = AttributeValue.objects.filter(
                attribute=self.instance.attribute,
                is_active=True
            ).order_by('order', 'value')
        else:
            self.fields['attribute_value'].queryset = AttributeValue.objects.none()
            
        self.fields['attribute_value'].empty_label = "--- 请先选择属性 ---"
    
    def clean_attribute_value(self):
        """验证属性值是否属于选定的属性"""
        attribute = self.cleaned_data.get('attribute')
        attribute_value = self.cleaned_data.get('attribute_value')
        
        if attribute and attribute_value:
            if not AttributeValue.objects.filter(
                id=attribute_value.id,
                attribute=attribute,
                is_active=True
            ).exists():
                raise forms.ValidationError("所选属性值不属于选定的属性")
        
        return attribute_value
    
    def clean(self):
        """表单整体验证"""
        cleaned_data = super().clean()
        attribute = cleaned_data.get('attribute')
        attribute_value = cleaned_data.get('attribute_value')
        
        if attribute and not attribute_value:
            raise forms.ValidationError("请为选定的属性选择一个属性值")
        
        if attribute_value and not attribute:
            raise forms.ValidationError("请先选择属性")
        
        return cleaned_data



class SKUAttributeValueInline(admin.TabularInline):
    """SKU属性值内联编辑"""
    model = SKUAttributeValue
    form = SKUAttributeValueForm
    extra = 1
    min_num = 0
    max_num = 20
    fields = ['attribute', 'attribute_value']
    
    # 使用Django Admin标准样式
    # class Media:
    #     css = {
    #         'all': ('admin/css/sku_attribute_value_inline.css',)
    #     }
    #     js = ('admin/js/sku_attribute_value_inline.js',)
    
    def get_queryset(self, request):
        """优化查询"""
        return super().get_queryset(request).select_related('attribute', 'attribute_value')
    
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """为外键字段设置默认值和过滤"""
        if db_field.name == "attribute":
            kwargs["queryset"] = Attribute.objects.filter(is_active=True).order_by('order', 'name')
            
        elif db_field.name == "attribute_value":
            kwargs["queryset"] = AttributeValue.objects.none()
            
            class AttributeValueChoiceField(ModelChoiceField):
                def label_from_instance(self, obj):
                    return obj.display_name or obj.value
            
            kwargs["form_class"] = AttributeValueChoiceField
            
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class ProductImageInline(admin.TabularInline):
    """产品图片内联编辑"""
    model = ProductImage
    extra = 1
    fields = ['image', 'alt_text', 'order', 'is_active']


class ProductsDimensionInline(admin.TabularInline):
    """SKU产品尺寸内联编辑器"""
    model = ProductsDimension
    extra = 1
    min_num = 0
    max_num = 8
    
    fields = [
        'dimension_type', 'standard_value', 'unit', 
        'min_value', 'max_value', 'is_key_dimension'
    ]
    
    verbose_name = "产品尺寸"
    verbose_name_plural = "产品尺寸"
    classes = []


class SKUPricingRuleInline(admin.TabularInline):
    """SKU专属加价规则内联编辑器"""
    model = ProductsPricingRule
    extra = 1
    min_num = 0
    max_num = 3

    fields = ['name', 'rule_type', 'threshold_value', 'unit_increment', 'price_increment', 'is_active']
    exclude = ['spu']

    verbose_name = "SKU专属加价规则"
    verbose_name_plural = "SKU专属加价规则"
    
    def get_queryset(self, request):
        """只显示当前SKU的专属规则"""
        queryset = super().get_queryset(request)
        return queryset.filter(
            sku__isnull=False,
            spu__isnull=False
        ).select_related('spu', 'sku')


@admin.register(SKU)
class SKUAdmin(BaseModelAdmin, BulkActionMixin, DisplayMixin):
    """SKU管理 - 按照Django Admin官方文档标准配置"""

    # 参考SPU列表页设计的优化配置
    list_display = [
        'code', 'get_display_name_admin', 'spu', 'brand', 'get_formatted_price',
        'get_all_attributes', 'get_status_badge', 'updated_at'
    ]

    # 参考SPU的筛选器设计
    list_filter = [
        'status', 'spu__category', 'brand', 'is_featured',
        'stock_quantity', SeriesFilter, WidthFilter, 'updated_at'
    ]

    search_fields = ['code', 'name', 'spu__name', 'spu__code', 'brand__name']
    ordering = ['spu', 'code']

    # 分页配置 - 每页显示20条记录
    list_per_page = 20
    list_max_show_all = 100

    # 移除可编辑字段，专注于查看和详情页编辑
    # list_editable = []

    def get_queryset(self, request):
        """优化查询性能 - 参考SPU设计"""
        return super().get_queryset(request).select_related(
            'spu', 'spu__category', 'brand'
        ).prefetch_related(
            'sku_attribute_values__attribute',
            'sku_attribute_values__attribute_value'
        ).annotate(
            attribute_count=Count('sku_attribute_values')
        )

    # 完整的内联编辑器 - 包含所有功能模块
    inlines = [SKUAttributeValueInline, ProductImageInline, ProductsDimensionInline, SKUPricingRuleInline]

    # 移除jazzmin特定配置，使用标准Django Admin
    # jazzmin_section_order = ("基本信息", "价格信息", "库存管理", "产品描述", "状态设置", "SKU属性值", "产品图片", "产品尺寸", "SKU专属加价规则")
    # jazzmin_form_tabs = [
    #     ("基本信息", ["name", "code", "spu", "brand"]),
    #     ("价格信息", ["price", "cost_price", "market_price"]),
    #     ("库存管理", ["stock_quantity", "min_stock"]),
    #     ("产品描述", ["description", "remarks", "selling_points"]),
    #     ("状态设置", ["status", "is_featured", "launch_date", "tags"])
    # ]

    actions = [
        'sync_from_spu_action',
        'make_active',
        'make_inactive',
        'make_out_of_stock',
        'make_discontinued'
    ]
    
    # 使用标准的Django Admin功能，不重写changelist_view和get_search_results
    
    def get_actions(self, request):
        """
        重写get_actions方法，控制批量操作的显示
        """
        actions = super().get_actions(request)
        # 可以在这里过滤或修改可用的操作
        return actions
    
    def has_add_permission(self, request):
        """
        控制"添加"按钮的显示
        """
        # 为了保持功能完整性，这里仍然允许添加权限
        return super().has_add_permission(request)
    
    # 使用标准Django Admin fieldsets配置
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'code', 'spu', 'brand')
        }),
        ('价格信息', {
            'fields': ('price', 'cost_price', 'market_price')
        }),
        ('库存管理', {
            'fields': ('stock_quantity', 'min_stock')
        }),
        ('产品描述', {
            'fields': ('description', 'remarks', 'selling_points'),
            'classes': ('collapse',)
        }),
        ('状态设置', {
            'fields': ('status', 'is_featured', 'launch_date', 'tags')
        }),
    )

    # 优化的显示方法
    def get_display_name_admin(self, obj):
        """优化的产品名称显示 - 去除英文，添加关键属性"""
        try:
            from product_library.views import _generate_detailed_sku_name
            return _generate_detailed_sku_name(obj)
        except Exception:
            # 如果优化失败，回退到原始名称
            return obj.name
    get_display_name_admin.short_description = '产品名称'

    def get_full_name(self, obj):
        """完整的产品名称显示"""
        return obj.name
    get_full_name.short_description = '完整名称'

    def get_spu_brand(self, obj):
        """SPU和品牌组合显示"""
        spu_name = obj.spu.name[:20] + "..." if len(obj.spu.name) > 20 else obj.spu.name
        return f"{spu_name} | {obj.brand.name}"
    get_spu_brand.short_description = 'SPU | 品牌'

    def get_formatted_price(self, obj):
        """格式化价格显示"""
        if hasattr(obj, 'price') and obj.price:
            return f"¥{obj.price:,.2f}"
        return "-"
    get_formatted_price.short_description = '售价'

    def get_all_attributes(self, obj):
        """显示所有属性，使用|分隔"""
        attrs = []
        # 获取所有属性值，按属性顺序排序
        attr_values = obj.sku_attribute_values.select_related('attribute', 'attribute_value').order_by(
            'attribute__order', 'attribute__name'
        )

        for attr_val in attr_values:
            attr_name = attr_val.attribute.name

            # 安全获取属性值，处理None的情况
            if attr_val.attribute_value and hasattr(attr_val.attribute_value, 'value'):
                attr_value = str(attr_val.attribute_value.value)
            elif hasattr(attr_val, 'custom_value') and attr_val.custom_value:
                attr_value = str(attr_val.custom_value)
            else:
                attr_value = '-'

            attrs.append(f"{attr_name}: {attr_value}")

        # 使用|分隔符连接所有属性
        if attrs:
            attrs_text = ' | '.join(attrs)
            return format_html(
                '<div style="max-width: 300px; word-wrap: break-word; white-space: normal; font-size: 12px;">{}</div>',
                attrs_text
            )
        return "-"
    get_all_attributes.short_description = '产品属性'

    def get_status_badge(self, obj):
        """状态徽章显示 - 优化宽度和样式"""
        status_mapping = {
            'draft': ('草稿', '#6c757d', '#f8f9fa'),
            'active': ('在售', '#28a745', '#d4edda'),
            'inactive': ('停售', '#fd7e14', '#fff3cd'),
            'discontinued': ('停产', '#dc3545', '#f8d7da'),
            'out_of_stock': ('缺货', '#dc3545', '#f8d7da')
        }

        status_text, text_color, bg_color = status_mapping.get(
            obj.status, ('未知', '#6c757d', '#f8f9fa')
        )

        return format_html(
            '<span style="display: inline-block; min-width: 60px; padding: 4px 8px; '
            'background-color: {}; color: {}; border-radius: 4px; text-align: center; '
            'font-weight: bold; font-size: 12px;">{}</span>',
            bg_color, text_color, status_text
        )
    get_status_badge.short_description = '状态'

    def has_change_permission(self, request, obj=None):
        """检查修改权限"""
        if obj and obj.status == 'discontinued':
            if not request.user.is_superuser:
                return False
        return super().has_change_permission(request, obj)
    
    def get_readonly_fields(self, request, obj=None):
        """SKU模型没有created_at和updated_at字段，因此不添加到只读字段"""
        readonly_fields = list(self.readonly_fields)
        
        if obj and obj.status == 'discontinued' and not request.user.is_superuser:
            readonly_fields.extend(['name', 'code', 'spu', 'brand', 'price', 'cost_price', 'market_price'])
            
        return readonly_fields
    
    def save_model(self, request, obj, form, change):
        """重写保存方法，简化处理逻辑"""
        try:
            obj.full_clean()
        except ValidationError as e:
            print(f"验证失败: {e}")
            if hasattr(e, 'error_dict'):
                for field, errors in e.error_dict.items():
                    for error in errors:
                        messages.error(request, f'{field}: {error.message}')
            else:
                messages.error(request, f'数据验证错误: {e}')
            raise
        
        super().save_model(request, obj, form, change)
        
        if not change and obj.spu:
            self.sync_spu_attributes_and_rules(obj)
    
    def sync_spu_attributes_and_rules(self, sku):
        """同步SPU的属性、尺寸模板和加价规则到新创建的SKU"""
        if not sku.spu:
            return
            
        from ..models import SKUAttributeValue, ProductsPricingRule, ProductsDimension
        
        print(f"开始同步SPU '{sku.spu.name}' 的属性、尺寸模板和加价规则到SKU '{sku.name}'")
        
        # 1. 同步SPU的所有属性
        spu_attributes = sku.spu.spuattribute_set.all().select_related('attribute')
        
        for spu_attr in spu_attributes:
            existing_value = sku.sku_attribute_values.filter(
                attribute=spu_attr.attribute
            ).first()
            
            if not existing_value:
                if spu_attr.default_value:
                    try:
                        from ..models import AttributeValue
                        attribute_value = AttributeValue.objects.filter(
                            attribute=spu_attr.attribute,
                            value=spu_attr.default_value,
                            is_active=True
                        ).first()
                        
                        if attribute_value:
                            SKUAttributeValue.objects.create(
                                sku=sku,
                                attribute=spu_attr.attribute,
                                attribute_value=attribute_value
                            )
                            print(f"  同步属性: {spu_attr.attribute.name} = {attribute_value.value}")
                        else:
                            SKUAttributeValue.objects.create(
                                sku=sku,
                                attribute=spu_attr.attribute,
                                custom_value=spu_attr.default_value
                            )
                            print(f"  同步属性: {spu_attr.attribute.name} = {spu_attr.default_value} (自定义值)")
                    except Exception as e:
                        print(f"  属性同步失败: {spu_attr.attribute.name} - {e}")
                else:
                    SKUAttributeValue.objects.create(
                        sku=sku,
                        attribute=spu_attr.attribute,
                        custom_value=''
                    )
                    print(f"  创建空属性: {spu_attr.attribute.name}")
        
        # 2. 同步SPU的尺寸模板到SKU
        spu_dimension_templates = sku.spu.dimension_templates.all()
        
        for template in spu_dimension_templates:
            existing_dimension = sku.dimensions.filter(
                dimension_type=template.dimension_type
            ).first()
            
            if not existing_dimension:
                ProductsDimension.objects.create(
                    sku=sku,
                    dimension_type=template.dimension_type,
                    standard_value=template.default_value,
                    min_value=template.min_value,
                    max_value=template.max_value,
                    unit=template.unit,
                    custom_unit=template.custom_unit,
                    tolerance=template.tolerance,
                    is_key_dimension=template.is_key_dimension,
                    description=f"从SPU模板同步: {template.get_dimension_type_display()}",
                    created_by=getattr(request, 'user', None) if hasattr(self, 'request') else None
                )
                print(f"  同步尺寸: {template.get_dimension_type_display()} = {template.default_value}{template.get_display_unit()}")
            else:
                print(f"  尺寸已存在: {template.get_dimension_type_display()}")
        
        # 3. 同步SPU级别的加价规则（复制为SKU专属规则）
        spu_pricing_rules = ProductsPricingRule.objects.filter(
            spu=sku.spu,
            sku__isnull=True,
            is_active=True
        )
        
        for spu_rule in spu_pricing_rules:
            existing_rule = ProductsPricingRule.objects.filter(
                spu=sku.spu,
                sku=sku,
                rule_type=spu_rule.rule_type,
                threshold_value=spu_rule.threshold_value
            ).first()
            
            if not existing_rule:
                try:
                    ProductsPricingRule.objects.create(
                        spu=sku.spu,
                        sku=sku,
                        name=f"{spu_rule.name} (SKU专属)",
                        rule_type=spu_rule.rule_type,
                        threshold_value=spu_rule.threshold_value,
                        price_increment=spu_rule.price_increment,
                        unit_increment=spu_rule.unit_increment,
                        calculation_method=spu_rule.calculation_method,
                        multiplier=spu_rule.multiplier,
                        max_increment=spu_rule.max_increment,
                        effective_date=spu_rule.effective_date,
                        expiry_date=spu_rule.expiry_date,
                        is_active=spu_rule.is_active
                    )
                    print(f"  同步加价规则: {spu_rule.name} -> {spu_rule.name} (SKU专属)")
                except IntegrityError:
                    print(f"  跳过重复规则: {spu_rule.name} (已存在相同的规则类型和阈值)")
            else:
                print(f"  规则已存在: {spu_rule.name} -> {existing_rule.name}")
        
        print(f"同步完成：SPU '{sku.spu.name}' -> SKU '{sku.name}'")

    def sync_from_spu_action(self, request, queryset):
        """批量同步SPU属性、尺寸模板和加价规则到选中的SKU"""
        updated_count = 0
        skipped_count = 0
        
        for sku in queryset:
            if sku.spu:
                self.sync_spu_attributes_and_rules(sku)
                updated_count += 1
            else:
                skipped_count += 1
        
        if updated_count > 0:
            self.message_user(
                request,
                f"成功同步了 {updated_count} 个SKU的属性、尺寸模板和加价规则。"
            )
        
        if skipped_count > 0:
            self.message_user(
                request,
                f"跳过了 {skipped_count} 个没有关联SPU的SKU。",
                level='warning'
            )
    
    sync_from_spu_action.short_description = "🔄 从SPU同步属性、尺寸和规则"

    def make_active(self, request, queryset):
        """批量设置为在售状态"""
        updated = queryset.update(status='active')
        self.message_user(
            request,
            f'成功将 {updated} 个SKU设置为在售状态',
            messages.SUCCESS
        )
    make_active.short_description = "设置为在售状态"

    def make_inactive(self, request, queryset):
        """批量设置为停售状态"""
        updated = queryset.update(status='inactive')
        self.message_user(
            request,
            f'成功将 {updated} 个SKU设置为停售状态',
            messages.SUCCESS
        )
    make_inactive.short_description = "设置为停售状态"

    def make_out_of_stock(self, request, queryset):
        """批量设置为缺货状态"""
        updated = queryset.update(status='out_of_stock', stock_quantity=0)
        self.message_user(
            request,
            f'成功将 {updated} 个SKU设置为缺货状态，库存已清零',
            messages.WARNING
        )
    make_out_of_stock.short_description = "设置为缺货状态"

    def make_discontinued(self, request, queryset):
        """批量设置为停产状态"""
        updated = queryset.update(status='discontinued')
        self.message_user(
            request,
            f'成功将 {updated} 个SKU设置为停产状态',
            messages.INFO
        )
    make_discontinued.short_description = "设置为停产状态"


@admin.register(SKUAttributeValue)
class SKUAttributeValueAdmin(BaseModelAdmin):
    """SKU属性值管理"""
    
    list_display = ['sku', 'attribute', 'get_value_display', 'get_attribute_type', 'created_at']
    list_filter = ['attribute', 'attribute__type', 'created_at', 'sku__spu', 'sku__brand']
    search_fields = ['sku__name', 'sku__code', 'attribute__name', 'custom_value', 'attribute_value__value']
    ordering = ['sku', 'attribute__order', 'attribute']
    
    fieldsets = (
        ('基本信息', {
            'fields': ('sku', 'attribute')
        }),
        ('属性值', {
            'fields': ('attribute_value', 'custom_value'),
            'description': '对于选择类型的属性请选择"属性值"，对于文本/数字类型请填写"自定义值"'
        }),
    )
    
    def get_value_display(self, obj):
        """显示属性值"""
        value = obj.get_display_value()
        if obj.attribute.type == 'color' and obj.attribute_value and obj.attribute_value.color_code:
            return format_html(
                '<span style="background-color: {}; width: 20px; height: 20px; display: inline-block; margin-right: 5px; border: 1px solid #ccc;"></span>{}',
                obj.attribute_value.color_code,
                value
            )
        elif obj.attribute.type == 'image' and obj.attribute_value and obj.attribute_value.image:
            return format_html(
                '<img src="{}" style="width: 30px; height: 30px; object-fit: cover; margin-right: 5px;" />{}',
                obj.attribute_value.image.url,
                value
            )
        return value or "-"
    get_value_display.short_description = "属性值"
    
    def get_attribute_type(self, obj):
        """显示属性类型"""
        return obj.attribute.get_type_display()
    get_attribute_type.short_description = "属性类型"
    
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        """自定义外键字段显示"""
        if db_field.name == "sku":
            kwargs["queryset"] = SKU.objects.select_related('spu', 'brand').order_by('spu__name', 'brand__name', 'name')
        elif db_field.name == "attribute":
            kwargs["queryset"] = Attribute.objects.filter(is_active=True).order_by('order', 'name')
            
            class AttributeChoiceFieldWithType(ModelChoiceField):
                def label_from_instance(self, obj):
                    type_display = dict(obj.ATTRIBUTE_TYPES).get(obj.type, obj.type)
                    unit_info = f" ({obj.unit})" if obj.unit else ""
                    return f"{obj.name} [{type_display}]{unit_info} - {obj.code}"
            
            kwargs["form_class"] = AttributeChoiceFieldWithType
            
        elif db_field.name == "attribute_value":
            kwargs["queryset"] = AttributeValue.objects.select_related('attribute').filter(is_active=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'sku__spu', 'sku__brand', 'attribute', 'attribute_value'
        )