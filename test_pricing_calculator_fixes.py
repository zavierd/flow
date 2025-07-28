#!/usr/bin/env python3
"""
测试价格计算器修复效果
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'flow.settings')
django.setup()

from products.models import SKU, ProductsPricingRule
from product_library.views import _generate_detailed_sku_name
from django.db.models import Q


def test_sku_name_optimization():
    """测试SKU名称优化效果"""
    print("🔍 测试SKU名称优化")
    print("=" * 60)
    
    # 获取一些测试SKU
    test_skus = SKU.objects.filter(
        name__icontains='Ⅱ'
    )[:5]
    
    if not test_skus.exists():
        test_skus = SKU.objects.all()[:5]
    
    for i, sku in enumerate(test_skus, 1):
        print(f"\n📋 SKU {i}: {sku.code}")
        print(f"原始名称: {sku.name}")
        
        # 生成优化后的名称
        optimized_name = _generate_detailed_sku_name(sku)
        print(f"优化名称: {optimized_name}")
        
        # 检查是否去除了重复的等级标识
        if '-Ⅰ' in sku.name or '-Ⅱ' in sku.name or '-Ⅲ' in sku.name or '-Ⅳ' in sku.name or '-Ⅴ' in sku.name:
            if not any(level in optimized_name for level in ['-Ⅰ', '-Ⅱ', '-Ⅲ', '-Ⅳ', '-Ⅴ']):
                print("  ✅ 成功去除重复的等级标识")
            else:
                print("  ⚠️  仍包含等级标识")
        
        # 检查是否包含属性信息
        if '(' in optimized_name and ')' in optimized_name:
            print("  ✅ 包含尺寸或属性信息")
        else:
            print("  ⚠️  缺少尺寸或属性信息")


def test_pricing_rules_query():
    """测试加价规则查询逻辑"""
    print("\n\n🎯 测试加价规则查询")
    print("=" * 60)
    
    # 检查加价规则总数
    total_rules = ProductsPricingRule.objects.count()
    print(f"总加价规则数: {total_rules}")
    
    if total_rules == 0:
        print("⚠️  数据库中没有加价规则，创建测试规则...")
        create_test_pricing_rules()
        total_rules = ProductsPricingRule.objects.count()
        print(f"创建后的规则数: {total_rules}")
    
    # 检查激活的规则
    active_rules = ProductsPricingRule.objects.filter(is_active=True).count()
    print(f"激活的规则数: {active_rules}")
    
    # 测试SKU专属规则和SPU通用规则查询
    test_skus = SKU.objects.filter(status='active', spu__isnull=False)[:5]
    
    for i, sku in enumerate(test_skus, 1):
        print(f"\n📋 测试SKU {i}: {sku.code}")
        
        # 查询适用的规则（新逻辑）
        applicable_rules = ProductsPricingRule.objects.filter(
            Q(sku=sku) |  # SKU专属规则
            Q(spu=sku.spu, sku__isnull=True),  # SPU通用规则
            is_active=True
        )
        
        sku_specific_rules = applicable_rules.filter(sku=sku).count()
        spu_general_rules = applicable_rules.filter(spu=sku.spu, sku__isnull=True).count()
        
        print(f"  SKU专属规则: {sku_specific_rules}")
        print(f"  SPU通用规则: {spu_general_rules}")
        print(f"  总适用规则: {applicable_rules.count()}")
        
        if applicable_rules.exists():
            print("  ✅ 找到适用的加价规则")
            for rule in applicable_rules[:3]:  # 显示前3个规则
                rule_type = "SKU专属" if rule.sku else "SPU通用"
                print(f"    - {rule_type}: {rule.name} ({rule.get_rule_type_display()})")
        else:
            print("  ⚠️  没有找到适用的加价规则")


def create_test_pricing_rules():
    """创建测试加价规则"""
    from products.models import SPU
    from decimal import Decimal
    
    # 获取前几个SPU创建测试规则
    spus = SPU.objects.all()[:3]
    
    for spu in spus:
        # 创建SPU通用规则
        ProductsPricingRule.objects.get_or_create(
            spu=spu,
            sku=None,  # SPU通用规则
            rule_type='height',
            threshold_value=Decimal('2335'),
            defaults={
                'name': f'{spu.name} - 高度加价规则',
                'unit_increment': Decimal('10'),
                'price_increment': Decimal('20'),
                'calculation_method': 'step',
                'is_active': True,
                'effective_date': '2024-01-01'
            }
        )
        
        # 为前几个SKU创建专属规则
        for sku in spu.skus.filter(status='active')[:2]:
            ProductsPricingRule.objects.get_or_create(
                spu=spu,
                sku=sku,  # SKU专属规则
                rule_type='width',
                threshold_value=Decimal('600'),
                defaults={
                    'name': f'{sku.name} - 宽度加价规则',
                    'unit_increment': Decimal('50'),
                    'price_increment': Decimal('30'),
                    'calculation_method': 'step',
                    'is_active': True,
                    'effective_date': '2024-01-01'
                }
            )


def test_calculator_integration():
    """测试计算器集成效果"""
    print("\n\n🧮 测试计算器集成")
    print("=" * 60)
    
    # 模拟价格计算器的SKU过滤逻辑
    from django.db.models import Q
    
    skus = SKU.objects.filter(
        status='active',
        spu__isnull=False
    ).select_related('spu', 'brand')
    
    # 过滤有加价规则的SKU
    filtered_skus = []
    for sku in skus[:10]:  # 只测试前10个
        has_rules = ProductsPricingRule.objects.filter(
            Q(sku=sku) |  # SKU专属规则
            Q(spu=sku.spu, sku__isnull=True),  # SPU通用规则
            is_active=True
        ).exists()
        
        if has_rules:
            filtered_skus.append(sku)
    
    print(f"总SKU数: {skus.count()}")
    print(f"有加价规则的SKU数: {len(filtered_skus)}")
    
    if filtered_skus:
        print(f"\n前5个有规则的SKU:")
        for i, sku in enumerate(filtered_skus[:5], 1):
            optimized_name = _generate_detailed_sku_name(sku)
            print(f"  {i}. {optimized_name}")
            print(f"     编码: {sku.code}")
            print(f"     价格: ¥{sku.price}")
    else:
        print("⚠️  没有找到有加价规则的SKU")


if __name__ == '__main__':
    test_sku_name_optimization()
    test_pricing_rules_query()
    test_calculator_integration()
