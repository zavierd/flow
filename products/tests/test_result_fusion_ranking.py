"""
结果融合与排序服务测试
"""

import unittest
from django.test import TestCase

from products.models import KnowledgeBase, KnowledgeEntry
from products.services.result_fusion_ranking_service import (
    ResultFusionRankingService, RankingStrategy, FusionMethod
)
from products.services.enhanced_vector_search_service import EnhancedVectorSearchService


class TestResultFusionRankingService(TestCase):
    """测试结果融合与排序服务"""
    
    def setUp(self):
        self.fusion_service = ResultFusionRankingService()
        
        # 创建测试数据
        self.sample_multi_source_results = {
            'exact_match': [
                {
                    'id': 1,
                    'input_pattern': 'N-U30-7256-L/R',
                    'output_mapping': {
                        'code': 'N-U30-7256-L/R',
                        'brand': 'ROYANA',
                        'series': 'NOVO',
                        'type': '底柜'
                    },
                    'confidence_score': 0.95,
                    'match_score': 1.0
                }
            ],
            'semantic': [
                {
                    'id': 1,  # 重复ID，测试去重
                    'input_pattern': 'N-U30-7256-L/R',
                    'output_mapping': {
                        'code': 'N-U30-7256-L/R',
                        'brand': 'ROYANA',
                        'series': 'NOVO',
                        'type': '底柜'
                    },
                    'confidence_score': 0.90,
                    'similarity': 0.85
                },
                {
                    'id': 2,
                    'input_pattern': 'N-U60-7256-L/R',
                    'output_mapping': {
                        'code': 'N-U60-7256-L/R',
                        'brand': 'ROYANA',
                        'series': 'NOVO',
                        'type': '底柜'
                    },
                    'confidence_score': 0.88,
                    'similarity': 0.75
                }
            ],
            'attribute_filter': [
                {
                    'id': 3,
                    'input_pattern': 'L-T80-2000',
                    'output_mapping': {
                        'code': 'L-T80-2000',
                        'brand': 'ROYANA',
                        'series': 'LUNA',
                        'type': '高柜'
                    },
                    'confidence_score': 0.85,
                    'relevance_score': 0.8
                }
            ]
        }
        
        self.sample_query_context = {
            'original_query': 'ROYANA品牌的产品',
            'routing_decision': {
                'query_type': 'attribute_filter',
                'confidence_score': 0.85
            }
        }
    
    def test_validate_and_preprocess_results(self):
        """测试结果验证和预处理"""
        processed_results = self.fusion_service._validate_and_preprocess_results(
            self.sample_multi_source_results
        )
        
        # 验证处理结果
        self.assertGreater(len(processed_results), 0)
        
        # 验证每个结果都有必要字段
        for result in processed_results:
            self.assertIn('source', result)
            self.assertIn('source_weight', result)
            self.assertIn('relevance_score', result)
            self.assertIn('confidence_score', result)
    
    def test_extract_relevance_score(self):
        """测试相关性分数提取"""
        # 测试有similarity字段的结果
        result_with_similarity = {'similarity': 0.85, 'source': 'semantic'}
        relevance = self.fusion_service._extract_relevance_score(result_with_similarity)
        self.assertEqual(relevance, 0.85)
        
        # 测试有match_score字段的结果
        result_with_match = {'match_score': 1.0, 'source': 'exact_match'}
        relevance = self.fusion_service._extract_relevance_score(result_with_match)
        self.assertEqual(relevance, 1.0)
        
        # 测试没有分数字段的结果
        result_without_score = {'source': 'exact_match'}
        relevance = self.fusion_service._extract_relevance_score(result_without_score)
        self.assertEqual(relevance, 1.0)  # exact_match默认分数
    
    def test_deduplicate_results(self):
        """测试结果去重"""
        # 创建包含重复ID的结果
        results_with_duplicates = [
            {'id': 1, 'source': 'exact_match', 'relevance_score': 1.0, 'source_weight': 0.4},
            {'id': 1, 'source': 'semantic', 'relevance_score': 0.8, 'source_weight': 0.3},
            {'id': 2, 'source': 'semantic', 'relevance_score': 0.7, 'source_weight': 0.3}
        ]
        
        deduplicated = self.fusion_service._deduplicate_results(results_with_duplicates)
        
        # 验证去重结果
        self.assertEqual(len(deduplicated), 2)  # 应该只有2个唯一ID
        
        # 验证合并后的结果包含多源信息
        merged_result = next(r for r in deduplicated if r['id'] == 1)
        self.assertIn('sources', merged_result)
        self.assertEqual(len(merged_result['sources']), 2)  # 来自两个源
    
    def test_normalize_scores(self):
        """测试分数标准化"""
        results = [
            {'relevance_score': 1.0, 'confidence_score': 0.95},
            {'relevance_score': 0.5, 'confidence_score': 0.8},
            {'relevance_score': 0.8, 'confidence_score': 0.9}
        ]
        
        normalized = self.fusion_service._normalize_scores(results)
        
        # 验证标准化结果
        for result in normalized:
            self.assertIn('normalized_relevance', result)
            self.assertIn('normalized_confidence', result)
            self.assertGreaterEqual(result['normalized_relevance'], 0)
            self.assertLessEqual(result['normalized_relevance'], 1)
            self.assertGreaterEqual(result['normalized_confidence'], 0)
            self.assertLessEqual(result['normalized_confidence'], 1)
    
    def test_weighted_average_fusion(self):
        """测试加权平均融合"""
        results = [
            {
                'normalized_relevance': 1.0,
                'normalized_confidence': 0.95,
                'source_weight': 0.4
            },
            {
                'normalized_relevance': 0.8,
                'normalized_confidence': 0.85,
                'source_weight': 0.3
            }
        ]
        
        fused = self.fusion_service._weighted_average_fusion(results, self.sample_query_context)
        
        # 验证融合结果
        for result in fused:
            self.assertIn('fusion_score', result)
            self.assertGreater(result['fusion_score'], 0)
    
    def test_rank_fusion(self):
        """测试排名融合（RRF）"""
        results = [
            {'id': 1, 'normalized_relevance': 1.0, 'normalized_confidence': 0.95},
            {'id': 2, 'normalized_relevance': 0.8, 'normalized_confidence': 0.85},
            {'id': 3, 'normalized_relevance': 0.6, 'normalized_confidence': 0.75}
        ]
        
        fused = self.fusion_service._rank_fusion(results, self.sample_query_context)
        
        # 验证RRF融合结果
        for result in fused:
            self.assertIn('fusion_score', result)
            self.assertGreater(result['fusion_score'], 0)
        
        # 验证排序（最高相关性和置信度的应该有最高RRF分数）
        fused.sort(key=lambda x: x['fusion_score'], reverse=True)
        self.assertEqual(fused[0]['id'], 1)
    
    def test_enhance_result_features(self):
        """测试结果特征增强"""
        results = [
            {
                'id': 1,
                'output_mapping': {
                    'code': 'N-U30-7256-L/R',
                    'brand': 'ROYANA',
                    'series': 'NOVO',
                    'type': '底柜',
                    '产品描述': '单门底柜'
                },
                'confidence_score': 0.95
            }
        ]
        
        enhanced = self.fusion_service._enhance_result_features(results, self.sample_query_context)
        
        # 验证特征增强
        for result in enhanced:
            self.assertIn('completeness_score', result)
            self.assertIn('freshness_score', result)
            self.assertIn('popularity_score', result)
            self.assertIn('product_attributes', result)
            
            # 验证产品属性提取
            attributes = result['product_attributes']
            self.assertIn('brand', attributes)
            self.assertIn('series', attributes)
            self.assertIn('type', attributes)
    
    def test_calculate_completeness_score(self):
        """测试完整性分数计算"""
        # 完整的结果
        complete_result = {
            'output_mapping': {
                'code': 'N-U30-7256-L/R',
                '产品描述': '单门底柜',
                'brand': 'ROYANA',
                'series': 'NOVO',
                'type': '底柜'
            }
        }
        
        completeness = self.fusion_service._calculate_completeness_score(complete_result)
        self.assertEqual(completeness, 1.0)  # 所有重要字段都有
        
        # 不完整的结果
        incomplete_result = {
            'output_mapping': {
                'code': 'N-U30-7256-L/R',
                'brand': 'ROYANA'
            }
        }
        
        completeness = self.fusion_service._calculate_completeness_score(incomplete_result)
        self.assertEqual(completeness, 0.4)  # 5个字段中有2个
    
    def test_full_fusion_and_ranking(self):
        """测试完整的融合和排序流程"""
        result = self.fusion_service.fuse_and_rank_results(
            self.sample_multi_source_results,
            self.sample_query_context,
            ranking_strategy=RankingStrategy.HYBRID_OPTIMAL,
            fusion_method=FusionMethod.WEIGHTED_AVERAGE,
            max_results=10
        )
        
        # 验证结果结构
        self.assertIn('results', result)
        self.assertIn('metadata', result)
        self.assertIn('fusion_config', result)
        
        # 验证结果内容
        results = result['results']
        self.assertGreater(len(results), 0)
        
        # 验证结果排序（应该按final_ranking_score降序）
        for i in range(len(results) - 1):
            current_score = results[i].get('final_ranking_score', 0)
            next_score = results[i + 1].get('final_ranking_score', 0)
            self.assertGreaterEqual(current_score, next_score)
        
        # 验证元数据
        metadata = result['metadata']
        self.assertIn('fusion_time_ms', metadata)
        self.assertIn('quality_metrics', metadata)
        self.assertIn('diversity_metrics', metadata)
    
    def test_different_ranking_strategies(self):
        """测试不同的排序策略"""
        strategies_to_test = [
            RankingStrategy.RELEVANCE_FIRST,
            RankingStrategy.CONFIDENCE_FIRST,
            RankingStrategy.DIVERSITY_BALANCED,
            RankingStrategy.HYBRID_OPTIMAL
        ]
        
        for strategy in strategies_to_test:
            with self.subTest(strategy=strategy):
                result = self.fusion_service.fuse_and_rank_results(
                    self.sample_multi_source_results,
                    self.sample_query_context,
                    ranking_strategy=strategy,
                    fusion_method=FusionMethod.WEIGHTED_AVERAGE,
                    max_results=10
                )
                
                # 验证每种策略都能产生结果
                self.assertIn('results', result)
                self.assertGreater(len(result['results']), 0)
                
                # 验证配置信息
                self.assertEqual(result['fusion_config']['ranking_strategy'], strategy.value)
    
    def test_different_fusion_methods(self):
        """测试不同的融合方法"""
        methods_to_test = [
            FusionMethod.WEIGHTED_AVERAGE,
            FusionMethod.RANK_FUSION,
            FusionMethod.SCORE_NORMALIZATION,
            FusionMethod.BAYESIAN_FUSION
        ]
        
        for method in methods_to_test:
            with self.subTest(method=method):
                result = self.fusion_service.fuse_and_rank_results(
                    self.sample_multi_source_results,
                    self.sample_query_context,
                    ranking_strategy=RankingStrategy.HYBRID_OPTIMAL,
                    fusion_method=method,
                    max_results=10
                )
                
                # 验证每种方法都能产生结果
                self.assertIn('results', result)
                self.assertGreater(len(result['results']), 0)
                
                # 验证配置信息
                self.assertEqual(result['fusion_config']['fusion_method'], method.value)
    
    def test_diversity_optimization(self):
        """测试多样性优化"""
        # 创建包含相同品牌多个产品的结果
        diverse_results = [
            {
                'id': 1,
                'product_attributes': {'brand': 'ROYANA', 'series': 'NOVO', 'type': '底柜'},
                'fusion_score': 0.9
            },
            {
                'id': 2,
                'product_attributes': {'brand': 'ROYANA', 'series': 'NOVO', 'type': '底柜'},
                'fusion_score': 0.85
            },
            {
                'id': 3,
                'product_attributes': {'brand': 'ROYANA', 'series': 'NOVO', 'type': '底柜'},
                'fusion_score': 0.8
            },
            {
                'id': 4,
                'product_attributes': {'brand': 'ROYANA', 'series': 'LUNA', 'type': '高柜'},
                'fusion_score': 0.75
            }
        ]
        
        optimized = self.fusion_service._apply_diversity_optimization(
            diverse_results, self.sample_query_context
        )
        
        # 验证多样性优化（应该限制同品牌同系列的数量）
        novo_count = sum(1 for r in optimized 
                        if r.get('product_attributes', {}).get('series') == 'NOVO')
        self.assertLessEqual(novo_count, self.fusion_service.fusion_config['diversity_config']['max_same_series'])
    
    def test_fusion_statistics(self):
        """测试融合统计"""
        # 执行几次融合操作
        for _ in range(3):
            self.fusion_service.fuse_and_rank_results(
                self.sample_multi_source_results,
                self.sample_query_context,
                max_results=5
            )
        
        # 获取统计信息
        stats = self.fusion_service.get_fusion_statistics()
        
        # 验证统计信息
        self.assertIn('fusion_statistics', stats)
        self.assertIn('fusion_config', stats)
        
        fusion_stats = stats['fusion_statistics']
        self.assertEqual(fusion_stats['total_fusions'], 3)
        self.assertGreater(fusion_stats['avg_fusion_time'], 0)


