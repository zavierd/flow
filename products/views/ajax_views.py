"""
Products AJAX Views
处理前端AJAX请求的视图函数
"""

from django.db.models import Q, Count, Prefetch
from django.core.cache import cache
from decimal import Decimal
import json

from .base import (
    JsonResponse, require_http_methods, require_GET, require_POST,
    staff_member_required, csrf_exempt, ajax_required, safe_json_response,
    get_object_or_404, logger, BaseAPIView, method_decorator
)
from products.models import (
    Attribute, AttributeValue, SKU, SPU, SPUAttribute,
    ProductsPricingRule, ProductsDimension, SPUDimensionTemplate
)


@require_GET
def attribute_values_api(request, attribute_id):
    """获取指定属性的所有值 - API接口"""
    try:
        attribute = get_object_or_404(Attribute, id=attribute_id)
        
        # 缓存键
        cache_key = f'attribute_values_{attribute_id}'
        cached_values = cache.get(cache_key)
        
        if cached_values is not None:
            return JsonResponse(cached_values)
        
        # 获取属性值，按使用频率排序
        values = AttributeValue.objects.filter(
            attribute=attribute,
            is_active=True
        ).annotate(
            usage_count=Count('sku_attribute_values')
        ).order_by('-usage_count', 'display_name')
        
        values_data = []
        for value in values:
            values_data.append({
                'id': value.id,
                'value': value.value,
                'display_name': value.display_name,
                'usage_count': value.usage_count
            })
        
        result = {
            'attribute': {
                'id': attribute.id,
                'name': attribute.name,
                'type': attribute.type
            },
            'values': values_data
        }
        
        # 缓存结果
        cache.set(cache_key, result, 300)  # 缓存5分钟
        
        return JsonResponse(result)
        
    except Exception as e:
        logger.error(f"获取属性值失败: {e}")
        return JsonResponse({'error': '获取属性值失败'}, status=500)


@staff_member_required
@csrf_exempt
@require_http_methods(["POST"])
def clear_attribute_cache(request):
    """清除属性相关缓存"""
    try:
        # 获取所有属性相关的缓存键
        cache_patterns = [
            'attributes_api_*',
            'category_attributes_recommendations_*',
            'attribute_values_*'
        ]
        
        cleared_count = 0
        for pattern in cache_patterns:
            # Django缓存不直接支持模式删除，这里简化处理
            # 在实际项目中可能需要使用Redis的SCAN命令
            pass
        
        # 清除特定的缓存键
        specific_keys = [
            'all_attributes',
            'filterable_attributes',
            'required_attributes'
        ]
        
        for key in specific_keys:
            if cache.delete(key):
                cleared_count += 1
        
        return JsonResponse({
            'success': True,
            'message': f'已清除 {cleared_count} 个缓存项',
            'cleared_count': cleared_count
        })
        
    except Exception as e:
        logger.error(f"清除缓存失败: {e}")
        return JsonResponse({
            'success': False,
            'error': f'清除缓存失败: {str(e)}'
        }, status=500)


