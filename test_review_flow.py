#!/usr/bin/env python3
"""
测试审核流程的完整性

检查所有组件是否正确集成
"""

import os
import sys
import requests
import json

def test_django_server():
    """测试Django服务器是否运行"""
    try:
        response = requests.get('http://localhost/admin/', timeout=5)
        print(f"✅ Django服务器运行正常 (状态码: {response.status_code})")
        return True
    except requests.exceptions.RequestException as e:
        print(f"❌ Django服务器连接失败: {e}")
        return False

def test_admin_interface():
    """测试管理界面是否可访问"""
    try:
        response = requests.get('http://localhost/admin/products/reviewqueue/', timeout=5)
        if response.status_code in [200, 302]:  # 200 或重定向到登录页面
            print("✅ 审核队列管理界面可访问")
            return True
        else:
            print(f"❌ 审核队列管理界面访问失败 (状态码: {response.status_code})")
            return False
    except requests.exceptions.RequestException as e:
        print(f"❌ 审核队列管理界面连接失败: {e}")
        return False

def test_api_endpoints():
    """测试API端点是否配置正确"""
    test_review_id = 1
    endpoints = [
        f'/admin/products/review/{test_review_id}/submit_complete/',
        f'/admin/products/review/{test_review_id}/similar_products/',
        f'/admin/products/review/{test_review_id}/preview_batch_changes/',
        f'/admin/products/review/{test_review_id}/validate_corrections/',
    ]
    
    for endpoint in endpoints:
        try:
            url = f'http://localhost{endpoint}'
            response = requests.get(url, timeout=5)
            # 期望401/403（未认证）或405（方法不允许），而不是404
            if response.status_code in [401, 403, 405]:
                print(f"✅ API端点配置正确: {endpoint}")
            elif response.status_code == 404:
                print(f"❌ API端点未找到: {endpoint}")
                return False
            else:
                print(f"⚠️ API端点响应异常: {endpoint} (状态码: {response.status_code})")
        except requests.exceptions.RequestException as e:
            print(f"❌ API端点连接失败: {endpoint} - {e}")
            return False
    
    return True

def check_static_files():
    """检查静态文件是否存在"""
    static_files = [
        'static/admin/js/enhanced_review_submission.js',
        'static/admin/js/product_code_parser.js',
        'static/admin/js/ai_correction_system.js',
    ]
    
    for file_path in static_files:
        if os.path.exists(file_path):
            print(f"✅ 静态文件存在: {file_path}")
        else:
            print(f"❌ 静态文件缺失: {file_path}")
            return False
    
    return True

def check_template_files():
    """检查模板文件是否存在"""
    template_files = [
        'templates/admin/products/reviewqueue/change_form.html',
        'templates/admin/products/reviewqueue/includes/ai_data_correction.html',
        'templates/admin/products/reviewqueue/includes/data_formatting_preview.html',
        'templates/admin/products/reviewqueue/includes/batch_processing.html',
        'templates/admin/products/reviewqueue/includes/rag_learning_feedback.html',
        'templates/admin/products/reviewqueue/includes/javascript_functions.html',
    ]
    
    for file_path in template_files:
        if os.path.exists(file_path):
            print(f"✅ 模板文件存在: {file_path}")
        else:
            print(f"❌ 模板文件缺失: {file_path}")
            return False
    
    return True

def check_service_files():
    """检查服务文件是否存在"""
    service_files = [
        'products/services/product_data_storage_service.py',
        'products/services/enhanced_batch_processing_service.py',
        'products/services/rag_knowledge_service.py',
        'products/views/enhanced_review_submission.py',
    ]
    
    for file_path in service_files:
        if os.path.exists(file_path):
            print(f"✅ 服务文件存在: {file_path}")
        else:
            print(f"❌ 服务文件缺失: {file_path}")
            return False
    
    return True

def check_javascript_functions():
    """检查JavaScript函数是否完整"""
    js_file = 'templates/admin/products/reviewqueue/includes/javascript_functions.html'
    
    if not os.path.exists(js_file):
        print(f"❌ JavaScript文件不存在: {js_file}")
        return False
    
    with open(js_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    required_functions = [
        'submitFinalReview',
        'validateCorrections',
        'applyCorrections',
        'startBatchProcessing',
        'previewBatchChanges',
        'submitLearningFeedback',
        'refreshPreview',
        'validateFormatting',
        'exportPreview',
        'updateFormattingPreview',
        'switchJsonTab',
        'switchLearningTab',
    ]
    
    missing_functions = []
    for func in required_functions:
        if f'function {func}(' not in content:
            missing_functions.append(func)
    
    if missing_functions:
        print(f"❌ 缺失JavaScript函数: {', '.join(missing_functions)}")
        return False
    else:
        print("✅ 所有必需的JavaScript函数都存在")
        return True

def generate_test_report():
    """生成测试报告"""
    print("\n" + "="*60)
    print("🔍 审核提交功能完整性检查报告")
    print("="*60)
    
    tests = [
        ("Django服务器", test_django_server),
        ("管理界面", test_admin_interface),
        ("API端点", test_api_endpoints),
        ("静态文件", check_static_files),
        ("模板文件", check_template_files),
        ("服务文件", check_service_files),
        ("JavaScript函数", check_javascript_functions),
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"\n📋 检查 {test_name}...")
        result = test_func()
        results.append((test_name, result))
    
    print("\n" + "="*60)
    print("📊 测试结果汇总")
    print("="*60)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{test_name:20} {status}")
        if result:
            passed += 1
    
    print(f"\n总计: {passed}/{total} 项测试通过")
    
    if passed == total:
        print("\n🎉 所有测试通过！审核提交功能已完整集成。")
        print("\n📝 使用说明:")
        print("1. 访问 http://localhost/admin/products/reviewqueue/")
        print("2. 点击任意审核项目进入详细页面")
        print("3. 使用AI数据纠正界面进行数据纠正")
        print("4. 配置批处理和RAG学习选项")
        print("5. 点击'提交审核结果'完成整个流程")
    else:
        print(f"\n⚠️ 有 {total - passed} 项测试失败，请检查相关组件。")
    
    return passed == total

if __name__ == '__main__':
    success = generate_test_report()
    sys.exit(0 if success else 1)