class TestEnhancedVectorSearchServiceWithFusion(TestCase):
    """测试增强向量搜索服务的融合集成"""
    
    def setUp(self):
        # 创建测试知识库
        self.knowledge_base = KnowledgeBase.objects.create(
            name='test_fusion_integration',
            description='测试融合集成'
        )
        
        self.enhanced_search_service = EnhancedVectorSearchService('test_fusion_integration')
        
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
            },
            {
                'input_pattern': '高柜 L-T80-2000',
                'output_mapping': {
                    'code': 'L-T80-2000',
                    '产品描述': '高柜',
                    'brand': 'ROYANA',
                    'series': 'LUNA',
                    'type': '高柜'
                },
                'confidence_score': 0.85,
                'embedding_vector': [0.3] * 768
            }
        ]
        
        for entry_data in test_entries:
            KnowledgeEntry.objects.create(
                knowledge_base=self.knowledge_base,
                source_type='test_data',
                **entry_data
            )
    
    def test_advanced_intelligent_search(self):
        """测试高级智能搜索"""
        # 构建索引
        self.enhanced_search_service.build_all_indexes(force_rebuild=True)
        
        # 执行高级智能搜索
        result = self.enhanced_search_service.advanced_intelligent_search(
            query="ROYANA品牌NOVO系列的底柜",
            ranking_strategy=RankingStrategy.HYBRID_OPTIMAL,
            fusion_method=FusionMethod.WEIGHTED_AVERAGE,
            max_results=10,
            enable_fusion=True
        )
        
        # 验证结果结构
        self.assertIn('query_analysis', result)
        self.assertIn('search_results', result)
        self.assertIn('multi_source_breakdown', result)
        self.assertIn('fusion_metadata', result)
        self.assertIn('performance_metrics', result)
        self.assertIn('configuration', result)
        
        # 验证查询分析
        query_analysis = result['query_analysis']
        self.assertIn('query_type', query_analysis)
        self.assertIn('search_strategy', query_analysis)
        
        # 验证搜索结果
        search_results = result['search_results']
        self.assertIsInstance(search_results, list)
        
        # 验证性能指标
        performance = result['performance_metrics']
        self.assertIn('total_search_time_ms', performance)
        self.assertIn('fusion_time_ms', performance)
        self.assertIn('query_analysis_confidence', performance)
    
    def test_advanced_search_without_fusion(self):
        """测试不启用融合的高级搜索"""
        # 构建索引
        self.enhanced_search_service.build_all_indexes(force_rebuild=True)
        
        # 执行不启用融合的搜索
        result = self.enhanced_search_service.advanced_intelligent_search(
            query="N-U30-7256-L/R",
            enable_fusion=False,
            max_results=5
        )
        
        # 验证结果
        self.assertIn('search_results', result)
        self.assertIn('fusion_metadata', result)
        
        # 验证融合未启用
        self.assertFalse(result['fusion_metadata'].get('fusion_enabled', True))
    
    def test_execute_comprehensive_search(self):
        """测试综合搜索执行"""
        # 构建索引
        self.enhanced_search_service.build_all_indexes(force_rebuild=True)
        
        # 模拟路由决策
        routing_decision = {
            'search_params': {
                'query': 'ROYANA品牌的产品',
                'enable_exact_match': False,
                'enable_semantic_search': True,
                'enable_attribute_filter': True,
                'attribute_filters': {'brand': 'ROYANA'}
            }
        }
        
        # 执行综合搜索
        multi_source_results = self.enhanced_search_service._execute_comprehensive_search(
            routing_decision, 10
        )
        
        # 验证多源结果
        self.assertIsInstance(multi_source_results, dict)
        
        # 验证至少有一个源返回了结果
        total_results = sum(len(results) for results in multi_source_results.values())
        self.assertGreater(total_results, 0)
    
    def test_simple_merge_results(self):
        """测试简单结果合并"""
        multi_source_results = {
            'exact_match': [
                {'id': 1, 'confidence_score': 0.95, 'input_pattern': 'test1'}
            ],
            'semantic': [
                {'id': 2, 'confidence_score': 0.85, 'input_pattern': 'test2'},
                {'id': 1, 'confidence_score': 0.80, 'input_pattern': 'test1'}  # 重复ID
            ]
        }
        
        merged = self.enhanced_search_service._simple_merge_results(multi_source_results, 5)
        
        # 验证合并结果
        self.assertIsInstance(merged, list)
        self.assertLessEqual(len(merged), 5)
        
        # 验证去重（应该只有2个唯一ID）
        unique_ids = set(r['id'] for r in merged)
        self.assertEqual(len(unique_ids), 2)
        
        # 验证排序（按置信度降序）
        for i in range(len(merged) - 1):
            current_confidence = merged[i].get('confidence_score', 0)
            next_confidence = merged[i + 1].get('confidence_score', 0)
            self.assertGreaterEqual(current_confidence, next_confidence)
