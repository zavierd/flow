"""
查询分析与路由服务测试
"""

import unittest
from django.test import TestCase

from products.models import KnowledgeBase, KnowledgeEntry
from products.services.query_analysis_router_service import (
    QueryAnalysisRouterService, QueryType, SearchStrategy
)
from products.services.enhanced_vector_search_service import EnhancedVectorSearchService


class TestQueryAnalysisRouterService(TestCase):
    """测试查询分析与路由服务"""
    
    def setUp(self):
        self.router_service = QueryAnalysisRouterService()
    
    def test_analyze_exact_code_query(self):
        """测试精确产品编码查询分析"""
        # 测试标准产品编码
        result = self.router_service.analyze_and_route_query("N-U30-7256-L/R")
        
        self.assertEqual(result['query_type'], QueryType.EXACT_CODE.value)
        self.assertEqual(result['search_strategy'], SearchStrategy.EXACT_MATCH_ONLY.value)
        self.assertTrue(result['search_params']['enable_exact_match'])
        self.assertFalse(result['search_params']['enable_semantic_search'])
        self.assertGreater(result['confidence_score'], 0.9)
    
    def test_analyze_fuzzy_code_query(self):
        """测试模糊产品编码查询分析"""
        # 测试部分编码
        result = self.router_service.analyze_and_route_query("N-U30")
        
        self.assertEqual(result['query_type'], QueryType.FUZZY_CODE.value)
        self.assertEqual(result['search_strategy'], SearchStrategy.EXACT_SEMANTIC_HYBRID.value)
        self.assertTrue(result['search_params']['enable_exact_match'])
        self.assertTrue(result['search_params']['enable_semantic_search'])
        self.assertGreater(result['confidence_score'], 0.7)
    
    def test_analyze_attribute_filter_query(self):
        """测试属性过滤查询分析"""
        # 测试品牌查询
        result = self.router_service.analyze_and_route_query("ROYANA品牌的产品")
        
        self.assertEqual(result['query_type'], QueryType.ATTRIBUTE_FILTER.value)
        self.assertEqual(result['search_strategy'], SearchStrategy.ATTRIBUTE_FILTER_ONLY.value)
        self.assertTrue(result['search_params']['enable_attribute_filter'])
        self.assertIn('brand', result['search_params']['attribute_filters'])
        self.assertEqual(result['search_params']['attribute_filters']['brand'], 'ROYANA')
    
    def test_analyze_hybrid_complex_query(self):
        """测试复合混合查询分析"""
        # 测试包含多个属性的查询
        result = self.router_service.analyze_and_route_query("ROYANA品牌NOVO系列的底柜")
        
        self.assertEqual(result['query_type'], QueryType.HYBRID_COMPLEX.value)
        self.assertEqual(result['search_strategy'], SearchStrategy.FULL_MULTI_DIMENSIONAL.value)
        self.assertTrue(result['search_params']['enable_exact_match'])
        self.assertTrue(result['search_params']['enable_semantic_search'])
        self.assertTrue(result['search_params']['enable_attribute_filter'])
        
        # 验证属性过滤器
        filters = result['search_params']['attribute_filters']
        self.assertIn('brand', filters)
        self.assertIn('series', filters)
        self.assertEqual(filters['brand'], 'ROYANA')
        self.assertEqual(filters['series'], 'NOVO')
    
    def test_analyze_semantic_description_query(self):
        """测试语义描述查询分析"""
        # 测试描述性查询
        result = self.router_service.analyze_and_route_query("单门抽屉配置的柜子")
        
        self.assertEqual(result['query_type'], QueryType.SEMANTIC_DESCRIPTION.value)
        self.assertEqual(result['search_strategy'], SearchStrategy.SEMANTIC_ONLY.value)
        self.assertTrue(result['search_params']['enable_semantic_search'])
        self.assertFalse(result['search_params']['enable_exact_match'])
    
    def test_analyze_natural_language_query(self):
        """测试自然语言查询分析"""
        # 测试一般性自然语言查询（不包含特定属性关键词）
        result = self.router_service.analyze_and_route_query("我想要一个好看的家具")

        self.assertEqual(result['query_type'], QueryType.NATURAL_LANGUAGE.value)
        self.assertEqual(result['search_strategy'], SearchStrategy.WEIGHTED_COMBINATION.value)
        self.assertTrue(result['search_params']['enable_semantic_search'])
        self.assertTrue(result['search_params']['enable_attribute_filter'])
    
    def test_query_preprocessing(self):
        """测试查询预处理"""
        # 测试空格处理
        processed = self.router_service._preprocess_query("  N-U30-7256-L/R  ")
        self.assertEqual(processed, "N-U30-7256-L_R")
        
        # 测试中英文混合处理
        processed = self.router_service._preprocess_query("ROYANA品牌")
        self.assertIn(" ", processed)  # 应该在中英文之间添加空格
    
    def test_extract_query_features(self):
        """测试查询特征提取"""
        features = self.router_service._extract_query_features(
            "N-U30-7256-L/R ROYANA品牌", 
            QueryType.HYBRID_COMPLEX
        )
        
        # 验证基础特征
        self.assertGreater(features['length'], 0)
        self.assertGreater(features['word_count'], 0)
        self.assertTrue(features['has_numbers'])
        self.assertTrue(features['has_special_chars'])
        self.assertEqual(features['language'], 'mixed')
        
        # 验证提取的编码
        self.assertGreater(len(features['extracted_codes']), 0)
        
        # 验证提取的属性
        self.assertIn('brand', features['extracted_attributes'])
    
    def test_build_attribute_filters(self):
        """测试属性过滤器构建"""
        query_features = {
            'extracted_attributes': {
                'brand': ['ROYANA', 'royana'],
                'series': ['NOVO', 'novo'],
                'type': ['底柜']
            }
        }
        
        filters = self.router_service._build_attribute_filters(query_features)
        
        self.assertEqual(filters['brand'], 'ROYANA')
        self.assertEqual(filters['series'], 'NOVO')
        self.assertEqual(filters['product_type'], '底柜')
    
    def test_routing_confidence_calculation(self):
        """测试路由置信度计算"""
        # 精确编码查询应该有高置信度
        confidence = self.router_service._calculate_routing_confidence(
            QueryType.EXACT_CODE,
            {'extracted_codes': ['N-U30-7256-L/R']}
        )
        self.assertGreater(confidence, 0.9)
        
        # 自然语言查询置信度较低
        confidence = self.router_service._calculate_routing_confidence(
            QueryType.NATURAL_LANGUAGE,
            {}
        )
        self.assertLess(confidence, 0.8)
    
    def test_search_parameter_generation(self):
        """测试搜索参数生成"""
        params = self.router_service._generate_search_parameters(
            QueryType.EXACT_CODE,
            SearchStrategy.EXACT_MATCH_ONLY,
            {'length': 15, 'word_count': 1},
            "N-U30-7256-L/R"
        )
        
        # 验证基础参数
        self.assertEqual(params['query'], "N-U30-7256-L/R")
        self.assertEqual(params['top_k'], 5)  # 短查询应该减少结果数
        self.assertTrue(params['enable_exact_match'])
        self.assertFalse(params['enable_semantic_search'])
        self.assertEqual(params['search_weights']['exact_match'], 1.0)
    
    def test_performance_estimation(self):
        """测试性能估算"""
        performance = self.router_service._estimate_search_performance(
            SearchStrategy.EXACT_MATCH_ONLY,
            {}
        )
        
        self.assertIn('estimated_time_ms', performance)
        self.assertIn('expected_recall', performance)
        self.assertIn('expected_precision', performance)
        self.assertIn('resource_usage', performance)
        
        # 精确匹配应该有较低的时间估算
        self.assertLess(performance['estimated_time_ms'], 100)
        self.assertEqual(performance['resource_usage'], 'low')
    
    def test_routing_statistics(self):
        """测试路由统计"""
        # 执行几个查询来生成统计数据
        self.router_service.analyze_and_route_query("N-U30-7256-L/R")
        self.router_service.analyze_and_route_query("ROYANA品牌")
        self.router_service.analyze_and_route_query("单门底柜")
        
        stats = self.router_service.get_routing_statistics()
        
        self.assertIn('query_statistics', stats)
        self.assertIn('routing_config', stats)
        self.assertIn('supported_query_types', stats)
        self.assertIn('supported_strategies', stats)
        
        # 验证统计数据
        query_stats = stats['query_statistics']
        self.assertEqual(query_stats['total_queries'], 3)
        self.assertGreater(len(query_stats['query_type_distribution']), 0)
        self.assertGreater(len(query_stats['strategy_usage']), 0)


