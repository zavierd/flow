#!/usr/bin/env python3
"""
调试导入错误
"""

import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

def debug_ai_import_service():
    """调试AI导入服务的具体错误"""
    print("🔍 调试AI导入服务...")
    
    try:
        from products.services.ai_data_import_service import AIDataImportService
        from products.models import ImportTask
        from django.contrib.auth.models import User
        
        # 获取或创建测试用户
        user, created = User.objects.get_or_create(
            username='test_user',
            defaults={'email': 'test@example.com'}
        )
        
        # 创建测试任务
        task = ImportTask.objects.create(
            name='debug_import_errors',
            task_type='ai_data',
            status='pending',
            created_by=user
        )
        
        # 初始化导入服务
        service = AIDataImportService(task)
        print("  ✅ AI导入服务初始化成功")
        
        # 简化的测试数据
        test_csv = '''产品描述 (Description),产品编码 (Code),系列 (Series),类型代码 (Type_Code),宽度 (Width_cm),高度 (Height_cm),深度 (Depth_cm),配置代码 (Config_Code),开门方向 (Door_Swing),等级Ⅰ,等级Ⅱ,等级Ⅲ,等级Ⅳ,等级Ⅴ,备注 (Remarks)
自弹单门墙柜,L-W30-120-L/R,NOVO,U30,30,120,35,7256,左开,5680,6040,6380,7290,8230,二块可调节隔板'''
        
        # 执行导入
        result = service.process_ai_data_import(test_csv)
        
        print(f"  📊 导入结果:")
        print(f"    成功: {result.get('success', False)}")
        print(f"    总行数: {result.get('total_rows', 0)}")
        print(f"    成功行数: {result.get('success_rows', 0)}")
        print(f"    错误行数: {result.get('error_rows', 0)}")
        print(f"    消息: {result.get('message', 'N/A')}")
        
        # 检查错误详情
        if result.get('error_rows', 0) > 0:
            print(f"  ❌ 检查导入错误...")
            
            # 查看任务的错误记录
            from products.models import ImportError
            errors = ImportError.objects.filter(task=task)
            
            print(f"    错误记录数: {errors.count()}")
            for error in errors[:5]:  # 只显示前5个错误
                print(f"    行 {error.row_number}: {error.field_name}")
                print(f"      错误: {error.error_message}")
                if hasattr(error, 'row_data') and error.row_data:
                    print(f"      数据: {error.row_data[:100]}...")
        
        # 清理测试数据
        task.delete()
        
        return result.get('success', False)
        
    except Exception as e:
        print(f"  ❌ AI导入服务调试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def debug_single_product_creation():
    """调试单个产品创建过程"""
    print("\n🔧 调试单个产品创建...")
    
    try:
        from products.services.ai_data_import_service import AIDataImportService
        from products.models import ImportTask, Brand, Category
        from django.contrib.auth.models import User
        
        # 获取或创建测试用户
        user, created = User.objects.get_or_create(
            username='test_user',
            defaults={'email': 'test@example.com'}
        )
        
        # 创建测试任务
        task = ImportTask.objects.create(
            name='debug_single_product',
            task_type='ai_data',
            status='pending',
            created_by=user
        )
        
        # 初始化导入服务
        service = AIDataImportService(task)
        
        # 确保品牌存在
        brand, created = Brand.objects.get_or_create(
            name='ROYANA',
            defaults={'code': 'royana', 'description': '罗亚纳整木定制'}
        )
        print(f"  ✅ 品牌: {brand.name} (ID: {brand.id})")
        
        # 确保分类存在
        category, created = Category.objects.get_or_create(
            name='墙柜',
            defaults={'code': 'wall_cabinet', 'description': '墙柜类产品'}
        )
        print(f"  ✅ 分类: {category.name} (ID: {category.id})")
        
        # 测试单行数据处理 - 使用正确的字段名
        test_row = {
            '产品编码 (Code)': 'L-W30-120-L/R',
            '产品描述_处理': '自弹单门墙柜',
            '系列': 'NOVO',
            '类型代码': 'U30',
            '宽度': '30',
            '高度': '120',
            '深度': '35',
            '配置代码': '7256',
            '开门方向': '左开',
            '等级Ⅰ': '5680',
            '等级Ⅱ': '6040',
            '等级Ⅲ': '6380',
            '等级Ⅳ': '7290',
            '等级Ⅴ': '8230',
            '备注': '二块可调节隔板'
        }
        
        print(f"  📋 测试数据: {test_row['产品编码 (Code)']}")
        
        # 尝试处理单行数据
        try:
            result = service._process_ai_data_row(test_row, 1)
            print(f"  ✅ 单行处理结果: {result}")
        except Exception as e:
            print(f"  ❌ 单行处理失败: {e}")
            import traceback
            traceback.print_exc()
        
        # 清理测试数据
        task.delete()
        
        return True
        
    except Exception as e:
        print(f"  ❌ 单个产品创建调试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def check_database_constraints():
    """检查数据库约束"""
    print("\n🗄️ 检查数据库约束...")
    
    try:
        from products.models import Brand, Category, SPU, SKU
        
        # 检查品牌
        brands = Brand.objects.all()
        print(f"  📊 品牌数量: {brands.count()}")
        
        # 检查分类
        categories = Category.objects.all()
        print(f"  📊 分类数量: {categories.count()}")
        
        # 检查SPU
        spus = SPU.objects.all()
        print(f"  📊 SPU数量: {spus.count()}")
        
        # 检查SKU
        skus = SKU.objects.all()
        print(f"  📊 SKU数量: {skus.count()}")
        
        # 检查最近的导入任务
        from products.models import ImportTask
        recent_tasks = ImportTask.objects.order_by('-created_at')[:5]
        print(f"  📊 最近导入任务:")
        for task in recent_tasks:
            print(f"    {task.name} - {task.status} ({task.created_at})")
        
        return True
        
    except Exception as e:
        print(f"  ❌ 数据库约束检查失败: {e}")
        return False

def main():
    print("🔧 导入错误调试\n")
    
    tests = [
        ("数据库约束检查", check_database_constraints),
        ("单个产品创建调试", debug_single_product_creation),
        ("AI导入服务调试", debug_ai_import_service),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"{'='*50}")
        print(f"调试: {test_name}")
        print(f"{'='*50}")
        
        if test_func():
            passed += 1
            print(f"✅ {test_name} 调试完成")
        else:
            print(f"❌ {test_name} 调试失败")
    
    print(f"\n{'='*60}")
    print(f"调试结果: {passed}/{total} 完成")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
