#!/usr/bin/env python3
"""
测试加价规则修复效果
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'flow.settings')
django.setup()

from products.models import SKU, ProductsPricingRule
from django.db.models import Q


def test_sku_pricing_rules():
    """测试SKU加价规则查询"""
    print("🔍 测试SKU加价规则查询修复")
    print("=" * 60)
    
    # 测试特定的SKU
    test_sku_codes = [
        'N-UC30-30-7256-Ⅱ',
        'T-H30A-20456-L/R-Ⅰ',
        'T-H30B-20456-L/R-Ⅱ'
    ]
    
    for sku_code in test_sku_codes:
        sku = SKU.objects.filter(code=sku_code).first()
        if not sku:
            print(f"❌ 未找到SKU: {sku_code}")
            continue
            
        print(f"\n📋 测试SKU: {sku_code}")
        print(f"SKU ID: {sku.id}")
        print(f"SPU ID: {sku.spu.id if sku.spu else 'None'}")
        
        # 使用修复后的查询逻辑
        applicable_rules = ProductsPricingRule.objects.filter(
            Q(sku_id=sku.id) |  # SKU专属规则
            Q(spu_id=sku.spu.id, sku_id__isnull=True),  # SPU通用规则
            is_active=True
        ).order_by(
            'sku_id',  # SKU专属规则优先（非空值排在前面）
            'rule_type', 
            'threshold_value'
        )
        
        print(f"找到规则数: {applicable_rules.count()}")
        
        if applicable_rules.exists():
            print("✅ 找到适用的加价规则:")
            for rule in applicable_rules:
                rule_type = "SKU专属" if rule.sku_id else "SPU通用"
                print(f"  - {rule_type}: {rule.name}")
                print(f"    规则ID: {rule.id}")
                print(f"    SKU ID: {rule.sku_id}")
                print(f"    SPU ID: {rule.spu_id}")
                print(f"    规则类型: {rule.get_rule_type_display()}")
                print(f"    阈值: {rule.threshold_value}")
        else:
            print("❌ 没有找到适用的加价规则")
            
            # 调试：查看所有相关规则
            all_sku_rules = ProductsPricingRule.objects.filter(sku_id=sku.id)
            all_spu_rules = ProductsPricingRule.objects.filter(spu_id=sku.spu.id, sku_id__isnull=True)
            
            print(f"  调试信息:")
            print(f"    该SKU的专属规则数: {all_sku_rules.count()}")
            print(f"    该SPU的通用规则数: {all_spu_rules.count()}")
            
            for rule in all_sku_rules:
                print(f"      SKU规则: {rule.name}, 激活: {rule.is_active}")
            for rule in all_spu_rules:
                print(f"      SPU规则: {rule.name}, 激活: {rule.is_active}")


def test_database_consistency():
    """测试数据库一致性"""
    print("\n\n🔧 测试数据库一致性")
    print("=" * 60)
    
    # 检查加价规则表
    total_rules = ProductsPricingRule.objects.count()
    active_rules = ProductsPricingRule.objects.filter(is_active=True).count()
    sku_specific_rules = ProductsPricingRule.objects.filter(sku_id__isnull=False).count()
    spu_general_rules = ProductsPricingRule.objects.filter(sku_id__isnull=True).count()
    
    print(f"总加价规则数: {total_rules}")
    print(f"激活规则数: {active_rules}")
    print(f"SKU专属规则数: {sku_specific_rules}")
    print(f"SPU通用规则数: {spu_general_rules}")
    
    # 检查是否有孤立的规则（引用不存在的SKU或SPU）
    orphaned_sku_rules = ProductsPricingRule.objects.filter(
        sku_id__isnull=False
    ).exclude(
        sku_id__in=SKU.objects.values_list('id', flat=True)
    ).count()
    
    orphaned_spu_rules = ProductsPricingRule.objects.exclude(
        spu_id__in=SKU.objects.values_list('spu_id', flat=True)
    ).count()
    
    print(f"孤立的SKU规则数: {orphaned_sku_rules}")
    print(f"孤立的SPU规则数: {orphaned_spu_rules}")
    
    if orphaned_sku_rules == 0 and orphaned_spu_rules == 0:
        print("✅ 数据库一致性检查通过")
    else:
        print("⚠️  发现数据一致性问题")


def test_pricing_calculator_integration():
    """测试价格计算器集成"""
    print("\n\n🧮 测试价格计算器集成")
    print("=" * 60)
    
    # 模拟价格计算器的SKU过滤逻辑
    skus = SKU.objects.filter(
        status='active',
        spu__isnull=False
    ).select_related('spu', 'brand')
    
    # 使用修复后的过滤逻辑
    filtered_skus = []
    for sku in skus[:20]:  # 只测试前20个
        has_rules = ProductsPricingRule.objects.filter(
            Q(sku_id=sku.id) |  # SKU专属规则
            Q(spu_id=sku.spu.id, sku_id__isnull=True),  # SPU通用规则
            is_active=True
        ).exists()
        
        if has_rules:
            filtered_skus.append(sku)
    
    print(f"测试SKU数: 20")
    print(f"有加价规则的SKU数: {len(filtered_skus)}")
    
    if filtered_skus:
        print(f"\n前5个有规则的SKU:")
        for i, sku in enumerate(filtered_skus[:5], 1):
            print(f"  {i}. {sku.code} - {sku.name}")
            
            # 检查具体规则
            rules = ProductsPricingRule.objects.filter(
                Q(sku_id=sku.id) |
                Q(spu_id=sku.spu.id, sku_id__isnull=True),
                is_active=True
            )
            sku_rules = rules.filter(sku_id=sku.id).count()
            spu_rules = rules.filter(sku_id__isnull=True).count()
            print(f"     SKU专属规则: {sku_rules}, SPU通用规则: {spu_rules}")
    else:
        print("⚠️  没有找到有加价规则的SKU")


if __name__ == '__main__':
    test_sku_pricing_rules()
    test_database_consistency()
    test_pricing_calculator_integration()
