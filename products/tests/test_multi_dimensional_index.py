"""
多维度索引服务测试
"""

import unittest
from django.test import TestCase
import numpy as np

from products.models import KnowledgeBase, KnowledgeEntry
from products.services.structured_attribute_index_service import StructuredAttributeIndexService
from products.services.optimized_semantic_index_service import OptimizedSemanticIndexService
from products.services.enhanced_vector_search_service import EnhancedVectorSearchService


class TestStructuredAttributeIndexService(TestCase):
    """测试结构化属性索引服务"""
    
    def setUp(self):
        # 创建测试知识库
        self.knowledge_base = KnowledgeBase.objects.create(
            name='test_attribute_index',
            description='测试属性索引'
        )
        
        self.attribute_service = StructuredAttributeIndexService('test_attribute_index')
        
        # 创建测试数据
        self._create_test_entries()
    
    def _create_test_entries(self):
        """创建测试条目"""
        test_entries = [
            {
                'input_pattern': '单门底柜 N-U30-7256-L/R',
                'output_mapping': {
                    'code': 'N-U30-7256-L/R',
                    '产品描述': '单门底柜',
                    'brand': 'ROYANA',
                    'series': 'NOVO',
                    'width': 30,
                    'height': 72,
                    'depth': 56,
                    'price': 3730,
                    'type': '底柜'
                },
                'confidence_score': 0.95
            },
            {
                'input_pattern': '双门底柜 N-U60-7256-L/R',
                'output_mapping': {
                    'code': 'N-U60-7256-L/R',
                    '产品描述': '双门底柜',
                    'brand': 'ROYANA',
                    'series': 'NOVO',
                    'width': 60,
                    'height': 72,
                    'depth': 56,
                    'price': 4200,
                    'type': '底柜'
                },
                'confidence_score': 0.90
            },
            {
                'input_pattern': '高柜 L-T80-2000',
                'output_mapping': {
                    'code': 'L-T80-2000',
                    '产品描述': '高柜',
                    'brand': 'ROYANA',
                    'series': 'LUNA',
                    'width': 80,
                    'height': 200,
                    'depth': 35,
                    'price': 6500,
                    'type': '高柜'
                },
                'confidence_score': 0.85
            }
        ]
        
        for entry_data in test_entries:
            KnowledgeEntry.objects.create(
                knowledge_base=self.knowledge_base,
                source_type='test_data',
                **entry_data
            )
    
    def test_build_attribute_index(self):
        """测试构建属性索引"""
        stats = self.attribute_service.build_attribute_index(force_rebuild=True)
        
        # 验证统计信息
        self.assertIn('total_entries', stats)
        self.assertIn('indexed_entries', stats)
        self.assertIn('unique_brands', stats)
        self.assertIn('unique_series', stats)
        
        # 验证数据
        self.assertEqual(stats['total_entries'], 3)
        self.assertEqual(stats['indexed_entries'], 3)
        self.assertEqual(stats['unique_brands'], 1)  # ROYANA
        self.assertEqual(stats['unique_series'], 2)  # NOVO, LUNA
    
    def test_search_by_attributes(self):
        """测试属性过滤搜索"""
        # 构建索引
        self.attribute_service.build_attribute_index(force_rebuild=True)
        
        # 测试品牌过滤
        brand_results = self.attribute_service.search_by_attributes({'brand': 'ROYANA'})
        self.assertEqual(len(brand_results), 3)  # 所有产品都是ROYANA品牌
        
        # 测试系列过滤
        series_results = self.attribute_service.search_by_attributes({'series': 'NOVO'})
        self.assertEqual(len(series_results), 2)  # 两个NOVO系列产品
        
        # 测试产品类型过滤
        type_results = self.attribute_service.search_by_attributes({'product_type': '底柜'})
        self.assertEqual(len(type_results), 2)  # 两个底柜产品
        
        # 测试组合过滤
        combo_results = self.attribute_service.search_by_attributes({
            'brand': 'ROYANA',
            'series': 'NOVO'
        })
        self.assertEqual(len(combo_results), 2)  # ROYANA + NOVO的产品
    
    def test_get_attribute_values(self):
        """测试获取属性值"""
        # 构建索引
        self.attribute_service.build_attribute_index(force_rebuild=True)
        
        # 测试获取品牌值
        brands = self.attribute_service.get_attribute_values('brand')
        self.assertIn('ROYANA', brands)
        
        # 测试获取系列值
        series = self.attribute_service.get_attribute_values('series')
        self.assertIn('NOVO', series)
        self.assertIn('LUNA', series)
    
    def test_extract_dimensions(self):
        """测试尺寸提取"""
        output_mapping = {
            'width': 30,
            'height': 72,
            'depth': 56
        }
        
        dimensions = self.attribute_service._extract_dimensions(output_mapping)
        
        # 验证尺寸范围键
        self.assertIn('width_narrow', dimensions)  # 30 <= 30
        self.assertIn('height_standard', dimensions)  # 70 < 72 <= 200
        self.assertIn('depth_standard', dimensions)  # 35 < 56 <= 60
    
    def test_calculate_price_ranges(self):
        """测试价格范围计算"""
        # 测试不同价格范围
        low_price_ranges = self.attribute_service._calculate_price_ranges([800])
        self.assertIn('price_low', low_price_ranges)
        
        medium_price_ranges = self.attribute_service._calculate_price_ranges([3000])
        self.assertIn('price_medium', medium_price_ranges)
        
        high_price_ranges = self.attribute_service._calculate_price_ranges([8000])
        self.assertIn('price_high', high_price_ranges)