class TestEnhancedVectorSearchServiceWithRouting(TestCase):
    """测试增强向量搜索服务的路由集成"""
    
    def setUp(self):
        # 创建测试知识库
        self.knowledge_base = KnowledgeBase.objects.create(
            name='test_routing_integration',
            description='测试路由集成'
        )
        
        self.enhanced_search_service = EnhancedVectorSearchService('test_routing_integration')
        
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
    
    def test_intelligent_search_exact_code(self):
        """测试智能搜索 - 精确编码"""
        # 构建索引
        self.enhanced_search_service.build_all_indexes(force_rebuild=True)
        
        # 执行智能搜索
        result = self.enhanced_search_service.intelligent_search("N-U30-7256-L/R")
        
        # 验证路由决策
        routing = result['routing_decision']
        self.assertEqual(routing['query_type'], QueryType.EXACT_CODE.value)
        self.assertEqual(routing['search_strategy'], SearchStrategy.EXACT_MATCH_ONLY.value)
        
        # 验证搜索结果
        self.assertGreater(result['total_results'], 0)
        self.assertGreater(result['confidence_score'], 0.9)
    
    def test_intelligent_search_attribute_filter(self):
        """测试智能搜索 - 属性过滤"""
        # 构建索引
        self.enhanced_search_service.build_all_indexes(force_rebuild=True)
        
        # 执行智能搜索
        result = self.enhanced_search_service.intelligent_search("ROYANA品牌的产品")
        
        # 验证路由决策
        routing = result['routing_decision']
        self.assertEqual(routing['query_type'], QueryType.ATTRIBUTE_FILTER.value)
        
        # 验证搜索参数
        search_params = routing['search_params']
        self.assertTrue(search_params['enable_attribute_filter'])
        self.assertIn('brand', search_params['attribute_filters'])
    
    def test_intelligent_search_hybrid_complex(self):
        """测试智能搜索 - 复合查询"""
        # 构建索引
        self.enhanced_search_service.build_all_indexes(force_rebuild=True)
        
        # 执行智能搜索
        result = self.enhanced_search_service.intelligent_search("ROYANA品牌NOVO系列的底柜")
        
        # 验证路由决策
        routing = result['routing_decision']
        self.assertEqual(routing['query_type'], QueryType.HYBRID_COMPLEX.value)
        self.assertEqual(routing['search_strategy'], SearchStrategy.FULL_MULTI_DIMENSIONAL.value)
        
        # 验证多维度搜索启用
        search_params = routing['search_params']
        self.assertTrue(search_params['enable_exact_match'])
        self.assertTrue(search_params['enable_semantic_search'])
        self.assertTrue(search_params['enable_attribute_filter'])
    
    def test_analyze_query_without_search(self):
        """测试仅分析查询不执行搜索"""
        result = self.enhanced_search_service.analyze_query_without_search("N-U30-7256-L/R")
        
        # 验证分析结果
        self.assertEqual(result['query_type'], QueryType.EXACT_CODE.value)
        self.assertEqual(result['search_strategy'], SearchStrategy.EXACT_MATCH_ONLY.value)
        self.assertIn('search_params', result)
        self.assertIn('confidence_score', result)
    
    def test_fallback_search_mechanism(self):
        """测试降级搜索机制"""
        # 不构建索引，模拟搜索失败情况
        result = self.enhanced_search_service.intelligent_search("不存在的产品编码XYZ-123")
        
        # 验证降级机制
        self.assertIn('fallback_used', result)
        # 即使没有结果，也应该有完整的响应结构
        self.assertIn('routing_decision', result)
        self.assertIn('search_results', result)
    
    def test_query_routing_statistics(self):
        """测试查询路由统计"""
        # 执行几个查询
        self.enhanced_search_service.analyze_query_without_search("N-U30-7256-L/R")
        self.enhanced_search_service.analyze_query_without_search("ROYANA品牌")
        
        # 获取统计信息
        stats = self.enhanced_search_service.get_query_routing_statistics()
        
        self.assertIn('query_statistics', stats)
        self.assertIn('routing_config', stats)
        
        # 验证查询计数
        query_stats = stats['query_statistics']
        self.assertGreater(query_stats['total_queries'], 0)
