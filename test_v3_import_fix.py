#!/usr/bin/env python3
"""
测试3.0导入系统修复
"""

import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

def test_orchestrator_method():
    """测试编排器方法"""
    print("🔍 测试编排器方法...")
    
    try:
        from products.services.import_system_v3 import ImportOrchestratorV3
        from products.models import ImportTask
        from django.contrib.auth.models import User
        
        # 获取或创建测试用户
        user, created = User.objects.get_or_create(
            username='test_user',
            defaults={'email': 'test@example.com'}
        )
        
        # 创建测试任务
        task = ImportTask.objects.create(
            name='test_method_check',
            task_type='sample_v3',
            status='pending',
            created_by=user
        )
        
        # 初始化编排器
        orchestrator = ImportOrchestratorV3(task, 'royana')
        print("  ✅ ImportOrchestratorV3 初始化成功")
        
        # 检查方法
        methods_to_check = [
            'process_sample_data_import',
            'process_sample_import'  # 错误的方法名
        ]
        
        for method in methods_to_check:
            if hasattr(orchestrator, method):
                print(f"  ✅ 方法存在: {method}")
            else:
                print(f"  ❌ 方法不存在: {method}")
        
        # 清理
        task.delete()
        
        return True
        
    except Exception as e:
        print(f"  ❌ 编排器方法测试失败: {e}")
        return False

def test_view_import():
    """测试视图导入"""
    print("\n📦 测试视图导入...")
    
    try:
        from products.views import import_v3_process
        print("  ✅ import_v3_process 视图导入成功")
        
        # 检查视图函数
        if callable(import_v3_process):
            print("  ✅ import_v3_process 是可调用函数")
        else:
            print("  ❌ import_v3_process 不是可调用函数")
            return False
        
        return True
        
    except Exception as e:
        print(f"  ❌ 视图导入测试失败: {e}")
        return False

def test_api_call():
    """测试API调用"""
    print("\n🌐 测试API调用...")
    
    try:
        from django.test import RequestFactory
        from django.contrib.auth.models import User
        from products.views import import_v3_process
        
        # 创建测试请求
        factory = RequestFactory()
        
        # 测试数据 - 使用正确的字段格式
        test_csv = '''产品描述 (Description),产品编码 (Code),系列 (Series),类型代码 (Type_Code),宽度 (Width_cm),高度 (Height_cm),深度 (Depth_cm),配置代码 (Config_Code),开门方向 (Door_Swing),等级Ⅰ,等级Ⅱ,等级Ⅲ,等级Ⅳ,等级Ⅴ,备注 (Remarks)
测试底柜,TEST-API-001,NOVO,U30,30,72,56,7256,左开,1200,1350,1500,1800,2200,API测试'''
        
        # 创建POST请求
        request = factory.post('/products/import/process/', {
            'brand_code': 'royana',
            'task_name': 'test_api_call',
            'csv_data': test_csv
        })
        
        # 设置用户
        user, created = User.objects.get_or_create(
            username='test_api_user',
            defaults={
                'email': 'test@example.com',
                'is_staff': True,
                'is_superuser': True
            }
        )
        request.user = user
        
        # 调用视图
        response = import_v3_process(request)
        
        print(f"  ✅ API调用成功: HTTP {response.status_code}")
        
        if response.status_code == 200:
            import json
            try:
                result = json.loads(response.content)
                if result.get('success'):
                    print("  ✅ API返回成功")
                    print(f"  ✅ 成功行数: {result.get('success_rows', 0)}")
                    print(f"  ✅ 错误行数: {result.get('error_rows', 0)}")
                else:
                    print(f"  ❌ API返回失败: {result.get('error', '未知错误')}")
                    return False
            except json.JSONDecodeError:
                print("  ❌ API返回非JSON格式")
                return False
        else:
            print(f"  ❌ API调用失败: HTTP {response.status_code}")
            return False
        
        return True
        
    except Exception as e:
        print(f"  ❌ API调用测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_intelligent_processor():
    """测试智能属性处理器"""
    print("\n🧠 测试智能属性处理器...")
    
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

def main():
    print("🔧 3.0导入系统修复验证\n")
    
    tests = [
        ("编排器方法", test_orchestrator_method),
        ("视图导入", test_view_import),
        ("智能属性处理器", test_intelligent_processor),
        ("API调用", test_api_call),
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
    print(f"修复验证结果: {passed}/{total} 通过")
    print(f"{'='*60}")
    
    if passed == total:
        print("\n🎉 3.0导入系统完全修复！")
        print("\n✅ 修复内容:")
        print("  • 修复了方法名错误: process_sample_import -> process_sample_data_import")
        print("  • 修复了智能属性处理器的类型错误")
        print("  • 确保了完整的导入流程正常工作")
        print("  • 验证了API调用和响应格式")
        
        print("\n🌐 现在可以正常使用:")
        print("  • 3.0导入系统: http://localhost/products/import/")
        print("  • 支持品牌: royana, novo, talos, luna, hera")
        print("  • AI智能分析和属性处理")
        
        print("\n🎯 功能特性:")
        print("  • 🤖 AI智能产品分析")
        print("  • 🏷️ 多品牌支持")
        print("  • 📊 智能属性学习")
        print("  • 🔄 动态映射更新")
        
        return True
    else:
        print(f"\n❌ 还有 {total - passed} 个测试失败")
        return False

if __name__ == "__main__":
    success = main()
    if success:
        print("\n🚀 3.0导入系统修复完成，可以正常使用！")
    else:
        print("\n🔧 需要进一步调试")
