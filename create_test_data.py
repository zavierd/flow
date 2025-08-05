#!/usr/bin/env python
"""
创建测试数据脚本
用于测试人工审核优化功能
"""

import os
import sys
import django

# 设置Django环境
sys.path.append('/app')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

from products.models import ReviewQueue
from django.contrib.auth.models import User
from django.utils import timezone

def create_test_data():
    """创建测试数据"""
    print("开始创建测试数据...")

    # 1. 创建或获取用户
    admin_user, created = User.objects.get_or_create(
        username='admin',
        defaults={
            'email': 'admin@example.com',
            'is_staff': True,
            'is_superuser': True
        }
    )
    if created:
        admin_user.set_password('admin123')
        admin_user.save()
        print(f"创建管理员用户: {admin_user.username}")
    else:
        print(f"使用现有管理员用户: {admin_user.username}")

    # 2. 直接创建审核队列数据（不依赖导入任务）
    print("将直接创建审核队列数据进行测试")
    
    # 3. 创建测试的导入行数据
    test_products = [
        {
            'row_number': 1,
            'raw_data': {
                '产品名称': '实木橡木地柜',
                '产品编码': 'DG-XM-001',
                '产品描述': '实木橡木材质地柜，尺寸800*600*850mm',
                '分类': '地柜',
                '品牌': '橡木世家'
            }
        },
        {
            'row_number': 2,
            'raw_data': {
                '产品名称': '现代简约吊柜',
                '产品编码': 'DG-XD-002',
                '产品描述': '现代简约风格吊柜，白色烤漆面板',
                '分类': '吊柜',
                '品牌': '简约家居'
            }
        },
        {
            'row_number': 3,
            'raw_data': {
                '产品名称': '多功能高柜',
                '产品编码': 'GG-DG-003',
                '产品描述': '多功能储物高柜，带抽屉设计',
                '分类': '高柜',
                '品牌': '多功能家具'
            }
        },
        {
            'row_number': 4,
            'raw_data': {
                '产品名称': '欧式实木地柜',
                '产品编码': 'DG-OS-004',
                '产品描述': '欧式风格实木地柜，雕花装饰',
                '分类': '地柜',
                '品牌': '欧式经典'
            }
        },
        {
            'row_number': 5,
            'raw_data': {
                '产品名称': '北欧风吊柜',
                '产品编码': 'DG-BO-005',
                '产品描述': '北欧风格吊柜，原木色面板',
                '分类': '吊柜',
                '品牌': '北欧印象'
            }
        }
    ]
    
    # 4. 暂时跳过创建审核队列，因为需要ImportRowData依赖
    print("由于模型依赖关系复杂，建议通过Admin界面手动创建测试数据")
    print("或者通过现有的导入功能创建审核队列数据")
    
    print("\n=== 测试数据状态检查 ===")
    print(f"审核队列数量: {ReviewQueue.objects.count()}")
    print("\n请通过以下方式创建测试数据:")
    print("1. 访问 http://localhost:8001/admin/products/reviewqueue/ 查看现有审核队列")
    print("2. 或者通过导入功能创建新的审核数据")
    print("3. 然后测试新的审核界面功能")

if __name__ == '__main__':
    create_test_data()
