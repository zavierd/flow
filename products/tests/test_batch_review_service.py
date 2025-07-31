"""
批量审核服务测试
"""

import json
from django.test import TestCase
from django.contrib.auth.models import User
from unittest.mock import patch, MagicMock

from products.models import ReviewQueue, ImportRowData, AsyncImportTask
from products.services.batch_review_service import (
    BatchReviewService, BatchDecision, BatchOperationResult, QuickTemplate,
    batch_review_service
)


class TestBatchReviewService(TestCase):
    """测试批量审核服务"""
    
    def setUp(self):
        """设置测试数据"""
        self.service = BatchReviewService()
        
        # 创建测试用户
        self.user = User.objects.create_user(
            username='reviewer',
            email='reviewer@test.com',
            password='testpass123'
        )
        
        # 创建测试任务
        self.task = AsyncImportTask.objects.create(
            name='测试导入任务',
            created_by=self.user,
            total_rows=10,
            processed_rows=5,
            success_rows=4
        )
        
        # 创建测试行数据和审核队列
        self.reviews = []
        for i in range(5):
            row_data = ImportRowData.objects.create(
                task=self.task,
                row_number=i + 1,
                raw_data={
                    '产品编码': f'N-U{30+i*10}-7256-L',
                    '产品描述': f'NOVO系列底柜 宽{30+i*10}高72深56',
                    '宽度': str(30 + i * 10),
                    '高度': '72',
                    '深度': '56'
                },
                ai_analysis={
                    '系列': 'NOVO',
                    '类型代码': 'U',
                    '宽度': 30 + i * 10,
                    '高度': 72,
                    '深度': 56
                }
            )
            
            review = ReviewQueue.objects.create(
                row_data=row_data,
                queue_status='pending',
                priority='normal',
                ai_summary={
                    'confidence': 0.9 - i * 0.1,  # 递减的置信度
                    'summary': f'AI分析结果摘要 {i+1}'
                }
            )
            self.reviews.append(review)
    
    def test_batch_decision_creation(self):
        """测试批量决策创建"""
        review_ids = [r.id for r in self.reviews[:3]]
        
        batch_decision = BatchDecision(
            decision='approve',
            review_ids=review_ids,
            feedback='批量批准测试',
            confidence_rating=5
        )
        
        self.assertEqual(batch_decision.decision, 'approve')
        self.assertEqual(len(batch_decision.review_ids), 3)
        self.assertEqual(batch_decision.feedback, '批量批准测试')
        self.assertEqual(batch_decision.confidence_rating, 5)
    
    def test_get_quick_templates(self):
        """测试获取快速模板"""
        templates = self.service.get_quick_templates()
        
        self.assertIsInstance(templates, dict)
        self.assertIn('high_confidence_approve', templates)
        self.assertIn('low_confidence_expert', templates)
        self.assertIn('format_error_reject', templates)
        self.assertIn('dimension_mismatch_modify', templates)
        
        # 验证模板结构
        template = templates['high_confidence_approve']
        self.assertIsInstance(template, QuickTemplate)
        self.assertEqual(template.decision, 'approve')
        self.assertTrue(template.auto_apply)
    
    def test_validate_batch_reviews(self):
        """测试批量审核验证"""
        # 测试有效的审核任务
        valid_reviews = ReviewQueue.objects.filter(id__in=[r.id for r in self.reviews[:2]])
        result = self.service._validate_batch_reviews(valid_reviews, self.user)
        
        self.assertTrue(result['valid'])
        
        # 测试分配给其他用户的任务
        other_user = User.objects.create_user(
            username='other_reviewer',
            email='other@test.com',
            password='testpass123'
        )
        
        self.reviews[0].assigned_to = other_user
        self.reviews[0].save()
        
        invalid_reviews = ReviewQueue.objects.filter(id=self.reviews[0].id)
        result = self.service._validate_batch_reviews(invalid_reviews, self.user)
        
        self.assertFalse(result['valid'])
        self.assertIn('无权限审核', result['error'])
    
    def test_apply_quick_template(self):
        """测试应用快速模板"""
        review_ids = [r.id for r in self.reviews[:2]]
        
        batch_decision = BatchDecision(
            decision='',
            review_ids=review_ids,
            feedback=''
        )
        
        # 应用高置信度批准模板
        updated_decision = self.service._apply_quick_template(
            batch_decision, 'high_confidence_approve'
        )
        
        self.assertEqual(updated_decision.decision, 'approve')
        self.assertEqual(updated_decision.feedback, 'AI分析置信度高，自动批准')
    
    def test_analyze_batch_characteristics(self):
        """测试批量任务特征分析"""
        reviews = ReviewQueue.objects.filter(id__in=[r.id for r in self.reviews])
        
        analysis = self.service._analyze_batch_characteristics(reviews)
        
        self.assertEqual(analysis['total_count'], 5)
        self.assertIn('avg_confidence', analysis)
        self.assertIn('high_confidence_count', analysis)
        self.assertIn('low_confidence_count', analysis)
        self.assertIn('confidence_distribution', analysis)
        
        # 验证置信度分布
        confidence_dist = analysis['confidence_distribution']
        self.assertIn('high', confidence_dist)
        self.assertIn('medium', confidence_dist)
        self.assertIn('low', confidence_dist)
    
    def test_generate_batch_suggestions(self):
        """测试生成批量建议"""
        analysis = {
            'total_count': 10,
            'high_confidence_count': 3,
            'low_confidence_count': 2,
            'validation_issues_count': 1
        }
        
        suggestions = self.service._generate_batch_suggestions(analysis)
        
        self.assertIsInstance(suggestions, list)
        self.assertGreater(len(suggestions), 0)
        
        # 验证建议结构
        suggestion = suggestions[0]
        self.assertIn('type', suggestion)
        self.assertIn('title', suggestion)
        self.assertIn('description', suggestion)
        self.assertIn('count', suggestion)
    
    def test_check_template_conditions(self):
        """测试模板条件检查"""
        # 测试高置信度条件
        high_confidence_analysis = {
            'avg_confidence': 0.95,
            'validation_issues_count': 0
        }
        
        high_confidence_conditions = {
            'min_confidence': 0.9,
            'no_validation_issues': True
        }
        
        result = self.service._check_template_conditions(
            high_confidence_analysis, high_confidence_conditions
        )
        self.assertTrue(result)
        
        # 测试低置信度条件
        low_confidence_analysis = {
            'avg_confidence': 0.5
        }
        
        low_confidence_conditions = {
            'max_confidence': 0.6
        }
        
        result = self.service._check_template_conditions(
            low_confidence_analysis, low_confidence_conditions
        )
        self.assertTrue(result)
        
        # 测试不满足条件
        result = self.service._check_template_conditions(
            high_confidence_analysis, low_confidence_conditions
        )
        self.assertFalse(result)
    
    def test_check_validation_issues(self):
        """测试验证问题检查"""
        # 测试无验证问题的审核
        review_no_issues = self.reviews[0]
        review_no_issues.ai_summary = {
            'validation_summary': {
                'critical_issues': [],
                'validation_score': 0.95
            }
        }
        review_no_issues.save()
        
        result = self.service._check_validation_issues(review_no_issues)
        self.assertFalse(result)
        
        # 测试有验证问题的审核
        review_with_issues = self.reviews[1]
        review_with_issues.ai_summary = {
            'validation_summary': {
                'critical_issues': ['缺少必需字段'],
                'validation_score': 0.6
            }
        }
        review_with_issues.save()
        
        result = self.service._check_validation_issues(review_with_issues)
        self.assertTrue(result)
    
    def test_check_format_errors(self):
        """测试格式错误检查"""
        # 测试正确格式
        review_correct = self.reviews[0]
        result = self.service._check_format_errors(review_correct)
        self.assertFalse(result)
        
        # 测试错误格式
        review_error = self.reviews[1]
        review_error.row_data.raw_data['产品编码'] = 'INVALID-CODE'
        review_error.row_data.save()
        
        result = self.service._check_format_errors(review_error)
        self.assertTrue(result)
    
    def test_check_dimension_mismatch(self):
        """测试尺寸不匹配检查"""
        # 测试匹配的尺寸
        review_match = self.reviews[0]
        result = self.service._check_dimension_mismatch(review_match)
        self.assertFalse(result)
        
        # 测试不匹配的尺寸
        review_mismatch = self.reviews[1]
        review_mismatch.row_data.raw_data['宽度'] = '100'  # 与编码中的宽度不匹配
        review_mismatch.row_data.save()
        
        result = self.service._check_dimension_mismatch(review_mismatch)
        self.assertTrue(result)
    
    def test_get_batch_suggestions(self):
        """测试获取批量建议"""
        review_ids = [r.id for r in self.reviews[:3]]
        
        result = self.service.get_batch_suggestions(review_ids, self.user)
        
        self.assertTrue(result['success'])
        self.assertEqual(result['total_count'], 3)
        self.assertIn('analysis', result)
        self.assertIn('suggestions', result)
        self.assertIn('applicable_templates', result)
        self.assertIn('quick_actions', result)
    
    def test_get_batch_suggestions_empty_ids(self):
        """测试获取批量建议 - 空ID列表"""
        result = self.service.get_batch_suggestions([], self.user)
        
        self.assertFalse(result['success'])
        self.assertIn('没有找到有效的审核任务', result['error'])
    
    @patch('products.services.batch_review_service.EnhancedReviewService')
    def test_execute_batch_decision_success(self, mock_enhanced_service):
        """测试执行批量决策 - 成功"""
        # 模拟增强审核服务
        mock_service_instance = mock_enhanced_service.return_value
        mock_service_instance.submit_review.return_value = {
            'success': True,
            'message': '审核提交成功'
        }
        
        review_ids = [r.id for r in self.reviews[:2]]
        
        batch_decision = BatchDecision(
            decision='approve',
            review_ids=review_ids,
            feedback='批量批准测试',
            confidence_rating=5
        )
        
        result = self.service.execute_batch_decision(batch_decision, self.user)
        
        self.assertTrue(result.success)
        self.assertEqual(result.total_count, 2)
        self.assertEqual(result.success_count, 2)
        self.assertEqual(result.failed_count, 0)
        self.assertEqual(len(result.success_ids), 2)
    
    @patch('products.services.batch_review_service.EnhancedReviewService')
    def test_execute_batch_decision_partial_failure(self, mock_enhanced_service):
        """测试执行批量决策 - 部分失败"""
        # 模拟增强审核服务
        mock_service_instance = mock_enhanced_service.return_value
        
        def mock_submit_review(*args, **kwargs):
            review_id = kwargs.get('review_id')
            if review_id == self.reviews[0].id:
                return {'success': True, 'message': '审核提交成功'}
            else:
                return {'success': False, 'error': '审核提交失败'}
        
        mock_service_instance.submit_review.side_effect = mock_submit_review
        
        review_ids = [r.id for r in self.reviews[:2]]
        
        batch_decision = BatchDecision(
            decision='approve',
            review_ids=review_ids,
            feedback='批量批准测试'
        )
        
        result = self.service.execute_batch_decision(batch_decision, self.user)
        
        self.assertFalse(result.success)  # 有失败项
        self.assertEqual(result.total_count, 2)
        self.assertEqual(result.success_count, 1)
        self.assertEqual(result.failed_count, 1)
        self.assertEqual(len(result.success_ids), 1)
        self.assertEqual(len(result.failed_items), 1)
    
    def test_apply_smart_batch_processing(self):
        """测试智能批量处理"""
        # 设置不同置信度的审核任务
        for i, review in enumerate(self.reviews):
            review.ai_summary = {
                'confidence': 0.95 - i * 0.2  # 0.95, 0.75, 0.55, 0.35, 0.15
            }
            review.save()
        
        review_ids = [r.id for r in self.reviews]
        
        with patch('products.services.batch_review_service.EnhancedReviewService') as mock_enhanced_service:
            mock_service_instance = mock_enhanced_service.return_value
            mock_service_instance.submit_review.return_value = {
                'success': True,
                'message': '审核提交成功'
            }
            
            result = self.service.apply_smart_batch_processing(
                review_ids=review_ids,
                user=self.user,
                auto_approve_threshold=0.9,
                auto_expert_threshold=0.6
            )
            
            self.assertTrue(result.success)
            self.assertIn('auto_approved', result.summary)
            self.assertIn('auto_expert', result.summary)
            self.assertIn('manual_review', result.summary)
    
    def test_create_custom_template(self):
        """测试创建自定义模板"""
        result = self.service.create_custom_template(
            name='自定义批准模板',
            decision='approve',
            description='自定义的批准模板',
            conditions={'min_confidence': 0.8},
            default_feedback='自定义批准反馈',
            user=self.user
        )
        
        self.assertTrue(result['success'])
        self.assertIn('template_key', result)
        self.assertIn('template', result)
        
        template_data = result['template']
        self.assertEqual(template_data['name'], '自定义批准模板')
        self.assertEqual(template_data['decision'], 'approve')
    
    def test_global_service_instance(self):
        """测试全局服务实例"""
        self.assertIsNotNone(batch_review_service)
        self.assertIsInstance(batch_review_service, BatchReviewService)
        
        # 验证可以正常使用
        templates = batch_review_service.get_quick_templates()
        self.assertIsInstance(templates, dict)


