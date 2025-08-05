#!/usr/bin/env python
"""
AI分析器诊断脚本
用于检查AI分析器的配置和功能状态
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'flow.settings')
django.setup()

def test_openai_import():
    """测试OpenAI库导入"""
    print("=== 测试OpenAI库导入 ===")
    try:
        import openai
        print(f"✅ OpenAI库导入成功，版本: {openai.__version__}")
        
        from openai import OpenAI
        print("✅ OpenAI客户端类导入成功")
        return True
    except ImportError as e:
        print(f"❌ OpenAI库导入失败: {e}")
        return False

def test_deepseek_config():
    """测试DeepSeek配置"""
    print("\n=== 测试DeepSeek配置 ===")
    from django.conf import settings
    
    api_key = getattr(settings, 'DEEPSEEK_API_KEY', None)
    if api_key:
        print(f"✅ DEEPSEEK_API_KEY已配置 (长度: {len(api_key)})")
        # 不显示完整的API密钥，只显示前后几位
        masked_key = api_key[:8] + "..." + api_key[-4:] if len(api_key) > 12 else "***"
        print(f"   密钥: {masked_key}")
        return True
    else:
        print("❌ DEEPSEEK_API_KEY未配置")
        return False

def test_ai_analyzer_init():
    """测试AI分析器初始化"""
    print("\n=== 测试AI分析器初始化 ===")
    try:
        from products.services.import_system_v3.ai_product_analyzer import AIProductAnalyzer
        
        analyzer = AIProductAnalyzer('royana')
        print(f"✅ AI分析器初始化成功")
        print(f"   品牌代码: {analyzer.brand_code}")
        print(f"   客户端状态: {'已初始化' if analyzer.client else '未初始化'}")
        print(f"   备用模式: {getattr(analyzer, 'fallback_mode', '未知')}")
        
        return analyzer
    except Exception as e:
        print(f"❌ AI分析器初始化失败: {e}")
        return None

def test_simple_analysis(analyzer):
    """测试简单的产品分析"""
    print("\n=== 测试简单产品分析 ===")
    if not analyzer:
        print("❌ 分析器未初始化，跳过测试")
        return
    
    test_product = {
        'code': 'N-U30-7256-L/R',
        'Description': '单门底柜1 door base unitH.720 D.560'
    }
    
    print(f"测试产品: {test_product}")
    
    try:
        result = analyzer.analyze_single_product(test_product)
        
        print("✅ 产品分析完成")
        print(f"   AI置信度: {result.get('_ai_confidence', 'N/A')}")
        print(f"   AI分析状态: {result.get('_ai_analyzed', 'N/A')}")
        print(f"   服务状态: {result.get('_service_status', 'N/A')}")
        
        if '_ai_analysis_result' in result:
            ai_result = result['_ai_analysis_result']
            print(f"   产品名称: {ai_result.get('产品描述', 'N/A')}")
            print(f"   尺寸: {ai_result.get('宽度', 0)}x{ai_result.get('深度', 0)}x{ai_result.get('高度', 0)}")
            print(f"   系列: {ai_result.get('系列', 'N/A')}")
        
        return result
    except Exception as e:
        print(f"❌ 产品分析失败: {e}")
        return None

def test_deepseek_connection(analyzer):
    """测试DeepSeek连接"""
    print("\n=== 测试DeepSeek连接 ===")
    if not analyzer or not analyzer.client:
        print("❌ AI客户端未初始化，跳过连接测试")
        return
    
    try:
        # 尝试一个简单的API调用
        prompt = "请回答：1+1等于几？"
        response = analyzer._call_deepseek_api(prompt)
        print("✅ DeepSeek API连接成功")
        print(f"   响应: {response[:100]}...")
        return True
    except Exception as e:
        print(f"❌ DeepSeek API连接失败: {e}")
        return False

def main():
    """主函数"""
    print("🔍 AI分析器诊断开始")
    print("=" * 50)
    
    # 1. 测试OpenAI库导入
    openai_ok = test_openai_import()
    
    # 2. 测试DeepSeek配置
    config_ok = test_deepseek_config()
    
    # 3. 测试AI分析器初始化
    analyzer = test_ai_analyzer_init()
    
    # 4. 测试简单分析
    analysis_result = test_simple_analysis(analyzer)
    
    # 5. 测试DeepSeek连接（如果配置正确）
    if openai_ok and config_ok and analyzer and analyzer.client:
        connection_ok = test_deepseek_connection(analyzer)
    else:
        print("\n=== 跳过DeepSeek连接测试 ===")
        print("❌ 前置条件不满足")
        connection_ok = False
    
    # 总结
    print("\n" + "=" * 50)
    print("🎯 诊断总结")
    print(f"OpenAI库: {'✅' if openai_ok else '❌'}")
    print(f"DeepSeek配置: {'✅' if config_ok else '❌'}")
    print(f"分析器初始化: {'✅' if analyzer else '❌'}")
    print(f"产品分析: {'✅' if analysis_result else '❌'}")
    print(f"API连接: {'✅' if connection_ok else '❌'}")
    
    if analysis_result:
        confidence = analysis_result.get('_ai_confidence', 0)
        print(f"\n🎯 当前AI置信度: {confidence}")
        if confidence == 0.0:
            print("⚠️  置信度为0.0，可能使用了备用分析器")
        elif confidence > 0.7:
            print("✅ 置信度良好，AI分析正常工作")
        else:
            print("⚠️  置信度偏低，可能存在配置问题")

if __name__ == "__main__":
    main()