class TestOptimizedSemanticIndexService(TestCase):
    """测试优化的语义索引服务"""
    
    def setUp(self):
        # 创建测试知识库
        self.knowledge_base = KnowledgeBase.objects.create(
            name='test_semantic_index',
            description='测试语义索引'
        )
        
        self.semantic_service = OptimizedSemanticIndexService('test_semantic_index')
        
        # 创建测试数据
        self._create_test_entries()
    
    def _create_test_entries(self):
        """创建测试条目"""
        test_entries = [
            {
                'input_pattern': '单门底柜 N-U30-7256-L/R',
                'output_mapping': {
                    'code': 'N-U30-7256-L/R',
                    '产品描述': '单门底柜'
                },
                'confidence_score': 0.95,
                'embedding_vector': [0.1] * 768  # 模拟嵌入向量
            },
            {
                'input_pattern': '双门底柜 N-U60-7256-L/R',
                'output_mapping': {
                    'code': 'N-U60-7256-L/R',
                    '产品描述': '双门底柜'
                },
                'confidence_score': 0.90,
                'embedding_vector': [0.2] * 768
            }
        ]
        
        for entry_data in test_entries:
            KnowledgeEntry.objects.create(
                knowledge_base=self.knowledge_base,
                source_type='test_data',
                **entry_data
            )
    
    def test_build_semantic_index(self):
        """测试构建语义索引"""
        stats = self.semantic_service.build_semantic_index(force_rebuild=True)
        
        # 验证统计信息
        self.assertIn('total_vectors', stats)
        self.assertIn('indexed_entries', stats)
        self.assertIn('vector_dimension', stats)
        
        # 验证数据
        self.assertEqual(stats['total_vectors'], 2)
        self.assertEqual(stats['indexed_entries'], 2)
        self.assertEqual(stats['vector_dimension'], 768)
    
    def test_semantic_search(self):
        """测试语义搜索"""
        # 构建索引
        self.semantic_service.build_semantic_index(force_rebuild=True)
        
        # 执行语义搜索
        query_vector = [0.15] * 768  # 介于两个测试向量之间
        results = self.semantic_service.semantic_search(
            query_vector, top_k=5, min_similarity=0.0
        )
        
        # 验证结果
        self.assertIsInstance(results, list)
        self.assertGreater(len(results), 0)
        
        # 验证结果结构
        if results:
            first_result = results[0]
            self.assertIn('id', first_result)
            self.assertIn('similarity', first_result)
            self.assertIn('aspect', first_result)
    
    def test_batch_semantic_search(self):
        """测试批量语义搜索"""
        # 构建索引
        self.semantic_service.build_semantic_index(force_rebuild=True)
        
        # 执行批量搜索
        query_vectors = [
            [0.1] * 768,
            [0.2] * 768
        ]
        batch_results = self.semantic_service.batch_semantic_search(
            query_vectors, top_k=3
        )
        
        # 验证结果
        self.assertEqual(len(batch_results), 2)
        self.assertIsInstance(batch_results[0], list)
        self.assertIsInstance(batch_results[1], list)


