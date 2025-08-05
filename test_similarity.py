#!/usr/bin/env python3
"""
测试相似度分析功能
"""
import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'flow.settings')
sys.path.append('/Users/zavier/Desktop/Flow')
django.setup()

from products.services.import_system_v3.orchestrator_v3 import ImportOrchestratorV3

def test_similarity_analysis():
    """测试相似度分析功能"""

    # 创建测试数据
    test_data = [
        {'产品编码': 'N-U30-7256-L/R', '产品描述': '单门底柜1 door base unitH.720 D.560 W.300'},
        {'产品编码': 'N-U45-7256-L/R', '产品描述': '单门底柜1 door base unitH.720 D.560 W.450'},
        {'产品编码': 'N-U50-7256-L/R', '产品描述': '单门底柜1 door base unitH.720 D.560 W.500'},
        {'产品编码': 'N-U60-7256-L/R', '产品描述': '单门底柜1 door base unitH.720 D.560 W.600'},
        {'产品编码': 'N-U90-7256', '产品描述': '双门底柜1 door base unitH.720 D.560 W.900'},
        {'产品编码': 'N-US30-10-7256-L/R', '产品描述': '单门单抽底柜1 door 1 drawer base unitH.720 D.560 W.300'},
        {'产品编码': 'N-US45-10-7256-L/R', '产品描述': '单门单抽底柜1 door 1 drawer base unitH.720 D.560 W.450'},
        {'产品编码': 'N-UC30-30-7256', '产品描述': '内置抽屉柜Inner drawers base unitH.720 D.560 W.300'},
        {'产品编码': 'N-UC45-30-7256', '产品描述': '内置抽屉柜Inner drawers base unitH.720 D.560 W.450'},
    ]

    # 创建编排器实例
    orchestrator = ImportOrchestratorV3(brand_code='NOVO')

    print("🔍 开始相似度分析测试...")
    print("=" * 60)

    # 测试产品类型提取
    print("\n1. 产品类型提取测试:")
    for item in test_data:
        code = item['产品编码']
        product_type = orchestrator._extract_product_type(code)
        print(f"   {code} -> 类型: {product_type}")

    # 测试特征提取
    print("\n2. 产品特征提取测试:")
    for item in test_data[:3]:  # 只测试前3个
        code = item['产品编码']
        desc = item['产品描述']
        features = orchestrator._extract_product_features(code, desc)
        print(f"   {code}:")
        print(f"      类型: {features['type']}, 宽度: {features['width']}, 高度: {features['height']}, 深度: {features['depth']}")
        print(f"      门数: {features['door_count']}, 抽屉数: {features['drawer_count']}, 方向: {features['direction']}")

    # 测试相似度计算
    print("\n3. 相似度计算测试:")
    base_item = test_data[0]  # N-U30-7256-L/R
    base_code = base_item['产品编码']
    base_desc = base_item['产品描述']

    print(f"   基准产品: {base_code}")
    print("   与其他产品的相似度:")

    for item in test_data[1:]:
        code = item['产品编码']
        desc = item['产品描述']
        similarity = orchestrator._calculate_product_similarity(base_code, base_desc, code, desc)
        print(f"      {code}: {similarity:.3f}")

    # 测试批量相似性分析
    print("\n4. 批量相似性分析测试:")
    groups = orchestrator._perform_batch_similarity_analysis(test_data)

    print(f"   识别到 {len(groups)} 个相似组:")
    for i, group in enumerate(groups, 1):
        print(f"   组 {i}: {group['group_name']}")
        print(f"      代表产品: {group['representative']['产品编码']}")
        print(f"      组内产品数: {len(group['items'])}")
        if len(group['items']) > 1:
            print(f"      相似产品: {[item['产品编码'] for item in group['items'][1:]]}")
        print(f"      批量处理: {'是' if group['batch_processing_enabled'] else '否'}")
        print()

    # 测试动态阈值
    print("\n5. 动态阈值测试:")
    for product_type in ['U', 'US', 'UC']:
        threshold = orchestrator._get_dynamic_threshold(product_type, 0.75)
        print(f"   产品类型 {product_type}: 动态阈值 = {threshold:.3f}")

if __name__ == '__main__':
    test_similarity_analysis()
