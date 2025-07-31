"""
Products Tool Views
工具页面和API视图
"""

from decimal import Decimal
from django.db.models import Q, Count, Min, Max

from .base import (
    render, JsonResponse, require_POST, require_GET, csrf_exempt,
    staff_member_required, logger
)
from products.models import SKU, SPU, ProductsPricingRule, ProductsDimension


@csrf_exempt
@require_POST
@staff_member_required
def clear_product_data_api(request):
    """清空产品数据API"""
    try:
        from products.services.data_cleaner_v2 import DataCleanerV2 as DataCleaner

        # 获取参数
        action = request.POST.get('action', 'summary')  # summary, dry_run, confirm
        data_types = request.POST.getlist('data_types', [])  # 指定数据类型

        cleaner = DataCleaner()

        if action == 'summary':
            # 获取数据摘要
            summary = cleaner.get_data_summary()
            return JsonResponse({
                'success': True,
                'action': 'summary',
                'data': summary
            })

        elif action == 'dry_run':
            # 干运行模式
            stats = cleaner._get_current_stats()
            total_records = sum(stats.values())

            return JsonResponse({
                'success': True,
                'action': 'dry_run',
                'data': {
                    'total_records': total_records,
                    'stats': stats,
                    'will_delete': [
                        {'name': 'SKU属性值关联', 'count': stats['sku_attribute_value_count']},
                        {'name': 'SPU属性关联', 'count': stats['spu_attribute_count']},
                        {'name': 'SKU产品', 'count': stats['sku_count']},
                        {'name': 'SPU产品', 'count': stats['spu_count']},
                        {'name': '属性值', 'count': stats['attribute_value_count']},
                        {'name': '属性', 'count': stats['attribute_count']},
                        {'name': '品牌', 'count': stats['brand_count']},
                        {'name': '产品分类', 'count': stats['category_count']},
                        {'name': '导入错误', 'count': stats['import_error_count']},
                        {'name': '导入任务', 'count': stats['import_task_count']},
                    ]
                }
            })

        elif action == 'confirm':
            # 执行清理
            if data_types:
                # 清理指定类型
                result = cleaner.clear_specific_data(data_types, confirm=True)
            else:
                # 清理所有数据
                result = cleaner.clear_product_data(confirm=True)

            return JsonResponse({
                'success': result['success'],
                'action': 'confirm',
                'data': result
            })

        else:
            return JsonResponse({
                'success': False,
                'error': f'不支持的操作: {action}'
            }, status=400)

    except Exception as e:
        logger.error(f"数据清理API失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'操作失败: {str(e)}'
        }, status=500)


@require_GET
@staff_member_required
def get_data_summary_api(request):
    """获取数据摘要API"""
    try:
        from products.services.data_cleaner_v2 import DataCleanerV2 as DataCleaner
        
        cleaner = DataCleaner()
        summary = cleaner.get_data_summary()
        
        return JsonResponse({
            'success': True,
            'data': summary
        })
        
    except Exception as e:
        logger.error(f"获取数据摘要失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'获取数据摘要失败: {str(e)}'
        }, status=500)


@staff_member_required
def clear_data_tool_view(request):
    """数据清理工具页面视图"""
    from django.contrib.admin import site

    context = {
        'title': '产品数据清理工具',
        'has_permission': True,
        'site_title': site.site_title,
        'site_header': site.site_header,
        'site_url': '/',
        'has_permission': request.user.is_active and request.user.is_staff,
        'available_apps': site.get_app_list(request),
        'is_popup': False,
        'is_nav_sidebar_enabled': True,
    }
    return render(request, 'admin/tools/data_cleaner_simpleui.html', context)