class TestEnhancedVectorSearchServiceIntegration(TestCase):
    """测试增强向量搜索服务的多维度集成"""
    
    def setUp(self):
        # 创建测试知识库
        self.knowledge_base = KnowledgeBase.objects.create(
            name='test_multi_dimensional',
            description='测试多维度搜索'
        )
        
        self.enhanced_search_service = EnhancedVectorSearchService('test_multi_dimensional')
        
        # 创建测试数据
        self._create_test_entries()
    
    def _create_test_entries(self):
        """创建测试条目"""
        test_entries = [
            {
                'input_pattern': '单门底柜 N-U30-7256-L/R',
                'output_mapping': {
                    'code': 'N-U30-7256-L/R',
                    '产品描述': '单门底柜',
                    'brand': 'ROYANA',
                    'series': 'NOVO',
                    'type': '底柜'
                },
                'confidence_score': 0.95,
                'embedding_vector': [0.1] * 768
            },
            {
                'input_pattern': '双门底柜 N-U60-7256-L/R',
                'output_mapping': {
                    'code': 'N-U60-7256-L/R',
                    '产品描述': '双门底柜',
                    'brand': 'ROYANA',
                    'series': 'NOVO',
                    'type': '底柜'
                },
                'confidence_score': 0.90,
                'embedding_vector': [0.2] * 768
            }
        ]
        
        for entry_data in test_entries:
            KnowledgeEntry.objects.create(
                knowledge_base=self.knowledge_base,
                source_type='test_data',
                **entry_data
            )
    
    def test_build_all_indexes(self):
        """测试构建所有索引"""
        build_results = self.enhanced_search_service.build_all_indexes(force_rebuild=True)
        
        # 验证构建结果
        self.assertIn('overall_status', build_results)
        self.assertIn('exact_match_index', build_results)
        self.assertIn('semantic_index', build_results)
        self.assertIn('attribute_index', build_results)
        
        # 验证状态
        self.assertIn(build_results['overall_status'], ['success', 'partial_failure'])
    
    def test_multi_dimensional_search(self):
        """测试多维度搜索"""
        # 构建所有索引
        self.enhanced_search_service.build_all_indexes(force_rebuild=True)
        
        # 执行多维度搜索
        results = self.enhanced_search_service.multi_dimensional_search(
            query='N-U30-7256-L/R',
            attribute_filters={'brand': 'ROYANA'},
            top_k=5
        )
        
        # 验证结果
        self.assertIsInstance(results, list)
        
        # 如果有结果，验证结果结构
        if results:
            first_result = results[0]
            self.assertIn('id', first_result)
            self.assertIn('fusion_score', first_result)
            self.assertIn('search_sources', first_result)
    
    def test_get_comprehensive_statistics(self):
        """测试获取综合统计"""
        stats = self.enhanced_search_service.get_comprehensive_statistics()
        
        # 验证统计信息结构
        self.assertIn('timestamp', stats)
        self.assertIn('search_config', stats)
        self.assertIn('exact_match_index', stats)
        self.assertIn('semantic_index', stats)
        self.assertIn('attribute_index', stats)
        self.assertIn('performance_metrics', stats)
    
    def test_get_available_attribute_filters(self):
        """测试获取可用属性过滤选项"""
        # 构建属性索引
        self.enhanced_search_service.attribute_index_service.build_attribute_index(force_rebuild=True)
        
        filters = self.enhanced_search_service.get_available_attribute_filters()
        
        # 验证过滤选项结构
        self.assertIn('brands', filters)
        self.assertIn('series', filters)
        self.assertIn('product_types', filters)
        self.assertIn('categories', filters)
        
        # 验证具体值
        if filters['brands']:
            self.assertIn('ROYANA', filters['brands'])
        if filters['series']:
            self.assertIn('NOVO', filters['series'])
    
    def test_calculate_multi_dimensional_fusion_score(self):
        """测试多维度融合分数计算"""
        # 模拟来源数据
        sources = [
            {
                'source': 'exact_match',
                'score': 1.0,
                'details': {'match_type': 'exact'}
            },
            {
                'source': 'semantic',
                'score': 0.8,
                'details': {'similarity': 0.8}
            },
            {
                'source': 'attribute_filter',
                'score': 1.0,
                'details': {'matched_attributes': {'brand': 'ROYANA'}}
            }
        ]
        
        # 计算融合分数
        fusion_score = self.enhanced_search_service._calculate_multi_dimensional_fusion_score(
            sources, 'test_query', {'brand': 'ROYANA'}
        )
        
        # 验证分数
        self.assertIsInstance(fusion_score, float)
        self.assertGreaterEqual(fusion_score, 0.0)
        self.assertLessEqual(fusion_score, 1.0)
        
        # 由于有三个维度的匹配，分数应该较高
        self.assertGreater(fusion_score, 0.7)
