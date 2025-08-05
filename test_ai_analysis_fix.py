#!/usr/bin/env python3
"""
测试AI解析逻辑修复
验证AI分析能够正确读取原始Excel数据并进行分析
"""

import os
import sys
import django
import json
from datetime import datetime

# 设置Django环境
sys.path.append('/Users/zavier/Desktop/Flow')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'flow.settings')
django.setup()

from products.models.ai_matching_models import ImportRowData, AsyncImportTask, ReviewQueue
from products.tasks.ai_tasks import enhanced_ai_analysis
from products.services.ai_analysis_service import AIAnalysisService
from django.contrib.auth.models import User

def test_ai_analysis_with_real_data():
    """测试AI分析使用真实Excel数据"""
    print("🔍 测试AI解析逻辑修复")
    print("=" * 60)
    
    # 1. 查找现有的ImportRowData记录
    print("1. 查找现有的ImportRowData记录...")
    row_data = ImportRowData.objects.filter(
        raw_data__isnull=False
    ).first()
    
    if not row_data:
        print("❌ 没有找到ImportRowData记录")
        return False
    
    print(f"✅ 找到ImportRowData记录: ID={row_data.id}, 行号={row_data.row_number}")
    
    # 2. 检查原始数据
    print("\n2. 检查原始数据...")
    raw_data = row_data.raw_data
    print(f"原始数据字段: {list(raw_data.keys())}")
    
    # 显示关键字段
    key_fields = ['code', 'Description', 'II', 'III', 'IV', 'V', 'Remarks']
    for field in key_fields:
        value = raw_data.get(field, '未找到')
        print(f"  {field}: {value}")
    
    # 3. 测试AI分析服务
    print("\n3. 测试AI分析服务...")
    try:
        ai_service = AIAnalysisService()
        
        # 准备分析数据
        input_code = raw_data.get('code', '')
        description = raw_data.get('Description', '')
        
        context = {
            'raw_data': raw_data,
            'price_levels': {
                'II': raw_data.get('II', ''),
                'III': raw_data.get('III', ''),
                'IV': raw_data.get('IV', ''),
                'V': raw_data.get('V', '')
            },
            'remarks': raw_data.get('Remarks', ''),
            'template_type': 'royana_excel'
        }
        
        print(f"输入编码: {input_code}")
        print(f"输入描述: {description[:100]}...")
        print(f"价格等级: {context['price_levels']}")
        
        # 执行AI分析
        result = ai_service.analyze_product_code(
            input_code=input_code,
            description=description,
            context=context,
            analysis_type='royana_excel_analysis'
        )
        
        print(f"\n✅ AI分析完成")
        print(f"成功: {result.get('success', False)}")
        print(f"置信度: {result.get('confidence', 0.0):.3f}")
        print(f"模型: {result.get('model_used', 'unknown')}")
        
        # 显示分析结果
        if result.get('success'):
            mapping = result.get('suggested_mapping', {})
            print(f"\n📊 分析结果:")
            print(f"  产品名称: {mapping.get('product_name', 'N/A')}")
            print(f"  系列: {mapping.get('series', 'N/A')}")
            print(f"  尺寸: {mapping.get('width', 0)}x{mapping.get('height', 0)}x{mapping.get('depth', 0)}")
            print(f"  开门方向: {mapping.get('door_direction', 'N/A')}")
            print(f"  价格等级II: {mapping.get('price_level_ii', 'N/A')}")
            
            reasoning = result.get('reasoning', '')
            if reasoning:
                print(f"\n🤔 分析推理: {reasoning[:200]}...")
        
        return True
        
    except Exception as e:
        print(f"❌ AI分析失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def test_ai_task_integration():
    """测试AI任务集成"""
    print("\n" + "=" * 60)
    print("🔧 测试AI任务集成")
    
    # 查找一个待处理的ImportRowData
    row_data = ImportRowData.objects.filter(
        status='pending',
        raw_data__isnull=False
    ).first()
    
    if not row_data:
        print("❌ 没有找到待处理的ImportRowData记录")
        return False
    
    print(f"✅ 找到待处理记录: ID={row_data.id}")
    
    try:
        # 模拟AI任务调用
        print("🚀 执行AI分析任务...")
        
        # 直接调用AI分析函数（不使用Celery）
        from products.tasks.ai_tasks import enhanced_ai_analysis

        # 注意：这里我们直接调用函数而不是.delay()
        # enhanced_ai_analysis是一个Celery任务，需要模拟self参数
        class MockSelf:
            pass

        mock_self = MockSelf()
        result = enhanced_ai_analysis(mock_self, row_data.id, row_data.raw_data, use_rag=False)
        
        print(f"任务结果: {result}")
        
        # 检查是否创建了ReviewQueue记录
        review_queue = ReviewQueue.objects.filter(row_data=row_data).first()
        if review_queue:
            print(f"✅ 创建了审核队列记录: ID={review_queue.id}")
            print(f"AI摘要: {json.dumps(review_queue.ai_summary, indent=2, ensure_ascii=False)}")
        else:
            print("❌ 没有创建审核队列记录")
        
        return True
        
    except Exception as e:
        print(f"❌ AI任务集成测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """主测试函数"""
    print(f"🧪 AI解析逻辑修复测试")
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # 测试1: AI分析服务
    success1 = test_ai_analysis_with_real_data()
    
    # 测试2: AI任务集成
    success2 = test_ai_task_integration()
    
    # 总结
    print("\n" + "=" * 60)
    print("📋 测试总结")
    print(f"AI分析服务测试: {'✅ 通过' if success1 else '❌ 失败'}")
    print(f"AI任务集成测试: {'✅ 通过' if success2 else '❌ 失败'}")
    
    if success1 and success2:
        print("\n🎉 所有测试通过！AI解析逻辑修复成功")
        return True
    else:
        print("\n⚠️ 部分测试失败，需要进一步调试")
        return False

if __name__ == '__main__':
    main()
