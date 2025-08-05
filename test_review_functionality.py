#!/usr/bin/env python3
"""
审核功能测试脚本
测试第二阶段智能交互功能的完整性
"""

import os
import sys
import json
import requests

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')

import django
django.setup()

from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from products.models import ReviewQueue, ImportRowData


class ReviewFunctionalityTest:
    """审核功能测试类"""
    
    def __init__(self):
        self.client = Client()
        self.base_url = 'http://localhost'
        self.admin_user = None
        self.test_review = None
        
    def setup(self):
        """设置测试环境"""
        print("🔧 设置测试环境...")
        
        # 创建管理员用户
        self.admin_user = User.objects.filter(is_superuser=True).first()
        if not self.admin_user:
            self.admin_user = User.objects.create_superuser(
                'testadmin', 'test@example.com', 'testpass123'
            )
        
        # 登录
        self.client.login(username=self.admin_user.username, password='testpass123')
        
        # 获取测试审核记录
        self.test_review = ReviewQueue.objects.filter(id=56).first()
        if not self.test_review:
            print("❌ 未找到测试审核记录 ID=56")
            return False
            
        print(f"✅ 测试环境设置完成，使用审核记录 ID={self.test_review.id}")
        return True
    
    def test_page_loading(self):
        """测试页面加载"""
        print("\n📄 测试页面加载...")
        
        try:
            # 测试审核列表页面
            response = self.client.get('/admin/products/reviewqueue/')
            if response.status_code == 200:
                print("✅ 审核列表页面加载成功")
            else:
                print(f"❌ 审核列表页面加载失败: {response.status_code}")
                return False
            
            # 测试审核详情页面
            response = self.client.get(f'/admin/products/reviewqueue/{self.test_review.id}/change/')
            if response.status_code == 200:
                print("✅ 审核详情页面加载成功")
                
                # 检查页面内容
                content = response.content.decode('utf-8')
                required_elements = [
                    'review-workspace',  # 三栏布局
                    'suggestions-form',  # 建议表单
                    'preview-content',   # 实时预览
                    'smart-suggest-btn', # 智能建议按钮
                    'loading-overlay',   # 加载遮罩
                    'shortcut-hint'      # 快捷键提示
                ]
                
                missing_elements = []
                for element in required_elements:
                    if element not in content:
                        missing_elements.append(element)
                
                if missing_elements:
                    print(f"❌ 页面缺少必要元素: {missing_elements}")
                    return False
                else:
                    print("✅ 页面包含所有必要元素")
                    
            else:
                print(f"❌ 审核详情页面加载失败: {response.status_code}")
                return False
                
            return True
            
        except Exception as e:
            print(f"❌ 页面加载测试失败: {str(e)}")
            return False
    
    def test_save_suggestions(self):
        """测试保存建议功能"""
        print("\n💾 测试保存建议功能...")
        
        try:
            url = f'/admin/products/reviewqueue/{self.test_review.id}/save_suggestions/'
            data = {
                'suggestions': {
                    'suggested_name': '测试产品名称',
                    'suggested_code': 'TEST-001',
                    'suggested_category': '测试分类',
                    'suggested_brand': '测试品牌',
                    'review_notes': '测试备注'
                }
            }
            
            response = self.client.post(
                url,
                data=json.dumps(data),
                content_type='application/json'
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get('success'):
                    print("✅ 保存建议功能正常")
                    
                    # 验证数据是否保存
                    self.test_review.refresh_from_db()
                    if self.test_review.user_suggestions:
                        print("✅ 建议数据已保存到数据库")
                    else:
                        print("❌ 建议数据未保存到数据库")
                        return False
                else:
                    print(f"❌ 保存建议失败: {result.get('error')}")
                    return False
            else:
                print(f"❌ 保存建议请求失败: {response.status_code}")
                return False
                
            return True
            
        except Exception as e:
            print(f"❌ 保存建议测试失败: {str(e)}")
            return False
    
    def test_smart_suggestions(self):
        """测试智能建议功能"""
        print("\n🧠 测试智能建议功能...")
        
        try:
            url = f'/admin/products/reviewqueue/{self.test_review.id}/smart_suggestions/'
            data = {
                'field_name': 'suggested_name',
                'current_value': '诺沃',
                'original_data': self.test_review.row_data.raw_data if self.test_review.row_data else {},
                'ai_suggestions': self.test_review.ai_summary or {}
            }
            
            response = self.client.post(
                url,
                data=json.dumps(data),
                content_type='application/json'
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get('success'):
                    suggestions = result.get('suggestions', [])
                    print(f"✅ 智能建议功能正常，返回 {len(suggestions)} 个建议")
                    
                    # 检查建议格式
                    for suggestion in suggestions:
                        required_keys = ['value', 'reason', 'confidence']
                        if all(key in suggestion for key in required_keys):
                            print(f"  - {suggestion['value']} ({suggestion['confidence']}%): {suggestion['reason']}")
                        else:
                            print(f"❌ 建议格式不正确: {suggestion}")
                            return False
                else:
                    print(f"❌ 智能建议失败: {result.get('error')}")
                    return False
            else:
                print(f"❌ 智能建议请求失败: {response.status_code}")
                return False
                
            return True
            
        except Exception as e:
            print(f"❌ 智能建议测试失败: {str(e)}")
            return False
    
    def test_reanalyze(self):
        """测试AI重新分析功能"""
        print("\n🔄 测试AI重新分析功能...")
        
        try:
            url = f'/admin/products/reviewqueue/{self.test_review.id}/reanalyze/'
            data = {
                'suggestions': {
                    'suggested_name': '优化后的产品名称',
                    'suggested_code': 'OPTIMIZED-001',
                    'suggested_category': '优化分类',
                    'suggested_brand': '优化品牌'
                }
            }
            
            response = self.client.post(
                url,
                data=json.dumps(data),
                content_type='application/json'
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get('success'):
                    print("✅ AI重新分析功能正常")
                    
                    # 检查是否有新的分析结果
                    if 'analysis_result' in result:
                        print("✅ 返回了新的分析结果")
                    else:
                        print("⚠️  未返回新的分析结果")
                else:
                    print(f"❌ AI重新分析失败: {result.get('error')}")
                    return False
            else:
                print(f"❌ AI重新分析请求失败: {response.status_code}")
                return False
                
            return True
            
        except Exception as e:
            print(f"❌ AI重新分析测试失败: {str(e)}")
            return False
    
    def run_all_tests(self):
        """运行所有测试"""
        print("🚀 开始审核功能测试")
        print("=" * 50)
        
        if not self.setup():
            print("❌ 测试环境设置失败")
            return False
        
        tests = [
            self.test_page_loading,
            self.test_save_suggestions,
            self.test_smart_suggestions,
            self.test_reanalyze
        ]
        
        passed = 0
        total = len(tests)
        
        for test in tests:
            if test():
                passed += 1
            else:
                print(f"❌ 测试失败: {test.__name__}")
        
        print("\n" + "=" * 50)
        print(f"📊 测试结果: {passed}/{total} 通过")
        
        if passed == total:
            print("🎉 所有测试通过！第二阶段智能交互功能完整可用")
            return True
        else:
            print("⚠️  部分测试失败，需要修复")
            return False


if __name__ == '__main__':
    tester = ReviewFunctionalityTest()
    success = tester.run_all_tests()
    sys.exit(0 if success else 1)
