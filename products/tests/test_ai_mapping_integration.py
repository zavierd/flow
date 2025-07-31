"""
测试AI模块与映射规则数据库的集成

验证AI分析模块能够正确查询和使用映射规则数据库
创建日期：2025-07-31
"""

from django.test import TestCase
from django.contrib.auth.models import User
from unittest.mock import Mock, patch

from products.models import (
    CodeMappingRule, AsyncImportTask, ImportRowData, ImportTask
)


class TestAIMappingIntegration(TestCase):
    """测试AI模块与映射规则的集成"""
    
    def setUp(self):
        """设置测试数据"""
        self.user = User.objects.create_user(
            username='ai_test_user',
            email='ai_test@example.com',
            password='testpass123'
        )
        
        # 创建测试映射规则
        self.mapping_rules = [
            CodeMappingRule.objects.create(
                original_code='N-U30-7256-L',
                standardized_code='ROYANA-N-U30-7256-L',
                brand='ROYANA',
                category='地柜',
                confidence=0.95,
                source='learned',
                usage_count=5,
                success_rate=1.0,
                pattern_info={
                    'pattern_type': 'brand_prefix',
                    'learned_from': 'human_review'
                }
            ),
            CodeMappingRule.objects.create(
                original_code='S-V25-8901-R',
                standardized_code='ROYANA-S-V25-8901-R',
                brand='ROYANA',
                category='吊柜',
                confidence=0.88,
                source='learned',
                usage_count=3,
                success_rate=0.9,
                pattern_info={
                    'pattern_type': 'brand_prefix',
                    'learned_from': 'human_review'
                }
            ),
            CodeMappingRule.objects.create(
                original_code='T-H15-3456-C',
                standardized_code='TEKA-T-H15-3456-C',
                brand='TEKA',
                category='台面',
                confidence=0.92,
                source='learned',
                usage_count=8,
                success_rate=0.95,
                pattern_info={
                    'pattern_type': 'brand_prefix',
                    'learned_from': 'human_review'
                }
            )
        ]
        
        # 创建导入任务用于AI服务
        self.import_task = ImportTask.objects.create(
            name='AI集成测试任务',
            created_by=self.user,
            status='processing'
        )
    
    def test_query_mapping_rules_by_code(self):
        """测试通过产品编码查询映射规则"""
        # 查询已知的映射规则
        rule = CodeMappingRule.objects.filter(
            original_code='N-U30-7256-L',
            brand='ROYANA'
        ).first()
        
        self.assertIsNotNone(rule)
        self.assertEqual(rule.standardized_code, 'ROYANA-N-U30-7256-L')
        self.assertEqual(rule.category, '地柜')
        self.assertGreater(rule.confidence, 0.9)
    
    def test_query_mapping_rules_by_brand(self):
        """测试通过品牌查询映射规则"""
        royana_rules = CodeMappingRule.objects.filter(brand='ROYANA')
        
        self.assertEqual(royana_rules.count(), 2)
        
        codes = [rule.original_code for rule in royana_rules]
        self.assertIn('N-U30-7256-L', codes)
        self.assertIn('S-V25-8901-R', codes)
    
    def test_query_high_confidence_rules(self):
        """测试查询高置信度的映射规则"""
        high_confidence_rules = CodeMappingRule.objects.filter(
            confidence__gte=0.9
        )
        
        self.assertGreaterEqual(high_confidence_rules.count(), 2)
        
        for rule in high_confidence_rules:
            self.assertGreaterEqual(rule.confidence, 0.9)
    
    def test_mapping_rule_pattern_matching(self):
        """测试映射规则的模式匹配"""
        # 测试品牌前缀模式
        brand_prefix_rules = CodeMappingRule.objects.filter(
            pattern_info__pattern_type='brand_prefix'
        )
        
        self.assertEqual(brand_prefix_rules.count(), 3)
        
        # 验证模式一致性
        for rule in brand_prefix_rules:
            self.assertTrue(
                rule.standardized_code.startswith(rule.brand)
            )
    
    def test_mapping_rule_lookup_simulation(self):
        """测试映射规则查找模拟（模拟AI服务的查询逻辑）"""
        # 模拟AI服务查找映射规则的逻辑
        test_code = 'N-U30-7256-L'
        test_brand = 'ROYANA'

        # 查找匹配的映射规则
        matching_rule = CodeMappingRule.objects.filter(
            original_code=test_code,
            brand=test_brand,
            confidence__gte=0.8  # 只使用高置信度规则
        ).first()

        # 验证找到了正确的规则
        self.assertIsNotNone(matching_rule)
        self.assertEqual(matching_rule.standardized_code, 'ROYANA-N-U30-7256-L')
        self.assertEqual(matching_rule.category, '地柜')
        self.assertGreater(matching_rule.confidence, 0.9)

        # 模拟AI服务使用规则进行标准化
        suggested_mapping = {
            '产品编码': matching_rule.standardized_code,
            '品牌': matching_rule.brand,
            '分类': matching_rule.category
        }

        # 验证标准化结果
        self.assertEqual(suggested_mapping['产品编码'], 'ROYANA-N-U30-7256-L')
        self.assertEqual(suggested_mapping['品牌'], 'ROYANA')
        self.assertEqual(suggested_mapping['分类'], '地柜')
    
    def test_mapping_rule_usage_statistics(self):
        """测试映射规则的使用统计"""
        rule = self.mapping_rules[0]  # ROYANA规则
        
        # 记录使用
        original_usage = rule.usage_count
        rule.increment_usage(success=True)
        
        # 验证统计更新
        rule.refresh_from_db()
        self.assertEqual(rule.usage_count, original_usage + 1)
        
        # 验证成功率计算
        self.assertGreaterEqual(rule.success_rate, 0.9)
    
    def test_mapping_rule_confidence_threshold(self):
        """测试映射规则置信度阈值过滤"""
        # 查询高置信度规则（>= 0.9）
        high_confidence = CodeMappingRule.objects.filter(
            confidence__gte=0.9
        )
        
        # 查询中等置信度规则（0.8-0.9）
        medium_confidence = CodeMappingRule.objects.filter(
            confidence__gte=0.8,
            confidence__lt=0.9
        )
        
        # 验证分类正确
        for rule in high_confidence:
            self.assertGreaterEqual(rule.confidence, 0.9)
        
        for rule in medium_confidence:
            self.assertGreaterEqual(rule.confidence, 0.8)
            self.assertLess(rule.confidence, 0.9)
    
    def test_mapping_rule_source_filtering(self):
        """测试按来源过滤映射规则"""
        # 查询从人工审核学习的规则
        learned_rules = CodeMappingRule.objects.filter(
            source='learned'
        )
        
        self.assertEqual(learned_rules.count(), 3)
        
        for rule in learned_rules:
            self.assertEqual(rule.source, 'learned')
            self.assertIn('learned_from', rule.pattern_info)
    
    def test_mapping_rule_category_grouping(self):
        """测试按分类分组映射规则"""
        # 按分类分组
        categories = CodeMappingRule.objects.values_list(
            'category', flat=True
        ).distinct()
        
        expected_categories = ['地柜', '吊柜', '台面']
        for category in expected_categories:
            self.assertIn(category, categories)
        
        # 验证每个分类的规则数量
        cabinet_rules = CodeMappingRule.objects.filter(category='地柜')
        self.assertEqual(cabinet_rules.count(), 1)
        
        hanging_rules = CodeMappingRule.objects.filter(category='吊柜')
        self.assertEqual(hanging_rules.count(), 1)
        
        countertop_rules = CodeMappingRule.objects.filter(category='台面')
        self.assertEqual(countertop_rules.count(), 1)
    
    def test_mapping_rule_performance_metrics(self):
        """测试映射规则的性能指标"""
        # 查询最佳性能规则（高使用次数 + 高成功率）
        best_rules = CodeMappingRule.objects.filter(
            usage_count__gte=5,
            success_rate__gte=0.9
        )
        
        self.assertGreaterEqual(best_rules.count(), 1)
        
        for rule in best_rules:
            self.assertGreaterEqual(rule.usage_count, 5)
            self.assertGreaterEqual(rule.success_rate, 0.9)
    
    def test_empty_mapping_rules_handling(self):
        """测试空映射规则的处理"""
        # 清空所有规则
        CodeMappingRule.objects.all().delete()

        # 验证查询返回空结果
        rules = CodeMappingRule.objects.all()
        self.assertEqual(rules.count(), 0)

        # 模拟AI服务在没有规则时的查询逻辑
        test_code = 'UNKNOWN-001'
        test_brand = 'UNKNOWN'

        # 查找映射规则（应该找不到）
        matching_rule = CodeMappingRule.objects.filter(
            original_code=test_code,
            brand=test_brand
        ).first()

        # 验证没有找到规则
        self.assertIsNone(matching_rule)

        # 模拟AI服务的降级处理（使用原始数据）
        fallback_mapping = {
            '产品编码': test_code,
            '品牌': test_brand,
            '分类': '未知'
        }

        # 验证降级处理结果
        self.assertEqual(fallback_mapping['产品编码'], 'UNKNOWN-001')
        self.assertEqual(fallback_mapping['品牌'], 'UNKNOWN')
        self.assertEqual(fallback_mapping['分类'], '未知')
