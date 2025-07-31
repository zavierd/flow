from django.shortcuts import render
from django.http import JsonResponse
from products.models import SKU
from django.db import models
import re


def _extract_chinese_name(description: str) -> str:
    """
    从产品描述中提取中文部分，参考SPU生成时的方法

    Args:
        description: 完整的产品描述

    Returns:
        提取的中文名称（不包含等级标识，因为会在属性中显示）
    """
    if not description:
        return ''

    text = description.strip()

    # 移除末尾的等级标识（如-Ⅰ、-IV、-V等），因为会在属性中显示，避免重复
    text = re.sub(r'[-\s][ⅠⅡⅢⅣⅤIVXLCDMivxlcdm]+$', '', text)

    # 移除末尾的英文部分（在中文括号后面的英文）
    # 匹配模式：中文括号结束后的空格+英文内容
    text = re.sub(r'）\s+[A-Za-z0-9\s\.\-_]+$', '）', text)
    text = re.sub(r'\s+[A-Za-z0-9\s\.\-_]+$', '', text)

    # 移除开头的英文部分
    text = re.sub(r'^[A-Za-z0-9\s\.\-_]+\s+', '', text)

    # 处理中文内容，保持括号内容的完整性
    result_parts = []

    # 使用正则表达式分割文本，保留括号作为分隔符
    parts = re.split(r'([（(][^）)]*[）)])', text)

    for part in parts:
        if not part:
            continue

        # 如果是括号部分（包含括号的完整内容）
        if (part.startswith('（') and part.endswith('）')) or (part.startswith('(') and part.endswith(')')):
            # 保留整个括号内容，包括其中的英文字母
            result_parts.append(part)
        else:
            # 对于非括号部分，只提取中文字符
            chinese_chars = re.findall(r'[\u4e00-\u9fff]+', part)
            if chinese_chars:
                result_parts.extend(chinese_chars)

    if result_parts:
        # 连接所有部分
        chinese_name = ''.join(result_parts)
        return chinese_name

    # 如果上述方法失败，使用备用方法
    # 提取所有中文字符和中文括号内容
    chinese_with_brackets = re.findall(r'[\u4e00-\u9fff]+|[（(][^）)]*[）)]', text)
    if chinese_with_brackets:
        result = ''.join(chinese_with_brackets)
        return result

    # 最后的备用方案
    cleaned_text = re.sub(r'\s+', ' ', text).strip()
    return cleaned_text if cleaned_text else description.strip()


def _generate_detailed_sku_name(sku):
    """
    生成详细的SKU名称，包含关键属性信息

    Args:
        sku: SKU对象

    Returns:
        str: 详细的产品名称
    """
    # 基础名称 - 提取中文部分
    base_name = sku.name or '未命名产品'
    chinese_name = _extract_chinese_name(base_name)

    # 获取关键属性
    key_attributes = []
    dimensions = []
    other_attrs = []

    try:
        # 获取SKU的关键属性值
        attr_values = sku.sku_attribute_values.select_related(
            'attribute', 'attribute_value'
        ).filter(
            attribute__code__in=['WIDTH', 'HEIGHT', 'DEPTH', 'CABINET_TYPE', 'DOOR_DIRECTION', 'MATERIAL_LEVEL']
        ).order_by('attribute__order', 'attribute__name')

        for attr_val in attr_values:
            if attr_val.attribute_value and hasattr(attr_val.attribute_value, 'value'):
                value = str(attr_val.attribute_value.value)
            elif hasattr(attr_val, 'custom_value') and attr_val.custom_value:
                value = str(attr_val.custom_value)
            else:
                continue

            # 分类处理属性
            attr_name = attr_val.attribute.name
            attr_code = attr_val.attribute.code

            if attr_code == 'WIDTH':
                dimensions.append(f"W{value}")
            elif attr_code == 'HEIGHT':
                dimensions.append(f"H{value}")
            elif attr_code == 'DEPTH':
                dimensions.append(f"D{value}")
            elif attr_code == 'CABINET_TYPE':
                other_attrs.append(value)
            elif attr_code == 'DOOR_DIRECTION' and value not in ['-', '', '双开']:
                other_attrs.append(value)
            elif attr_code == 'MATERIAL_LEVEL':
                other_attrs.append(f"等级{value}")

    except Exception:
        pass

    # 构建详细名称
    name_parts = [chinese_name]

    # 添加尺寸信息（优先显示）
    if dimensions:
        dimensions_str = 'x'.join(dimensions)
        name_parts.append(f"({dimensions_str})")

    # 添加其他关键属性
    if other_attrs:
        # 限制属性数量，避免名称过长
        attrs_str = ' '.join(other_attrs[:2])
        name_parts.append(f"[{attrs_str}]")

    # 如果没有属性信息，使用编码
    if not dimensions and not other_attrs and sku.code:
        name_parts.append(f"(编码:{sku.code})")

    # 组合最终名称
    detailed_name = ' '.join(name_parts)

    # 确保名称不会过长
    if len(detailed_name) > 60:  # 减少长度限制，因为去掉了英文
        # 如果太长，简化显示
        if dimensions:
            dimensions_str = 'x'.join(dimensions)
            detailed_name = f"{chinese_name} ({dimensions_str})"
        else:
            detailed_name = f"{chinese_name} (编码:{sku.code})" if sku.code else chinese_name

    return detailed_name