@require_POST
@csrf_exempt
def calculate_dynamic_price(request):
    """动态价格计算API - 支持SKU专属规则优先级"""
    try:
        import json
        from django.utils import timezone

        # 解析请求数据
        if request.content_type == 'application/json':
            data = json.loads(request.body)
        else:
            data = request.POST

        sku_id = data.get('sku_id')
        custom_dimensions = data.get('dimensions', {})

        if not sku_id:
            return JsonResponse({'error': '缺少sku_id参数'}, status=400)

        # 获取SKU信息
        try:
            sku = SKU.objects.select_related('spu').get(id=sku_id)
        except SKU.DoesNotExist:
            return JsonResponse({'error': 'SKU不存在'}, status=404)

        if not sku.spu:
            return JsonResponse({'error': '该SKU没有关联的SPU，无法计算价格'}, status=400)

        # 获取适用的加价规则（直接通过SKU ID查询）
        from django.db.models import Q, Case, When, IntegerField

        # 查询SKU专属规则和SPU通用规则
        applicable_rules = ProductsPricingRule.objects.filter(
            Q(sku_id=sku.id) |  # SKU专属规则（通过sku_id直接匹配）
            Q(spu_id=sku.spu.id, sku_id__isnull=True),  # SPU通用规则
            is_active=True
        ).order_by(
            Case(
                When(sku_id__isnull=False, then=0),  # SKU专属规则优先
                default=1,  # SPU通用规则其次
                output_field=IntegerField()
            ),
            'rule_type',
            'threshold_value'
        )

        # 生成优化的产品名称（去除重复的等级标识）
        from product_library.views import _generate_detailed_sku_name
        optimized_sku_name = _generate_detailed_sku_name(sku)

        if not applicable_rules.exists():
            return JsonResponse({
                'sku_id': sku_id,
                'sku_name': optimized_sku_name,
                'base_price': float(sku.price),
                'total_price': float(sku.price),
                'pricing_details': [],
                'calculation_summary': {
                    'total_increment': 0.0,
                    'applied_rules_count': 0,
                    'calculation_time': timezone.now().isoformat(),
                    'message': '无适用的加价规则'
                }
            })

        # 获取SKU的标准尺寸
        sku_dimensions = {}
        for dimension in sku.dimensions.all():
            sku_dimensions[dimension.dimension_type] = {
                'standard_value': float(dimension.standard_value),
                'unit': dimension.unit
            }

        # 计算价格
        total_increment = Decimal('0')
        pricing_details = []
        used_rule_types = set()  # 跟踪已使用的规则类型，避免重复应用

        for rule in applicable_rules:
            # 如果该规则类型已经被更高优先级的规则处理过，跳过
            if rule.rule_type in used_rule_types:
                continue

            # 获取对应维度的自定义值和标准值
            custom_value = custom_dimensions.get(rule.rule_type)
            standard_dimension = sku_dimensions.get(rule.rule_type)

            if custom_value is None or standard_dimension is None:
                continue

            custom_value = Decimal(str(custom_value))
            threshold_value = rule.threshold_value

            # 计算超出值
            if custom_value > threshold_value:
                excess_value = custom_value - threshold_value
                increment = rule.calculate_increment(excess_value)

                if increment > 0:
                    total_increment += increment
                    pricing_details.append({
                        'rule_id': rule.id,
                        'rule_name': rule.name,
                        'rule_type': rule.get_rule_type_display(),
                        'rule_scope': rule.rule_scope,  # 使用模型的rule_scope属性
                        'priority': rule.priority,  # 使用模型的priority属性
                        'threshold_value': float(threshold_value),
                        'custom_value': float(custom_value),
                        'excess_value': float(excess_value),
                        'unit': standard_dimension['unit'],
                        'calculation_method': rule.get_calculation_method_display(),
                        'price_increment': float(rule.price_increment),
                        'calculated_increment': float(increment),
                        'unit_increment': float(rule.unit_increment)
                    })

                    # 标记该规则类型已被处理
                    used_rule_types.add(rule.rule_type)

        # 计算最终价格
        base_price = sku.price
        total_price = base_price + total_increment

        return JsonResponse({
            'sku_id': sku_id,
            'sku_name': optimized_sku_name,
            'sku_code': sku.code,
            'spu_name': sku.spu.name,
            'base_price': float(base_price),
            'total_price': float(total_price),
            'pricing_details': pricing_details,
            'calculation_summary': {
                'total_increment': float(total_increment),
                'applied_rules_count': len(pricing_details),
                'calculation_time': timezone.now().isoformat(),
                'rule_priority_info': {
                    'sku_specific_rules': len([r for r in applicable_rules if r.sku]),
                    'spu_general_rules': len([r for r in applicable_rules if not r.sku]),
                    'total_available_rules': applicable_rules.count()
                }
            }
        })
        
    except Exception as e:
        logger.error(f"动态价格计算失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'价格计算失败: {str(e)}'
        }, status=500)


