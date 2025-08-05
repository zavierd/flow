#!/usr/bin/env python
"""
测试AI分析器是否正常工作
"""

import os
import sys
import django

# 设置Django环境
sys.path.append('/Users/zavier/Desktop/Flow')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

from products.services.import_system_v3.ai_product_analyzer import AIProductAnalyzer

def test_ai_analyzer():
    """测试AI分析器"""
    print("🔧 测试AI分析器初始化...")
    
    # 检查环境变量
    deepseek_key = os.getenv('DEEPSEEK_API_KEY')
    print(f"DEEPSEEK_API_KEY: {'已设置' if deepseek_key else '未设置'}")
    if deepseek_key:
        print(f"API Key前缀: {deepseek_key[:10]}...")
    
    # 初始化AI分析器
    try:
        analyzer = AIProductAnalyzer('royana')
        print(f"✅ AI分析器初始化成功")
        print(f"客户端状态: {'已初始化' if analyzer.client else '未初始化'}")
        
        if not analyzer.client:
            print("❌ AI客户端未初始化，检查原因...")
            return False
            
        # 测试单个产品分析
        test_product = {
            'code': 'N-U30-7256-L/R',
            'Description': 'ROYANA整木定制 NOVO系列地柜'
        }
        
        print(f"\n🧪 测试产品分析: {test_product['code']}")
        result = analyzer.analyze_single_product(test_product, force_ai_analysis=True)
        
        print(f"✅ 分析完成")
        print(f"分析路径: {result.get('_analysis_path', 'N/A')}")
        print(f"需要审核: {result.get('_requires_review', False)}")
        print(f"AI置信度: {result.get('_ai_confidence', 'N/A')}")
        
        return True
        
    except Exception as e:
        print(f"❌ AI分析器测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    test_ai_analyzer()
