#!/usr/bin/env python3
"""
测试数据清理工具的访问问题
"""

import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

def test_url_resolution():
    """测试URL解析"""
    print("🔍 测试URL解析...")
    
    try:
        from django.urls import reverse, resolve
        
        # 测试主要URL
        url1 = reverse('admin_data_cleaner')
        print(f"  ✅ 主要URL: {url1}")
        
        # 测试兼容性URL
        url2 = reverse('clear_data_tool')
        print(f"  ✅ 兼容性URL: {url2}")
        
        # 测试URL解析
        resolver1 = resolve(url1)
        print(f"  ✅ URL解析: {resolver1.func.__name__}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ URL解析失败: {e}")
        return False

def test_view_import():
    """测试视图导入"""
    print("\n📦 测试视图导入...")
    
    try:
        from products.views import clear_data_tool_view
        print(f"  ✅ 视图函数导入成功: {clear_data_tool_view}")
        
        # 检查函数属性
        if hasattr(clear_data_tool_view, '__name__'):
            print(f"  ✅ 函数名: {clear_data_tool_view.__name__}")
        
        return True
        
    except Exception as e:
        print(f"  ❌ 视图导入失败: {e}")
        return False

def test_template_exists():
    """测试模板文件"""
    print("\n📄 测试模板文件...")
    
    try:
        import os
        template_path = 'templates/admin/clear_data_tool.html'
        
        if os.path.exists(template_path):
            print(f"  ✅ 模板文件存在: {template_path}")
            
            # 检查文件大小
            size = os.path.getsize(template_path)
            print(f"  ✅ 文件大小: {size} 字节")
            
            return True
        else:
            print(f"  ❌ 模板文件不存在: {template_path}")
            return False
            
    except Exception as e:
        print(f"  ❌ 模板检查失败: {e}")
        return False

def test_view_execution():
    """测试视图执行"""
    print("\n🚀 测试视图执行...")
    
    try:
        from django.test import RequestFactory
        from django.contrib.auth.models import User
        from products.views import clear_data_tool_view
        
        # 创建测试请求
        factory = RequestFactory()
        request = factory.get('/admin/tools/data-cleaner/')
        
        # 创建测试用户
        user = User(username='test', is_staff=True, is_superuser=True)
        request.user = user
        
        # 调用视图
        response = clear_data_tool_view(request)
        
        print(f"  ✅ 视图执行成功")
        print(f"  ✅ HTTP状态码: {response.status_code}")
        
        if response.status_code == 200:
            print(f"  ✅ 响应正常")
            return True
        else:
            print(f"  ❌ 响应状态异常: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"  ❌ 视图执行失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_full_request():
    """测试完整请求流程"""
    print("\n🌐 测试完整请求流程...")
    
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
        
        # 访问页面
        response = client.get('/admin/tools/data-cleaner/')
        
        print(f"  ✅ 完整请求执行成功")
        print(f"  ✅ HTTP状态码: {response.status_code}")
        
        if response.status_code == 200:
            print(f"  ✅ 页面访问成功")
            
            # 检查响应内容
            content = response.content.decode('utf-8')
            if '产品数据清理工具' in content:
                print(f"  ✅ 页面内容正确")
            else:
                print(f"  ⚠️ 页面内容可能有问题")
            
            return True
        elif response.status_code == 404:
            print(f"  ❌ 页面404错误")
            return False
        elif response.status_code == 500:
            print(f"  ❌ 服务器内部错误")
            return False
        else:
            print(f"  ❌ 其他错误: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"  ❌ 完整请求测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("🔧 数据清理工具404问题诊断\n")
    
    tests = [
        ("URL解析", test_url_resolution),
        ("视图导入", test_view_import),
        ("模板文件", test_template_exists),
        ("视图执行", test_view_execution),
        ("完整请求", test_full_request),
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
    print(f"诊断结果: {passed}/{total} 通过")
    print(f"{'='*60}")
    
    if passed == total:
        print("\n🎉 所有测试通过！数据清理工具应该正常工作")
        print("\n🌐 访问地址:")
        print("  • 主要地址: http://localhost/admin/tools/data-cleaner/")
        print("  • 兼容地址: http://localhost/admin/clear-data-tool/")
        
        return True
    else:
        print(f"\n❌ 发现 {total - passed} 个问题，需要修复")
        return False

if __name__ == "__main__":
    success = main()
    if success:
        print("\n🚀 数据清理工具诊断完成！")
    else:
        print("\n🔧 需要进一步修复问题")
