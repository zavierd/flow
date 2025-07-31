#!/usr/bin/env python3
"""
测试导入日志功能的脚本
演示如何查看每条数据的详细处理过程
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

from products.services.import_system_v3.data_process_logger import get_data_logger

def test_data_processing_logs():
    """测试数据处理日志功能"""
    
    # 创建测试日志记录器
    logger = get_data_logger("test_task_123")
    
    print("🚀 开始测试数据处理日志功能...")
    print("=" * 80)
    
    # 模拟处理几条数据
    test_data = [
        {
            "产品编码": "RY-001",
            "产品名称": "罗亚纳实木门",
            "规格": "2000*800*40",
            "材质": "橡木",
            "颜色": "原木色"
        },
        {
            "产品编码": "RY-002", 
            "产品名称": "罗亚纳衣柜",
            "规格": "2400*600*2200",
            "材质": "实木颗粒板",
            "颜色": "白色"
        },
        {
            "产品编码": "RY-003",
            "产品名称": "罗亚纳书桌",
            "规格": "1200*600*750",
            "材质": "实木",
            "颜色": "胡桃木色"
        }
    ]
    
    for i, data in enumerate(test_data):
        # 记录行处理开始
        logger.log_row_start(i, data)
        
        # 模拟解析步骤
        logger.log_parsing_step(
            "字段标准化",
            data,
            {**data, "_normalized": True},
            success=True
        )
        
        # 模拟AI分析
        ai_result = {
            "category": "家具",
            "attributes": {
                "材质": data.get("材质", "未知"),
                "颜色": data.get("颜色", "未知"),
                "尺寸": data.get("规格", "未知")
            },
            "confidence": 0.95
        }
        
        logger.log_ai_analysis(
            data["产品编码"],
            data,
            ai_result
        )
        
        # 模拟属性处理
        processing_result = {
            "learning_result": {
                "total_discovered": 1,
                "new_attributes": {
                    "表面处理": {
                        "description": "产品表面处理工艺",
                        "confidence": 0.8
                    }
                }
            },
            "auto_update_applied": True
        }
        
        logger.log_attribute_processing(
            data["产品编码"],
            data,
            processing_result
        )
        
        # 模拟尺寸提取
        dimensions = {
            "dimensions": {
                "width": 800,
                "height": 2000,
                "depth": 40
            }
        }
        
        extraction_details = {
            "confidence": 0.9,
            "sources": ["产品规格字段", "正则表达式匹配"]
        }
        
        logger.log_dimension_extraction(
            data["产品编码"],
            data.get("规格", ""),
            dimensions,
            extraction_details
        )
        
        # 模拟数据转换
        transformed_data = {
            "code": data["产品编码"],
            "name": data["产品名称"],
            "material": data["材质"],
            "color": data["颜色"],
            "dimensions": data["规格"]
        }
        
        field_mappings = {
            "产品编码": "code",
            "产品名称": "name", 
            "材质": "material",
            "颜色": "color",
            "规格": "dimensions"
        }
        
        logger.log_data_transformation(
            data["产品编码"],
            data,
            transformed_data,
            field_mappings
        )
        
        # 模拟数据库操作
        logger.log_database_operation(
            data["产品编码"],
            "INSERT",
            "products_spu",
            transformed_data,
            success=True
        )
        
        # 记录行处理完成
        logger.log_row_complete(
            i,
            success=True,
            final_data=transformed_data
        )
    
    # 记录批处理摘要
    logger.log_batch_summary(
        total_rows=len(test_data),
        success_count=len(test_data),
        error_count=0,
        processing_time=2.5
    )
    
    print("\n✅ 测试完成！")
    print("\n📋 查看日志的方法:")
    print("1. 控制台输出：上面显示的就是实时日志")
    print("2. 日志文件：logs/import_detail.log 和 logs/data_processing.log")
    print("3. 管理命令：python manage.py view_import_logs")
    print("4. 实时跟踪：python manage.py view_import_logs --follow")
    print("5. 搜索日志：python manage.py view_import_logs --search 'RY-001'")
    print("6. 任务过滤：python manage.py view_import_logs --task-id 'test_task_123'")

if __name__ == "__main__":
    test_data_processing_logs()
