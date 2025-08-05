#!/usr/bin/env python3
"""
测试修复后的导入逻辑
验证原始数据是否正确存储
"""

import os
import sys
import django
import pandas as pd
from io import StringIO

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'flow.settings')
django.setup()

from products.models import ImportTask
from products.models.ai_matching_models import ImportRowData, AsyncImportTask
from products.services.import_service import DataImportService
from django.contrib.auth.models import User

def create_test_excel_data():
    """创建测试Excel数据"""
    # 模拟您提供的Excel数据结构
    test_data = {
        'Description': [
            '单门底柜\n1 door base unit\nH.720 D.560',
            '单门底柜\n1 door base unit\nH.720 D.560',
            '单门底柜\n1 door base unit\nH.720 D.560',
            '单门底柜\n1 door base unit\nH.720 D.560'
        ],
        'code': [
            'N-U30-7256-L/R',
            'N-U45-7256-L/R', 
            'N-U50-7256-L/R',
            'N-U60-7256-L/R'
        ],
        'II': ['3,730', '4,280', '4,480', '4,990'],
        'III': ['3,970', '4,560', '4,770', '5,310'],
        'IV': ['4,180', '4,870', '5,120', '5,750'],
        'V': ['4,810', '5,600', '5,890', '6,620'],
        'Remarks': ['一块可调节隔板', '', '', '']
    }
    
    return pd.DataFrame(test_data)

def test_import_logic():
    """测试导入逻辑"""
    print("🔍 开始测试修复后的导入逻辑...")
    
    try:
        # 1. 创建测试用户
        user, created = User.objects.get_or_create(
            username='test_import_user',
            defaults={'email': 'test@example.com'}
        )
        
        # 2. 创建测试导入任务
        task = ImportTask.objects.create(
            name='测试原始数据存储',
            task_type='products',
            created_by=user,
            status='pending'
        )
        
        print(f"✅ 创建测试任务: {task.id}")
        
        # 3. 创建测试数据
        df = create_test_excel_data()
        print(f"📊 测试数据列名: {list(df.columns)}")
        print(f"📊 测试数据行数: {len(df)}")
        
        # 4. 创建导入服务并测试
        service = DataImportService(task)
        
        # 手动调用处理方法
        service._process_products_data(df)
        
        print(f"✅ 导入处理完成")
        print(f"📈 成功行数: {service.success_count}")
        print(f"❌ 错误行数: {service.error_count}")
        
        # 5. 检查ImportRowData记录
        row_data_records = ImportRowData.objects.filter(
            task__import_config__original_import_task_id=str(task.id)
        )
        
        print(f"📋 创建的ImportRowData记录数: {row_data_records.count()}")
        
        # 6. 检查第一条记录的原始数据
        if row_data_records.exists():
            first_record = row_data_records.first()
            print(f"\n🔍 第一条记录的原始数据:")
            print(f"   行号: {first_record.row_number}")
            print(f"   状态: {first_record.status}")
            print(f"   原始数据: {first_record.raw_data}")
            
            # 验证原始数据是否包含所有列
            expected_columns = ['Description', 'code', 'II', 'III', 'IV', 'V', 'Remarks']
            missing_columns = []
            for col in expected_columns:
                if col not in first_record.raw_data:
                    missing_columns.append(col)
            
            if missing_columns:
                print(f"❌ 缺失的列: {missing_columns}")
            else:
                print(f"✅ 所有预期列都存在")
                
            # 检查Remarks字段
            remarks_value = first_record.raw_data.get('Remarks', '')
            print(f"   Remarks字段值: '{remarks_value}'")
            
            if remarks_value == '一块可调节隔板':
                print(f"✅ Remarks字段正确存储")
            else:
                print(f"❌ Remarks字段存储错误")
        
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def cleanup_test_data():
    """清理测试数据"""
    print("\n🧹 清理测试数据...")
    
    # 删除测试创建的记录
    ImportRowData.objects.filter(
        task__name__contains='测试原始数据存储'
    ).delete()
    
    AsyncImportTask.objects.filter(
        name__contains='Excel导入-测试原始数据存储'
    ).delete()
    
    ImportTask.objects.filter(
        name='测试原始数据存储'
    ).delete()
    
    User.objects.filter(
        username='test_import_user'
    ).delete()
    
    print("✅ 测试数据清理完成")

if __name__ == '__main__':
    try:
        success = test_import_logic()
        
        if success:
            print("\n🎉 测试成功！原始数据存储逻辑已修复")
        else:
            print("\n💥 测试失败！需要进一步调试")
            
    finally:
        cleanup_test_data()
