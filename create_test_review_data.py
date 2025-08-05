#!/usr/bin/env python3
"""
创建测试审核数据

用于测试增强的审核提交功能
"""

import os
import sys
import django

# 设置Django环境
sys.path.append('/Users/zavier/Desktop/Flow')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

from django.contrib.auth.models import User
from products.models import (
    AsyncImportTask, ImportRowData, ReviewQueue,
    Category, Brand
)
from django.utils import timezone
import json

def create_test_data():
    """创建测试数据"""
    print("🚀 开始创建测试审核数据...")
    
    # 创建测试用户
    user, created = User.objects.get_or_create(
        username='test_reviewer',
        defaults={
            'email': 'test@example.com',
            'is_staff': True,
            'is_superuser': True
        }
    )
    if created:
        user.set_password('admin123')
        user.save()
        print(f"✅ 创建测试用户: {user.username}")
    else:
        print(f"✅ 使用现有用户: {user.username}")
    
    # 创建测试分类和品牌
    category, _ = Category.objects.get_or_create(
        name='底柜',
        defaults={'description': '测试分类', 'is_active': True}
    )
    
    brand, _ = Brand.objects.get_or_create(
        name='NOVO',
        defaults={'description': '测试品牌', 'is_active': True}
    )
    
    # 创建异步导入任务
    task, created = AsyncImportTask.objects.get_or_create(
        name='测试审核数据导入',
        defaults={
            'status': 'completed',
            'total_rows': 3,
            'processed_rows': 3,
            'success_rows': 3,
            'created_by': user
        }
    )
    if created:
        print(f"✅ 创建导入任务: {task.name}")
    
    # 创建测试数据
    test_products = [
        {
            'row_number': 1,
            'raw_data': {
                '产品编码': 'N-U30-7256-L',
                '产品描述': 'NOVO系列单门底柜 左开门 30cm宽',
                '产品系列': 'NOVO',
                '类型代码': 'U30',
                '宽度': '30',
                '高度': '72',
                '深度': '56',
                '开门方向': '左开门',
                '备注': '标准底柜'
            },
            'ai_analysis': {
                '产品名称': 'NOVO系列单门底柜',
                '产品编码': 'N-U30-7256-L',
                '产品系列': 'NOVO',
                '类型代码': 'U30',
                '宽度': 30,
                '高度': 72,
                '深度': 56,
                '开门方向': '左开门'
            },
            'ai_summary': {
                'product_code': 'N-U30-7256-L',
                'confidence': 95.5,
                'analysis_path': 'ai_enhanced',
                'service_status': 'completed',
                'review_reason': '需要人工确认产品信息'
            }
        },
        {
            'row_number': 2,
            'raw_data': {
                '产品编码': 'N-U30-7256-R',
                '产品描述': 'NOVO系列单门底柜 右开门 30cm宽',
                '产品系列': 'NOVO',
                '类型代码': 'U30',
                '宽度': '30',
                '高度': '72',
                '深度': '56',
                '开门方向': '右开门',
                '备注': '标准底柜'
            },
            'ai_analysis': {
                '产品名称': 'NOVO系列单门底柜',
                '产品编码': 'N-U30-7256-R',
                '产品系列': 'NOVO',
                '类型代码': 'U30',
                '宽度': 30,
                '高度': 72,
                '深度': 56,
                '开门方向': '右开门'
            },
            'ai_summary': {
                'product_code': 'N-U30-7256-R',
                'confidence': 93.2,
                'analysis_path': 'ai_enhanced',
                'service_status': 'completed',
                'review_reason': '需要人工确认产品信息'
            }
        },
        {
            'row_number': 3,
            'raw_data': {
                '产品编码': 'N-U35-7256-L/R',
                '产品描述': 'NOVO系列单门底柜 35cm宽 双开门',
                '产品系列': 'NOVO',
                '类型代码': 'U35',
                '宽度': '35',
                '高度': '72',
                '深度': '56',
                '开门方向': '左右开门',
                '备注': '宽版底柜'
            },
            'ai_analysis': {
                '产品名称': 'NOVO系列单门底柜',
                '产品编码': 'N-U35-7256-L/R',
                '产品系列': 'NOVO',
                '类型代码': 'U35',
                '宽度': 35,
                '高度': 72,
                '深度': 56,
                '开门方向': '左右开门'
            },
            'ai_summary': {
                'product_code': 'N-U35-7256-L/R',
                'confidence': 87.8,
                'analysis_path': 'ai_enhanced',
                'service_status': 'completed',
                'review_reason': '需要人工确认产品信息'
            }
        }
    ]
    
    # 创建导入行数据和审核队列
    for product_data in test_products:
        # 创建导入行数据
        row_data, created = ImportRowData.objects.get_or_create(
            task=task,
            row_number=product_data['row_number'],
            defaults={
                'status': 'waiting_review',
                'raw_data': product_data['raw_data'],
                'ai_analysis': product_data['ai_analysis']
            }
        )
        
        if created:
            print(f"✅ 创建行数据: 第{product_data['row_number']}行")
        
        # 创建审核队列
        review, created = ReviewQueue.objects.get_or_create(
            row_data=row_data,
            defaults={
                'priority': 'normal',
                'queue_status': 'pending',
                'ai_summary': product_data['ai_summary'],
                'suggested_action': 'review',
                'estimated_time': 5
            }
        )
        
        if created:
            print(f"✅ 创建审核队列: {product_data['ai_summary']['product_code']}")
    
    print("\n📊 测试数据创建完成！")
    print(f"导入任务数量: {AsyncImportTask.objects.count()}")
    print(f"导入行数据数量: {ImportRowData.objects.count()}")
    print(f"审核队列数量: {ReviewQueue.objects.count()}")
    
    # 显示审核队列信息
    print("\n📋 审核队列列表:")
    for review in ReviewQueue.objects.all():
        print(f"  - ID: {review.id}, 产品编码: {review.ai_summary.get('product_code', 'N/A')}, 状态: {review.queue_status}")
    
    print("\n🎯 可以开始测试审核提交功能了！")
    print("访问: http://localhost:8000/admin/products/reviewqueue/")

if __name__ == '__main__':
    create_test_data()