def home(request):
    """首页视图"""
    return render(request, 'base.html')

def health_check(request):
    """健康检查视图"""
    return JsonResponse({
        'status': 'ok',
        'message': '整木定制产品库管理系统运行正常',
        'version': '1.0.0'
    })

def dynamic_pricing_calculator(request):
    """动态价格计算器页面"""
    # 获取有加价规则的SKU - 包括SKU专属规则和SPU通用规则
    from products.models import ProductsPricingRule
    from django.db.models import Q

    skus = SKU.objects.filter(
        status='active',
        spu__isnull=False  # 必须有SPU
    ).select_related('spu', 'brand').distinct().order_by('name')

    # 进一步过滤有加价规则的SKU（包括SKU专属规则和SPU通用规则）
    filtered_skus = []
    for sku in skus:
        # 检查是否有适用的加价规则（直接通过ID查询）
        has_rules = ProductsPricingRule.objects.filter(
            Q(sku_id=sku.id) |  # SKU专属规则（通过sku_id直接匹配）
            Q(spu_id=sku.spu.id, sku_id__isnull=True),  # SPU通用规则
            is_active=True
        ).exists()

        if has_rules:
            filtered_skus.append(sku)
    
    # 如果是AJAX搜索请求
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        search_term = request.GET.get('q', '').strip()
        if search_term:
            # 根据搜索关键词过滤SKU
            filtered_skus = [
                sku for sku in filtered_skus
                if (search_term.lower() in sku.name.lower() or
                    search_term.lower() in (sku.code or '').lower() or
                    search_term.lower() in (sku.brand.name if sku.brand else '').lower() or
                    search_term.lower() in (sku.spu.name if sku.spu else '').lower())
            ]
        
        # 返回JSON数据
        sku_data = []
        for sku in filtered_skus[:20]:  # 限制返回数量
            # 生成详细的产品名称，包含关键属性
            detailed_name = _generate_detailed_sku_name(sku)

            sku_data.append({
                'id': sku.id,
                'name': detailed_name,  # 使用详细名称
                'sku_code': sku.code,  # 使用code字段
                'price': float(sku.price) if sku.price else 0,
                'brand': sku.brand.name if sku.brand else '',
                'spu': sku.spu.name if sku.spu else '',
                'display_text': f"{detailed_name} - {sku.brand.name if sku.brand else '未知品牌'} - ¥{sku.price}"
            })
        
        return JsonResponse({'skus': sku_data})
    
    from django.contrib.admin import site

    context = {
        'skus': filtered_skus,
        'title': '动态价格计算器',
        'site_title': site.site_title,
        'site_header': site.site_header,
        'site_url': '/',
        'has_permission': request.user.is_active and request.user.is_staff,
        'available_apps': site.get_app_list(request),
        'is_popup': False,
        'is_nav_sidebar_enabled': True,
    }

    return render(request, 'admin/tools/pricing_calculator_simpleui.html', context)