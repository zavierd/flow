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
        from products.services.import_system.utils.data_cleaner import DataCleaner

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
        from products.services.import_system.utils.data_cleaner import DataCleaner
        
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
    context = {
        'title': '产品数据清理工具',
        'has_permission': True,
    }
    return render(request, 'admin/clear_data_tool.html', context)


@require_POST
@csrf_exempt
def calculate_dynamic_price(request):
    """动态价格计算API"""
    try:
        import json
        
        # 解析请求数据
        if request.content_type == 'application/json':
            data = json.loads(request.body)
        else:
            data = request.POST
        
        sku_id = data.get('sku_id')
        custom_width = data.get('width')
        custom_height = data.get('height')
        custom_depth = data.get('depth')
        
        if not sku_id:
            return JsonResponse({'error': '缺少SKU ID'}, status=400)
        
        # 获取SKU信息
        try:
            sku = SKU.objects.select_related('spu').get(id=sku_id)
        except SKU.DoesNotExist:
            return JsonResponse({'error': 'SKU不存在'}, status=404)
        
        # 基础价格
        base_price = sku.price or Decimal('0')
        
        # 获取当前尺寸
        current_dimensions = {}
        try:
            dimension = ProductsDimension.objects.get(sku=sku)
            current_dimensions = {
                'width': dimension.width,
                'height': dimension.height,
                'depth': dimension.depth
            }
        except ProductsDimension.DoesNotExist:
            # 如果没有尺寸信息，使用默认值
            current_dimensions = {
                'width': Decimal('30'),
                'height': Decimal('72'),
                'depth': Decimal('35')
            }
        
        # 计算尺寸差异
        width_diff = Decimal('0')
        height_diff = Decimal('0')
        depth_diff = Decimal('0')
        
        if custom_width:
            width_diff = Decimal(str(custom_width)) - current_dimensions['width']
        if custom_height:
            height_diff = Decimal(str(custom_height)) - current_dimensions['height']
        if custom_depth:
            depth_diff = Decimal(str(custom_depth)) - current_dimensions['depth']
        
        # 应用加价规则
        total_adjustment = Decimal('0')
        applied_rules = []
        
        if sku.spu:
            pricing_rules = ProductsPricingRule.objects.filter(
                spu=sku.spu,
                is_active=True
            ).order_by('priority')
            
            for rule in pricing_rules:
                adjustment = Decimal('0')
                
                if rule.rule_type == 'dimension':
                    # 尺寸相关的加价规则
                    if rule.calculation_method == 'per_cm':
                        # 按厘米计算
                        if 'width' in rule.name.lower() and width_diff > 0:
                            adjustment = width_diff * rule.value
                        elif 'height' in rule.name.lower() and height_diff > 0:
                            adjustment = height_diff * rule.value
                        elif 'depth' in rule.name.lower() and depth_diff > 0:
                            adjustment = depth_diff * rule.value
                    
                    elif rule.calculation_method == 'percentage':
                        # 按百分比计算
                        if width_diff > 0 or height_diff > 0 or depth_diff > 0:
                            adjustment = base_price * (rule.value / 100)
                
                elif rule.rule_type == 'fixed':
                    # 固定加价
                    adjustment = rule.value
                
                if adjustment > 0:
                    total_adjustment += adjustment
                    applied_rules.append({
                        'name': rule.name,
                        'type': rule.rule_type,
                        'method': rule.calculation_method,
                        'value': float(rule.value),
                        'adjustment': float(adjustment)
                    })
        
        # 计算最终价格
        final_price = base_price + total_adjustment
        
        return JsonResponse({
            'success': True,
            'sku_id': sku_id,
            'base_price': float(base_price),
            'total_adjustment': float(total_adjustment),
            'final_price': float(final_price),
            'current_dimensions': {
                'width': float(current_dimensions['width']),
                'height': float(current_dimensions['height']),
                'depth': float(current_dimensions['depth'])
            },
            'custom_dimensions': {
                'width': float(custom_width) if custom_width else None,
                'height': float(custom_height) if custom_height else None,
                'depth': float(custom_depth) if custom_depth else None
            },
            'dimension_differences': {
                'width': float(width_diff),
                'height': float(height_diff),
                'depth': float(depth_diff)
            },
            'applied_rules': applied_rules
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
        dimensions = {}
        try:
            dimension = ProductsDimension.objects.get(sku=sku)
            dimensions = {
                'width': float(dimension.width) if dimension.width else None,
                'height': float(dimension.height) if dimension.height else None,
                'depth': float(dimension.depth) if dimension.depth else None,
                'unit': dimension.unit,
                'volume': float(dimension.volume) if dimension.volume else None,
                'weight': float(dimension.weight) if dimension.weight else None
            }
        except ProductsDimension.DoesNotExist:
            dimensions = {
                'width': None,
                'height': None,
                'depth': None,
                'unit': 'cm',
                'volume': None,
                'weight': None
            }
        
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