@require_GET
def get_sku_dimensions(request, sku_id):
    """获取SKU尺寸信息"""
    try:
        sku = SKU.objects.get(id=sku_id)

        # 获取尺寸信息
        dimensions = {
            'width': None,
            'height': None,
            'depth': None,
            'unit': 'cm',
            'volume': None,
            'weight': None
        }

        # 获取SKU的所有尺寸信息
        dimension_objects = ProductsDimension.objects.filter(sku=sku)
        for dim in dimension_objects:
            if dim.dimension_type == 'width':
                dimensions['width'] = float(dim.standard_value)
                dimensions['unit'] = dim.get_display_unit()
            elif dim.dimension_type == 'height':
                dimensions['height'] = float(dim.standard_value)
            elif dim.dimension_type == 'depth':
                dimensions['depth'] = float(dim.standard_value)
            elif dim.dimension_type == 'volume':
                dimensions['volume'] = float(dim.standard_value)
            elif dim.dimension_type == 'weight':
                dimensions['weight'] = float(dim.standard_value)
        
        return JsonResponse({
            'success': True,
            'sku_id': sku_id,
            'dimensions': dimensions
        })
        
    except SKU.DoesNotExist:
        return JsonResponse({'error': 'SKU不存在'}, status=404)
    except Exception as e:
        logger.error(f"获取SKU尺寸失败: {str(e)}")
        return JsonResponse({'error': '获取尺寸信息失败'}, status=500)


@require_GET
def get_sku_info(request, sku_id):
    """获取SKU详细信息"""
    try:
        sku = SKU.objects.select_related('spu', 'brand').prefetch_related(
            'sku_attribute_values__attribute',
            'sku_attribute_values__attribute_value'
        ).get(id=sku_id)
        
        # 构建属性信息
        attributes = []
        for sku_attr_value in sku.sku_attribute_values.all():
            attributes.append({
                'attribute_name': sku_attr_value.attribute.name,
                'attribute_code': sku_attr_value.attribute.code,
                'value': sku_attr_value.attribute_value.value if sku_attr_value.attribute_value else None,
                'display_name': sku_attr_value.attribute_value.display_name if sku_attr_value.attribute_value else None
            })
        
        return JsonResponse({
            'success': True,
            'sku': {
                'id': sku.id,
                'name': sku.name,
                'code': sku.code,
                'price': float(sku.price) if sku.price else None,
                'status': sku.status,
                'description': sku.description
            },
            'spu': {
                'id': sku.spu.id if sku.spu else None,
                'name': sku.spu.name if sku.spu else None,
                'code': sku.spu.code if sku.spu else None
            } if sku.spu else None,
            'brand': {
                'id': sku.brand.id if sku.brand else None,
                'name': sku.brand.name if sku.brand else None
            } if sku.brand else None,
            'attributes': attributes
        })
        
    except SKU.DoesNotExist:
        return JsonResponse({'error': 'SKU不存在'}, status=404)
    except Exception as e:
        logger.error(f"获取SKU信息失败: {str(e)}")
        return JsonResponse({'error': '获取SKU信息失败'}, status=500)
