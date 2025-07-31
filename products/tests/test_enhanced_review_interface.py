"""
增强审核界面测试
"""

import json
from django.test import TestCase, Client
from django.contrib.auth.models import User, Permission
from django.urls import reverse
from unittest.mock import patch, MagicMock

from products.models import (
    ReviewQueue, ImportRowData, AsyncImportTask, 
    AIAnalysisHistory, LearningFeedback
)


class TestEnhancedReviewInterface(TestCase):
    """测试增强审核界面"""
    
    def setUp(self):
        """设置测试数据"""
        self.client = Client()
        
        # 创建测试用户
        self.user = User.objects.create_user(
            username='reviewer',
            email='reviewer@test.com',
            password='testpass123'
        )
        
        # 添加权限
        permissions = [
            'view_reviewqueue',
            'change_reviewqueue',
            'assign_reviews'
        ]
        
        for perm_name in permissions:
            try:
                permission = Permission.objects.get(codename=perm_name)
                self.user.user_permissions.add(permission)
            except Permission.DoesNotExist:
                # 如果权限不存在，创建一个模拟权限
                pass
        
        # 创建测试任务
        self.task = AsyncImportTask.objects.create(
            name='测试导入任务',
            created_by=self.user,
            total_rows=100,
            processed_rows=50,
            success_rows=43  # 这样success_rate会自动计算为86%
        )
        
        # 创建测试行数据
        self.row_data = ImportRowData.objects.create(
            task=self.task,
            row_number=1,
            raw_data={
                '产品编码': 'N-U30-7256-L',
                '产品描述': 'NOVO系列底柜 宽30高72深56',
                '宽度': '30',
                '高度': '72',
                '深度': '56'
            },
            ai_analysis={
                '系列': 'NOVO',
                '类型代码': 'U',
                '宽度': 30,
                '高度': 72,
                '深度': 56
            }
        )
        
        # 创建测试审核队列
        self.review = ReviewQueue.objects.create(
            row_data=self.row_data,
            queue_status='pending',
            priority='normal',
            ai_summary={'confidence': 0.85, 'summary': 'AI分析结果摘要'}
        )
        
        # 登录用户
        self.client.login(username='reviewer', password='testpass123')
    
    def test_enhanced_interface_view_access(self):
        """测试增强界面访问"""
        url = reverse('products:review:enhanced_interface')
        
        with patch('products.views.enhanced_review_interface.EnhancedReviewService') as mock_service:
            # 模拟服务返回
            mock_service_instance = mock_service.return_value
            mock_service_instance.get_reviewer_dashboard.return_value = {
                'success': True,
                'personal_stats': {
                    'assigned_count': 5,
                    'completed_today': 3,
                    'accuracy_rate': 92.5
                },
                'ai_stats': {
                    'avg_confidence': 87.3
                }
            }
            mock_service_instance._find_suitable_tasks_for_reviewer.return_value = [self.review.id]
            
            response = self.client.get(url)
            
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, '智能审核工作台')
            self.assertContains(response, 'AI增强的人工审核界面')
    
    def test_enhanced_interface_without_permission(self):
        """测试无权限访问增强界面"""
        # 移除权限
        self.user.user_permissions.clear()
        
        url = reverse('products:review:enhanced_interface')
        response = self.client.get(url)

        # 应该被重定向或返回403
        self.assertIn(response.status_code, [302, 403])

    def test_enhanced_detail_view(self):
        """测试增强详情页面"""
        url = reverse('products:review:enhanced_detail', args=[self.review.id])
        
        with patch('products.views.enhanced_review_interface.enhanced_ai_analyzer') as mock_analyzer:
            # 模拟增强AI分析结果
            mock_result = MagicMock()
            mock_result.final_result = {
                '产品编码': 'N-U30-7256-L',
                '宽度': 30,
                '高度': 72,
                '深度': 56
            }
            mock_result.confidence = 0.92
            mock_result.validation_summary = {
                'overall_valid': True,
                'validation_score': 0.95,
                'critical_issues': [],
                'warnings': []
            }
            mock_result.improvement_suggestions = ['建议增加更多上下文信息']
            
            mock_analyzer.analyze_product_enhanced.return_value = mock_result
            
            with patch('products.views.enhanced_review_interface.ai_dimension_analyzer') as mock_dim_analyzer:
                # 模拟尺寸分析结果
                mock_dim_result = MagicMock()
                mock_dim_result.width = 30
                mock_dim_result.height = 72
                mock_dim_result.depth = 56
                mock_dim_result.confidence = 0.88
                mock_dim_result.unit = 'cm'
                mock_dim_result.extraction_source = 'code_and_description'
                
                mock_dim_analyzer.analyze_dimensions_comprehensive.return_value = mock_dim_result
                
                response = self.client.get(url)
                
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, '智能审核 - 第1行数据')
                self.assertContains(response, 'N-U30-7256-L')
                self.assertContains(response, '增强AI分析')
                self.assertContains(response, '尺寸分析')
    
    def test_enhanced_detail_assigned_to_other_user(self):
        """测试查看分配给其他用户的任务"""
        # 创建另一个用户
        other_user = User.objects.create_user(
            username='other_reviewer',
            email='other@test.com',
            password='testpass123'
        )
        
        # 将任务分配给其他用户
        self.review.assigned_to = other_user
        self.review.save()
        
        url = reverse('products:review:enhanced_detail', args=[self.review.id])
        response = self.client.get(url)

        # 应该被重定向（无权限查看）
        self.assertEqual(response.status_code, 302)

    def test_enhanced_submit_review_approve(self):
        """测试提交审核 - 通过"""
        # 分配任务给当前用户
        self.review.assigned_to = self.user
        self.review.save()

        url = reverse('products:review:enhanced_submit_review', args=[self.review.id])
        
        with patch('products.views.enhanced_review_interface.EnhancedReviewService') as mock_service:
            mock_service_instance = mock_service.return_value
            mock_service_instance.submit_review.return_value = {
                'success': True,
                'message': '审核提交成功'
            }
            
            response = self.client.post(url, {
                'decision': 'approve',
                'feedback': '数据准确，通过审核',
                'confidence_rating': '5',
                'ai_accuracy_rating': '4',
                'ai_usefulness_rating': '5'
            })
            
            self.assertEqual(response.status_code, 302)  # 重定向
            
            # 验证服务被调用
            mock_service_instance.submit_review.assert_called_once()
    
    def test_enhanced_submit_review_modify(self):
        """测试提交审核 - 修改"""
        # 分配任务给当前用户
        self.review.assigned_to = self.user
        self.review.save()
        
        url = reverse('products:enhanced_review:enhanced_submit_review', args=[self.review.id])
        
        with patch('products.views.enhanced_review_interface.EnhancedReviewService') as mock_service:
            mock_service_instance = mock_service.return_value
            mock_service_instance.submit_review.return_value = {
                'success': True,
                'message': '审核提交成功'
            }
            
            response = self.client.post(url, {
                'decision': 'modify',
                'feedback': '需要修正尺寸信息',
                'confidence_rating': '4',
                'corrected_宽度': '35',
                'corrected_高度': '75',
                'ai_accuracy_rating': '3',
                'ai_usefulness_rating': '4'
            })
            
            self.assertEqual(response.status_code, 302)  # 重定向
            
            # 验证服务被调用，包含修正数据
            call_args = mock_service_instance.submit_review.call_args
            self.assertIn('corrected_data', call_args[1])
            self.assertEqual(call_args[1]['corrected_data']['宽度'], '35')
    
    def test_enhanced_submit_review_invalid_decision(self):
        """测试提交审核 - 无效决定"""
        # 分配任务给当前用户
        self.review.assigned_to = self.user
        self.review.save()
        
        url = reverse('products:enhanced_review:enhanced_submit_review', args=[self.review.id])
        
        response = self.client.post(url, {
            'decision': 'invalid_decision',
            'feedback': '测试反馈'
        })
        
        self.assertEqual(response.status_code, 302)  # 重定向回详情页
    
    def test_quick_claim_and_start(self):
        """测试快速认领并开始"""
        url = reverse('products:enhanced_review:quick_claim_and_start')
        
        with patch('products.views.enhanced_review_interface.EnhancedReviewService') as mock_service:
            mock_service_instance = mock_service.return_value
            mock_service_instance.claim_review_task.return_value = {
                'success': True,
                'claimed_tasks': [self.review.id]
            }
            
            response = self.client.post(url)
            
            self.assertEqual(response.status_code, 302)  # 重定向到详情页
            
            # 验证重定向到正确的详情页
            expected_url = reverse('products:enhanced_review:enhanced_detail', args=[self.review.id])
            self.assertRedirects(response, expected_url)
    
    def test_quick_claim_no_available_tasks(self):
        """测试快速认领 - 无可用任务"""
        url = reverse('products:enhanced_review:quick_claim_and_start')
        
        with patch('products.views.enhanced_review_interface.EnhancedReviewService') as mock_service:
            mock_service_instance = mock_service.return_value
            mock_service_instance.claim_review_task.return_value = {
                'success': False,
                'error': '没有找到适合的任务',
                'claimed_tasks': []
            }
            
            response = self.client.post(url)
            
            self.assertEqual(response.status_code, 302)  # 重定向回主界面
    
    def test_api_enhanced_dashboard_data(self):
        """测试API获取仪表板数据"""
        url = reverse('products:enhanced_review:api_enhanced_dashboard_data')
        
        with patch('products.views.enhanced_review_interface.EnhancedReviewService') as mock_service:
            mock_service_instance = mock_service.return_value
            mock_service_instance.get_reviewer_dashboard.return_value = {
                'success': True,
                'personal_stats': {
                    'assigned_count': 5,
                    'completed_today': 3,
                    'accuracy_rate': 92.5
                }
            }
            mock_service_instance._find_suitable_tasks_for_reviewer.return_value = [self.review.id]
            
            response = self.client.get(url)
            
            self.assertEqual(response.status_code, 200)
            
            data = json.loads(response.content)
            self.assertTrue(data['success'])
            self.assertIn('dashboard_data', data)
            self.assertIn('recommended_task_count', data)
            self.assertEqual(data['recommended_task_count'], 1)
    
    def test_api_enhanced_ai_analysis(self):
        """测试API获取增强AI分析"""
        url = reverse('products:enhanced_review:api_enhanced_ai_analysis', args=[self.review.id])
        
        with patch('products.views.enhanced_review_interface.enhanced_ai_analyzer') as mock_analyzer:
            # 模拟增强AI分析结果
            mock_result = MagicMock()
            mock_result.final_result = {'宽度': 30, '高度': 72, '深度': 56}
            mock_result.confidence = 0.92
            mock_result.total_rounds = 2
            mock_result.validation_summary = {'overall_valid': True}
            mock_result.improvement_suggestions = ['建议1', '建议2']
            mock_result.processing_time = 1.5
            
            mock_analyzer.analyze_product_enhanced.return_value = mock_result
            
            with patch('products.views.enhanced_review_interface.ai_dimension_analyzer') as mock_dim_analyzer:
                # 模拟尺寸分析结果
                mock_dim_result = MagicMock()
                mock_dim_result.width = 30
                mock_dim_result.height = 72
                mock_dim_result.depth = 56
                mock_dim_result.confidence = 0.88
                mock_dim_result.extraction_source = 'code_and_description'
                
                mock_dim_analyzer.analyze_dimensions_comprehensive.return_value = mock_dim_result
                
                response = self.client.post(url)
                
                self.assertEqual(response.status_code, 200)
                
                data = json.loads(response.content)
                self.assertTrue(data['success'])
                self.assertIn('enhanced_analysis', data)
                self.assertIn('dimension_analysis', data)
                
                # 验证增强分析数据
                enhanced_analysis = data['enhanced_analysis']
                self.assertEqual(enhanced_analysis['confidence'], 0.92)
                self.assertEqual(enhanced_analysis['total_rounds'], 2)
                
                # 验证尺寸分析数据
                dimension_analysis = data['dimension_analysis']
                self.assertEqual(dimension_analysis['width'], 30)
                self.assertEqual(dimension_analysis['height'], 72)
                self.assertEqual(dimension_analysis['depth'], 56)
    
    def test_api_enhanced_ai_analysis_permission_denied(self):
        """测试API获取增强AI分析 - 权限拒绝"""
        # 创建另一个用户并分配任务
        other_user = User.objects.create_user(
            username='other_reviewer',
            email='other@test.com',
            password='testpass123'
        )
        
        self.review.assigned_to = other_user
        self.review.save()
        
        url = reverse('products:enhanced_review:api_enhanced_ai_analysis', args=[self.review.id])
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, 403)
        
        data = json.loads(response.content)
        self.assertFalse(data['success'])
        self.assertIn('无权限访问', data['error'])


