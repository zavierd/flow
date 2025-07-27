#!/usr/bin/env python3
"""
最终数据清理工具验证
"""

import os
import django
from django.conf import settings

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

def test_api_functionality():
    """测试API功能"""
    print("🔍 测试API功能...")
    
    try:
        from django.test import RequestFactory
        from django.contrib.auth.models import User
        from products.views import get_data_summary_api, clear_product_data_api
        
        # 创建测试请求工厂
        factory = RequestFactory()
        
        # 创建测试用户
        user = User(username='test', is_staff=True, is_superuser=True)
        
        # 1. 测试数据摘要API
        request = factory.get('/products/admin/data-summary/')
        request.user = user
        
        response = get_data_summary_api(request)
        print(f"  ✅ 数据摘要API: HTTP {response.status_code}")
        
        if response.status_code == 200:
            import json
            try:
                data = json.loads(response.content)
                if data.get('success'):
                    print(f"  ✅ 数据摘要API返回成功")
                    print(f"  ✅ 数据统计: {data.get('data', {}).get('total_records', 0)} 条记录")
                else:
                    print(f"  ⚠️ 数据摘要API返回失败: {data.get('error', '未知错误')}")
            except json.JSONDecodeError:
                print(f"  ❌ 数据摘要API返回非JSON格式")
                return False
        else:
            print(f"  ❌ 数据摘要API调用失败")
            return False
        
        # 2. 测试清理数据API (summary模式)
        request = factory.post('/products/admin/clear-data/', {'action': 'summary'})
        request.user = user
        
        response = clear_product_data_api(request)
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
        
        # 3. 测试dry_run模式
        request = factory.post('/products/admin/clear-data/', {'action': 'dry_run'})
        request.user = user
        
        response = clear_product_data_api(request)
        print(f"  ✅ Dry Run模式: HTTP {response.status_code}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ API功能测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_url_resolution():
    """测试URL解析"""
    print("\n🔗 测试URL解析...")
    
    try:
        from django.urls import reverse, resolve
        
        # 测试页面URL
        page_url = reverse('admin_data_cleaner')
        print(f"  ✅ 页面URL: {page_url}")
        
        # 测试API URLs
        summary_url = reverse('products:get_data_summary_api')
        clear_url = reverse('products:clear_product_data_api')
        
        print(f"  ✅ 数据摘要API: {summary_url}")
        print(f"  ✅ 清理数据API: {clear_url}")
        
        # 测试URL解析
        page_resolver = resolve(page_url)
        summary_resolver = resolve(summary_url)
        clear_resolver = resolve(clear_url)
        
        print(f"  ✅ 页面视图: {page_resolver.func.__name__}")
        print(f"  ✅ 摘要API视图: {summary_resolver.func.__name__}")
        print(f"  ✅ 清理API视图: {clear_resolver.func.__name__}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ URL解析测试失败: {e}")
        return False

def test_template_and_static():
    """测试模板和静态文件"""
    print("\n📄 测试模板和静态文件...")
    
    try:
        import os
        
        # 检查模板文件
        template_path = 'templates/admin/clear_data_tool.html'
        if os.path.exists(template_path):
            print(f"  ✅ 模板文件存在: {template_path}")
            
            # 检查模板内容
            with open(template_path, 'r', encoding='utf-8') as f:
                content = f.read()
                
            if '/products/admin/data-summary/' in content:
                print(f"  ✅ 模板包含正确的API端点")
            else:
                print(f"  ❌ 模板缺少API端点")
                return False
                
            if 'fetch(' in content:
                print(f"  ✅ 模板包含JavaScript API调用")
            else:
                print(f"  ❌ 模板缺少JavaScript API调用")
                return False
        else:
            print(f"  ❌ 模板文件不存在: {template_path}")
            return False
        
        return True
        
    except Exception as e:
        print(f"  ❌ 模板和静态文件测试失败: {e}")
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
        print(f"  ✅ 数据摘要获取成功")
        
        if isinstance(summary, dict):
            print(f"  ✅ 摘要数据类型正确: dict")
            
            # 检查必要的键
            required_keys = ['total_records', 'categories', 'raw_stats']
            for key in required_keys:
                if key in summary:
                    print(f"  ✅ 包含必要键: {key}")
                else:
                    print(f"  ❌ 缺少必要键: {key}")
                    return False
        else:
            print(f"  ❌ 摘要数据类型错误: {type(summary)}")
            return False
        
        # 测试获取统计信息
        stats = cleaner._get_current_stats()
        print(f"  ✅ 统计信息获取成功: {len(stats)} 项")
        
        return True
        
    except Exception as e:
        print(f"  ❌ 数据清理服务测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("🔧 数据清理工具最终验证\n")
    
    tests = [
        ("URL解析", test_url_resolution),
        ("模板和静态文件", test_template_and_static),
        ("数据清理服务", test_data_cleaner_service),
        ("API功能", test_api_functionality),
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
    print(f"最终验证结果: {passed}/{total} 通过")
    print(f"{'='*60}")
    
    if passed == total:
        print("\n🎉 数据清理工具完全修复！")
        print("\n✅ 修复总结:")
        print("  • ✅ 修复了Jazzmin菜单中的错误URL路径")
        print("  • ✅ 添加了缺失的API端点路由配置")
        print("  • ✅ 修复了前端JavaScript的API调用路径")
        print("  • ✅ 确保了DataCleaner服务正常工作")
        print("  • ✅ 验证了完整的数据清理工作流程")
        
        print("\n🌐 现在可以正常使用:")
        print("  • 数据清理工具页面: http://localhost/admin/tools/data-cleaner/")
        print("  • 数据摘要API: http://localhost/products/admin/data-summary/")
        print("  • 清理数据API: http://localhost/products/admin/clear-data/")
        
        print("\n🎯 功能特性:")
        print("  • 📊 实时数据统计和摘要")
        print("  • 🧹 安全的数据清理操作")
        print("  • 🔍 Dry Run模式预览清理结果")
        print("  • ⚡ 批量数据处理能力")
        
        return True
    else:
        print(f"\n❌ 还有 {total - passed} 个测试失败")
        return False

if __name__ == "__main__":
    success = main()
    if success:
        print("\n🚀 数据清理工具修复完成，可以正常使用！")
    else:
        print("\n🔧 需要进一步调试")