@require_GET
def sku_config_ajax(request, sku_id):
    """获取SKU配置信息 - AJAX接口"""
    try:
        sku = get_object_or_404(
            SKU.objects.select_related('spu', 'brand').prefetch_related(
                'sku_attribute_values__attribute',
                'sku_attribute_values__attribute_value'
            ),
            id=sku_id
        )
        
        # 构建属性配置
        attributes = {}
        for sku_attr_value in sku.sku_attribute_values.all():
            attr = sku_attr_value.attribute
            attr_value = sku_attr_value.attribute_value
            
            attributes[attr.code] = {
                'name': attr.name,
                'type': attr.type,
                'value': attr_value.value if attr_value else None,
                'display_name': attr_value.display_name if attr_value else None
            }
        
        # 获取尺寸信息
        dimensions = {}
        try:
            dimension = ProductsDimension.objects.get(sku=sku)
            dimensions = {
                'width': float(dimension.width) if dimension.width else None,
                'height': float(dimension.height) if dimension.height else None,
                'depth': float(dimension.depth) if dimension.depth else None,
                'unit': dimension.unit
            }
        except ProductsDimension.DoesNotExist:
            pass
        
        # 获取加价规则
        pricing_rules = []
        if sku.spu:
            rules = ProductsPricingRule.objects.filter(
                spu=sku.spu,
                is_active=True
            ).order_by('priority')
            
            for rule in rules:
                pricing_rules.append({
                    'id': rule.id,
                    'name': rule.name,
                    'rule_type': rule.rule_type,
                    'calculation_method': rule.calculation_method,
                    'value': float(rule.value) if rule.value else None,
                    'description': rule.description
                })
        
        result = {
            'sku': {
                'id': sku.id,
                'name': sku.name,
                'code': sku.code,
                'price': float(sku.price) if sku.price else None,
                'status': sku.status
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
            'attributes': attributes,
            'dimensions': dimensions,
            'pricing_rules': pricing_rules
        }
        
        return JsonResponse(result)
        
    except Exception as e:
        logger.error(f"获取SKU配置失败: {e}")
        return JsonResponse({'error': '获取SKU配置失败'}, status=500)


@require_GET
def get_spu_attributes_ajax(request, spu_id):
    """获取SPU的属性配置 - AJAX接口"""
    try:
        spu = get_object_or_404(SPU, id=spu_id)
        
        # 获取SPU关联的属性
        spu_attributes = SPUAttribute.objects.filter(
            spu=spu
        ).select_related('attribute').order_by('order', 'attribute__name')
        
        attributes_data = []
        for spu_attr in spu_attributes:
            attr = spu_attr.attribute
            
            # 获取该属性的可选值
            attr_values = AttributeValue.objects.filter(
                attribute=attr,
                is_active=True
            ).order_by('display_name')
            
            values_data = [
                {
                    'id': val.id,
                    'value': val.value,
                    'display_name': val.display_name
                }
                for val in attr_values
            ]
            
            attributes_data.append({
                'id': attr.id,
                'name': attr.name,
                'code': attr.code,
                'type': attr.type,
                'is_required': spu_attr.is_required,
                'order': spu_attr.order,
                'values': values_data
            })
        
        return JsonResponse({
            'spu': {
                'id': spu.id,
                'name': spu.name,
                'code': spu.code
            },
            'attributes': attributes_data
        })
        
    except Exception as e:
        logger.error(f"获取SPU属性失败: {e}")
        return JsonResponse({'error': '获取SPU属性失败'}, status=500)


@require_GET
def get_attribute_values_ajax(request, attribute_id):
    """获取属性值列表 - AJAX接口"""
    try:
        attribute = get_object_or_404(Attribute, id=attribute_id)
        
        # 获取搜索关键词
        search = request.GET.get('search', '').strip()
        
        # 构建查询
        values_query = AttributeValue.objects.filter(
            attribute=attribute,
            is_active=True
        )
        
        if search:
            values_query = values_query.filter(
                Q(value__icontains=search) |
                Q(display_name__icontains=search)
            )
        
        # 按使用频率排序
        values = values_query.annotate(
            usage_count=Count('sku_attribute_values')
        ).order_by('-usage_count', 'display_name')[:50]  # 限制返回数量
        
        values_data = [
            {
                'id': val.id,
                'value': val.value,
                'display_name': val.display_name,
                'usage_count': val.usage_count
            }
            for val in values
        ]
        
        return JsonResponse({
            'attribute': {
                'id': attribute.id,
                'name': attribute.name,
                'type': attribute.type
            },
            'values': values_data,
            'total_count': values_query.count()
        })
        
    except Exception as e:
        logger.error(f"获取属性值失败: {e}")
        return JsonResponse({'error': '获取属性值失败'}, status=500)


class AttributeAPIView(BaseAPIView):
    """属性相关 API 视图"""

    @method_decorator(staff_member_required)
    @method_decorator(csrf_exempt)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def get(self, request):
        """获取属性列表"""
        try:
            # 获取查询参数
            category_id = request.GET.get('category_id')
            attribute_type = request.GET.get('type')
            search = request.GET.get('search', '').strip()
            exclude_spu = request.GET.get('exclude_spu')  # 排除已关联的SPU
            only_filterable = request.GET.get('only_filterable') == 'true'

            # 安全处理 limit 参数
            try:
                limit = int(request.GET.get('limit', 50))
                limit = min(limit, 200)  # 最大限制200
            except (ValueError, TypeError):
                limit = 50

            # 构建基础查询
            queryset = Attribute.objects.filter(is_active=True)

            # 按类型筛选
            if attribute_type:
                queryset = queryset.filter(type=attribute_type)

            # 只显示可筛选的属性
            if only_filterable:
                queryset = queryset.filter(is_filterable=True)

            # 搜索功能
            if search:
                queryset = queryset.filter(
                    Q(name__icontains=search) |
                    Q(code__icontains=search)
                )

            # 排除已关联特定SPU的属性
            if exclude_spu:
                try:
                    spu_id = int(exclude_spu)
                    excluded_attr_ids = SPUAttribute.objects.filter(
                        spu_id=spu_id
                    ).values_list('attribute_id', flat=True)
                    queryset = queryset.exclude(id__in=excluded_attr_ids)
                except (ValueError, TypeError):
                    pass

            # 应用限制和排序
            attributes = queryset.order_by('name')[:limit]

            # 构建响应数据
            attributes_data = []
            for attr in attributes:
                # 获取属性值数量
                values_count = attr.values.filter(is_active=True).count()

                attributes_data.append({
                    'id': attr.id,
                    'name': attr.name,
                    'code': attr.code,
                    'type': attr.type,
                    'is_required': attr.is_required,
                    'is_filterable': attr.is_filterable,
                    'values_count': values_count,
                    'description': attr.description or ''
                })

            return JsonResponse({
                'success': True,
                'attributes': attributes_data,
                'total_count': queryset.count(),
                'returned_count': len(attributes_data)
            })

        except Exception as e:
            logger.error(f"获取属性列表失败: {e}")
            return JsonResponse({'error': '获取属性列表失败'}, status=500)


class CategoryAttributesAPIView(BaseAPIView):
    """分类属性推荐 API"""

    @method_decorator(staff_member_required)
    @method_decorator(csrf_exempt)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, category_id):
        """获取特定分类的推荐属性"""
        try:
            # 构建缓存键
            cache_key = f"category_attributes_recommendations_{category_id}"
            cached_result = cache.get(cache_key)
            if cached_result:
                return JsonResponse(cached_result)

            try:
                from products.models import Category
                category = Category.objects.get(id=category_id, is_active=True)
            except Category.DoesNotExist:
                return JsonResponse({
                    'success': False,
                    'error': '分类不存在或已禁用'
                }, status=404)

            # 获取该分类下产品常用的属性
            # 通过分析该分类下的SKU使用的属性来推荐
            from django.db.models import Count

            # 获取该分类下的所有SKU使用的属性，按使用频率排序
            attribute_usage = Attribute.objects.filter(
                sku_attribute_values__sku__spu__category=category,
                is_active=True
            ).annotate(
                usage_count=Count('sku_attribute_values', distinct=True),
                sku_count=Count('sku_attribute_values__sku', distinct=True)
            ).filter(
                usage_count__gt=0
            ).order_by('-usage_count', 'name')[:20]  # 限制返回前20个

            # 构建推荐属性数据
            recommended_attributes = []
            for attr in attribute_usage:
                # 获取该属性在此分类下的常用值
                common_values = AttributeValue.objects.filter(
                    attribute=attr,
                    sku_attribute_values__sku__spu__category=category,
                    is_active=True
                ).annotate(
                    usage_count=Count('sku_attribute_values')
                ).order_by('-usage_count')[:10]  # 前10个常用值

                values_data = [
                    {
                        'id': val.id,
                        'value': val.value,
                        'display_name': val.display_name,
                        'usage_count': val.usage_count
                    }
                    for val in common_values
                ]

                recommended_attributes.append({
                    'id': attr.id,
                    'name': attr.name,
                    'code': attr.code,
                    'type': attr.type,
                    'usage_count': attr.usage_count,
                    'sku_count': attr.sku_count,
                    'is_filterable': attr.is_filterable,
                    'common_values': values_data
                })

            result = {
                'success': True,
                'category': {
                    'id': category.id,
                    'name': category.name,
                    'code': category.code
                },
                'recommended_attributes': recommended_attributes,
                'total_count': len(recommended_attributes)
            }

            # 缓存结果
            cache.set(cache_key, result, 600)  # 缓存10分钟

            return JsonResponse(result)

        except Exception as e:
            logger.error(f"获取分类属性推荐失败: {e}")
            return JsonResponse({
                'success': False,
                'error': '获取推荐属性失败'
            }, status=500)
