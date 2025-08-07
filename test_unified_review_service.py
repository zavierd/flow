#!/usr/bin/env python3
"""
统一审核服务功能测试脚本

测试重构后的审核提交功能是否正常工作
创建日期：2025-01-08
"""

import os
import sys
import django
import json
from datetime import datetime

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'flow.settings')
django.setup()

from django.contrib.auth.models import User
from products.models import ReviewQueue, ImportRowData
from products.services.unified_review_submission_service import UnifiedReviewSubmissionService


class UnifiedReviewServiceTester:
    """统一审核服务测试器"""
    
    def __init__(self):
        self.service = UnifiedReviewSubmissionService()
        self.test_results = []
        
    def log_test(self, test_name, success, message, details=None):
        """记录测试结果"""
        result = {
            'test_name': test_name,
            'success': success,
            'message': message,
            'details': details,
            'timestamp': datetime.now().isoformat()
        }
        self.test_results.append(result)
        
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        if details:
            print(f"   详情: {details}")
    
    def setup_test_data(self):
        """准备测试数据"""
        try:
            # 获取测试用户
            self.test_user = User.objects.filter(is_superuser=True).first()
            if not self.test_user:
                self.test_user = User.objects.create_superuser(
                    username='test_admin',
                    email='test@example.com',
                    password='testpass123'
                )
            
            # 获取测试审核项
            self.test_review = ReviewQueue.objects.filter(
                is_active=True,
                queue_status__in=['pending', 'assigned', 'in_review']
            ).first()
            
            if not self.test_review:
                raise Exception("没有可用的测试审核数据")
            
            self.log_test(
                "数据准备",
                True,
                f"成功准备测试数据 - 用户: {self.test_user.username}, 审核ID: {self.test_review.id}"
            )
            return True
            
        except Exception as e:
            self.log_test("数据准备", False, f"准备测试数据失败: {str(e)}")
            return False
    
    def test_basic_submission(self):
        """测试基础审核提交"""
        try:
            data = {
                'decision': 'approve',
                'feedback': '测试基础审核提交',
                'confidence_rating': 8.5,
                'corrected_data': {}
            }
            
            result = self.service.submit_review(
                review_id=self.test_review.id,
                user=self.test_user,
                submission_type='basic',
                data=data
            )
            
            success = result.get('success', False)
            message = result.get('message', result.get('error', '未知错误'))
            
            self.log_test(
                "基础审核提交",
                success,
                message,
                f"提交类型: basic, 决定: approve"
            )
            
            return success
            
        except Exception as e:
            self.log_test("基础审核提交", False, f"测试失败: {str(e)}")
            return False
    
    def test_api_submission(self):
        """测试API审核提交"""
        try:
            data = {
                'decision': 'modify',
                'feedback': '测试API审核提交',
                'confidence_rating': 7.0,
                'corrected_data': {
                    'product_name': '测试产品名称',
                    'product_code': 'TEST-001'
                }
            }
            
            result = self.service.submit_review(
                review_id=self.test_review.id,
                user=self.test_user,
                submission_type='api',
                data=data
            )
            
            success = result.get('success', False)
            message = result.get('message', result.get('error', '未知错误'))
            
            self.log_test(
                "API审核提交",
                success,
                message,
                f"提交类型: api, 决定: modify"
            )
            
            return success
            
        except Exception as e:
            self.log_test("API审核提交", False, f"测试失败: {str(e)}")
            return False
    
    def test_enhanced_submission(self):
        """测试增强审核提交"""
        try:
            data = {
                'decision': 'need_expert',
                'feedback': '测试增强审核提交',
                'confidence_rating': 6.0,
                'corrected_data': {},
                'ai_feedback': '需要专家进一步审核'
            }
            
            result = self.service.submit_review(
                review_id=self.test_review.id,
                user=self.test_user,
                submission_type='enhanced',
                data=data
            )
            
            success = result.get('success', False)
            message = result.get('message', result.get('error', '未知错误'))
            
            self.log_test(
                "增强审核提交",
                success,
                message,
                f"提交类型: enhanced, 决定: need_expert"
            )
            
            return success
            
        except Exception as e:
            self.log_test("增强审核提交", False, f"测试失败: {str(e)}")
            return False
    
    def test_complete_submission(self):
        """测试完整审核提交"""
        try:
            data = {
                'decision': 'approve',
                'feedback': '测试完整审核提交',
                'confidence_rating': 9.0,
                'corrected_data': {
                    'product_name': '完整测试产品',
                    'product_code': 'COMPLETE-001',
                    'category': '测试分类'
                },
                'store_to_database': False,  # 测试时不实际存储
                'batch_config': {'enabled': False},  # 测试时不启用批处理
                'rag_config': {'enabled': False}  # 测试时不启用RAG学习
            }
            
            result = self.service.submit_review(
                review_id=self.test_review.id,
                user=self.test_user,
                submission_type='complete',
                data=data
            )
            
            success = result.get('success', False)
            message = result.get('message', result.get('error', '未知错误'))
            
            self.log_test(
                "完整审核提交",
                success,
                message,
                f"提交类型: complete, 决定: approve"
            )
            
            return success
            
        except Exception as e:
            self.log_test("完整审核提交", False, f"测试失败: {str(e)}")
            return False
    
    def test_error_handling(self):
        """测试错误处理"""
        try:
            # 测试无效的提交类型
            result1 = self.service.submit_review(
                review_id=self.test_review.id,
                user=self.test_user,
                submission_type='invalid_type',
                data={'decision': 'approve'}
            )
            
            # 测试无效的决定
            result2 = self.service.submit_review(
                review_id=self.test_review.id,
                user=self.test_user,
                submission_type='basic',
                data={'decision': 'invalid_decision'}
            )
            
            # 测试不存在的审核ID
            result3 = self.service.submit_review(
                review_id=99999,
                user=self.test_user,
                submission_type='basic',
                data={'decision': 'approve'}
            )
            
            error_tests = [
                (result1, "无效提交类型"),
                (result2, "无效决定"),
                (result3, "不存在的审核ID")
            ]
            
            all_handled = True
            for result, test_desc in error_tests:
                if result.get('success', True):  # 应该失败
                    all_handled = False
                    break
            
            self.log_test(
                "错误处理",
                all_handled,
                "错误处理正常" if all_handled else "错误处理异常",
                f"测试了3种错误情况"
            )
            
            return all_handled
            
        except Exception as e:
            self.log_test("错误处理", False, f"测试失败: {str(e)}")
            return False
    
    def run_all_tests(self):
        """运行所有测试"""
        print("🔍 开始统一审核服务功能测试...")
        print("=" * 60)
        
        # 准备测试数据
        if not self.setup_test_data():
            return False
        
        # 运行各项测试
        tests = [
            self.test_basic_submission,
            self.test_api_submission,
            self.test_enhanced_submission,
            self.test_complete_submission,
            self.test_error_handling
        ]
        
        passed = 0
        total = len(tests)
        
        for test in tests:
            if test():
                passed += 1
        
        print("=" * 60)
        print(f"📊 测试结果: {passed}/{total} 通过")
        
        if passed == total:
            print("🎉 所有测试通过！统一审核服务工作正常")
            return True
        else:
            print(f"⚠️  有 {total - passed} 个测试失败，需要检查")
            return False
    
    def save_test_report(self):
        """保存测试报告"""
        report = {
            'test_time': datetime.now().isoformat(),
            'total_tests': len(self.test_results),
            'passed_tests': sum(1 for r in self.test_results if r['success']),
            'failed_tests': sum(1 for r in self.test_results if not r['success']),
            'test_details': self.test_results
        }
        
        with open('unified_review_service_test_report.json', 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        print(f"📋 测试报告已保存到: unified_review_service_test_report.json")


if __name__ == '__main__':
    tester = UnifiedReviewServiceTester()
    success = tester.run_all_tests()
    tester.save_test_report()
    
    sys.exit(0 if success else 1)
