#!/usr/bin/env python3
"""
测试优化后的AI导入系统
验证批量相似性分析和AI请求优化效果
"""

import os
import sys
import django
import time
from datetime import datetime

# 设置Django环境
sys.path.append('/Users/zavier/Desktop/Flow')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

from products.models import ImportTask
from products.services.ai_data_import_service_v3 import AIDataImportServiceV3

def test_optimized_import():
    """测试优化后的导入功能"""
    
    # 测试数据：包含相似产品的柜体数据
    test_data = """
| Description | code | Ⅱ | Ⅲ | Ⅳ | Ⅴ | Remarks |
|-------------|------|----|----|----|----|---------|
| 单门底柜 1 door base unit H.720 D.560 | N-U30-7256-L/R | 3730 | 3970 | 4180 | 4810 | 一块可调节隔板 |
| 单门底柜 1 door base unit H.720 D.560 | N-U45-7256-L/R | 4280 | 4560 | 4870 | 5600 | 一块可调节隔板 |
| 单门底柜 1 door base unit H.720 D.560 | N-U50-7256-L/R | 4480 | 4770 | 5120 | 5890 | 一块可调节隔板 |
| 单门底柜 1 door base unit H.720 D.560 | N-U60-7256-L/R | 4990 | 5310 | 5750 | 6620 | 一块可调节隔板 |
| 双门底柜 2 door base unit H.720 D.560 | N-U90-7256-L/R | 6200 | 6600 | 7100 | 8200 | 两块可调节隔板 |
| 双门底柜 2 door base unit H.720 D.560 | N-U120-7256-L/R | 7800 | 8300 | 8900 | 10200 | 两块可调节隔板 |
| 三门底柜 3 door base unit H.720 D.560 | N-U135-7256-L/R | 8500 | 9100 | 9800 | 11300 | 三块可调节隔板 |
| 三门底柜 3 door base unit H.720 D.560 | N-U150-7256-L/R | 9200 | 9800 | 10500 | 12100 | 三块可调节隔板 |
"""

    print("🚀 开始测试优化后的AI导入系统")
    print("=" * 60)
    
    try:
        # 创建导入任务
        task = ImportTask.objects.create(
            name=f"优化测试_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            status='pending',
            created_by_id=1  # 假设存在ID为1的用户
        )
        
        print(f"📋 创建导入任务: {task.name} (ID: {task.id})")
        
        # 初始化导入服务
        import_service = AIDataImportServiceV3(task, 'royana')
        
        print("🤖 开始处理样本册数据...")
        start_time = time.time()
        
        # 执行导入
        result = import_service.process_sample_data_import(test_data)
        
        end_time = time.time()
        processing_time = end_time - start_time
        
        print(f"⏱️ 处理时间: {processing_time:.2f} 秒")
        print("=" * 60)
        
        # 分析结果
        if result.get('success'):
            print("✅ 导入成功!")
            
            # 显示统计信息
            stats = result.get('stats', {})
            print(f"📊 统计信息:")
            print(f"   - 总行数: {stats.get('total_rows', 0)}")
            print(f"   - 导入行数: {stats.get('imported_rows', 0)}")
            print(f"   - 错误行数: {stats.get('error_rows', 0)}")
            
            # 显示处理摘要
            process_summary = result.get('process_summary', {})
            if process_summary:
                print(f"📋 处理摘要:")
                for step in process_summary.get('steps', [])[:10]:  # 显示前10个步骤
                    print(f"   - {step.get('title', '')}: {step.get('message', '')}")
            
            # 查找AI优化信息
            all_steps = process_summary.get('steps', [])
            for step in all_steps:
                if 'AI请求优化率' in step.get('message', ''):
                    print(f"🎯 {step.get('message', '')}")
                    break
            
            # 显示导入结果
            import_result = result.get('import_result', {})
            if import_result:
                print(f"📈 导入结果:")
                print(f"   - 消息: {import_result.get('message', '')}")
                if 'review_result' in import_result:
                    review_result = import_result['review_result']
                    print(f"   - 待审核数量: {review_result.get('pending_count', 0)}")
                    print(f"   - 直接通过数量: {review_result.get('approved_count', 0)}")
            
        else:
            print("❌ 导入失败!")
            print(f"错误信息: {result.get('error', '未知错误')}")
            
    except Exception as e:
        print(f"❌ 测试过程中出现异常: {e}")
        import traceback
        traceback.print_exc()
    
    print("=" * 60)
    print("🏁 测试完成")

if __name__ == "__main__":
    test_optimized_import()
