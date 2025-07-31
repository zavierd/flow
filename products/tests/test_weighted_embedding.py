"""
加权嵌入服务测试
"""

import unittest
from django.test import TestCase
import numpy as np

from products.services.weighted_embedding_service import WeightedEmbeddingService
from products.services.enhanced_embedding_service import EnhancedEmbeddingService


class TestWeightedEmbeddingService(TestCase):
    """测试加权嵌入服务"""
    
    def setUp(self):
        self.weighted_service = WeightedEmbeddingService()
        self.test_data = {
            'code': 'N-U30-7256-L/R',
            '产品编码': 'N-U30-7256-L/R',
            'description': '单门底柜',
            '产品描述': '单门底柜',
            'series': 'NOVO',
            '系列': 'NOVO',
            'brand': 'ROYANA',
            '品牌': 'ROYANA',
            'width': 30,
            'height': 72,
            'depth': 56,
            'price': 3730
        }
    
    def test_generate_weighted_embedding_text(self):
        """测试生成加权嵌入文本"""
        weighted_text = self.weighted_service.generate_weighted_embedding_text(self.test_data)
        
        # 验证结果不为空
        self.assertIsNotNone(weighted_text)
        self.assertGreater(len(weighted_text), 0)
        
        # 验证code字段被强化（应该出现多次）
        self.assertIn('N-U30-7256-L/R', weighted_text)
        
        # 验证特殊标记
        self.assertIn('[CODE]', weighted_text)
        self.assertIn('[/CODE]', weighted_text)
        
        # 验证code字段出现次数多于或等于其他字段
        code_count = weighted_text.count('N-U30-7256-L/R')
        desc_count = weighted_text.count('单门底柜')
        self.assertGreaterEqual(code_count, desc_count)

        # 验证code字段至少出现2次（由于重复策略）
        self.assertGreaterEqual(code_count, 2)
    
    def test_extract_and_enhance_code(self):
        """测试code字段提取和增强"""
        enhanced_code = self.weighted_service._extract_and_enhance_code(self.test_data)
        
        # 验证增强结果
        self.assertIsNotNone(enhanced_code)
        self.assertIn('N-U30-7256-L/R', enhanced_code)
        self.assertIn('[CODE]', enhanced_code)
        self.assertIn('[/CODE]', enhanced_code)
        
        # 验证重复次数
        code_count = enhanced_code.count('N-U30-7256-L/R')
        self.assertGreaterEqual(code_count, 2)  # 至少重复2次
    
    def test_analyze_code_pattern(self):
        """测试编码模式分析"""
        pattern_info = self.weighted_service._analyze_code_pattern('N-U30-7256-L/R')
        
        # 验证模式分析结果
        self.assertIsNotNone(pattern_info)
        self.assertIn('编码模式', pattern_info)
        self.assertIn('编码段数', pattern_info)
        self.assertIn('左右开门标识', pattern_info)
        self.assertIn('包含数字', pattern_info)
        self.assertIn('包含字母', pattern_info)
    
    def test_get_field_weight(self):
        """测试字段权重获取"""
        # 测试code字段高权重
        code_weight = self.weighted_service._get_field_weight('code')
        self.assertEqual(code_weight, 3.0)
        
        # 测试描述字段中等权重
        desc_weight = self.weighted_service._get_field_weight('description')
        self.assertEqual(desc_weight, 1.5)
        
        # 测试默认权重
        default_weight = self.weighted_service._get_field_weight('unknown_field')
        self.assertEqual(default_weight, 1.0)
        
        # 测试重点字段额外权重
        focus_weight = self.weighted_service._get_field_weight('description', ['description'])
        self.assertEqual(focus_weight, 2.25)  # 1.5 * 1.5
    
    def test_apply_field_weight(self):
        """测试字段权重应用"""
        # 测试高权重字段
        high_weight_text = self.weighted_service._apply_field_weight(
            'code', 'N-U30', 3.0
        )
        self.assertIn('[CODE]', high_weight_text)
        self.assertEqual(high_weight_text.count('N-U30'), 3)
        
        # 测试低权重字段
        low_weight_text = self.weighted_service._apply_field_weight(
            'price', '3730', 0.6
        )
        self.assertEqual(low_weight_text, '3730')  # 权重<1时只出现一次
    
    def test_calculate_embedding_weights(self):
        """测试嵌入向量权重计算"""
        # 创建测试向量
        test_vector = [0.1] * 100
        
        # 计算权重调整
        weighted_vector = self.weighted_service.calculate_embedding_weights(
            self.test_data, test_vector
        )
        
        # 验证结果
        self.assertEqual(len(weighted_vector), len(test_vector))
        
        # 由于包含code字段，向量应该被增强
        original_norm = np.linalg.norm(test_vector)
        weighted_norm = np.linalg.norm(weighted_vector)
        self.assertGreater(weighted_norm, original_norm)
    
    def test_generate_multi_aspect_embeddings(self):
        """测试多方面嵌入生成"""
        aspects = self.weighted_service.generate_multi_aspect_embeddings(self.test_data)
        
        # 验证生成的方面
        expected_aspects = ['code_focused', 'description_focused', 'brand_focused', 'weighted_complete']
        for aspect in expected_aspects:
            self.assertIn(aspect, aspects)
            self.assertIsNotNone(aspects[aspect])
            self.assertGreater(len(aspects[aspect]), 0)
        
        # 验证code专用嵌入包含增强的code信息
        code_focused = aspects['code_focused']
        self.assertIn('N-U30-7256-L/R', code_focused)
        self.assertIn('[CODE]', code_focused)
    
    def test_get_embedding_strategy_info(self):
        """测试嵌入策略信息获取"""
        info = self.weighted_service.get_embedding_strategy_info()
        
        # 验证信息结构
        self.assertIn('field_weights', info)
        self.assertIn('code_enhancement_config', info)
        self.assertIn('supported_patterns', info)
        self.assertIn('version', info)
        
        # 验证字段权重配置
        field_weights = info['field_weights']
        self.assertEqual(field_weights['code'], 3.0)
        self.assertEqual(field_weights['description'], 1.5)