class TestBatchOperationResult(TestCase):
    """测试批量操作结果数据类"""
    
    def test_batch_operation_result_creation(self):
        """测试批量操作结果创建"""
        result = BatchOperationResult(
            success=True,
            total_count=10,
            success_count=8,
            failed_count=2,
            success_ids=[1, 2, 3, 4, 5, 6, 7, 8],
            failed_items=[
                {'review_id': 9, 'error': '错误1'},
                {'review_id': 10, 'error': '错误2'}
            ],
            processing_time=5.5,
            summary={'auto_approved': 5, 'manual_review': 3}
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.total_count, 10)
        self.assertEqual(result.success_count, 8)
        self.assertEqual(result.failed_count, 2)
        self.assertEqual(len(result.success_ids), 8)
        self.assertEqual(len(result.failed_items), 2)
        self.assertEqual(result.processing_time, 5.5)
        self.assertIn('auto_approved', result.summary)


class TestQuickTemplate(TestCase):
    """测试快速模板数据类"""
    
    def test_quick_template_creation(self):
        """测试快速模板创建"""
        template = QuickTemplate(
            name='测试模板',
            decision='approve',
            description='测试模板描述',
            conditions={'min_confidence': 0.9},
            default_feedback='测试反馈',
            auto_apply=True
        )
        
        self.assertEqual(template.name, '测试模板')
        self.assertEqual(template.decision, 'approve')
        self.assertEqual(template.description, '测试模板描述')
        self.assertEqual(template.conditions['min_confidence'], 0.9)
        self.assertEqual(template.default_feedback, '测试反馈')
        self.assertTrue(template.auto_apply)
