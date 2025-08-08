"""
测试字符级TF-IDF相似度计算
"""

import sys
import os
import django

# 添加项目路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'flow.settings')
django.setup()

from products.services.import_system_v3.similarity_analyzer import SimilarityAnalyzer


def test_tfidf_similarity():
    """测试TF-IDF相似度计算"""
    
    print("🔧 测试字符级TF-IDF产品编码相似度计算")
    print("=" * 60)
    
    # 初始化分析器
    analyzer = SimilarityAnalyzer()
    
    # 测试用例：塔洛斯系列产品
    test_cases = [
        # 高相似度测试
        ("T-H30A-20456-L/R", "T-H30B-20456-L/R", "相同系列，不同配置"),
        ("T-H30A-20456-L/R", "T-H30A-20456-R", "相同产品，不同开门方向"),
        ("T-H60A-20456-L/R", "T-H30A-20456-L/R", "相同系列，不同宽度"),
        
        # 中等相似度测试
        ("T-H30A-20456-L/R", "T-U30A-7256-L/R", "相同品牌，不同类型"),
        ("T-H30A-20456-L/R", "N-H30A-20456-L/R", "不同品牌，相同规格"),
        
        # 低相似度测试
        ("T-H30A-20456-L/R", "N-U60-7256-L/R", "不同品牌和类型"),
        ("T-H30A-20456-L/R", "CUSTOM-CABINET-001", "完全不同的编码格式"),
        
        # 边界情况测试
        ("T-H30A-20456-L/R", "T-H30A-20456-L/R", "完全相同"),
        ("", "T-H30A-20456-L/R", "空编码"),
        ("T-H30A", "T-H30A-20456-L/R", "不完整编码"),
    ]
    
    print("📊 TF-IDF相似度测试结果:")
    print("-" * 60)
    
    for code1, code2, description in test_cases:
        try:
            # 计算TF-IDF相似度
            tfidf_similarity = analyzer.calculate_code_similarity_tfidf(code1, code2)
            
            # 计算原有方法相似度（用于对比）
            old_similarity = analyzer.calculate_product_similarity(code1, "", code2, "")
            
            print(f"编码1: {code1}")
            print(f"编码2: {code2}")
            print(f"描述: {description}")
            print(f"TF-IDF相似度: {tfidf_similarity:.3f}")
            print(f"原方法相似度: {old_similarity:.3f}")
            print(f"差异: {abs(tfidf_similarity - old_similarity):.3f}")
            print("-" * 40)
            
        except Exception as e:
            print(f"❌ 测试失败: {code1} vs {code2} - {e}")
            print("-" * 40)


def test_batch_similarity():
    """测试批量相似度计算"""
    
    print("\n🚀 测试批量TF-IDF相似度计算")
    print("=" * 60)
    
    # 初始化分析器
    analyzer = SimilarityAnalyzer()
    
    # 测试数据：模拟导入的产品数据
    test_products = [
        {"产品编码": "T-H30A-20456-L/R", "产品描述": "开门高柜 (A) 2 door tall unit H.2040 D.560"},
        {"产品编码": "T-H30B-20456-L/R", "产品描述": "开门高柜 (B) 2 door tall unit H.2040 D.560"},
        {"产品编码": "T-H60A-20456-L/R", "产品描述": "开门高柜 (A) 2 door tall unit H.2040 D.560"},
        {"产品编码": "N-U30-7256-L/R", "产品描述": "单门底柜 1 door base unit H.720 D.560"},
        {"产品编码": "N-U60-7256-L/R", "产品描述": "单门底柜 1 door base unit H.720 D.560"},
        {"产品编码": "T-HF60B-21556-L/R", "产品描述": "内置冰箱高柜 Built-in fridge tall unit H.2040 D.560"},
    ]
    
    print(f"📋 测试产品数量: {len(test_products)}")
    print("-" * 60)
    
    try:
        # 使用优化版分组方法
        groups = analyzer.find_similar_groups_optimized(test_products, threshold=0.7)
        
        print(f"🎯 分组结果: {len(test_products)} 个产品 → {len(groups)} 个分组")
        print("-" * 60)
        
        for i, group in enumerate(groups, 1):
            print(f"分组 {i}: {group['group_size']} 个产品")
            print(f"代表产品: {group['representative']['产品编码']}")
            
            if group['similar_products']:
                print("相似产品:")
                for similar in group['similar_products']:
                    code = similar['product']['产品编码']
                    score = similar['similarity_score']
                    print(f"  - {code} (相似度: {score:.3f})")
            
            print("-" * 40)
        
        # 计算优化效果
        total_products = len(test_products)
        ai_requests_needed = len(groups)  # 每组只需要分析代表产品
        optimization_rate = ((total_products - ai_requests_needed) / total_products) * 100
        
        print(f"📈 优化效果:")
        print(f"总产品数: {total_products}")
        print(f"需要AI分析: {ai_requests_needed}")
        print(f"优化率: {optimization_rate:.1f}%")
        
    except Exception as e:
        print(f"❌ 批量测试失败: {e}")


def test_performance_comparison():
    """测试性能对比"""
    
    print("\n⚡ 性能对比测试")
    print("=" * 60)
    
    import time
    
    # 初始化分析器
    analyzer = SimilarityAnalyzer()
    
    # 生成测试数据
    test_codes = [
        "T-H30A-20456-L/R", "T-H30B-20456-L/R", "T-H60A-20456-L/R",
        "N-U30-7256-L/R", "N-U60-7256-L/R", "T-HF60B-21556-L/R",
        "L-W30-8040-L/R", "L-W60-8040-L/R", "H-T90-21560-L/R",
        "O-UC30-7256-L/R", "O-UC60-7256-L/R", "M-US30-7256-L/R"
    ]
    
    print(f"测试编码数量: {len(test_codes)}")
    
    # 测试单个计算性能
    print("\n1. 单个相似度计算性能:")
    start_time = time.time()
    
    for i in range(len(test_codes)):
        for j in range(i + 1, len(test_codes)):
            similarity = analyzer.calculate_code_similarity_tfidf(test_codes[i], test_codes[j])
    
    single_time = time.time() - start_time
    print(f"单个计算总时间: {single_time:.3f}秒")
    
    # 测试批量计算性能
    print("\n2. 批量相似度计算性能:")
    start_time = time.time()
    
    similarity_matrix = analyzer.batch_calculate_similarities(test_codes)
    
    batch_time = time.time() - start_time
    print(f"批量计算总时间: {batch_time:.3f}秒")
    
    # 性能提升
    if single_time > 0:
        speedup = single_time / batch_time
        print(f"性能提升: {speedup:.1f}x")
    
    print(f"相似度矩阵形状: {similarity_matrix.shape}")


if __name__ == "__main__":
    test_tfidf_similarity()
    test_batch_similarity()
    test_performance_comparison()
    
    print("\n✅ 所有测试完成!")
