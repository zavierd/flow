#!/usr/bin/env python3
"""
测试导入修复
"""

import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

def test_intelligent_processor():
    """测试智能属性处理器修复"""
    print("🔧 测试智能属性处理器修复...")
    
    try:
        from products.services.import_system_v3.intelligent_attribute_processor import IntelligentAttributeProcessor
        
        # 创建处理器
        processor = IntelligentAttributeProcessor('royana', auto_update=False)
        print("  ✅ 智能属性处理器初始化成功")
        
        # 测试数据
        test_data = {
            '产品描述 (Description)': '测试底柜',
            '产品编码 (Code)': 'TEST-001',
            '系列 (Series)': 'NOVO',
            '宽度 (Width_cm)': '30',
            '高度 (Height_cm)': '72'
        }
        
        # 处理属性
        result = processor.process_product_attributes(test_data)
        print("  ✅ 属性处理完成，无错误")
        
        return True
        
    except Exception as e:
        print(f"  ❌ 智能属性处理器测试失败: {e}")
        return False

def test_ai_import_service():
    """测试AI导入服务"""
    print("\n📥 测试AI导入服务...")
    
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
            name='test_ai_import_fix',
            task_type='ai_data',
            status='pending',
            created_by=user
        )
        
        # 初始化服务
        service = AIDataImportService(task)
        print("  ✅ AI导入服务初始化成功")
        
        # 测试CSV解析
        test_csv = '''产品描述 (Description),产品编码 (Code),系列 (Series),类型代码 (Type_Code),宽度 (Width_cm),高度 (Height_cm),深度 (Depth_cm),配置代码 (Config_Code),开门方向 (Door_Swing),等级Ⅰ,等级Ⅱ,等级Ⅲ,等级Ⅳ,等级Ⅴ,备注 (Remarks)
测试底柜,TEST-FIX-001,NOVO,U30,30,72,56,7256,左开,1200,1350,1500,1800,2200,修复测试'''
        
        # 解析CSV
        parsed_data = service._parse_ai_csv_data(test_csv)
        if parsed_data and len(parsed_data) > 0:
            print("  ✅ CSV解析成功")
            print(f"  ✅ 解析到 {len(parsed_data)} 行数据")
        else:
            print("  ❌ CSV解析失败")
            return False
        
        # 清理测试数据
        task.delete()
        
        return True
        
    except Exception as e:
        print(f"  ❌ AI导入服务测试失败: {e}")
        return False

def test_basic_import():
    """测试基础导入功能"""
    print("\n🚀 测试基础导入功能...")
    
    try:
        from products.views import import_ai_data
        from django.test import RequestFactory
        from django.contrib.auth.models import User
        import json
        
        # 创建测试请求
        factory = RequestFactory()
        
        # 测试数据
        test_csv = '''产品描述 (Description),产品编码 (Code),系列 (Series),类型代码 (Type_Code),宽度 (Width_cm),高度 (Height_cm),深度 (Depth_cm),配置代码 (Config_Code),开门方向 (Door_Swing),等级Ⅰ,等级Ⅱ,等级Ⅲ,等级Ⅳ,等级Ⅴ,备注 (Remarks)
测试底柜,TEST-BASIC-001,NOVO,U30,30,72,56,7256,左开,1200,1350,1500,1800,2200,基础测试'''
        
        # 创建POST请求
        request = factory.post('/products/ai-data/import/', {
            'csv_data': test_csv,
            'template_type': 'ai_data',
            'name': 'test_basic_import'
        })
        
        # 设置用户
        user, created = User.objects.get_or_create(
            username='test_user',
            defaults={'email': 'test@example.com'}
        )
        request.user = user
        
        # 调用视图
        response = import_ai_data(request)
        
        if response.status_code == 200:
            try:
                result = json.loads(response.content)
                if result.get('success'):
                    print("  ✅ 基础导入功能正常")
                    print(f"  ✅ 导入结果: {result.get('message', '成功')}")
                else:
                    print(f"  ❌ 导入失败: {result.get('error', '未知错误')}")
                    return False
            except json.JSONDecodeError:
                print("  ❌ 响应格式错误")
                return False
        else:
            print(f"  ❌ HTTP状态码错误: {response.status_code}")
            return False
        
        return True
        
    except Exception as e:
        print(f"  ❌ 基础导入功能测试失败: {e}")
        return False

def main():
    print("🔍 测试导入功能修复\n")
    
    tests = [
        ("智能属性处理器", test_intelligent_processor),
        ("AI导入服务", test_ai_import_service),
        ("基础导入功能", test_basic_import),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        if test_func():
            passed += 1
            print(f"✅ {test_name} 测试通过")
        else:
            print(f"❌ {test_name} 测试失败")
    
    print(f"\n{'='*50}")
    print(f"测试结果: {passed}/{total} 通过")
    print(f"{'='*50}")
    
    if passed == total:
        print("\n🎉 所有测试通过！导入功能已修复！")
        print("\n✅ 修复内容:")
        print("  • 修复了智能属性处理器中的类型错误")
        print("  • 解决了'list' object has no attribute 'update'问题")
        print("  • 添加了类型检查和转换逻辑")
        print("  • 确保了数据类型的一致性")
        
        print("\n🌐 现在可以正常使用:")
        print("  • AI数据导入: http://localhost/products/ai-data/import/")
        print("  • 3.0导入系统: http://localhost/products/import/")
        
        return True
    else:
        print(f"\n❌ 还有 {total - passed} 个测试失败")
        return False

if __name__ == "__main__":
    success = main()
    if success:
        print("\n🚀 导入功能修复完成！")
    else:
        print("\n🔧 需要进一步调试")
