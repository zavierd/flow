#!/usr/bin/env python
"""
验证价格字段修正
确保价格存储在SKU字段中，而不是作为属性
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

from products.models import SKU, SKUAttributeValue

def verify_price_field():
    """验证价格字段处理"""
    print("🔍 验证价格字段处理...")
    
    # 查看最新的SKU
    latest_skus = SKU.objects.order_by('-created_at')[:5]
    
    if not latest_skus.exists():
        print("❌ 没有找到SKU")
        return False
    
    print(f"检查最新的{latest_skus.count()}个SKU:")
    
    all_correct = True
    
    for sku in latest_skus:
        print(f"\n📦 SKU: {sku.code}")
        print(f"   价格字段: ¥{sku.price}")
        
        # 检查属性
        attrs = SKUAttributeValue.objects.filter(sku=sku).select_related('attribute', 'attribute_value')
        
        # 检查是否有价格相关属性（不应该有）
        price_attrs = attrs.filter(attribute__name__icontains='价格')
        sales_price_attrs = attrs.filter(attribute__name__icontains='销售价格')
        
        if price_attrs.exists() or sales_price_attrs.exists():
            print("   ❌ 错误：发现价格相关属性")
            for attr in price_attrs:
                print(f"      - {attr.attribute.name}: {attr.attribute_value.value}")
            for attr in sales_price_attrs:
                print(f"      - {attr.attribute.name}: {attr.attribute_value.value}")
            all_correct = False
        else:
            print("   ✅ 正确：价格存储在SKU字段中，不是属性")
        
        # 显示正确的属性
        valid_attrs = attrs.exclude(attribute__name__icontains='价格').exclude(attribute__name__icontains='销售价格')
        if valid_attrs.exists():
            print("   属性列表:")
            for attr in valid_attrs:
                print(f"      - {attr.attribute.name}: {attr.attribute_value.value}")
        else:
            print("   属性列表: 无")
    
    if all_correct:
        print("\n🎉 验证通过！价格正确存储在SKU字段中")
        return True
    else:
        print("\n❌ 验证失败！发现价格被错误地存储为属性")
        return False

if __name__ == '__main__':
    success = verify_price_field()
    sys.exit(0 if success else 1)
