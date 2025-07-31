"""
结果融合与排序服务
智能融合多源搜索结果并进行个性化排序
"""

import logging
import math
from typing import Dict, List, Any, Optional, Tuple, Set
from enum import Enum
from django.utils import timezone
from collections import defaultdict, Counter

logger = logging.getLogger(__name__)


class RankingStrategy(Enum):
    """排序策略枚举"""
    RELEVANCE_FIRST = "relevance_first"           # 相关性优先
    CONFIDENCE_FIRST = "confidence_first"         # 置信度优先
    DIVERSITY_BALANCED = "diversity_balanced"     # 多样性平衡
    RECENCY_WEIGHTED = "recency_weighted"         # 时效性加权
    POPULARITY_BOOSTED = "popularity_boosted"     # 热度提升
    HYBRID_OPTIMAL = "hybrid_optimal"             # 混合最优


class FusionMethod(Enum):
    """融合方法枚举"""
    WEIGHTED_AVERAGE = "weighted_average"         # 加权平均
    RANK_FUSION = "rank_fusion"                   # 排名融合
    SCORE_NORMALIZATION = "score_normalization"  # 分数标准化
    BAYESIAN_FUSION = "bayesian_fusion"           # 贝叶斯融合
    LEARNING_TO_RANK = "learning_to_rank"         # 学习排序


