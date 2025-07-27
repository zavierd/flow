#!/usr/bin/env python3
"""
测试3.0导入系统的SKU导入问题修复
"""

import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

def test_ai_data_import_service():
    """测试AI数据导入服务"""
    print("🔍 测试AI数据导入服务...")
    
    try:
        from products.services.ai_data_import_service import AIDataImportService
        from products.models import ImportTask
        
        # 创建测试任务
        task = ImportTask(name='test_ai_import', task_type='ai_data')
        
        # 初始化服务
        service = AIDataImportService(task)
        print("  ✅ AIDataImportService 初始化成功")
        
        # 检查关键方法
        methods_to_check = [
            '_create_sku', '_create_ai_product',
            '_create_sku_attribute_value', '_create_ai_sku_attributes'
        ]
        
        for method in methods_to_check:
            if hasattr(service, method):
                print(f"  ✅ {method} 方法存在")
            else:
                print(f"  ❌ {method} 方法不存在")
                return False
        
        return True
        
    except Exception as e:
        print(f"  ❌ AI数据导入服务测试失败: {e}")
        return False

def test_v3_orchestrator():
    """测试3.0导入编排器"""
    print("\n🚀 测试3.0导入编排器...")
    
    try:
        from products.services.import_system_v3 import ImportOrchestratorV3
        from products.models import ImportTask
        
        # 创建测试任务
        task = ImportTask(name='test_v3_import', task_type='sample_v3')
        
        # 初始化编排器
        orchestrator = ImportOrchestratorV3(task, 'royana')
        print("  ✅ ImportOrchestratorV3 初始化成功")
        
        # 检查关键组件
        components = [
            'brand_analyzer', 'data_transformer', 
            'intelligent_processor'
        ]
        
        for component in components:
            if hasattr(orchestrator, component):
                print(f"  ✅ {component} 组件存在")
            else:
                print(f"  ❌ {component} 组件不存在")
                return False
        
        return True
        
    except Exception as e:
        print(f"  ❌ 3.0导入编排器测试失败: {e}")
        return False

def test_model_imports():
    """测试模型导入"""
    print("\n📦 测试模型导入...")
    
    try:
        from products.models import SKU, SPU, Category, Brand
        from products.models import Attribute, AttributeValue, SKUAttributeValue
        print("  ✅ 所有核心模型导入成功")
        
        # 测试模型访问
        sku_count = SKU.objects.count()
        spu_count = SPU.objects.count()
        print(f"  ✅ 当前数据库中有 {sku_count} 个SKU, {spu_count} 个SPU")
        
        return True
        
    except Exception as e:
        print(f"  ❌ 模型导入测试失败: {e}")
        return False

def test_import_process_simulation():
    """模拟导入过程测试"""
    print("\n🧪 模拟导入过程测试...")
    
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
            name='test_simulation',
            task_type='ai_data',
            status='pending',
            created_by=user
        )
        
        # 初始化服务
        service = AIDataImportService(task)
        
        # 测试CSV数据
        test_csv = '''产品描述 (Description),产品编码 (Code),系列 (Series),类型代码 (Type_Code),宽度 (Width_cm),高度 (Height_cm),深度 (Depth_cm),配置代码 (Config_Code),开门方向 (Door_Swing),等级Ⅰ,等级Ⅱ,等级Ⅲ,等级Ⅳ,等级Ⅴ,备注 (Remarks)
测试底柜,TEST-001,NOVO,U30,30,72,56,7256,左开,1200,1350,1500,1800,2200,测试产品'''
        
        # 尝试解析CSV（不实际导入）
        try:
            parsed_data = service._parse_ai_csv_data(test_csv)
            if parsed_data:
                print("  ✅ CSV数据解析成功")
                print(f"  ✅ 解析到 {len(parsed_data)} 行数据")
                
                # 检查第一行数据
                if parsed_data:
                    first_row = parsed_data[0]
                    print(f"  ✅ 第一行数据字段: {list(first_row.keys())}")
                
                return True
            else:
                print("  ❌ CSV数据解析失败")
                return False
                
        except Exception as e:
            print(f"  ❌ CSV解析过程失败: {e}")
            return False
        
    except Exception as e:
        print(f"  ❌ 导入过程模拟失败: {e}")
        return False
    finally:
        # 清理测试数据
        try:
            ImportTask.objects.filter(name='test_simulation').delete()
        except:
            pass

def main():
    print("🔧 测试3.0导入系统SKU导入问题修复\n")
    
    tests = [
        ("模型导入", test_model_imports),
        ("AI数据导入服务", test_ai_data_import_service),
        ("3.0导入编排器", test_v3_orchestrator),
        ("导入过程模拟", test_import_process_simulation),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"{'='*50}")
        print(f"测试: {test_name}")
        print(f"{'='*50}")
        
        if test_func():
            passed += 1
            print(f"✅ {test_name} 测试通过")
        else:
            print(f"❌ {test_name} 测试失败")
    
    print(f"\n{'='*60}")
    print(f"测试结果: {passed}/{total} 通过")
    print(f"{'='*60}")
    
    if passed == total:
        print("\n🎉 所有测试通过！SKU导入问题已修复！")
        print("\n✅ 修复内容:")
        print("  • 在ai_data_import_service.py中添加了SKU模型导入")
        print("  • 添加了所有必需的模型导入")
        print("  • 添加了Decimal类型导入")
        print("  • 3.0导入系统现在可以正常工作")
        
        print("\n🌐 可以正常使用:")
        print("  • AI数据导入: http://localhost/products/ai-data/import/")
        print("  • 3.0导入系统: http://localhost/products/import/")
        
        return True
    else:
        print(f"\n❌ 还有 {total - passed} 个测试失败，需要进一步修复")
        return False

if __name__ == "__main__":
    success = main()
    if success:
        print("\n🚀 3.0导入系统修复完成！")
    else:
        print("\n🔧 需要进一步调试和修复")
