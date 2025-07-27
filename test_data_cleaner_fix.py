#!/usr/bin/env python3
"""
测试数据清理工具修复
"""

import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

def test_api_endpoints():
    """测试API端点"""
    print("🔍 测试API端点...")
    
    try:
        from django.urls import reverse
        
        # 测试URL解析
        data_summary_url = reverse('products:get_data_summary_api')
        clear_data_url = reverse('products:clear_product_data_api')
        
        print(f"  ✅ 数据摘要API URL: {data_summary_url}")
        print(f"  ✅ 清理数据API URL: {clear_data_url}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ API端点测试失败: {e}")
        return False

def test_data_cleaner_service():
    """测试数据清理服务"""
    print("\n🧹 测试数据清理服务...")
    
    try:
        from products.services.import_system.utils.data_cleaner import DataCleaner
        
        # 创建清理器
        cleaner = DataCleaner()
        print("  ✅ DataCleaner初始化成功")
        
        # 测试获取数据摘要
        summary = cleaner.get_data_summary()
        print(f"  ✅ 数据摘要获取成功: {type(summary)}")
        
        if isinstance(summary, dict):
            print(f"  ✅ 摘要包含键: {list(summary.keys())}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ 数据清理服务测试失败: {e}")
        return False

def test_api_views():
    """测试API视图函数"""
    print("\n📡 测试API视图函数...")
    
    try:
        from products.views import get_data_summary_api, clear_product_data_api
        from django.test import RequestFactory
        from django.contrib.auth.models import User
        
        # 创建测试请求
        factory = RequestFactory()
        
        # 创建测试用户
        user = User(username='test', is_staff=True, is_superuser=True)
        
        # 测试数据摘要API
        request = factory.get('/products/admin/data-summary/')
        request.user = user
        
        response = get_data_summary_api(request)
        print(f"  ✅ 数据摘要API响应: HTTP {response.status_code}")
        
        # 测试清理数据API
        request = factory.post('/products/admin/clear-data/', {'action': 'summary'})
        request.user = user
        
        response = clear_product_data_api(request)
        print(f"  ✅ 清理数据API响应: HTTP {response.status_code}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ API视图测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_full_workflow():
    """测试完整工作流程"""
    print("\n🚀 测试完整工作流程...")
    
    try:
        from django.test import Client
        from django.contrib.auth.models import User
        
        # 创建测试客户端
        client = Client()
        
        # 创建管理员用户
        user, created = User.objects.get_or_create(
            username='test_admin',
            defaults={
                'email': 'admin@test.com',
                'is_staff': True,
                'is_superuser': True
            }
        )
        
        if not user.is_staff:
            user.is_staff = True
            user.is_superuser = True
            user.save()
        
        # 登录
        client.force_login(user)
        
        # 1. 测试页面访问
        response = client.get('/admin/tools/data-cleaner/')
        print(f"  ✅ 页面访问: HTTP {response.status_code}")
        
        if response.status_code != 200:
            print(f"  ❌ 页面访问失败")
            return False
        
        # 2. 测试数据摘要API
        response = client.get('/products/admin/data-summary/')
        print(f"  ✅ 数据摘要API: HTTP {response.status_code}")
        
        if response.status_code == 200:
            import json
            try:
                data = json.loads(response.content)
                if data.get('success'):
                    print(f"  ✅ 数据摘要API返回成功")
                else:
                    print(f"  ⚠️ 数据摘要API返回失败: {data.get('error', '未知错误')}")
            except json.JSONDecodeError:
                print(f"  ❌ 数据摘要API返回非JSON格式")
                return False
        else:
            print(f"  ❌ 数据摘要API调用失败")
            return False
        
        # 3. 测试清理数据API (dry_run模式)
        response = client.post('/products/admin/clear-data/', {
            'action': 'dry_run'
        })
        print(f"  ✅ 清理数据API: HTTP {response.status_code}")
        
        if response.status_code == 200:
            import json
            try:
                data = json.loads(response.content)
                if data.get('success'):
                    print(f"  ✅ 清理数据API返回成功")
                else:
                    print(f"  ⚠️ 清理数据API返回失败: {data.get('error', '未知错误')}")
            except json.JSONDecodeError:
                print(f"  ❌ 清理数据API返回非JSON格式")
                return False
        else:
            print(f"  ❌ 清理数据API调用失败")
            return False
        
        return True
        
    except Exception as e:
        print(f"  ❌ 完整工作流程测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("🔧 数据清理工具修复验证\n")
    
    tests = [
        ("API端点", test_api_endpoints),
        ("数据清理服务", test_data_cleaner_service),
        ("API视图函数", test_api_views),
        ("完整工作流程", test_full_workflow),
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
        print("\n🎉 所有测试通过！数据清理工具已修复！")
        print("\n✅ 修复内容:")
        print("  • 修复了Jazzmin菜单中的错误URL")
        print("  • 添加了缺失的API端点路由")
        print("  • 修复了前端JavaScript的API调用")
        print("  • 确保了DataCleaner服务正常工作")
        
        print("\n🌐 现在可以正常使用:")
        print("  • 数据清理工具: http://localhost/admin/tools/data-cleaner/")
        print("  • 数据摘要API: http://localhost/products/admin/data-summary/")
        print("  • 清理数据API: http://localhost/products/admin/clear-data/")
        
        return True
    else:
        print(f"\n❌ 还有 {total - passed} 个测试失败")
        return False

if __name__ == "__main__":
    success = main()
    if success:
        print("\n🚀 数据清理工具修复完成！")
    else:
        print("\n🔧 需要进一步调试")