class ResultFusionRankingService:
    """
    结果融合与排序服务
    
    智能融合来自不同索引的搜索结果，并根据多种因素进行个性化排序
    """
    
    def __init__(self):
        # 融合配置
        self.fusion_config = {
            # 数据源权重
            'source_weights': {
                'exact_match': 0.4,
                'semantic': 0.3,
                'attribute_filter': 0.2,
                'keyword_fallback': 0.1
            },
            
            # 排序因子权重
            'ranking_factors': {
                'relevance_score': 0.35,      # 相关性分数
                'confidence_score': 0.25,     # 置信度分数
                'source_authority': 0.15,     # 数据源权威性
                'freshness': 0.10,            # 数据新鲜度
                'completeness': 0.10,         # 数据完整性
                'popularity': 0.05            # 热度分数
            },
            
            # 多样性控制
            'diversity_config': {
                'enable_diversity': True,
                'max_same_brand': 3,          # 同品牌最大数量
                'max_same_series': 2,         # 同系列最大数量
                'diversity_penalty': 0.1      # 多样性惩罚因子
            },
            
            # 去重配置
            'deduplication_config': {
                'enable_dedup': True,
                'similarity_threshold': 0.95,  # 相似度阈值
                'merge_strategy': 'best_score'  # 合并策略
            }
        }
        
        # 统计信息
        self.fusion_stats = {
            'total_fusions': 0,
            'avg_fusion_time': 0.0,
            'source_distribution': defaultdict(int),
            'ranking_strategy_usage': defaultdict(int),
            'quality_metrics': {
                'avg_relevance': 0.0,
                'avg_diversity': 0.0,
                'user_satisfaction': 0.0
            }
        }
    
    def fuse_and_rank_results(self,
                             multi_source_results: Dict[str, List[Dict[str, Any]]],
                             query_context: Dict[str, Any],
                             ranking_strategy: RankingStrategy = RankingStrategy.HYBRID_OPTIMAL,
                             fusion_method: FusionMethod = FusionMethod.WEIGHTED_AVERAGE,
                             max_results: int = 20) -> Dict[str, Any]:
        """
        融合和排序多源搜索结果
        
        Args:
            multi_source_results: 多源搜索结果
            query_context: 查询上下文
            ranking_strategy: 排序策略
            fusion_method: 融合方法
            max_results: 最大结果数量
            
        Returns:
            融合排序后的结果
        """
        try:
            start_time = timezone.now()
            
            # 1. 预处理和验证
            validated_results = self._validate_and_preprocess_results(multi_source_results)
            
            # 2. 结果去重
            if self.fusion_config['deduplication_config']['enable_dedup']:
                deduplicated_results = self._deduplicate_results(validated_results)
            else:
                deduplicated_results = validated_results
            
            # 3. 分数标准化
            normalized_results = self._normalize_scores(deduplicated_results)
            
            # 4. 结果融合
            fused_results = self._fuse_results(normalized_results, fusion_method, query_context)
            
            # 5. 特征增强
            enhanced_results = self._enhance_result_features(fused_results, query_context)
            
            # 6. 智能排序
            ranked_results = self._rank_results(enhanced_results, ranking_strategy, query_context)
            
            # 7. 多样性优化
            if self.fusion_config['diversity_config']['enable_diversity']:
                diversified_results = self._apply_diversity_optimization(ranked_results, query_context)
            else:
                diversified_results = ranked_results
            
            # 8. 结果截取和后处理
            final_results = self._finalize_results(diversified_results, max_results)
            
            # 9. 计算融合统计
            fusion_time = (timezone.now() - start_time).total_seconds()
            fusion_metadata = self._calculate_fusion_metadata(
                multi_source_results, final_results, fusion_time
            )
            
            # 10. 更新统计信息
            self._update_fusion_stats(ranking_strategy, fusion_time, fusion_metadata)
            
            return {
                'results': final_results,
                'metadata': fusion_metadata,
                'fusion_config': {
                    'ranking_strategy': ranking_strategy.value,
                    'fusion_method': fusion_method.value,
                    'total_sources': len(multi_source_results),
                    'fusion_time_ms': fusion_time * 1000
                }
            }
            
        except Exception as e:
            logger.error(f"结果融合排序失败: {str(e)}")
            return self._generate_fallback_result(multi_source_results, max_results)
    
    def _validate_and_preprocess_results(self, 
                                       multi_source_results: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        """验证和预处理结果"""
        try:
            all_results = []
            
            for source_name, results in multi_source_results.items():
                if not isinstance(results, list):
                    continue
                
                for result in results:
                    if not isinstance(result, dict) or 'id' not in result:
                        continue
                    
                    # 添加源信息
                    enhanced_result = result.copy()
                    enhanced_result['source'] = source_name
                    enhanced_result['source_weight'] = self.fusion_config['source_weights'].get(source_name, 0.1)
                    
                    # 标准化分数字段
                    enhanced_result['relevance_score'] = self._extract_relevance_score(result)
                    enhanced_result['confidence_score'] = self._extract_confidence_score(result)
                    
                    all_results.append(enhanced_result)
            
            logger.debug(f"预处理完成: {len(all_results)} 个结果")
            return all_results
            
        except Exception as e:
            logger.error(f"结果预处理失败: {str(e)}")
            return []
    
    def _extract_relevance_score(self, result: Dict[str, Any]) -> float:
        """提取相关性分数"""
        # 尝试多个可能的分数字段
        score_fields = ['similarity', 'relevance_score', 'match_score', 'score']
        
        for field in score_fields:
            if field in result and isinstance(result[field], (int, float)):
                return float(result[field])
        
        # 如果没有找到分数，根据源类型给默认分数
        source = result.get('source', '')
        if source == 'exact_match':
            return 1.0
        elif source == 'semantic':
            return 0.8
        elif source == 'attribute_filter':
            return 0.7
        else:
            return 0.5
    
    def _extract_confidence_score(self, result: Dict[str, Any]) -> float:
        """提取置信度分数"""
        if 'confidence_score' in result:
            return float(result['confidence_score'])
        
        # 根据源类型估算置信度
        source = result.get('source', '')
        if source == 'exact_match':
            return 0.95
        elif source == 'semantic':
            return 0.8
        elif source == 'attribute_filter':
            return 0.85
        else:
            return 0.6
    
    def _deduplicate_results(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """结果去重"""
        try:
            if not results:
                return results
            
            # 按ID分组
            id_groups = defaultdict(list)
            for result in results:
                entry_id = result.get('id')
                if entry_id:
                    id_groups[entry_id].append(result)
            
            # 合并重复结果
            deduplicated = []
            for entry_id, group in id_groups.items():
                if len(group) == 1:
                    deduplicated.append(group[0])
                else:
                    # 合并多个相同ID的结果
                    merged_result = self._merge_duplicate_results(group)
                    deduplicated.append(merged_result)
            
            logger.debug(f"去重完成: {len(results)} -> {len(deduplicated)}")
            return deduplicated
            
        except Exception as e:
            logger.error(f"结果去重失败: {str(e)}")
            return results
    
    def _merge_duplicate_results(self, duplicate_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """合并重复结果"""
        try:
            # 选择最佳结果作为基础
            best_result = max(duplicate_results, key=lambda x: x.get('relevance_score', 0))
            merged_result = best_result.copy()
            
            # 合并来源信息
            sources = [r.get('source', '') for r in duplicate_results]
            merged_result['sources'] = list(set(sources))
            merged_result['source_count'] = len(sources)
            
            # 计算加权平均分数
            total_weight = sum(r.get('source_weight', 0.1) for r in duplicate_results)
            if total_weight > 0:
                weighted_relevance = sum(
                    r.get('relevance_score', 0) * r.get('source_weight', 0.1)
                    for r in duplicate_results
                ) / total_weight
                
                weighted_confidence = sum(
                    r.get('confidence_score', 0) * r.get('source_weight', 0.1)
                    for r in duplicate_results
                ) / total_weight
                
                merged_result['relevance_score'] = weighted_relevance
                merged_result['confidence_score'] = weighted_confidence
            
            # 多源加成
            if len(sources) > 1:
                merged_result['multi_source_bonus'] = 0.1 * (len(sources) - 1)
            
            return merged_result
            
        except Exception as e:
            logger.error(f"合并重复结果失败: {str(e)}")
            return duplicate_results[0]
    
    def _normalize_scores(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """分数标准化"""
        try:
            if not results:
                return results
            
            # 收集所有分数
            relevance_scores = [r.get('relevance_score', 0) for r in results]
            confidence_scores = [r.get('confidence_score', 0) for r in results]
            
            # 计算标准化参数
            rel_min, rel_max = min(relevance_scores), max(relevance_scores)
            conf_min, conf_max = min(confidence_scores), max(confidence_scores)
            
            # 标准化分数
            normalized_results = []
            for result in results:
                normalized_result = result.copy()
                
                # Min-Max标准化到[0,1]
                if rel_max > rel_min:
                    normalized_relevance = (result.get('relevance_score', 0) - rel_min) / (rel_max - rel_min)
                else:
                    normalized_relevance = 1.0
                
                if conf_max > conf_min:
                    normalized_confidence = (result.get('confidence_score', 0) - conf_min) / (conf_max - conf_min)
                else:
                    normalized_confidence = 1.0
                
                normalized_result['normalized_relevance'] = normalized_relevance
                normalized_result['normalized_confidence'] = normalized_confidence
                
                normalized_results.append(normalized_result)
            
            return normalized_results
            
        except Exception as e:
            logger.error(f"分数标准化失败: {str(e)}")
            return results
    
    def _fuse_results(self, 
                     results: List[Dict[str, Any]], 
                     fusion_method: FusionMethod,
                     query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """融合结果"""
        try:
            if fusion_method == FusionMethod.WEIGHTED_AVERAGE:
                return self._weighted_average_fusion(results, query_context)
            elif fusion_method == FusionMethod.RANK_FUSION:
                return self._rank_fusion(results, query_context)
            elif fusion_method == FusionMethod.SCORE_NORMALIZATION:
                return self._score_normalization_fusion(results, query_context)
            elif fusion_method == FusionMethod.BAYESIAN_FUSION:
                return self._bayesian_fusion(results, query_context)
            else:
                # 默认使用加权平均
                return self._weighted_average_fusion(results, query_context)
                
        except Exception as e:
            logger.error(f"结果融合失败: {str(e)}")
            return results
    
    def _weighted_average_fusion(self, 
                               results: List[Dict[str, Any]], 
                               query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """加权平均融合"""
        try:
            fused_results = []
            
            for result in results:
                fused_result = result.copy()
                
                # 计算融合分数
                relevance = result.get('normalized_relevance', 0)
                confidence = result.get('normalized_confidence', 0)
                source_weight = result.get('source_weight', 0.1)
                
                # 加权融合
                fusion_score = (
                    relevance * self.fusion_config['ranking_factors']['relevance_score'] +
                    confidence * self.fusion_config['ranking_factors']['confidence_score'] +
                    source_weight * self.fusion_config['ranking_factors']['source_authority']
                )
                
                # 添加多源加成
                if result.get('multi_source_bonus', 0) > 0:
                    fusion_score += result['multi_source_bonus']
                
                fused_result['fusion_score'] = fusion_score
                fused_results.append(fused_result)
            
            return fused_results
            
        except Exception as e:
            logger.error(f"加权平均融合失败: {str(e)}")
            return results
    
    def _rank_fusion(self, 
                    results: List[Dict[str, Any]], 
                    query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """排名融合（RRF - Reciprocal Rank Fusion）"""
        try:
            # 按不同维度排序
            relevance_ranked = sorted(results, key=lambda x: x.get('normalized_relevance', 0), reverse=True)
            confidence_ranked = sorted(results, key=lambda x: x.get('normalized_confidence', 0), reverse=True)
            
            # 计算RRF分数
            k = 60  # RRF参数
            rrf_scores = defaultdict(float)
            
            for i, result in enumerate(relevance_ranked):
                rrf_scores[result['id']] += 1.0 / (k + i + 1)
            
            for i, result in enumerate(confidence_ranked):
                rrf_scores[result['id']] += 1.0 / (k + i + 1)
            
            # 应用RRF分数
            fused_results = []
            for result in results:
                fused_result = result.copy()
                fused_result['fusion_score'] = rrf_scores[result['id']]
                fused_results.append(fused_result)
            
            return fused_results
            
        except Exception as e:
            logger.error(f"排名融合失败: {str(e)}")
            return results
    
    def _score_normalization_fusion(self, 
                                  results: List[Dict[str, Any]], 
                                  query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """分数标准化融合"""
        try:
            # 已经在之前步骤中标准化了，这里直接使用标准化分数
            fused_results = []
            
            for result in results:
                fused_result = result.copy()
                
                # 使用标准化分数的线性组合
                fusion_score = (
                    result.get('normalized_relevance', 0) * 0.6 +
                    result.get('normalized_confidence', 0) * 0.4
                )
                
                fused_result['fusion_score'] = fusion_score
                fused_results.append(fused_result)
            
            return fused_results
            
        except Exception as e:
            logger.error(f"分数标准化融合失败: {str(e)}")
            return results
    
    def _bayesian_fusion(self, 
                        results: List[Dict[str, Any]], 
                        query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """贝叶斯融合"""
        try:
            # 简化的贝叶斯融合实现
            fused_results = []
            
            for result in results:
                fused_result = result.copy()
                
                # 贝叶斯更新
                prior = 0.5  # 先验概率
                likelihood_relevance = result.get('normalized_relevance', 0)
                likelihood_confidence = result.get('normalized_confidence', 0)
                
                # 简化的贝叶斯计算
                posterior = (likelihood_relevance * likelihood_confidence * prior) / (
                    likelihood_relevance * likelihood_confidence * prior +
                    (1 - likelihood_relevance) * (1 - likelihood_confidence) * (1 - prior)
                )
                
                fused_result['fusion_score'] = posterior
                fused_results.append(fused_result)
            
            return fused_results
            
        except Exception as e:
            logger.error(f"贝叶斯融合失败: {str(e)}")
            return results
    
    def _enhance_result_features(self, 
                               results: List[Dict[str, Any]], 
                               query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """增强结果特征"""
        try:
            enhanced_results = []
            
            for result in results:
                enhanced_result = result.copy()
                
                # 1. 计算数据完整性分数
                completeness_score = self._calculate_completeness_score(result)
                enhanced_result['completeness_score'] = completeness_score
                
                # 2. 计算新鲜度分数
                freshness_score = self._calculate_freshness_score(result)
                enhanced_result['freshness_score'] = freshness_score
                
                # 3. 计算热度分数
                popularity_score = self._calculate_popularity_score(result)
                enhanced_result['popularity_score'] = popularity_score
                
                # 4. 提取产品属性用于多样性计算
                product_attributes = self._extract_product_attributes(result)
                enhanced_result['product_attributes'] = product_attributes
                
                enhanced_results.append(enhanced_result)
            
            return enhanced_results
            
        except Exception as e:
            logger.error(f"特征增强失败: {str(e)}")
            return results
    
    def _calculate_completeness_score(self, result: Dict[str, Any]) -> float:
        """计算数据完整性分数"""
        try:
            output_mapping = result.get('output_mapping', {})
            if not isinstance(output_mapping, dict):
                return 0.5
            
            # 重要字段列表
            important_fields = ['code', '产品描述', 'brand', 'series', 'type']
            
            # 计算完整性
            filled_fields = sum(1 for field in important_fields if output_mapping.get(field))
            completeness = filled_fields / len(important_fields)
            
            return completeness
            
        except Exception as e:
            logger.warning(f"计算完整性分数失败: {str(e)}")
            return 0.5
    
    def _calculate_freshness_score(self, result: Dict[str, Any]) -> float:
        """计算新鲜度分数"""
        try:
            # 简化实现：假设所有数据都是新鲜的
            # 在实际应用中，可以根据数据的创建时间或更新时间计算
            return 1.0
            
        except Exception as e:
            logger.warning(f"计算新鲜度分数失败: {str(e)}")
            return 1.0
    
    def _calculate_popularity_score(self, result: Dict[str, Any]) -> float:
        """计算热度分数"""
        try:
            # 简化实现：根据置信度估算热度
            confidence = result.get('confidence_score', 0.5)
            return confidence
            
        except Exception as e:
            logger.warning(f"计算热度分数失败: {str(e)}")
            return 0.5
    
    def _extract_product_attributes(self, result: Dict[str, Any]) -> Dict[str, str]:
        """提取产品属性"""
        try:
            output_mapping = result.get('output_mapping', {})
            if not isinstance(output_mapping, dict):
                return {}
            
            attributes = {}
            
            # 提取关键属性
            if 'brand' in output_mapping:
                attributes['brand'] = str(output_mapping['brand'])
            if 'series' in output_mapping:
                attributes['series'] = str(output_mapping['series'])
            if 'type' in output_mapping:
                attributes['type'] = str(output_mapping['type'])
            
            return attributes
            
        except Exception as e:
            logger.warning(f"提取产品属性失败: {str(e)}")
            return {}
    
    def _rank_results(self,
                     results: List[Dict[str, Any]],
                     ranking_strategy: RankingStrategy,
                     query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """智能排序结果"""
        try:
            if ranking_strategy == RankingStrategy.RELEVANCE_FIRST:
                return self._relevance_first_ranking(results, query_context)
            elif ranking_strategy == RankingStrategy.CONFIDENCE_FIRST:
                return self._confidence_first_ranking(results, query_context)
            elif ranking_strategy == RankingStrategy.DIVERSITY_BALANCED:
                return self._diversity_balanced_ranking(results, query_context)
            elif ranking_strategy == RankingStrategy.RECENCY_WEIGHTED:
                return self._recency_weighted_ranking(results, query_context)
            elif ranking_strategy == RankingStrategy.POPULARITY_BOOSTED:
                return self._popularity_boosted_ranking(results, query_context)
            elif ranking_strategy == RankingStrategy.HYBRID_OPTIMAL:
                return self._hybrid_optimal_ranking(results, query_context)
            else:
                # 默认使用混合最优排序
                return self._hybrid_optimal_ranking(results, query_context)

        except Exception as e:
            logger.error(f"结果排序失败: {str(e)}")
            return sorted(results, key=lambda x: x.get('fusion_score', 0), reverse=True)

    def _relevance_first_ranking(self,
                               results: List[Dict[str, Any]],
                               query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """相关性优先排序"""
        try:
            for result in results:
                # 相关性优先的综合分数
                final_score = (
                    result.get('fusion_score', 0) * 0.7 +
                    result.get('normalized_relevance', 0) * 0.3
                )
                result['final_ranking_score'] = final_score

            return sorted(results, key=lambda x: x.get('final_ranking_score', 0), reverse=True)

        except Exception as e:
            logger.error(f"相关性优先排序失败: {str(e)}")
            return results

    def _confidence_first_ranking(self,
                                results: List[Dict[str, Any]],
                                query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """置信度优先排序"""
        try:
            for result in results:
                # 置信度优先的综合分数
                final_score = (
                    result.get('fusion_score', 0) * 0.6 +
                    result.get('normalized_confidence', 0) * 0.4
                )
                result['final_ranking_score'] = final_score

            return sorted(results, key=lambda x: x.get('final_ranking_score', 0), reverse=True)

        except Exception as e:
            logger.error(f"置信度优先排序失败: {str(e)}")
            return results

    def _diversity_balanced_ranking(self,
                                  results: List[Dict[str, Any]],
                                  query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """多样性平衡排序"""
        try:
            # 先按融合分数排序
            sorted_results = sorted(results, key=lambda x: x.get('fusion_score', 0), reverse=True)

            # 应用多样性重排
            diversified_results = []
            brand_count = defaultdict(int)
            series_count = defaultdict(int)

            for result in sorted_results:
                attributes = result.get('product_attributes', {})
                brand = attributes.get('brand', 'unknown')
                series = attributes.get('series', 'unknown')

                # 计算多样性惩罚
                diversity_penalty = 0
                if brand_count[brand] >= self.fusion_config['diversity_config']['max_same_brand']:
                    diversity_penalty += 0.2
                if series_count[series] >= self.fusion_config['diversity_config']['max_same_series']:
                    diversity_penalty += 0.1

                # 应用多样性惩罚
                final_score = result.get('fusion_score', 0) * (1 - diversity_penalty)
                result['final_ranking_score'] = final_score
                result['diversity_penalty'] = diversity_penalty

                diversified_results.append(result)
                brand_count[brand] += 1
                series_count[series] += 1

            return sorted(diversified_results, key=lambda x: x.get('final_ranking_score', 0), reverse=True)

        except Exception as e:
            logger.error(f"多样性平衡排序失败: {str(e)}")
            return results

    def _recency_weighted_ranking(self,
                                results: List[Dict[str, Any]],
                                query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """时效性加权排序"""
        try:
            for result in results:
                # 时效性加权的综合分数
                freshness = result.get('freshness_score', 1.0)
                final_score = (
                    result.get('fusion_score', 0) * 0.7 +
                    freshness * 0.3
                )
                result['final_ranking_score'] = final_score

            return sorted(results, key=lambda x: x.get('final_ranking_score', 0), reverse=True)

        except Exception as e:
            logger.error(f"时效性加权排序失败: {str(e)}")
            return results

    def _popularity_boosted_ranking(self,
                                  results: List[Dict[str, Any]],
                                  query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """热度提升排序"""
        try:
            for result in results:
                # 热度提升的综合分数
                popularity = result.get('popularity_score', 0.5)
                final_score = (
                    result.get('fusion_score', 0) * 0.8 +
                    popularity * 0.2
                )
                result['final_ranking_score'] = final_score

            return sorted(results, key=lambda x: x.get('final_ranking_score', 0), reverse=True)

        except Exception as e:
            logger.error(f"热度提升排序失败: {str(e)}")
            return results

    def _hybrid_optimal_ranking(self,
                              results: List[Dict[str, Any]],
                              query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """混合最优排序"""
        try:
            for result in results:
                # 混合最优的综合分数
                fusion_score = result.get('fusion_score', 0)
                completeness = result.get('completeness_score', 0.5)
                freshness = result.get('freshness_score', 1.0)
                popularity = result.get('popularity_score', 0.5)

                # 使用配置的权重
                factors = self.fusion_config['ranking_factors']
                final_score = (
                    fusion_score * (factors['relevance_score'] + factors['confidence_score'] + factors['source_authority']) +
                    completeness * factors['completeness'] +
                    freshness * factors['freshness'] +
                    popularity * factors['popularity']
                )

                result['final_ranking_score'] = final_score

            return sorted(results, key=lambda x: x.get('final_ranking_score', 0), reverse=True)

        except Exception as e:
            logger.error(f"混合最优排序失败: {str(e)}")
            return results

    def _apply_diversity_optimization(self,
                                    results: List[Dict[str, Any]],
                                    query_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """应用多样性优化"""
        try:
            if not self.fusion_config['diversity_config']['enable_diversity']:
                return results

            optimized_results = []
            brand_count = defaultdict(int)
            series_count = defaultdict(int)
            type_count = defaultdict(int)

            for result in results:
                attributes = result.get('product_attributes', {})
                brand = attributes.get('brand', 'unknown')
                series = attributes.get('series', 'unknown')
                product_type = attributes.get('type', 'unknown')

                # 检查多样性约束
                should_include = True

                if brand_count[brand] >= self.fusion_config['diversity_config']['max_same_brand']:
                    should_include = False

                if series_count[series] >= self.fusion_config['diversity_config']['max_same_series']:
                    should_include = False

                if should_include:
                    optimized_results.append(result)
                    brand_count[brand] += 1
                    series_count[series] += 1
                    type_count[product_type] += 1
                else:
                    # 添加多样性信息但不包含在最终结果中
                    result['excluded_for_diversity'] = True

            logger.debug(f"多样性优化: {len(results)} -> {len(optimized_results)}")
            return optimized_results

        except Exception as e:
            logger.error(f"多样性优化失败: {str(e)}")
            return results

    def _finalize_results(self,
                         results: List[Dict[str, Any]],
                         max_results: int) -> List[Dict[str, Any]]:
        """最终化结果"""
        try:
            # 截取指定数量的结果
            final_results = results[:max_results]

            # 添加排名信息
            for i, result in enumerate(final_results):
                result['rank'] = i + 1
                result['percentile'] = (len(final_results) - i) / len(final_results) if final_results else 0

            # 清理临时字段
            for result in final_results:
                # 保留重要字段，移除临时计算字段
                temp_fields = ['normalized_relevance', 'normalized_confidence']
                for field in temp_fields:
                    result.pop(field, None)

            return final_results

        except Exception as e:
            logger.error(f"结果最终化失败: {str(e)}")
            return results[:max_results]

    def _calculate_fusion_metadata(self,
                                 original_results: Dict[str, List[Dict[str, Any]]],
                                 final_results: List[Dict[str, Any]],
                                 fusion_time: float) -> Dict[str, Any]:
        """计算融合元数据"""
        try:
            # 统计原始结果
            total_original = sum(len(results) for results in original_results.values())
            source_counts = {source: len(results) for source, results in original_results.items()}

            # 统计最终结果的来源分布
            final_source_counts = defaultdict(int)
            for result in final_results:
                sources = result.get('sources', [result.get('source', 'unknown')])
                if isinstance(sources, list):
                    for source in sources:
                        final_source_counts[source] += 1
                else:
                    final_source_counts[sources] += 1

            # 计算质量指标
            avg_fusion_score = sum(r.get('fusion_score', 0) for r in final_results) / len(final_results) if final_results else 0
            avg_final_score = sum(r.get('final_ranking_score', 0) for r in final_results) / len(final_results) if final_results else 0

            # 计算多样性指标
            unique_brands = len(set(
                r.get('product_attributes', {}).get('brand', 'unknown')
                for r in final_results
            ))
            unique_series = len(set(
                r.get('product_attributes', {}).get('series', 'unknown')
                for r in final_results
            ))

            return {
                'fusion_time_ms': fusion_time * 1000,
                'original_results': {
                    'total_count': total_original,
                    'source_distribution': dict(source_counts)
                },
                'final_results': {
                    'total_count': len(final_results),
                    'source_distribution': dict(final_source_counts)
                },
                'quality_metrics': {
                    'avg_fusion_score': avg_fusion_score,
                    'avg_final_score': avg_final_score,
                    'deduplication_ratio': (total_original - len(final_results)) / total_original if total_original > 0 else 0
                },
                'diversity_metrics': {
                    'unique_brands': unique_brands,
                    'unique_series': unique_series,
                    'diversity_ratio': (unique_brands + unique_series) / (2 * len(final_results)) if final_results else 0
                }
            }

        except Exception as e:
            logger.error(f"计算融合元数据失败: {str(e)}")
            return {'fusion_time_ms': fusion_time * 1000}

    def _update_fusion_stats(self,
                           ranking_strategy: RankingStrategy,
                           fusion_time: float,
                           metadata: Dict[str, Any]):
        """更新融合统计"""
        try:
            self.fusion_stats['total_fusions'] += 1

            # 更新平均融合时间
            total_fusions = self.fusion_stats['total_fusions']
            current_avg = self.fusion_stats['avg_fusion_time']
            new_avg = (current_avg * (total_fusions - 1) + fusion_time) / total_fusions
            self.fusion_stats['avg_fusion_time'] = new_avg

            # 更新策略使用统计
            self.fusion_stats['ranking_strategy_usage'][ranking_strategy.value] += 1

            # 更新来源分布统计
            source_dist = metadata.get('final_results', {}).get('source_distribution', {})
            for source, count in source_dist.items():
                self.fusion_stats['source_distribution'][source] += count

            # 更新质量指标
            quality_metrics = metadata.get('quality_metrics', {})
            if quality_metrics:
                current_quality = self.fusion_stats['quality_metrics']
                for metric, value in quality_metrics.items():
                    if metric in current_quality:
                        current_quality[metric] = (current_quality[metric] * (total_fusions - 1) + value) / total_fusions
                    else:
                        current_quality[metric] = value

        except Exception as e:
            logger.warning(f"更新融合统计失败: {str(e)}")

    def _generate_fallback_result(self,
                                multi_source_results: Dict[str, List[Dict[str, Any]]],
                                max_results: int) -> Dict[str, Any]:
        """生成降级结果"""
        try:
            # 简单合并所有结果
            all_results = []
            for source, results in multi_source_results.items():
                for result in results:
                    result['source'] = source
                    all_results.append(result)

            # 简单排序
            all_results.sort(key=lambda x: x.get('confidence_score', 0), reverse=True)

            return {
                'results': all_results[:max_results],
                'metadata': {
                    'fallback_used': True,
                    'total_count': len(all_results)
                },
                'fusion_config': {
                    'ranking_strategy': 'fallback',
                    'fusion_method': 'simple_merge'
                }
            }

        except Exception as e:
            logger.error(f"生成降级结果失败: {str(e)}")
            return {
                'results': [],
                'metadata': {'error': str(e)},
                'fusion_config': {}
            }

    def get_fusion_statistics(self) -> Dict[str, Any]:
        """获取融合统计信息"""
        return {
            'timestamp': timezone.now().isoformat(),
            'fusion_statistics': self.fusion_stats,
            'fusion_config': self.fusion_config
        }
