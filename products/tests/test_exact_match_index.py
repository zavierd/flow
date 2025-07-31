"""
精确匹配索引服务测试
"""

import unittest
from django.test import TestCase

from products.models import KnowledgeBase, KnowledgeEntry
from products.services.exact_match_index_service import ExactMatchIndexService
from products.services.enhanced_vector_search_service import EnhancedVectorSearchService


class TestExactMatchIndexService(TestCase):
    """测试精确匹配索引服务"""
    
    def setUp(self):
        # 创建测试知识库
        self.knowledge_base = KnowledgeBase.objects.create(
            name='test_exact_match',
            description='测试精确匹配索引'
        )
        
        self.exact_match_service = ExactMatchIndexService('test_exact_match')
        
        # 创建测试数据
        self._create_test_entries()
    
    def _create_test_entries(self):
        """创建测试条目"""
        test_entries = [
            {
                'input_pattern': '单门底柜 N-U30-7256-L/R',
                'output_mapping': {
                    'code': 'N-U30-7256-L/R',
                    '产品编码': 'N-U30-7256-L/R',
                    '产品描述': '单门底柜',
                    '系列': 'NOVO'
                },
                'confidence_score': 0.95
            },
            {
                'input_pattern': '双门底柜 N-U60-7256-L/R',
                'output_mapping': {
                    'code': 'N-U60-7256-L/R',
                    '产品编码': 'N-U60-7256-L/R',
                    '产品描述': '双门底柜',
                    '系列': 'NOVO'
                },
                'confidence_score': 0.90
            },
            {
                'input_pattern': '高柜 L-T80-2000',
                'output_mapping': {
                    'code': 'L-T80-2000',
                    '产品编码': 'L-T80-2000',
                    '产品描述': '高柜',
                    '系列': 'LUNA'
                },
                'confidence_score': 0.85
            },
            {
                'input_pattern': '墙柜 W-U30-7256',
                'output_mapping': {
                    'code': 'W-U30-7256',
                    '产品编码': 'W-U30-7256',
                    '产品描述': '墙柜',
                    '系列': 'NOVO'
                },
                'confidence_score': 0.88
            }
        ]
        
        for entry_data in test_entries:
            KnowledgeEntry.objects.create(
                knowledge_base=self.knowledge_base,
                source_type='test_data',
                **entry_data
            )
    
    def test_build_index(self):
        """测试构建索引"""
        stats = self.exact_match_service.build_index(force_rebuild=True)
        
        # 验证统计信息
        self.assertIn('total_entries', stats)
        self.assertIn('indexed_entries', stats)
        self.assertIn('unique_codes', stats)
        self.assertIn('last_build_time', stats)
        
        # 验证数据
        self.assertEqual(stats['total_entries'], 4)
        self.assertEqual(stats['indexed_entries'], 4)
        self.assertGreater(stats['unique_codes'], 0)
        
        # 验证索引内容
        self.assertGreater(len(self.exact_match_service.index_types['exact']), 0)
        self.assertGreater(len(self.exact_match_service.index_types['prefix']), 0)
        self.assertGreater(len(self.exact_match_service.index_types['normalized']), 0)
    
    def test_exact_search_exact_match(self):
        """测试精确匹配搜索"""
        # 构建索引
        self.exact_match_service.build_index(force_rebuild=True)
        
        # 测试精确匹配
        results = self.exact_match_service.exact_search('N-U30-7256-L/R')
        
        # 验证结果
        self.assertGreater(len(results), 0)
        
        # 验证第一个结果是精确匹配
        first_result = results[0]
        self.assertEqual(first_result['match_type'], 'exact')
        self.assertEqual(first_result['match_score'], 1.0)
        self.assertIn('N-U30-7256-L/R', first_result['output_mapping']['code'])
    
    def test_exact_search_prefix_match(self):
        """测试前缀匹配搜索"""
        # 构建索引
        self.exact_match_service.build_index(force_rebuild=True)
        
        # 测试前缀匹配
        results = self.exact_match_service.exact_search('N-U30', search_types=['prefix'])
        
        # 验证结果
        self.assertGreater(len(results), 0)
        
        # 验证匹配类型
        for result in results:
            self.assertEqual(result['match_type'], 'prefix')
            self.assertLessEqual(result['match_score'], 1.0)
    
    def test_exact_search_normalized_match(self):
        """测试标准化匹配搜索"""
        # 构建索引
        self.exact_match_service.build_index(force_rebuild=True)
        
        # 测试标准化匹配（大小写不敏感）
        results = self.exact_match_service.exact_search('n-u30-7256-l/r', search_types=['normalized'])
        
        # 验证结果
        self.assertGreater(len(results), 0)
        
        # 验证匹配类型
        for result in results:
            self.assertEqual(result['match_type'], 'normalized')
    
    def test_extract_codes_from_entry(self):
        """测试从条目中提取编码"""
        entry = KnowledgeEntry.objects.filter(knowledge_base=self.knowledge_base).first()
        
        codes = self.exact_match_service._extract_codes_from_entry(entry)
        
        # 验证提取结果
        self.assertGreater(len(codes), 0)
        self.assertIn('N-U30-7256-L/R', codes)
    
    def test_extract_code_patterns(self):
        """测试编码模式提取"""
        patterns = self.exact_match_service._extract_code_patterns('N-U30-7256-L/R')
        
        # 验证模式
        self.assertIn('segments_4', patterns)  # 4个段
        self.assertIn('has_lr_indicator', patterns)  # 有L/R标识
        self.assertIn('length_14', patterns)  # 长度14（实际长度）
    
    def test_normalize_code(self):
        """测试编码标准化"""
        # 测试大小写转换
        normalized = self.exact_match_service._normalize_code('n-u30-7256-l/r')
        self.assertEqual(normalized, 'N-U30-7256-L_R')
        
        # 测试空格移除
        normalized = self.exact_match_service._normalize_code('N U30 7256')
        self.assertEqual(normalized, 'NU307256')
    
    def test_get_index_statistics(self):
        """测试获取索引统计"""
        # 构建索引
        self.exact_match_service.build_index(force_rebuild=True)
        
        stats = self.exact_match_service.get_index_statistics()
        
        # 验证统计信息
        self.assertIn('total_entries', stats)
        self.assertIn('exact_index_size', stats)
        self.assertIn('prefix_index_size', stats)
        self.assertIn('normalized_index_size', stats)
        
        # 验证数据
        self.assertGreater(stats['exact_index_size'], 0)
        self.assertGreater(stats['prefix_index_size'], 0)


