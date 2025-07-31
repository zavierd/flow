"""
增强版向量搜索服务
实现多路召回和智能排序的向量搜索
"""

import logging
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from django.db import models

from products.models import KnowledgeEntry
from .enhanced_embedding_service import EnhancedEmbeddingService
from .exact_match_index_service import ExactMatchIndexService
from .structured_attribute_index_service import StructuredAttributeIndexService
from .optimized_semantic_index_service import OptimizedSemanticIndexService
from .query_analysis_router_service import QueryAnalysisRouterService
from .result_fusion_ranking_service import (
    ResultFusionRankingService, RankingStrategy, FusionMethod
)

logger = logging.getLogger(__name__)


class EnhancedVectorSearchService:
    """
    增强版向量搜索服务
    
    实现多维度向量搜索和智能融合排序
    """
    
    def __init__(self, knowledge_base_name: str):
        self.knowledge_base_name = knowledge_base_name
        self.embedding_service = EnhancedEmbeddingService()
        self.exact_match_service = ExactMatchIndexService(knowledge_base_name)
        self.attribute_index_service = StructuredAttributeIndexService(knowledge_base_name)
        self.semantic_index_service = OptimizedSemanticIndexService(knowledge_base_name)
        self.query_router = QueryAnalysisRouterService()
        self.fusion_ranking_service = ResultFusionRankingService()
        
        # 搜索配置
        self.search_config = {
            'exact_match_weight': 0.4,   # 精确匹配权重
            'semantic_weight': 0.3,      # 语义搜索权重
            'attribute_filter_weight': 0.2,  # 属性过滤权重
            'code_weight': 0.1,          # 编码搜索权重
            'similarity_threshold': 0.3, # 相似度阈值
            'max_candidates': 100,       # 最大候选数量
            'enable_attribute_boost': True,  # 启用属性匹配加成
            'attribute_boost_factor': 1.2   # 属性匹配加成因子
        }
    
    def multi_aspect_search(self, 
                          query: str,
                          query_type: str = 'auto',
                          top_k: int = 5,
                          enable_reranking: bool = True) -> List[Dict[str, Any]]:
        """
        多方面向量搜索
        
        Args:
            query: 查询文本
            query_type: 查询类型 ('auto', 'code', 'semantic', 'specification')
            top_k: 返回结果数量
            enable_reranking: 是否启用重排序
            
        Returns:
            搜索结果列表
        """
        try:
            # 1. 分析查询类型
            if query_type == 'auto':
                query_type = self._analyze_query_type(query)
            
            # 2. 生成查询向量
            query_embeddings = self._generate_query_embeddings(query, query_type)
            
            # 3. 多路召回
            candidates = self._multi_recall(query_embeddings, query_type)
            
            # 4. 相似度计算和初步排序
            scored_candidates = self._calculate_similarities(query_embeddings, candidates)
            
            # 5. 重排序（可选）
            if enable_reranking:
                scored_candidates = self._rerank_results(query, scored_candidates)
            
            # 6. 返回top_k结果
            return scored_candidates[:top_k]
            
        except Exception as e:
            logger.error(f"多方面向量搜索失败: {str(e)}")
            return []
    
    def _analyze_query_type(self, query: str) -> str:
        """
        分析查询类型
        """
        query_upper = query.upper()
        
        # 检测是否包含产品编码
        import re
        code_patterns = [
            r'[A-Z]-[A-Z]+\d+-\d+(?:-[LR]/[LR])?',
            r'[A-Z]+\d+(?:-\d+)*',
            r'\b[A-Z]{1,3}\d{2,6}\b'
        ]
        
        for pattern in code_patterns:
            if re.search(pattern, query_upper):
                return 'code'
        
        # 检测是否包含尺寸规格
        if any(keyword in query for keyword in ['宽', '高', '深', 'W', 'H', 'D', 'cm', 'mm']):
            return 'specification'
        
        # 检测是否包含品牌系列
        brands = ['ROYANA', 'NOVO', 'LUNA', 'HERITAGE']
        if any(brand in query_upper for brand in brands):
            return 'brand_series'
        
        # 默认为语义搜索
        return 'semantic'
    
    def _generate_query_embeddings(self, query: str, query_type: str) -> Dict[str, List[float]]:
        """
        生成查询的多维度嵌入向量
        """
        embeddings = {}
        
        # 基础语义嵌入
        embeddings['semantic'] = self.embedding_service.generate_embedding(query)
        
        # 根据查询类型生成专门的嵌入
        if query_type == 'code':
            # 提取可能的编码
            potential_codes = self._extract_codes_from_query(query)
            if potential_codes:
                code_text = self.embedding_service._prepare_code_text(potential_codes[0])
                embeddings['code'] = self.embedding_service.generate_embedding(code_text)
        
        elif query_type == 'specification':
            # 强化规格相关的文本
            spec_text = self._enhance_specification_query(query)
            embeddings['specification'] = self.embedding_service.generate_embedding(spec_text)
        
        elif query_type == 'brand_series':
            # 强化品牌系列相关的文本
            brand_text = self._enhance_brand_query(query)
            embeddings['brand_series'] = self.embedding_service.generate_embedding(brand_text)
        
        return embeddings
    
    def _multi_recall(self, query_embeddings: Dict[str, List[float]], query_type: str) -> List[Dict[str, Any]]:
        """
        多路召回候选结果
        """
        all_candidates = []
        
        # 从数据库获取所有知识条目
        from products.models import KnowledgeBase
        try:
            knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)
            entries = knowledge_base.entries.all().values(
                'id', 'input_pattern', 'output_mapping', 'confidence_score', 
                'semantic_tags', 'embedding_vector'
            )
            
            for entry in entries:
                candidate = {
                    'id': entry['id'],
                    'input_pattern': entry['input_pattern'],
                    'output_mapping': entry['output_mapping'],
                    'confidence_score': entry['confidence_score'],
                    'semantic_tags': entry['semantic_tags'],
                    'embedding_vector': entry['embedding_vector'],
                    'recall_sources': []  # 记录召回来源
                }
                all_candidates.append(candidate)
            
            return all_candidates
            
        except Exception as e:
            logger.error(f"多路召回失败: {str(e)}")
            return []
    
    def _calculate_similarities(self, 
                              query_embeddings: Dict[str, List[float]], 
                              candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        计算相似度并排序
        """
        scored_candidates = []
        
        for candidate in candidates:
            try:
                # 获取候选项的嵌入向量
                candidate_embedding = candidate.get('embedding_vector')
                if not candidate_embedding:
                    continue
                
                # 计算多维度相似度
                similarities = {}
                total_score = 0.0
                
                # 语义相似度
                if 'semantic' in query_embeddings:
                    semantic_sim = self._cosine_similarity(
                        query_embeddings['semantic'], 
                        candidate_embedding
                    )
                    similarities['semantic'] = semantic_sim
                    total_score += semantic_sim * self.search_config['semantic_weight']
                
                # 编码相似度
                if 'code' in query_embeddings:
                    code_sim = self._calculate_code_similarity(
                        query_embeddings['code'],
                        candidate
                    )
                    similarities['code'] = code_sim
                    total_score += code_sim * self.search_config['code_weight']
                
                # 描述相似度
                if 'description' in query_embeddings:
                    desc_sim = self._calculate_description_similarity(
                        query_embeddings['description'],
                        candidate
                    )
                    similarities['description'] = desc_sim
                    total_score += desc_sim * self.search_config['description_weight']
                
                # 规格相似度
                if 'specification' in query_embeddings:
                    spec_sim = self._calculate_specification_similarity(
                        query_embeddings['specification'],
                        candidate
                    )
                    similarities['specification'] = spec_sim
                    total_score += spec_sim * self.search_config['specification_weight']
                
                # 过滤低相似度结果
                if total_score >= self.search_config['similarity_threshold']:
                    candidate['similarities'] = similarities
                    candidate['total_similarity'] = total_score
                    candidate['confidence_score'] = candidate.get('confidence_score', 0.0)
                    
                    # 综合分数 = 相似度 * 0.8 + 置信度 * 0.2
                    candidate['final_score'] = total_score * 0.8 + candidate['confidence_score'] * 0.2
                    
                    scored_candidates.append(candidate)
                
            except Exception as e:
                logger.error(f"计算候选项相似度失败: {str(e)}")
                continue
        
        # 按综合分数排序
        scored_candidates.sort(key=lambda x: x['final_score'], reverse=True)
        
        return scored_candidates[:self.search_config['max_candidates']]
    
    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        计算余弦相似度
        """
        try:
            v1 = np.array(vec1)
            v2 = np.array(vec2)
            
            # 计算余弦相似度
            dot_product = np.dot(v1, v2)
            norm1 = np.linalg.norm(v1)
            norm2 = np.linalg.norm(v2)
            
            if norm1 == 0 or norm2 == 0:
                return 0.0
            
            similarity = dot_product / (norm1 * norm2)
            return max(0.0, similarity)  # 确保非负
            
        except Exception as e:
            logger.error(f"计算余弦相似度失败: {str(e)}")
            return 0.0
    
    def _calculate_code_similarity(self, query_code_embedding: List[float], candidate: Dict[str, Any]) -> float:
        """
        计算编码相似度
        """
        try:
            # 从候选项中提取编码信息
            output_mapping = candidate.get('output_mapping', {})
            product_code = output_mapping.get('产品编码', output_mapping.get('code', ''))
            
            if not product_code:
                return 0.0
            
            # 生成候选编码的嵌入
            code_text = self.embedding_service._prepare_code_text(product_code)
            candidate_code_embedding = self.embedding_service.generate_embedding(code_text)
            
            # 计算相似度
            return self._cosine_similarity(query_code_embedding, candidate_code_embedding)
            
        except Exception as e:
            logger.error(f"计算编码相似度失败: {str(e)}")
            return 0.0
    
    def _calculate_description_similarity(self, query_desc_embedding: List[float], candidate: Dict[str, Any]) -> float:
        """
        计算描述相似度
        """
        try:
            output_mapping = candidate.get('output_mapping', {})
            description = output_mapping.get('产品描述', output_mapping.get('description', ''))
            
            if not description:
                return 0.0
            
            candidate_desc_embedding = self.embedding_service.generate_embedding(description)
            return self._cosine_similarity(query_desc_embedding, candidate_desc_embedding)
            
        except Exception as e:
            logger.error(f"计算描述相似度失败: {str(e)}")
            return 0.0
    
    def _calculate_specification_similarity(self, query_spec_embedding: List[float], candidate: Dict[str, Any]) -> float:
        """
        计算规格相似度
        """
        try:
            output_mapping = candidate.get('output_mapping', {})
            
            # 提取规格信息
            specs = self.embedding_service._extract_specifications(output_mapping)
            if not specs:
                return 0.0
            
            candidate_spec_embedding = self.embedding_service.generate_embedding(specs)
            return self._cosine_similarity(query_spec_embedding, candidate_spec_embedding)
            
        except Exception as e:
            logger.error(f"计算规格相似度失败: {str(e)}")
            return 0.0
    
    def _rerank_results(self, query: str, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        重排序结果
        
        使用更复杂的排序策略进一步优化结果
        """
        try:
            # 简单的重排序策略：结合多个因子
            for candidate in candidates:
                rerank_score = candidate['final_score']
                
                # 语义标签匹配奖励
                semantic_tags = candidate.get('semantic_tags', [])
                tag_bonus = self._calculate_tag_bonus(query, semantic_tags)
                
                # 数据完整性奖励
                completeness_bonus = self._calculate_completeness_bonus(candidate)
                
                # 重新计算最终分数
                candidate['rerank_score'] = (
                    rerank_score * 0.7 + 
                    tag_bonus * 0.2 + 
                    completeness_bonus * 0.1
                )
            
            # 按重排序分数排序
            candidates.sort(key=lambda x: x.get('rerank_score', x['final_score']), reverse=True)
            
            return candidates
            
        except Exception as e:
            logger.error(f"重排序失败: {str(e)}")
            return candidates
    
    def _calculate_tag_bonus(self, query: str, semantic_tags: List[str]) -> float:
        """
        计算语义标签匹配奖励
        """
        if not semantic_tags:
            return 0.0
        
        query_lower = query.lower()
        matched_tags = 0
        
        for tag in semantic_tags:
            tag_lower = tag.lower()
            if any(keyword in query_lower for keyword in tag_lower.split('_')):
                matched_tags += 1
        
        return min(matched_tags / len(semantic_tags), 1.0)
    
    def _calculate_completeness_bonus(self, candidate: Dict[str, Any]) -> float:
        """
        计算数据完整性奖励
        """
        output_mapping = candidate.get('output_mapping', {})
        
        # 检查关键字段的完整性
        key_fields = ['产品编码', '产品描述', '宽度', '高度', '深度', '系列', '品牌']
        complete_fields = sum(1 for field in key_fields if output_mapping.get(field))
        
        return complete_fields / len(key_fields)
    
    def _extract_codes_from_query(self, query: str) -> List[str]:
        """
        从查询中提取编码
        """
        import re
        codes = []
        
        patterns = [
            r'[A-Z]-[A-Z]+\d+-\d+(?:-[LR]/[LR])?',
            r'[A-Z]+\d+(?:-\d+)*',
            r'\b[A-Z]{1,3}\d{2,6}\b'
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, query.upper())
            codes.extend(matches)
        
        return list(set(codes))  # 去重
    
    def _enhance_specification_query(self, query: str) -> str:
        """
        增强规格查询文本
        """
        enhanced_parts = [query]
        
        # 添加规格相关的关键词
        spec_keywords = ['尺寸', '规格', '大小', 'size', 'dimension']
        enhanced_parts.extend(spec_keywords)
        
        return " | ".join(enhanced_parts)
    
    def _enhance_brand_query(self, query: str) -> str:
        """
        增强品牌查询文本
        """
        enhanced_parts = [query]
        
        # 添加品牌相关的关键词
        brand_keywords = ['品牌', '系列', 'brand', 'series']
        enhanced_parts.extend(brand_keywords)
        
        return " | ".join(enhanced_parts)

    def hybrid_search_with_exact_match(self,
                                     query: str,
                                     top_k: int = 10,
                                     enable_exact_match: bool = True,
                                     enable_semantic_search: bool = True) -> List[Dict[str, Any]]:
        """
        混合搜索：精确匹配 + 语义搜索

        Args:
            query: 查询字符串
            top_k: 返回结果数量
            enable_exact_match: 是否启用精确匹配
            enable_semantic_search: 是否启用语义搜索

        Returns:
            融合排序后的搜索结果
        """
        try:
            all_results = []

            # 1. 精确匹配搜索
            if enable_exact_match:
                exact_results = self._perform_exact_match_search(query)
                for result in exact_results:
                    result['search_source'] = 'exact_match'
                    result['base_score'] = result.get('match_score', 0.0)
                all_results.extend(exact_results)

            # 2. 语义搜索
            if enable_semantic_search:
                semantic_results = self._perform_semantic_search(query, top_k * 2)
                for result in semantic_results:
                    result['search_source'] = 'semantic'
                    result['base_score'] = result.get('similarity', 0.0)
                all_results.extend(semantic_results)

            # 3. 融合和排序
            final_results = self._fuse_search_results(all_results, query)

            # 4. 限制结果数量
            return final_results[:top_k]

        except Exception as e:
            logger.error(f"混合搜索失败: {str(e)}")
            return []

    def _perform_exact_match_search(self, query: str) -> List[Dict[str, Any]]:
        """执行精确匹配搜索"""
        try:
            # 确保索引已构建
            self.exact_match_service.build_index()

            # 执行精确匹配搜索
            exact_results = self.exact_match_service.exact_search(
                query,
                search_types=['exact', 'normalized', 'prefix'],
                max_results=50
            )

            # 转换结果格式
            formatted_results = []
            for result in exact_results:
                formatted_result = {
                    'id': result['id'],
                    'input_pattern': result['input_pattern'],
                    'output_mapping': result['output_mapping'],
                    'confidence_score': result['confidence_score'],
                    'semantic_tags': result['semantic_tags'],
                    'match_score': result['match_score'],
                    'match_type': result['match_type'],
                    'matched_code': result.get('matched_code', query)
                }
                formatted_results.append(formatted_result)

            logger.debug(f"精确匹配搜索返回 {len(formatted_results)} 个结果")
            return formatted_results

        except Exception as e:
            logger.error(f"精确匹配搜索失败: {str(e)}")
            return []

    def _perform_semantic_search(self, query: str, max_results: int = 20) -> List[Dict[str, Any]]:
        """执行语义搜索"""
        try:
            # 使用现有的多方面搜索
            semantic_results = self.multi_aspect_search(
                query,
                query_type='auto',
                top_k=max_results
            )

            logger.debug(f"语义搜索返回 {len(semantic_results)} 个结果")
            return semantic_results

        except Exception as e:
            logger.error(f"语义搜索失败: {str(e)}")
            return []

    def _fuse_search_results(self,
                           all_results: List[Dict[str, Any]],
                           query: str) -> List[Dict[str, Any]]:
        """融合不同来源的搜索结果"""
        try:
            # 按条目ID分组
            grouped_results = {}

            for result in all_results:
                entry_id = result['id']
                if entry_id not in grouped_results:
                    grouped_results[entry_id] = {
                        'entry_data': result,
                        'sources': []
                    }

                # 记录来源和分数
                source_info = {
                    'source': result['search_source'],
                    'score': result['base_score'],
                    'details': {}
                }

                # 添加特定来源的详细信息
                if result['search_source'] == 'exact_match':
                    source_info['details'] = {
                        'match_type': result.get('match_type'),
                        'matched_code': result.get('matched_code')
                    }
                elif result['search_source'] == 'semantic':
                    source_info['details'] = {
                        'similarity': result.get('similarity'),
                        'aspect': result.get('aspect')
                    }

                grouped_results[entry_id]['sources'].append(source_info)

            # 计算融合分数
            final_results = []
            for entry_id, group_data in grouped_results.items():
                entry_data = group_data['entry_data']
                sources = group_data['sources']

                # 计算加权融合分数
                fusion_score = self._calculate_fusion_score(sources, query)

                # 创建最终结果
                final_result = entry_data.copy()
                final_result['fusion_score'] = fusion_score
                final_result['search_sources'] = [s['source'] for s in sources]
                final_result['source_details'] = sources

                final_results.append(final_result)

            # 按融合分数排序
            final_results.sort(key=lambda x: x['fusion_score'], reverse=True)

            logger.debug(f"融合后返回 {len(final_results)} 个结果")
            return final_results

        except Exception as e:
            logger.error(f"融合搜索结果失败: {str(e)}")
            return all_results  # 降级返回原始结果

    def _calculate_fusion_score(self,
                              sources: List[Dict[str, Any]],
                              query: str) -> float:
        """计算融合分数"""
        try:
            total_score = 0.0

            # 按来源类型加权
            for source in sources:
                source_type = source['source']
                base_score = source['score']

                if source_type == 'exact_match':
                    weighted_score = base_score * self.search_config['exact_match_weight']
                elif source_type == 'semantic':
                    weighted_score = base_score * self.search_config['semantic_weight']
                else:
                    weighted_score = base_score * 0.1  # 其他来源低权重

                total_score += weighted_score

            # 多来源加成（如果同时有精确匹配和语义匹配）
            source_types = set(s['source'] for s in sources)
            if len(source_types) > 1:
                total_score *= 1.1  # 10%加成

            # 精确匹配优先加成
            if 'exact_match' in source_types:
                total_score *= 1.2  # 20%加成

            return min(total_score, 1.0)  # 限制最大分数为1.0

        except Exception as e:
            logger.error(f"计算融合分数失败: {str(e)}")
            return 0.0

    def build_exact_match_index(self, force_rebuild: bool = False) -> Dict[str, Any]:
        """构建精确匹配索引"""
        try:
            return self.exact_match_service.build_index(force_rebuild)
        except Exception as e:
            logger.error(f"构建精确匹配索引失败: {str(e)}")
            return {'error': str(e)}

    def get_search_statistics(self) -> Dict[str, Any]:
        """获取搜索统计信息"""
        try:
            from django.utils import timezone

            stats = {
                'timestamp': timezone.now().isoformat(),
                'search_config': self.search_config,
                'exact_match_index': self.exact_match_service.get_index_statistics()
            }

            return stats

        except Exception as e:
            logger.error(f"获取搜索统计失败: {str(e)}")
            return {'error': str(e)}

    def multi_dimensional_search(self,
                                query: str,
                                attribute_filters: Dict[str, Any] = None,
                                top_k: int = 10,
                                enable_exact_match: bool = True,
                                enable_semantic_search: bool = True,
                                enable_attribute_filter: bool = True) -> List[Dict[str, Any]]:
        """
        多维度搜索：精确匹配 + 语义搜索 + 属性过滤

        Args:
            query: 查询字符串
            attribute_filters: 属性过滤条件
            top_k: 返回结果数量
            enable_exact_match: 是否启用精确匹配
            enable_semantic_search: 是否启用语义搜索
            enable_attribute_filter: 是否启用属性过滤

        Returns:
            多维度融合搜索结果
        """
        try:
            all_results = []

            # 1. 精确匹配搜索
            if enable_exact_match:
                exact_results = self._perform_exact_match_search(query)
                for result in exact_results:
                    result['search_source'] = 'exact_match'
                    result['base_score'] = result.get('match_score', 0.0)
                all_results.extend(exact_results)

            # 2. 语义搜索
            if enable_semantic_search:
                semantic_results = self._perform_optimized_semantic_search(query, top_k * 2)
                for result in semantic_results:
                    result['search_source'] = 'semantic'
                    result['base_score'] = result.get('similarity', 0.0)
                all_results.extend(semantic_results)

            # 3. 属性过滤
            if enable_attribute_filter and attribute_filters:
                attribute_results = self._perform_attribute_filter_search(attribute_filters, top_k * 2)
                for result in attribute_results:
                    result['search_source'] = 'attribute_filter'
                    result['base_score'] = 1.0  # 属性过滤是精确匹配
                all_results.extend(attribute_results)

            # 4. 多维度融合和排序
            final_results = self._fuse_multi_dimensional_results(all_results, query, attribute_filters)

            # 5. 限制结果数量
            return final_results[:top_k]

        except Exception as e:
            logger.error(f"多维度搜索失败: {str(e)}")
            return []

    def _perform_optimized_semantic_search(self, query: str, max_results: int = 20) -> List[Dict[str, Any]]:
        """执行优化的语义搜索"""
        try:
            # 生成查询向量
            query_vector = self.embedding_service.generate_embedding(query)

            if not query_vector:
                return []

            # 使用优化的语义索引搜索
            semantic_results = self.semantic_index_service.semantic_search(
                query_vector,
                top_k=max_results,
                aspect='complete',
                min_similarity=self.search_config['similarity_threshold']
            )

            logger.debug(f"优化语义搜索返回 {len(semantic_results)} 个结果")
            return semantic_results

        except Exception as e:
            logger.error(f"优化语义搜索失败: {str(e)}")
            return []

    def _perform_attribute_filter_search(self,
                                       attribute_filters: Dict[str, Any],
                                       max_results: int = 50) -> List[Dict[str, Any]]:
        """执行属性过滤搜索"""
        try:
            # 确保属性索引已构建
            self.attribute_index_service.build_attribute_index()

            # 执行属性过滤
            attribute_results = self.attribute_index_service.search_by_attributes(
                attribute_filters, max_results
            )

            logger.debug(f"属性过滤搜索返回 {len(attribute_results)} 个结果")
            return attribute_results

        except Exception as e:
            logger.error(f"属性过滤搜索失败: {str(e)}")
            return []

    def _fuse_multi_dimensional_results(self,
                                      all_results: List[Dict[str, Any]],
                                      query: str,
                                      attribute_filters: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """融合多维度搜索结果"""
        try:
            # 按条目ID分组
            grouped_results = {}

            for result in all_results:
                entry_id = result['id']
                if entry_id not in grouped_results:
                    grouped_results[entry_id] = {
                        'entry_data': result,
                        'sources': []
                    }

                # 记录来源和分数
                source_info = {
                    'source': result['search_source'],
                    'score': result['base_score'],
                    'details': {}
                }

                # 添加特定来源的详细信息
                if result['search_source'] == 'exact_match':
                    source_info['details'] = {
                        'match_type': result.get('match_type'),
                        'matched_code': result.get('matched_code')
                    }
                elif result['search_source'] == 'semantic':
                    source_info['details'] = {
                        'similarity': result.get('similarity'),
                        'aspect': result.get('aspect')
                    }
                elif result['search_source'] == 'attribute_filter':
                    source_info['details'] = {
                        'matched_attributes': attribute_filters
                    }

                grouped_results[entry_id]['sources'].append(source_info)

            # 计算多维度融合分数
            final_results = []
            for entry_id, group_data in grouped_results.items():
                entry_data = group_data['entry_data']
                sources = group_data['sources']

                # 计算加权融合分数
                fusion_score = self._calculate_multi_dimensional_fusion_score(
                    sources, query, attribute_filters
                )

                # 创建最终结果
                final_result = entry_data.copy()
                final_result['fusion_score'] = fusion_score
                final_result['search_sources'] = [s['source'] for s in sources]
                final_result['source_details'] = sources

                # 计算属性匹配加成
                if self.search_config['enable_attribute_boost'] and attribute_filters:
                    attribute_match_score = self._calculate_attribute_match_score(
                        entry_data.get('output_mapping', {}), attribute_filters
                    )
                    if attribute_match_score > 0:
                        final_result['fusion_score'] *= self.search_config['attribute_boost_factor']
                        final_result['attribute_match_score'] = attribute_match_score

                final_results.append(final_result)

            # 按融合分数排序
            final_results.sort(key=lambda x: x['fusion_score'], reverse=True)

            logger.debug(f"多维度融合后返回 {len(final_results)} 个结果")
            return final_results

        except Exception as e:
            logger.error(f"融合多维度搜索结果失败: {str(e)}")
            return all_results  # 降级返回原始结果

    def _calculate_multi_dimensional_fusion_score(self,
                                                 sources: List[Dict[str, Any]],
                                                 query: str,
                                                 attribute_filters: Dict[str, Any] = None) -> float:
        """计算多维度融合分数"""
        try:
            total_score = 0.0

            # 按来源类型加权
            for source in sources:
                source_type = source['source']
                base_score = source['score']

                if source_type == 'exact_match':
                    weighted_score = base_score * self.search_config['exact_match_weight']
                elif source_type == 'semantic':
                    weighted_score = base_score * self.search_config['semantic_weight']
                elif source_type == 'attribute_filter':
                    weighted_score = base_score * self.search_config['attribute_filter_weight']
                else:
                    weighted_score = base_score * 0.1  # 其他来源低权重

                total_score += weighted_score

            # 多来源加成
            source_types = set(s['source'] for s in sources)
            if len(source_types) > 1:
                total_score *= 1.1  # 10%加成

            # 三维度完整匹配超级加成
            if len(source_types) >= 3:
                total_score *= 1.3  # 30%超级加成

            # 精确匹配优先加成
            if 'exact_match' in source_types:
                total_score *= 1.2  # 20%加成

            return min(total_score, 1.0)  # 限制最大分数为1.0

        except Exception as e:
            logger.error(f"计算多维度融合分数失败: {str(e)}")
            return 0.0

    def _calculate_attribute_match_score(self,
                                       output_mapping: Dict[str, Any],
                                       attribute_filters: Dict[str, Any]) -> float:
        """计算属性匹配分数"""
        try:
            if not attribute_filters or not output_mapping:
                return 0.0

            total_filters = len(attribute_filters)
            matched_filters = 0

            for filter_key, filter_value in attribute_filters.items():
                # 检查输出映射中是否有匹配的属性
                for output_key, output_value in output_mapping.items():
                    if self._is_attribute_match(filter_key, filter_value, output_key, output_value):
                        matched_filters += 1
                        break

            return matched_filters / total_filters if total_filters > 0 else 0.0

        except Exception as e:
            logger.error(f"计算属性匹配分数失败: {str(e)}")
            return 0.0

    def _is_attribute_match(self, filter_key: str, filter_value: Any,
                          output_key: str, output_value: Any) -> bool:
        """判断属性是否匹配"""
        try:
            # 简单的属性匹配逻辑
            if filter_key.lower() in output_key.lower():
                if isinstance(filter_value, list):
                    return str(output_value) in [str(v) for v in filter_value]
                else:
                    return str(filter_value).lower() in str(output_value).lower()

            return False

        except Exception as e:
            logger.warning(f"属性匹配判断失败: {str(e)}")
            return False

    def build_all_indexes(self, force_rebuild: bool = False) -> Dict[str, Any]:
        """
        构建所有索引

        Args:
            force_rebuild: 是否强制重建所有索引

        Returns:
            所有索引的构建结果
        """
        try:
            from django.utils import timezone

            build_results = {
                'timestamp': timezone.now().isoformat(),
                'exact_match_index': {},
                'semantic_index': {},
                'attribute_index': {},
                'overall_status': 'success'
            }

            # 1. 构建精确匹配索引
            try:
                exact_stats = self.exact_match_service.build_index(force_rebuild)
                build_results['exact_match_index'] = exact_stats
                logger.info("精确匹配索引构建完成")
            except Exception as e:
                build_results['exact_match_index'] = {'error': str(e)}
                build_results['overall_status'] = 'partial_failure'
                logger.error(f"精确匹配索引构建失败: {str(e)}")

            # 2. 构建语义索引
            try:
                semantic_stats = self.semantic_index_service.build_semantic_index(
                    force_rebuild, use_multi_aspect=True
                )
                build_results['semantic_index'] = semantic_stats
                logger.info("语义索引构建完成")
            except Exception as e:
                build_results['semantic_index'] = {'error': str(e)}
                build_results['overall_status'] = 'partial_failure'
                logger.error(f"语义索引构建失败: {str(e)}")

            # 3. 构建属性索引
            try:
                attribute_stats = self.attribute_index_service.build_attribute_index(force_rebuild)
                build_results['attribute_index'] = attribute_stats
                logger.info("属性索引构建完成")
            except Exception as e:
                build_results['attribute_index'] = {'error': str(e)}
                build_results['overall_status'] = 'partial_failure'
                logger.error(f"属性索引构建失败: {str(e)}")

            logger.info(f"所有索引构建完成，状态: {build_results['overall_status']}")
            return build_results

        except Exception as e:
            logger.error(f"构建所有索引失败: {str(e)}")
            from django.utils import timezone

            return {
                'timestamp': timezone.now().isoformat(),
                'overall_status': 'failure',
                'error': str(e)
            }

    def get_comprehensive_statistics(self) -> Dict[str, Any]:
        """
        获取综合统计信息

        Returns:
            所有索引的综合统计信息
        """
        try:
            from django.utils import timezone

            stats = {
                'timestamp': timezone.now().isoformat(),
                'search_config': self.search_config,
                'exact_match_index': {},
                'semantic_index': {},
                'attribute_index': {},
                'performance_metrics': {}
            }

            # 1. 精确匹配索引统计
            try:
                stats['exact_match_index'] = self.exact_match_service.get_index_statistics()
            except Exception as e:
                stats['exact_match_index'] = {'error': str(e)}

            # 2. 语义索引统计
            try:
                stats['semantic_index'] = self.semantic_index_service.get_index_statistics()
            except Exception as e:
                stats['semantic_index'] = {'error': str(e)}

            # 3. 属性索引统计
            try:
                stats['attribute_index'] = self.attribute_index_service.get_index_statistics()
            except Exception as e:
                stats['attribute_index'] = {'error': str(e)}

            # 4. 性能指标
            try:
                semantic_perf = stats['semantic_index'].get('search_performance', {})
                stats['performance_metrics'] = {
                    'avg_semantic_search_time': semantic_perf.get('avg_search_time', 0.0),
                    'total_semantic_searches': semantic_perf.get('total_searches', 0),
                    'index_readiness': {
                        'exact_match': 'exact_index_size' in stats['exact_match_index'],
                        'semantic': stats['semantic_index'].get('index_ready', False),
                        'attribute': 'brand_index_size' in stats['attribute_index']
                    }
                }
            except Exception as e:
                stats['performance_metrics'] = {'error': str(e)}

            return stats

        except Exception as e:
            logger.error(f"获取综合统计失败: {str(e)}")
            return {'error': str(e)}

    def clear_all_indexes(self):
        """清除所有索引"""
        try:
            self.exact_match_service.clear_index()
            self.semantic_index_service.clear_index()
            self.attribute_index_service.clear_indexes()

            logger.info("所有索引已清除")

        except Exception as e:
            logger.error(f"清除索引失败: {str(e)}")

    def get_available_attribute_filters(self) -> Dict[str, List[str]]:
        """
        获取可用的属性过滤选项

        Returns:
            可用的属性过滤选项
        """
        try:
            # 确保属性索引已构建
            self.attribute_index_service.build_attribute_index()

            filters = {
                'brands': self.attribute_index_service.get_attribute_values('brand'),
                'series': self.attribute_index_service.get_attribute_values('series'),
                'product_types': self.attribute_index_service.get_attribute_values('product_type'),
                'categories': self.attribute_index_service.get_attribute_values('category'),
                'dimension_ranges': self.attribute_index_service.get_dimension_ranges(),
                'price_ranges': self.attribute_index_service.get_price_ranges()
            }

            return filters

        except Exception as e:
            logger.error(f"获取属性过滤选项失败: {str(e)}")
            return {}

    def intelligent_search(self,
                          query: str,
                          context: Dict[str, Any] = None,
                          override_params: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        智能搜索：自动分析查询并选择最佳搜索策略

        Args:
            query: 用户查询字符串
            context: 查询上下文信息
            override_params: 覆盖参数

        Returns:
            智能搜索结果，包含路由决策和搜索结果
        """
        try:
            # 1. 查询分析和路由
            routing_decision = self.query_router.analyze_and_route_query(query, context)

            # 2. 提取搜索参数
            search_params = routing_decision['search_params'].copy()

            # 3. 应用覆盖参数
            if override_params:
                search_params.update(override_params)

            # 4. 执行搜索
            search_results = self._execute_routed_search(routing_decision, search_params)

            # 5. 构建完整结果
            intelligent_result = {
                'routing_decision': routing_decision,
                'search_results': search_results,
                'total_results': len(search_results),
                'search_time_ms': 0,  # 将在实际实现中计算
                'fallback_used': routing_decision.get('fallback_used', False),
                'confidence_score': routing_decision.get('confidence_score', 0.0)
            }

            # 6. 如果结果不满意且有降级策略，尝试降级搜索
            if (len(search_results) == 0 and
                routing_decision.get('fallback_available', False) and
                not routing_decision.get('fallback_used', False)):

                fallback_results = self._execute_fallback_search(query, routing_decision)
                if fallback_results:
                    intelligent_result['search_results'] = fallback_results
                    intelligent_result['total_results'] = len(fallback_results)
                    intelligent_result['fallback_used'] = True
                    logger.info("使用降级搜索策略获得结果")

            logger.debug(f"智能搜索完成: {routing_decision['query_type']} -> {len(search_results)} 个结果")

            return intelligent_result

        except Exception as e:
            logger.error(f"智能搜索失败: {str(e)}")
            return self._generate_error_result(query, str(e))

    def _execute_routed_search(self,
                             routing_decision: Dict[str, Any],
                             search_params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """执行路由搜索"""
        try:
            search_strategy = routing_decision['search_strategy']

            if search_strategy == 'exact_match_only':
                return self._perform_exact_match_search(search_params['query'])

            elif search_strategy == 'semantic_only':
                return self._perform_optimized_semantic_search(
                    search_params['query'],
                    search_params.get('top_k', 10)
                )

            elif search_strategy == 'attribute_filter_only':
                attribute_filters = search_params.get('attribute_filters', {})
                if attribute_filters:
                    return self._perform_attribute_filter_search(
                        attribute_filters,
                        search_params.get('top_k', 10)
                    )
                else:
                    # 降级到语义搜索
                    return self._perform_optimized_semantic_search(
                        search_params['query'],
                        search_params.get('top_k', 10)
                    )

            elif search_strategy == 'exact_semantic_hybrid':
                return self.hybrid_search_with_exact_match(
                    search_params['query'],
                    top_k=search_params.get('top_k', 10),
                    enable_exact_match=True,
                    enable_semantic_search=True
                )

            elif search_strategy == 'full_multi_dimensional':
                return self.multi_dimensional_search(
                    search_params['query'],
                    attribute_filters=search_params.get('attribute_filters', {}),
                    top_k=search_params.get('top_k', 10),
                    enable_exact_match=search_params.get('enable_exact_match', True),
                    enable_semantic_search=search_params.get('enable_semantic_search', True),
                    enable_attribute_filter=search_params.get('enable_attribute_filter', True)
                )

            elif search_strategy == 'weighted_combination':
                return self.multi_dimensional_search(
                    search_params['query'],
                    attribute_filters=search_params.get('attribute_filters', {}),
                    top_k=search_params.get('top_k', 10),
                    enable_exact_match=False,
                    enable_semantic_search=True,
                    enable_attribute_filter=True
                )

            else:
                # 默认使用语义搜索
                return self._perform_optimized_semantic_search(
                    search_params['query'],
                    search_params.get('top_k', 10)
                )

        except Exception as e:
            logger.error(f"执行路由搜索失败: {str(e)}")
            return []

    def _execute_fallback_search(self,
                               query: str,
                               original_decision: Dict[str, Any]) -> List[Dict[str, Any]]:
        """执行降级搜索"""
        try:
            # 使用语义搜索作为通用降级策略
            fallback_results = self._perform_optimized_semantic_search(query, 10)

            # 如果语义搜索也没有结果，尝试关键词搜索
            if not fallback_results:
                fallback_results = self._perform_keyword_fallback_search(query)

            return fallback_results

        except Exception as e:
            logger.error(f"执行降级搜索失败: {str(e)}")
            return []

    def _perform_keyword_fallback_search(self, query: str) -> List[Dict[str, Any]]:
        """执行关键词降级搜索"""
        try:
            # 简单的关键词匹配搜索
            knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)

            # 分词
            keywords = query.split()

            # 在输入模式和输出映射中搜索关键词
            results = []
            entries = knowledge_base.entries.all()[:100]  # 限制搜索范围

            for entry in entries:
                score = 0

                # 检查输入模式
                if entry.input_pattern:
                    for keyword in keywords:
                        if keyword.lower() in entry.input_pattern.lower():
                            score += 1

                # 检查输出映射
                if isinstance(entry.output_mapping, dict):
                    for value in entry.output_mapping.values():
                        if isinstance(value, str):
                            for keyword in keywords:
                                if keyword.lower() in value.lower():
                                    score += 0.5

                if score > 0:
                    result = {
                        'id': entry.id,
                        'input_pattern': entry.input_pattern,
                        'output_mapping': entry.output_mapping,
                        'confidence_score': entry.confidence_score or 0.0,
                        'semantic_tags': entry.semantic_tags or [],
                        'keyword_score': score,
                        'search_source': 'keyword_fallback'
                    }
                    results.append(result)

            # 按关键词分数排序
            results.sort(key=lambda x: x['keyword_score'], reverse=True)

            return results[:10]

        except Exception as e:
            logger.error(f"关键词降级搜索失败: {str(e)}")
            return []

    def _generate_error_result(self, query: str, error_message: str) -> Dict[str, Any]:
        """生成错误结果"""
        return {
            'routing_decision': {
                'original_query': query,
                'query_type': 'error',
                'search_strategy': 'none',
                'error': error_message
            },
            'search_results': [],
            'total_results': 0,
            'search_time_ms': 0,
            'fallback_used': False,
            'confidence_score': 0.0,
            'error': error_message
        }

    def analyze_query_without_search(self, query: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        仅分析查询而不执行搜索

        Args:
            query: 用户查询字符串
            context: 查询上下文信息

        Returns:
            查询分析结果
        """
        try:
            return self.query_router.analyze_and_route_query(query, context)
        except Exception as e:
            logger.error(f"查询分析失败: {str(e)}")
            return {'error': str(e)}

    def get_query_routing_statistics(self) -> Dict[str, Any]:
        """获取查询路由统计信息"""
        try:
            return self.query_router.get_routing_statistics()
        except Exception as e:
            logger.error(f"获取路由统计失败: {str(e)}")
            return {'error': str(e)}

    def advanced_intelligent_search(self,
                                   query: str,
                                   context: Dict[str, Any] = None,
                                   ranking_strategy: RankingStrategy = RankingStrategy.HYBRID_OPTIMAL,
                                   fusion_method: FusionMethod = FusionMethod.WEIGHTED_AVERAGE,
                                   max_results: int = 20,
                                   enable_fusion: bool = True) -> Dict[str, Any]:
        """
        高级智能搜索：查询分析 + 多维度搜索 + 结果融合排序

        Args:
            query: 用户查询字符串
            context: 查询上下文信息
            ranking_strategy: 排序策略
            fusion_method: 融合方法
            max_results: 最大结果数量
            enable_fusion: 是否启用结果融合

        Returns:
            高级智能搜索结果
        """
        try:
            from django.utils import timezone
            start_time = timezone.now()

            # 1. 查询分析和路由
            routing_decision = self.query_router.analyze_and_route_query(query, context)

            # 2. 执行多维度搜索，收集所有来源的结果
            multi_source_results = self._execute_comprehensive_search(routing_decision, max_results * 2)

            # 3. 结果融合与排序
            if enable_fusion and multi_source_results:
                fusion_result = self.fusion_ranking_service.fuse_and_rank_results(
                    multi_source_results,
                    query_context={
                        'original_query': query,
                        'routing_decision': routing_decision,
                        'context': context or {}
                    },
                    ranking_strategy=ranking_strategy,
                    fusion_method=fusion_method,
                    max_results=max_results
                )

                final_results = fusion_result['results']
                fusion_metadata = fusion_result['metadata']
                fusion_config = fusion_result['fusion_config']
            else:
                # 简单合并结果
                final_results = self._simple_merge_results(multi_source_results, max_results)
                fusion_metadata = {'fusion_enabled': False}
                fusion_config = {'fusion_method': 'simple_merge'}

            # 4. 计算总体搜索时间
            total_time = (timezone.now() - start_time).total_seconds()

            # 5. 构建完整响应
            advanced_result = {
                'query_analysis': routing_decision,
                'search_results': final_results,
                'multi_source_breakdown': self._calculate_source_breakdown(multi_source_results),
                'fusion_metadata': fusion_metadata,
                'performance_metrics': {
                    'total_search_time_ms': total_time * 1000,
                    'fusion_time_ms': fusion_metadata.get('fusion_time_ms', 0),
                    'query_analysis_confidence': routing_decision.get('confidence_score', 0),
                    'total_results_found': sum(len(results) for results in multi_source_results.values()),
                    'final_results_count': len(final_results)
                },
                'configuration': {
                    'ranking_strategy': ranking_strategy.value,
                    'fusion_method': fusion_method.value,
                    'fusion_enabled': enable_fusion,
                    'max_results': max_results
                }
            }

            logger.info(f"高级智能搜索完成: {routing_decision['query_type']} -> {len(final_results)} 个结果")

            return advanced_result

        except Exception as e:
            logger.error(f"高级智能搜索失败: {str(e)}")
            return self._generate_advanced_error_result(query, str(e))

    def _execute_comprehensive_search(self,
                                    routing_decision: Dict[str, Any],
                                    max_results_per_source: int) -> Dict[str, List[Dict[str, Any]]]:
        """执行综合搜索，收集所有来源的结果"""
        try:
            multi_source_results = {}
            search_params = routing_decision['search_params']
            query = search_params['query']

            # 1. 精确匹配搜索
            if search_params.get('enable_exact_match', False):
                try:
                    exact_results = self._perform_exact_match_search(query)
                    if exact_results:
                        multi_source_results['exact_match'] = exact_results[:max_results_per_source]
                except Exception as e:
                    logger.warning(f"精确匹配搜索失败: {str(e)}")

            # 2. 语义搜索
            if search_params.get('enable_semantic_search', False):
                try:
                    semantic_results = self._perform_optimized_semantic_search(query, max_results_per_source)
                    if semantic_results:
                        multi_source_results['semantic'] = semantic_results
                except Exception as e:
                    logger.warning(f"语义搜索失败: {str(e)}")

            # 3. 属性过滤搜索
            if search_params.get('enable_attribute_filter', False):
                attribute_filters = search_params.get('attribute_filters', {})
                if attribute_filters:
                    try:
                        attribute_results = self._perform_attribute_filter_search(
                            attribute_filters, max_results_per_source
                        )
                        if attribute_results:
                            multi_source_results['attribute_filter'] = attribute_results
                    except Exception as e:
                        logger.warning(f"属性过滤搜索失败: {str(e)}")

            # 4. 如果没有任何结果，尝试降级搜索
            if not any(multi_source_results.values()):
                try:
                    fallback_results = self._perform_keyword_fallback_search(query)
                    if fallback_results:
                        multi_source_results['keyword_fallback'] = fallback_results[:max_results_per_source]
                except Exception as e:
                    logger.warning(f"降级搜索失败: {str(e)}")

            return multi_source_results

        except Exception as e:
            logger.error(f"综合搜索执行失败: {str(e)}")
            return {}

    def _simple_merge_results(self,
                            multi_source_results: Dict[str, List[Dict[str, Any]]],
                            max_results: int) -> List[Dict[str, Any]]:
        """简单合并结果（不使用融合服务）"""
        try:
            all_results = []

            # 按优先级合并结果
            source_priority = ['exact_match', 'semantic', 'attribute_filter', 'keyword_fallback']

            for source in source_priority:
                if source in multi_source_results:
                    for result in multi_source_results[source]:
                        result['source'] = source
                        all_results.append(result)

            # 简单去重（基于ID）
            seen_ids = set()
            unique_results = []
            for result in all_results:
                result_id = result.get('id')
                if result_id and result_id not in seen_ids:
                    seen_ids.add(result_id)
                    unique_results.append(result)

            # 按置信度排序
            unique_results.sort(key=lambda x: x.get('confidence_score', 0), reverse=True)

            return unique_results[:max_results]

        except Exception as e:
            logger.error(f"简单合并结果失败: {str(e)}")
            return []

    def _calculate_source_breakdown(self,
                                  multi_source_results: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
        """计算来源分解统计"""
        try:
            breakdown = {}

            for source, results in multi_source_results.items():
                breakdown[source] = {
                    'count': len(results),
                    'avg_confidence': sum(r.get('confidence_score', 0) for r in results) / len(results) if results else 0,
                    'avg_relevance': sum(r.get('similarity', r.get('relevance_score', 0)) for r in results) / len(results) if results else 0
                }

            return breakdown

        except Exception as e:
            logger.error(f"计算来源分解失败: {str(e)}")
            return {}

    def _generate_advanced_error_result(self, query: str, error_message: str) -> Dict[str, Any]:
        """生成高级搜索错误结果"""
        return {
            'query_analysis': {
                'original_query': query,
                'error': error_message
            },
            'search_results': [],
            'multi_source_breakdown': {},
            'fusion_metadata': {'error': error_message},
            'performance_metrics': {
                'total_search_time_ms': 0,
                'error': error_message
            },
            'configuration': {
                'error': error_message
            }
        }