class TestEnhancedEmbeddingServiceIntegration(TestCase):
    """测试增强嵌入服务与加权策略的集成"""
    
    def setUp(self):
        self.enhanced_service = EnhancedEmbeddingService()
        self.test_data = {
            'code': 'N-U30-7256-L/R',
            'description': '单门底柜',
            'series': 'NOVO',
            'brand': 'ROYANA',
            'width': 30,
            'height': 72,
            'price': 3730
        }
    
    def test_generate_weighted_product_embedding(self):
        """测试生成加权产品嵌入"""
        weighted_embedding = self.enhanced_service.generate_weighted_product_embedding(
            self.test_data
        )
        
        # 验证结果
        self.assertIsNotNone(weighted_embedding)
        self.assertIsInstance(weighted_embedding, list)
        self.assertGreater(len(weighted_embedding), 0)
        
        # 验证向量维度（模拟实现返回768维）
        self.assertIn(len(weighted_embedding), [768, 1536])  # 支持两种常见维度
        
        # 验证向量值都是数字
        self.assertTrue(all(isinstance(x, (int, float)) for x in weighted_embedding))
    
    def test_generate_multi_aspect_embeddings(self):
        """测试生成多方面嵌入向量"""
        aspect_embeddings = self.enhanced_service.generate_multi_aspect_embeddings(
            self.test_data
        )
        
        # 验证结果结构
        self.assertIsInstance(aspect_embeddings, dict)
        self.assertGreater(len(aspect_embeddings), 0)
        
        # 验证每个方面的嵌入向量
        for aspect, embedding in aspect_embeddings.items():
            self.assertIsInstance(embedding, list)
            self.assertGreater(len(embedding), 0)
            self.assertTrue(all(isinstance(x, (int, float)) for x in embedding))
    
    def test_compare_embedding_strategies(self):
        """测试嵌入策略比较"""
        comparison = self.enhanced_service.compare_embedding_strategies(self.test_data)
        
        # 验证比较结果结构
        self.assertIn('timestamp', comparison)
        self.assertIn('strategies', comparison)
        self.assertIn('analysis', comparison)
        
        # 验证策略结果
        strategies = comparison['strategies']
        self.assertIn('basic', strategies)
        self.assertIn('weighted', strategies)
        self.assertIn('multi_aspect', strategies)
        
        # 验证基础策略
        basic = strategies['basic']
        self.assertIn('text', basic)
        self.assertIn('embedding_norm', basic)
        self.assertIn('text_length', basic)
        
        # 验证加权策略
        weighted = strategies['weighted']
        self.assertIn('text', weighted)
        self.assertIn('embedding_norm', weighted)
        self.assertIn('text_length', weighted)
        
        # 验证加权文本比基础文本更长（由于重复和增强）
        self.assertGreater(weighted['text_length'], basic['text_length'])
        
        # 验证分析结果
        analysis = comparison['analysis']
        if 'basic_vs_weighted_similarity' in analysis:
            similarity = analysis['basic_vs_weighted_similarity']
            self.assertGreaterEqual(similarity, -1.0)
            self.assertLessEqual(similarity, 1.0)
    
    def test_weighted_embedding_with_focus_fields(self):
        """测试带重点字段的加权嵌入"""
        # 测试重点关注code字段
        code_focused_embedding = self.enhanced_service.generate_weighted_product_embedding(
            self.test_data, focus_fields=['code']
        )
        
        # 测试重点关注description字段
        desc_focused_embedding = self.enhanced_service.generate_weighted_product_embedding(
            self.test_data, focus_fields=['description']
        )
        
        # 验证两个嵌入向量不同
        self.assertNotEqual(code_focused_embedding, desc_focused_embedding)
        
        # 验证向量维度一致
        self.assertEqual(len(code_focused_embedding), len(desc_focused_embedding))
    
    def test_weighted_embedding_robustness(self):
        """测试加权嵌入的鲁棒性"""
        # 测试空数据
        empty_embedding = self.enhanced_service.generate_weighted_product_embedding({})
        self.assertIsNotNone(empty_embedding)
        
        # 测试只有code字段
        code_only_data = {'code': 'N-U30-7256-L/R'}
        code_embedding = self.enhanced_service.generate_weighted_product_embedding(code_only_data)
        self.assertIsNotNone(code_embedding)
        self.assertGreater(len(code_embedding), 0)
        
        # 测试没有code字段
        no_code_data = {'description': '单门底柜', 'series': 'NOVO'}
        no_code_embedding = self.enhanced_service.generate_weighted_product_embedding(no_code_data)
        self.assertIsNotNone(no_code_embedding)
        self.assertGreater(len(no_code_embedding), 0)
