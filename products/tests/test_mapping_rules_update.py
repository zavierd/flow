"""
测试产品代码映射规则更新功能

测试review_service.py中的映射规则更新逻辑
创建日期：2025-07-31
"""

import json
from decimal import Decimal
from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from unittest.mock import Mock, patch

from products.models import (
    ReviewQueue, ImportRowData, AsyncImportTask, 
    CodeMappingRule, AIAnalysisHistory
)
from products.services.review_service import ReviewService


class TestMappingRulesUpdate(TestCase):
    """测试映射规则更新功能"""
    
    def setUp(self):
        """设置测试数据"""
        # 创建测试用户
        self.user = User.objects.create_user(
            username='test_reviewer',
            email='test@example.com',
            password='testpass123'
        )
        
        # 创建测试任务
        self.async_task = AsyncImportTask.objects.create(
            name='测试导入任务',
            created_by=self.user
        )
        
        # 创建测试行数据
        self.row_data = ImportRowData.objects.create(
            task=self.async_task,
            row_number=1,
            raw_data={
                '产品编码': 'N-U30-7256-L',
                '品牌': 'ROYANA',
                '分类': '地柜',
                '描述': '诺雅娜地柜左开门'
            },
            ai_analysis={
                'suggested_mapping': {
                    '产品编码': 'ROYANA-N-U30-7256-L',
                    '品牌': 'ROYANA',
                    '分类': '地柜',
                    '系列': 'NOVO'
                }
            },
            ai_confidence=0.85
        )
        
        # 创建测试审核队列
        self.review_queue = ReviewQueue.objects.create(
            row_data=self.row_data,
            priority='high',
            ai_summary={
                'confidence': 0.85,
                'suggested_mapping': self.row_data.ai_analysis['suggested_mapping']
            }
        )
        
        # 分配给测试用户
        self.review_queue.assigned_to = self.user
        self.review_queue.queue_status = 'in_review'
        self.review_queue.save()
        
        # 创建服务实例
        self.service = ReviewService()
    
    def test_extract_mapping_from_approve_decision(self):
        """测试从approve决定中提取映射关系"""
        mappings = self.service._extract_mapping_from_data(
            self.review_queue, 'approve', {}
        )
        
        self.assertEqual(len(mappings), 1)
        mapping = mappings[0]
        
        self.assertEqual(mapping['original_code'], 'N-U30-7256-L')
        self.assertEqual(mapping['standardized_code'], 'ROYANA-N-U30-7256-L')
        self.assertEqual(mapping['brand'], 'ROYANA')
        self.assertEqual(mapping['category'], '地柜')
        self.assertEqual(mapping['source'], 'learned')
        self.assertGreater(mapping['confidence'], 0.8)
    
    def test_extract_mapping_from_modify_decision(self):
        """测试从modify决定中提取映射关系"""
        corrected_data = {
            '产品编码': 'ROYANA-NOVO-U30-7256-L',
            '品牌': 'ROYANA',
            '分类': '地柜',
            '系列': 'NOVO'
        }
        
        mappings = self.service._extract_mapping_from_data(
            self.review_queue, 'modify', corrected_data
        )
        
        self.assertEqual(len(mappings), 1)
        mapping = mappings[0]
        
        self.assertEqual(mapping['original_code'], 'N-U30-7256-L')
        self.assertEqual(mapping['standardized_code'], 'ROYANA-NOVO-U30-7256-L')
        self.assertEqual(mapping['brand'], 'ROYANA')
        self.assertEqual(mapping['category'], '地柜')
        self.assertEqual(mapping['source'], 'learned')
        # modify决定的置信度应该略低于approve
        self.assertLess(mapping['confidence'], 0.95)
    
    def test_calculate_mapping_confidence(self):
        """测试置信度计算"""
        # 测试approve决定
        confidence_approve = self.service._calculate_mapping_confidence(
            self.review_queue, 'approve', {'产品编码': 'test', '品牌': 'test', '分类': 'test'}
        )
        self.assertGreater(confidence_approve, 0.9)
        
        # 测试modify决定
        confidence_modify = self.service._calculate_mapping_confidence(
            self.review_queue, 'modify', {'产品编码': 'test', '品牌': 'test', '分类': 'test'}
        )
        self.assertLess(confidence_modify, confidence_approve)
        
        # 测试数据不完整的情况
        confidence_incomplete = self.service._calculate_mapping_confidence(
            self.review_queue, 'approve', {'产品编码': 'test'}
        )
        self.assertLess(confidence_incomplete, confidence_approve)
    
    def test_create_new_mapping_rule(self):
        """测试创建新的映射规则"""
        mapping_data = {
            'original_code': 'TEST-001',
            'standardized_code': 'BRAND-TEST-001',
            'brand': 'TEST_BRAND',
            'category': '测试分类',
            'confidence': 0.9,
            'source': 'learned',
            'pattern_info': {'test': 'data'},
            'validation_rules': {'min_confidence': 0.7}
        }
        
        # 确保规则不存在
        self.assertFalse(
            CodeMappingRule.objects.filter(
                original_code='TEST-001',
                brand='TEST_BRAND'
            ).exists()
        )
        
        # 创建规则
        self.service._create_new_rule(mapping_data, self.user)
        
        # 验证规则已创建
        rule = CodeMappingRule.objects.get(
            original_code='TEST-001',
            brand='TEST_BRAND'
        )
        
        self.assertEqual(rule.standardized_code, 'BRAND-TEST-001')
        self.assertEqual(rule.category, '测试分类')
        self.assertEqual(rule.confidence, 0.9)
        self.assertEqual(rule.source, 'learned')
        self.assertEqual(rule.usage_count, 1)
        self.assertEqual(rule.success_rate, 1.0)
    
    def test_update_existing_mapping_rule(self):
        """测试更新现有的映射规则"""
        # 创建现有规则
        existing_rule = CodeMappingRule.objects.create(
            original_code='EXIST-001',
            standardized_code='OLD-EXIST-001',
            brand='EXIST_BRAND',
            category='旧分类',
            confidence=0.7,
            source='system',
            usage_count=5,
            success_rate=0.8
        )
        
        mapping_data = {
            'original_code': 'EXIST-001',
            'standardized_code': 'NEW-EXIST-001',
            'brand': 'EXIST_BRAND',
            'category': '新分类',
            'confidence': 0.9,
            'source': 'learned',
            'pattern_info': {'updated': True}
        }
        
        # 更新规则
        self.service._update_existing_rule(existing_rule, mapping_data, self.user)
        
        # 重新加载规则
        existing_rule.refresh_from_db()
        
        # 验证更新
        self.assertEqual(existing_rule.standardized_code, 'NEW-EXIST-001')
        self.assertEqual(existing_rule.category, '新分类')
        self.assertEqual(existing_rule.usage_count, 6)  # 应该增加1
        # 置信度应该是加权平均
        expected_confidence = (0.7 * 5 + 0.9 * 1) / 6
        self.assertAlmostEqual(existing_rule.confidence, expected_confidence, places=2)
    
    def test_empty_product_code_handling(self):
        """测试空产品编码的处理"""
        # 创建空编码的行数据
        empty_row_data = ImportRowData.objects.create(
            task=self.async_task,
            row_number=2,
            raw_data={
                '产品编码': '',  # 空编码
                '品牌': 'TEST',
                '分类': '测试'
            },
            ai_analysis={'suggested_mapping': {}}
        )
        
        empty_review = ReviewQueue.objects.create(
            row_data=empty_row_data,
            priority='normal',
            ai_summary={}
        )
        
        # 测试提取映射关系
        mappings = self.service._extract_mapping_from_data(
            empty_review, 'approve', {}
        )
        
        # 应该返回空列表
        self.assertEqual(len(mappings), 0)


