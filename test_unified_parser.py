#!/usr/bin/env python3
"""
测试统一编码解析器
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'flow.settings')
django.setup()

from products.utils.unified_code_parser import (
    parse_sku_code, 
    extract_dimensions_from_sku_code, 
    extract_attributes_from_sku_code
)


def test_unified_parser():
    """测试统一编码解析器"""
    
    test_cases = [
        {
            'code': 'N-UC30-30-7256-Ⅱ',
            'expected': {
                'width': 30,
                'height': 72,
                'depth': 56,
                'cabinet_type': '底柜',
                'series': 'NOVO',
                'material_level': 'II'
            }
        },
        {
            'code': 'T-HF60B-21556-L/R-Ⅴ',
            'expected': {
                'width': 60,
                'height': 215,
                'depth': 60,
                'cabinet_type': '高柜',
                'series': 'T',
                'door_direction': '左开/右开',
                'material_level': 'V'
            }
        },
        {
            'code': 'N-WC40-25-9035-I',
            'expected': {
                'width': 40,
                'height': 90,
                'depth': 35,
                'cabinet_type': '墙柜',
                'series': 'NOVO',
                'material_level': 'I'
            }
        }
    ]
    
    print("🔍 测试统一编码解析器")
    print("=" * 60)
    
    for i, test_case in enumerate(test_cases, 1):
        code = test_case['code']
        expected = test_case['expected']
        
        print(f"\n📋 测试用例 {i}: {code}")
        print("-" * 40)
        
        # 测试完整解析
        parsed_info = parse_sku_code(code)
        print(f"解析结果:")
        print(f"  品牌: {parsed_info.brand}")
        print(f"  系列: {parsed_info.series}")
        print(f"  产品类型: {parsed_info.product_type}")
        print(f"  宽度: {parsed_info.width}cm")
        print(f"  高度: {parsed_info.height}cm")
        print(f"  深度: {parsed_info.depth}cm")
        print(f"  柜体类型: {parsed_info.cabinet_type}")
        print(f"  门板方向: {parsed_info.door_direction}")
        print(f"  材质等级: {parsed_info.material_level}")
        print(f"  配置代码: {parsed_info.config_code}")
        
        # 测试尺寸提取
        dimensions = extract_dimensions_from_sku_code(code)
        print(f"\n尺寸信息:")
        print(f"  宽度: {dimensions['width']}cm")
        print(f"  高度: {dimensions['height']}cm")
        print(f"  深度: {dimensions['depth']}cm")
        
        # 测试属性提取
        attributes = extract_attributes_from_sku_code(code)
        print(f"\n属性信息:")
        for attr_name, attr_value in attributes.items():
            if attr_value is not None:
                print(f"  {attr_name}: {attr_value}")
        
        # 验证结果
        print(f"\n验证结果:")
        all_correct = True
        
        for key, expected_value in expected.items():
            if key == 'width':
                actual_value = parsed_info.width
            elif key == 'height':
                actual_value = parsed_info.height
            elif key == 'depth':
                actual_value = parsed_info.depth
            elif key == 'cabinet_type':
                actual_value = parsed_info.cabinet_type
            elif key == 'series':
                actual_value = parsed_info.series
            elif key == 'door_direction':
                actual_value = parsed_info.door_direction
            elif key == 'material_level':
                actual_value = parsed_info.material_level
            else:
                continue
            
            if actual_value == expected_value:
                print(f"  ✅ {key}: {actual_value} (期望: {expected_value})")
            else:
                print(f"  ❌ {key}: {actual_value} (期望: {expected_value})")
                all_correct = False
        
        if all_correct:
            print("  🎉 测试通过!")
        else:
            print("  ⚠️  测试失败!")


def test_real_sku_codes():
    """测试真实的SKU编码"""
    from products.models import SKU
    
    print("\n\n🎯 测试真实SKU编码")
    print("=" * 60)
    
    # 获取一些真实的SKU编码进行测试
    skus = SKU.objects.filter(code__isnull=False)[:5]
    
    for i, sku in enumerate(skus, 1):
        print(f"\n📋 SKU {i}: {sku.code}")
        print(f"原始名称: {sku.name}")
        print("-" * 40)
        
        # 解析编码
        parsed_info = parse_sku_code(sku.code)
        attributes = extract_attributes_from_sku_code(sku.code)
        
        print(f"解析结果:")
        print(f"  系列: {parsed_info.series}")
        print(f"  柜体类型: {parsed_info.cabinet_type}")
        print(f"  尺寸: {parsed_info.width}×{parsed_info.height}×{parsed_info.depth}")
        print(f"  等级: {parsed_info.material_level}")
        
        # 获取当前属性值
        current_attrs = {}
        for attr_val in sku.sku_attribute_values.select_related('attribute', 'attribute_value'):
            attr_name = attr_val.attribute.name
            if attr_val.attribute_value:
                current_attrs[attr_name] = attr_val.attribute_value.value
            elif hasattr(attr_val, 'custom_value'):
                current_attrs[attr_name] = attr_val.custom_value
        
        print(f"\n当前属性:")
        for attr_name, attr_value in current_attrs.items():
            print(f"  {attr_name}: {attr_value}")
        
        print(f"\n建议属性:")
        for attr_name, attr_value in attributes.items():
            if attr_value is not None:
                current_value = current_attrs.get(attr_name, '未设置')
                if str(current_value) != str(attr_value):
                    print(f"  🔄 {attr_name}: {current_value} → {attr_value}")
                else:
                    print(f"  ✅ {attr_name}: {attr_value}")


if __name__ == '__main__':
    test_unified_parser()
    test_real_sku_codes()