class TestEnhancedVectorSearchServiceIntegration(TestCase):
    """测试增强向量搜索服务与精确匹配的集成"""
    
    def setUp(self):
        # 创建测试知识库
        self.knowledge_base = KnowledgeBase.objects.create(
            name='test_enhanced_search',
            description='测试增强搜索'
        )
        
        self.enhanced_search_service = EnhancedVectorSearchService('test_enhanced_search')
        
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
                    '系列': 'NOVO'
                },
                'confidence_score': 0.95,
                'embedding_vector': [0.1] * 768  # 模拟嵌入向量
            },
            {
                'input_pattern': '双门底柜 N-U60-7256-L/R',
                'output_mapping': {
                    'code': 'N-U60-7256-L/R',
                    '产品描述': '双门底柜',
                    '系列': 'NOVO'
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
    
    def test_build_exact_match_index(self):
        """测试构建精确匹配索引"""
        stats = self.enhanced_search_service.build_exact_match_index(force_rebuild=True)
        
        # 验证构建结果
        self.assertIn('total_entries', stats)
        self.assertIn('indexed_entries', stats)
        self.assertEqual(stats['total_entries'], 2)
    
    def test_hybrid_search_with_exact_match(self):
        """测试混合搜索"""
        # 构建索引
        self.enhanced_search_service.build_exact_match_index(force_rebuild=True)
        
        # 执行混合搜索
        results = self.enhanced_search_service.hybrid_search_with_exact_match(
            'N-U30-7256-L/R', 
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
    
    def test_perform_exact_match_search(self):
        """测试执行精确匹配搜索"""
        # 构建索引
        self.enhanced_search_service.build_exact_match_index(force_rebuild=True)
        
        # 执行精确匹配搜索
        results = self.enhanced_search_service._perform_exact_match_search('N-U30-7256-L/R')
        
        # 验证结果
        self.assertIsInstance(results, list)
        
        # 如果有结果，验证结果结构
        if results:
            first_result = results[0]
            self.assertIn('id', first_result)
            self.assertIn('match_score', first_result)
            self.assertIn('match_type', first_result)
            self.assertIn('matched_code', first_result)
    
    def test_get_search_statistics(self):
        """测试获取搜索统计"""
        stats = self.enhanced_search_service.get_search_statistics()
        
        # 验证统计信息结构
        self.assertIn('timestamp', stats)
        self.assertIn('search_config', stats)
        self.assertIn('exact_match_index', stats)
        
        # 验证搜索配置
        search_config = stats['search_config']
        self.assertIn('exact_match_weight', search_config)
        self.assertIn('semantic_weight', search_config)
    
    def test_calculate_fusion_score(self):
        """测试融合分数计算"""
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
            }
        ]
        
        # 计算融合分数
        fusion_score = self.enhanced_search_service._calculate_fusion_score(sources, 'test_query')
        
        # 验证分数
        self.assertIsInstance(fusion_score, float)
        self.assertGreaterEqual(fusion_score, 0.0)
        self.assertLessEqual(fusion_score, 1.0)
        
        # 由于有精确匹配和多来源，分数应该较高
        self.assertGreater(fusion_score, 0.5)