class TestEnhancedReviewHelperMethods(TestCase):
    """测试增强审核界面的辅助方法"""
    
    def setUp(self):
        """设置测试数据"""
        self.user = User.objects.create_user(
            username='reviewer',
            email='reviewer@test.com',
            password='testpass123'
        )
    
    def test_calculate_data_completeness(self):
        """测试数据完整性计算"""
        from products.views.enhanced_review_interface import _calculate_data_completeness
        
        # 测试完整数据
        complete_data = {
            '产品编码': 'N-U30-7256-L',
            '产品描述': 'NOVO系列底柜',
            '宽度': '30',
            '高度': '72',
            '深度': '56'
        }
        
        result = _calculate_data_completeness(complete_data)
        
        self.assertEqual(result['score'], 1.0)
        self.assertEqual(result['complete_fields'], 5)
        self.assertEqual(result['total_fields'], 5)
        self.assertEqual(len(result['missing_fields']), 0)
        
        # 测试不完整数据
        incomplete_data = {
            '产品编码': 'N-U30-7256-L',
            '产品描述': 'NOVO系列底柜',
            '宽度': '30'
            # 缺少高度和深度
        }
        
        result = _calculate_data_completeness(incomplete_data)
        
        self.assertEqual(result['score'], 0.6)  # 3/5
        self.assertEqual(result['complete_fields'], 3)
        self.assertEqual(result['total_fields'], 5)
        self.assertEqual(len(result['missing_fields']), 2)
        self.assertIn('高度', result['missing_fields'])
        self.assertIn('深度', result['missing_fields'])
    
    def test_check_data_consistency(self):
        """测试数据一致性检查"""
        from products.views.enhanced_review_interface import _check_data_consistency
        
        # 测试一致数据
        consistent_data = {
            '产品编码': 'N-U30-7256-L',
            '产品描述': 'NOVO系列底柜',
            '宽度': '30'
        }
        
        result = _check_data_consistency(consistent_data)
        
        self.assertTrue(result['is_consistent'])
        self.assertEqual(len(result['issues']), 0)
        self.assertEqual(result['score'], 1.0)
        
        # 测试不一致数据
        inconsistent_data = {
            '产品编码': 'N-U30-7256-L',  # 编码显示宽度30
            '产品描述': 'NOVO系列底柜',
            '宽度': '45'  # 但实际宽度是45，不一致
        }
        
        result = _check_data_consistency(inconsistent_data)
        
        self.assertFalse(result['is_consistent'])
        self.assertGreater(len(result['issues']), 0)
        self.assertLess(result['score'], 1.0)
    
    def test_validate_data_format(self):
        """测试数据格式验证"""
        from products.views.enhanced_review_interface import _validate_data_format
        
        # 测试正确格式
        valid_data = {
            '产品编码': 'N-U30-7256-L',
            '宽度': '30',
            '高度': '72',
            '深度': '56'
        }
        
        result = _validate_data_format(valid_data)
        
        self.assertTrue(result['is_valid'])
        self.assertEqual(len(result['issues']), 0)
        self.assertEqual(result['score'], 1.0)
        
        # 测试错误格式
        invalid_data = {
            '产品编码': 'INVALID-CODE',  # 格式错误
            '宽度': 'abc',  # 非数字
            '高度': '-10',  # 负数
            '深度': '0'  # 零值
        }
        
        result = _validate_data_format(invalid_data)
        
        self.assertFalse(result['is_valid'])
        self.assertGreater(len(result['issues']), 0)
        self.assertLess(result['score'], 1.0)