class TestMappingRulesIntegration(TestCase):
    """测试映射规则更新的集成功能"""

    def setUp(self):
        """设置测试数据"""
        self.user = User.objects.create_user(
            username='integration_test',
            email='integration@example.com',
            password='testpass123'
        )

        self.async_task = AsyncImportTask.objects.create(
            name='集成测试任务',
            created_by=self.user
        )

        self.service = ReviewService()

    def test_submit_review_approve_creates_mapping_rule(self):
        """测试提交approve审核会创建映射规则"""
        # 创建测试数据
        row_data = ImportRowData.objects.create(
            task=self.async_task,
            row_number=1,
            raw_data={
                '产品编码': 'INT-TEST-001',
                '品牌': 'INTEGRATION',
                '分类': '集成测试'
            },
            ai_analysis={
                'suggested_mapping': {
                    '产品编码': 'INTEGRATION-INT-TEST-001',
                    '品牌': 'INTEGRATION',
                    '分类': '集成测试'
                }
            },
            ai_confidence=0.88
        )

        review_queue = ReviewQueue.objects.create(
            row_data=row_data,
            priority='normal',
            ai_summary={'confidence': 0.88},
            assigned_to=self.user,
            queue_status='in_review'
        )

        # 确保映射规则不存在
        self.assertFalse(
            CodeMappingRule.objects.filter(
                original_code='INT-TEST-001',
                brand='INTEGRATION'
            ).exists()
        )

        # 提交审核
        result = self.service.submit_review(
            review_id=review_queue.id,
            user=self.user,
            decision='approve',
            feedback='测试通过'
        )

        # 验证审核成功
        self.assertTrue(result['success'])
        self.assertEqual(result['decision'], 'approve')

        # 验证映射规则已创建
        rule = CodeMappingRule.objects.get(
            original_code='INT-TEST-001',
            brand='INTEGRATION'
        )

        self.assertEqual(rule.standardized_code, 'INTEGRATION-INT-TEST-001')
        self.assertEqual(rule.category, '集成测试')
        self.assertEqual(rule.source, 'learned')
        self.assertGreater(rule.confidence, 0.8)

    def test_submit_review_modify_creates_mapping_rule(self):
        """测试提交modify审核会创建映射规则"""
        row_data = ImportRowData.objects.create(
            task=self.async_task,
            row_number=2,
            raw_data={
                '产品编码': 'MOD-TEST-002',
                '品牌': 'MODIFY_TEST',
                '分类': '修改测试'
            },
            ai_analysis={
                'suggested_mapping': {
                    '产品编码': 'WRONG-MOD-TEST-002',
                    '品牌': 'MODIFY_TEST',
                    '分类': '修改测试'
                }
            },
            ai_confidence=0.65
        )

        review_queue = ReviewQueue.objects.create(
            row_data=row_data,
            priority='high',
            ai_summary={'confidence': 0.65},
            assigned_to=self.user,
            queue_status='in_review'
        )

        # 人工修正的数据
        corrected_data = {
            '产品编码': 'CORRECT-MOD-TEST-002',
            '品牌': 'MODIFY_TEST',
            '分类': '修改测试',
            '系列': 'CORRECTED'
        }

        # 提交审核
        result = self.service.submit_review(
            review_id=review_queue.id,
            user=self.user,
            decision='modify',
            corrected_data=corrected_data,
            feedback='需要修正产品编码'
        )

        # 验证审核成功
        self.assertTrue(result['success'])
        self.assertEqual(result['decision'], 'modify')

        # 验证映射规则已创建
        rule = CodeMappingRule.objects.get(
            original_code='MOD-TEST-002',
            brand='MODIFY_TEST'
        )

        self.assertEqual(rule.standardized_code, 'CORRECT-MOD-TEST-002')
        self.assertEqual(rule.category, '修改测试')
        self.assertEqual(rule.source, 'learned')
        # modify决定的置信度应该适中
        self.assertGreater(rule.confidence, 0.7)
        self.assertLess(rule.confidence, 0.95)

    def test_submit_review_reject_does_not_create_mapping_rule(self):
        """测试提交reject审核不会创建映射规则"""
        row_data = ImportRowData.objects.create(
            task=self.async_task,
            row_number=3,
            raw_data={
                '产品编码': 'REJ-TEST-003',
                '品牌': 'REJECT_TEST',
                '分类': '拒绝测试'
            },
            ai_analysis={
                'suggested_mapping': {
                    '产品编码': 'WRONG-REJ-TEST-003',
                    '品牌': 'REJECT_TEST',
                    '分类': '拒绝测试'
                }
            },
            ai_confidence=0.3
        )

        review_queue = ReviewQueue.objects.create(
            row_data=row_data,
            priority='low',
            ai_summary={'confidence': 0.3},
            assigned_to=self.user,
            queue_status='in_review'
        )

        # 提交审核
        result = self.service.submit_review(
            review_id=review_queue.id,
            user=self.user,
            decision='reject',
            feedback='AI分析完全错误'
        )

        # 验证审核成功
        self.assertTrue(result['success'])
        self.assertEqual(result['decision'], 'reject')

        # 验证映射规则未创建
        self.assertFalse(
            CodeMappingRule.objects.filter(
                original_code='REJ-TEST-003',
                brand='REJECT_TEST'
            ).exists()
        )

    def test_duplicate_mapping_rule_update(self):
        """测试重复映射规则的更新逻辑"""
        # 创建现有规则
        existing_rule = CodeMappingRule.objects.create(
            original_code='DUP-TEST-004',
            standardized_code='OLD-DUP-TEST-004',
            brand='DUPLICATE_TEST',
            category='重复测试',
            confidence=0.75,
            source='system',
            usage_count=3,
            success_rate=0.9
        )

        # 创建新的审核数据
        row_data = ImportRowData.objects.create(
            task=self.async_task,
            row_number=4,
            raw_data={
                '产品编码': 'DUP-TEST-004',
                '品牌': 'DUPLICATE_TEST',
                '分类': '重复测试'
            },
            ai_analysis={
                'suggested_mapping': {
                    '产品编码': 'NEW-DUP-TEST-004',
                    '品牌': 'DUPLICATE_TEST',
                    '分类': '重复测试'
                }
            },
            ai_confidence=0.92
        )

        review_queue = ReviewQueue.objects.create(
            row_data=row_data,
            priority='normal',
            ai_summary={'confidence': 0.92},
            assigned_to=self.user,
            queue_status='in_review'
        )

        # 提交审核
        result = self.service.submit_review(
            review_id=review_queue.id,
            user=self.user,
            decision='approve',
            feedback='更新现有规则'
        )

        # 验证审核成功
        self.assertTrue(result['success'])

        # 验证规则已更新而不是创建新的
        rules = CodeMappingRule.objects.filter(
            original_code='DUP-TEST-004',
            brand='DUPLICATE_TEST'
        )
        self.assertEqual(rules.count(), 1)

        updated_rule = rules.first()
        self.assertEqual(updated_rule.standardized_code, 'NEW-DUP-TEST-004')
        self.assertEqual(updated_rule.usage_count, 4)  # 应该增加1
        # 置信度应该是加权平均
        expected_confidence = (0.75 * 3 + 0.95 * 1) / 4  # approve会增加置信度
        self.assertAlmostEqual(updated_rule.confidence, expected_confidence, places=1)
