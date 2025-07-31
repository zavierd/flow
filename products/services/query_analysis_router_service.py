"""
查询分析与路由服务
智能分析用户查询并路由到最佳的搜索策略
"""

import logging
import re
from typing import Dict, List, Any, Optional, Tuple
from enum import Enum
from django.utils import timezone

logger = logging.getLogger(__name__)


class QueryType(Enum):
    """查询类型枚举"""
    EXACT_CODE = "exact_code"           # 精确产品编码查询
    FUZZY_CODE = "fuzzy_code"           # 模糊产品编码查询
    SEMANTIC_DESCRIPTION = "semantic_description"  # 语义描述查询
    ATTRIBUTE_FILTER = "attribute_filter"  # 属性过滤查询
    HYBRID_COMPLEX = "hybrid_complex"   # 复合混合查询
    NATURAL_LANGUAGE = "natural_language"  # 自然语言查询


class SearchStrategy(Enum):
    """搜索策略枚举"""
    EXACT_MATCH_ONLY = "exact_match_only"
    SEMANTIC_ONLY = "semantic_only"
    ATTRIBUTE_FILTER_ONLY = "attribute_filter_only"
    EXACT_SEMANTIC_HYBRID = "exact_semantic_hybrid"
    FULL_MULTI_DIMENSIONAL = "full_multi_dimensional"
    WEIGHTED_COMBINATION = "weighted_combination"


class QueryAnalysisRouterService:
    """
    查询分析与路由服务
    
    分析用户查询的意图和类型，选择最佳的搜索策略和参数配置
    """
    
    def __init__(self):
        # 查询模式配置
        self.query_patterns = {
            # 产品编码模式
            'exact_code_patterns': [
                r'^[A-Z]-[A-Z]\d+-\d+-[LR]/?[LR]?$',  # N-U30-7256-L/R
                r'^[A-Z]-[A-Z]\d+-\d+-[LR]_[LR]$',    # N-U30-7256-L_R (预处理后)
                r'^[A-Z]-[A-Z]\d+-\d+$',              # N-U30-7256
                r'^[A-Z]{2,}-\d+-\d+$',               # ABC-123-456
            ],
            'fuzzy_code_patterns': [
                r'^[A-Z]-[A-Z]\d+$',                   # N-U30 (部分编码)
                r'^[A-Z]{2,}-\d+$',                    # ABC-123 (部分编码)
                r'[A-Z]{2,}\d+',                       # 字母+数字
                r'\b[A-Z0-9]{3,}-[A-Z0-9]{2,}\b'       # 编码片段
            ],
            
            # 属性关键词
            'brand_keywords': ['品牌', 'brand', 'ROYANA', 'royana'],
            'series_keywords': ['系列', 'series', 'NOVO', 'LUNA', 'novo', 'luna'],
            'size_keywords': ['宽度', 'width', '高度', 'height', '深度', 'depth', '尺寸', 'size'],
            'price_keywords': ['价格', 'price', '费用', 'cost', '多少钱'],
            'type_keywords': ['底柜', '墙柜', '高柜', '柜子', 'cabinet', '类型', 'type'],
            'kitchen_keywords': ['厨房', 'kitchen', '橱柜'],  # 厨房相关关键词
            
            # 描述性关键词
            'description_keywords': ['单门', '双门', '抽屉', '隔板', '门板', '配置'],
            'feature_keywords': ['带', '有', '包含', '配备', '具有']
        }
        
        # 路由策略配置
        self.routing_config = {
            QueryType.EXACT_CODE: {
                'strategy': SearchStrategy.EXACT_MATCH_ONLY,
                'weights': {'exact_match': 1.0},
                'enable_fallback': True,
                'fallback_strategy': SearchStrategy.EXACT_SEMANTIC_HYBRID
            },
            QueryType.FUZZY_CODE: {
                'strategy': SearchStrategy.EXACT_SEMANTIC_HYBRID,
                'weights': {'exact_match': 0.7, 'semantic': 0.3},
                'enable_fallback': True,
                'fallback_strategy': SearchStrategy.SEMANTIC_ONLY
            },
            QueryType.SEMANTIC_DESCRIPTION: {
                'strategy': SearchStrategy.SEMANTIC_ONLY,
                'weights': {'semantic': 1.0},
                'enable_fallback': False
            },
            QueryType.ATTRIBUTE_FILTER: {
                'strategy': SearchStrategy.ATTRIBUTE_FILTER_ONLY,
                'weights': {'attribute_filter': 1.0},
                'enable_fallback': True,
                'fallback_strategy': SearchStrategy.SEMANTIC_ONLY
            },
            QueryType.HYBRID_COMPLEX: {
                'strategy': SearchStrategy.FULL_MULTI_DIMENSIONAL,
                'weights': {'exact_match': 0.4, 'semantic': 0.3, 'attribute_filter': 0.3},
                'enable_fallback': False
            },
            QueryType.NATURAL_LANGUAGE: {
                'strategy': SearchStrategy.WEIGHTED_COMBINATION,
                'weights': {'semantic': 0.6, 'attribute_filter': 0.4},
                'enable_fallback': True,
                'fallback_strategy': SearchStrategy.SEMANTIC_ONLY
            }
        }
        
        # 统计信息
        self.query_stats = {
            'total_queries': 0,
            'query_type_distribution': {},
            'strategy_usage': {},
            'performance_metrics': {}
        }
    
    def analyze_and_route_query(self, query: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        分析查询并返回路由决策
        
        Args:
            query: 用户查询字符串
            context: 查询上下文信息
            
        Returns:
            路由决策结果
        """
        try:
            start_time = timezone.now()
            
            # 1. 预处理查询
            processed_query = self._preprocess_query(query)
            
            # 2. 分析查询类型
            query_type = self._analyze_query_type(processed_query, context)
            
            # 3. 提取查询特征
            query_features = self._extract_query_features(processed_query, query_type)
            
            # 4. 选择搜索策略
            search_strategy = self._select_search_strategy(query_type, query_features)
            
            # 5. 生成搜索参数
            search_params = self._generate_search_parameters(
                query_type, search_strategy, query_features, processed_query
            )
            
            # 6. 构建路由决策
            routing_decision = {
                'timestamp': start_time.isoformat(),
                'original_query': query,
                'processed_query': processed_query,
                'query_type': query_type.value,
                'query_features': query_features,
                'search_strategy': search_strategy.value,
                'search_params': search_params,
                'confidence_score': self._calculate_routing_confidence(query_type, query_features),
                'fallback_available': self._has_fallback_strategy(query_type),
                'estimated_performance': self._estimate_search_performance(search_strategy, query_features)
            }
            
            # 7. 更新统计信息
            self._update_query_stats(query_type, search_strategy)
            
            logger.debug(f"查询路由分析完成: {query_type.value} -> {search_strategy.value}")
            
            return routing_decision
            
        except Exception as e:
            logger.error(f"查询分析路由失败: {str(e)}")
            return self._generate_fallback_decision(query)
    
    def _preprocess_query(self, query: str) -> str:
        """预处理查询字符串"""
        try:
            # 去除多余空格
            processed = re.sub(r'\s+', ' ', query.strip())
            
            # 标准化常见变体
            processed = processed.replace('/', '_')  # 标准化分隔符
            processed = processed.replace('\\', '_')
            
            # 处理中英文混合
            processed = re.sub(r'([a-zA-Z])([一-龯])', r'\1 \2', processed)
            processed = re.sub(r'([一-龯])([a-zA-Z])', r'\1 \2', processed)
            
            return processed
            
        except Exception as e:
            logger.warning(f"查询预处理失败: {str(e)}")
            return query
    
    def _analyze_query_type(self, query: str, context: Dict[str, Any] = None) -> QueryType:
        """分析查询类型"""
        try:
            query_lower = query.lower()
            query_stripped = query.strip()

            # 1. 检查精确产品编码（完整匹配）
            for pattern in self.query_patterns['exact_code_patterns']:
                if re.match(pattern, query_stripped):
                    return QueryType.EXACT_CODE

            # 2. 检查模糊产品编码（部分匹配）
            for pattern in self.query_patterns['fuzzy_code_patterns']:
                if re.match(pattern, query_stripped):  # 使用match而不是search，确保是开头匹配
                    return QueryType.FUZZY_CODE

            # 3. 检查属性过滤查询
            attribute_score = 0
            matched_attributes = []

            for attr_type, keywords in [
                ('brand', self.query_patterns['brand_keywords']),
                ('series', self.query_patterns['series_keywords']),
                ('size', self.query_patterns['size_keywords']),
                ('price', self.query_patterns['price_keywords']),
                ('type', self.query_patterns['type_keywords']),
                ('kitchen', self.query_patterns['kitchen_keywords'])
            ]:
                if any(keyword.lower() in query_lower for keyword in keywords):
                    attribute_score += 1
                    matched_attributes.append(attr_type)

            # 4. 检查语义描述查询
            description_score = sum(
                1 for keyword in self.query_patterns['description_keywords']
                if keyword in query_lower
            )

            # 5. 决策逻辑
            if attribute_score >= 2:  # 包含多个属性关键词
                return QueryType.HYBRID_COMPLEX
            elif attribute_score == 1 and description_score == 0:  # 纯属性查询
                return QueryType.ATTRIBUTE_FILTER
            elif description_score >= 2:  # 多个描述性关键词
                return QueryType.SEMANTIC_DESCRIPTION
            elif description_score >= 1 and attribute_score == 0:  # 纯描述查询
                return QueryType.SEMANTIC_DESCRIPTION
            elif len(query_stripped.split()) <= 3 and any(kw in query_lower for kw in ['厨房', '柜子', '需要']):
                # 短的自然语言查询
                return QueryType.NATURAL_LANGUAGE
            else:
                # 默认为自然语言查询
                return QueryType.NATURAL_LANGUAGE

        except Exception as e:
            logger.warning(f"查询类型分析失败: {str(e)}")
            return QueryType.NATURAL_LANGUAGE
    
    def _extract_query_features(self, query: str, query_type: QueryType) -> Dict[str, Any]:
        """提取查询特征"""
        try:
            features = {
                'length': len(query),
                'word_count': len(query.split()),
                'has_numbers': bool(re.search(r'\d', query)),
                'has_special_chars': bool(re.search(r'[^\w\s\u4e00-\u9fff]', query)),
                'language': 'mixed' if re.search(r'[a-zA-Z]', query) and re.search(r'[\u4e00-\u9fff]', query) else 'chinese' if re.search(r'[\u4e00-\u9fff]', query) else 'english',
                'extracted_codes': [],
                'extracted_attributes': {},
                'semantic_indicators': []
            }
            
            # 提取产品编码
            for pattern in self.query_patterns['exact_code_patterns'] + self.query_patterns['fuzzy_code_patterns']:
                matches = re.findall(pattern, query)
                features['extracted_codes'].extend(matches)
            
            # 提取属性信息
            query_lower = query.lower()
            for attr_type, keywords in [
                ('brand', self.query_patterns['brand_keywords']),
                ('series', self.query_patterns['series_keywords']),
                ('type', self.query_patterns['type_keywords'])
            ]:
                matched_keywords = [kw for kw in keywords if kw in query_lower]
                if matched_keywords:
                    features['extracted_attributes'][attr_type] = matched_keywords
            
            # 提取语义指示器
            for keyword in self.query_patterns['description_keywords'] + self.query_patterns['feature_keywords']:
                if keyword in query_lower:
                    features['semantic_indicators'].append(keyword)
            
            return features
            
        except Exception as e:
            logger.warning(f"查询特征提取失败: {str(e)}")
            return {'length': len(query), 'word_count': len(query.split())}
    
    def _select_search_strategy(self, query_type: QueryType, query_features: Dict[str, Any]) -> SearchStrategy:
        """选择搜索策略"""
        try:
            # 获取基础策略
            base_config = self.routing_config.get(query_type, self.routing_config[QueryType.NATURAL_LANGUAGE])
            base_strategy = base_config['strategy']
            
            # 根据查询特征调整策略
            if query_type == QueryType.EXACT_CODE:
                # 精确编码查询，优先精确匹配
                return SearchStrategy.EXACT_MATCH_ONLY
            
            elif query_type == QueryType.FUZZY_CODE:
                # 模糊编码查询，混合策略
                if len(query_features.get('extracted_codes', [])) > 0:
                    return SearchStrategy.EXACT_SEMANTIC_HYBRID
                else:
                    return SearchStrategy.SEMANTIC_ONLY
            
            elif query_type == QueryType.HYBRID_COMPLEX:
                # 复合查询，全维度搜索
                return SearchStrategy.FULL_MULTI_DIMENSIONAL
            
            elif query_type == QueryType.ATTRIBUTE_FILTER:
                # 属性过滤查询
                if len(query_features.get('extracted_attributes', {})) >= 2:
                    return SearchStrategy.FULL_MULTI_DIMENSIONAL
                else:
                    return SearchStrategy.ATTRIBUTE_FILTER_ONLY
            
            else:
                # 其他情况使用基础策略
                return base_strategy
                
        except Exception as e:
            logger.warning(f"搜索策略选择失败: {str(e)}")
            return SearchStrategy.WEIGHTED_COMBINATION
    
    def _generate_search_parameters(self, 
                                  query_type: QueryType,
                                  search_strategy: SearchStrategy,
                                  query_features: Dict[str, Any],
                                  processed_query: str) -> Dict[str, Any]:
        """生成搜索参数"""
        try:
            # 基础参数
            params = {
                'query': processed_query,
                'top_k': 10,
                'enable_exact_match': False,
                'enable_semantic_search': False,
                'enable_attribute_filter': False,
                'attribute_filters': {},
                'search_weights': {},
                'min_similarity': 0.3
            }
            
            # 根据策略配置参数
            if search_strategy == SearchStrategy.EXACT_MATCH_ONLY:
                params.update({
                    'enable_exact_match': True,
                    'search_weights': {'exact_match': 1.0}
                })
            
            elif search_strategy == SearchStrategy.SEMANTIC_ONLY:
                params.update({
                    'enable_semantic_search': True,
                    'search_weights': {'semantic': 1.0}
                })
            
            elif search_strategy == SearchStrategy.ATTRIBUTE_FILTER_ONLY:
                params.update({
                    'enable_attribute_filter': True,
                    'search_weights': {'attribute_filter': 1.0},
                    'attribute_filters': self._build_attribute_filters(query_features)
                })
            
            elif search_strategy == SearchStrategy.EXACT_SEMANTIC_HYBRID:
                params.update({
                    'enable_exact_match': True,
                    'enable_semantic_search': True,
                    'search_weights': {'exact_match': 0.7, 'semantic': 0.3}
                })
            
            elif search_strategy == SearchStrategy.FULL_MULTI_DIMENSIONAL:
                params.update({
                    'enable_exact_match': True,
                    'enable_semantic_search': True,
                    'enable_attribute_filter': True,
                    'search_weights': {'exact_match': 0.4, 'semantic': 0.3, 'attribute_filter': 0.3},
                    'attribute_filters': self._build_attribute_filters(query_features)
                })
            
            elif search_strategy == SearchStrategy.WEIGHTED_COMBINATION:
                params.update({
                    'enable_semantic_search': True,
                    'enable_attribute_filter': True,
                    'search_weights': {'semantic': 0.6, 'attribute_filter': 0.4},
                    'attribute_filters': self._build_attribute_filters(query_features)
                })
            
            # 根据查询特征调整参数
            if query_features.get('length', 0) > 50:  # 长查询
                params['top_k'] = 15
                params['min_similarity'] = 0.25
            elif query_features.get('word_count', 0) <= 2:  # 短查询
                params['top_k'] = 5
                params['min_similarity'] = 0.4
            
            return params
            
        except Exception as e:
            logger.warning(f"搜索参数生成失败: {str(e)}")
            return {'query': processed_query, 'top_k': 10}
    
    def _build_attribute_filters(self, query_features: Dict[str, Any]) -> Dict[str, Any]:
        """构建属性过滤器"""
        try:
            filters = {}
            extracted_attributes = query_features.get('extracted_attributes', {})
            
            for attr_type, keywords in extracted_attributes.items():
                if attr_type == 'brand':
                    # 提取品牌信息
                    for keyword in keywords:
                        if keyword.upper() in ['ROYANA', 'royana']:
                            filters['brand'] = 'ROYANA'
                            break
                
                elif attr_type == 'series':
                    # 提取系列信息
                    for keyword in keywords:
                        if keyword.upper() in ['NOVO', 'novo']:
                            filters['series'] = 'NOVO'
                        elif keyword.upper() in ['LUNA', 'luna']:
                            filters['series'] = 'LUNA'
                
                elif attr_type == 'type':
                    # 提取产品类型
                    for keyword in keywords:
                        if '底柜' in keyword:
                            filters['product_type'] = '底柜'
                        elif '墙柜' in keyword or '吊柜' in keyword:
                            filters['product_type'] = '墙柜'
                        elif '高柜' in keyword:
                            filters['product_type'] = '高柜'
            
            return filters
            
        except Exception as e:
            logger.warning(f"属性过滤器构建失败: {str(e)}")
            return {}
    
    def _calculate_routing_confidence(self, query_type: QueryType, query_features: Dict[str, Any]) -> float:
        """计算路由置信度"""
        try:
            base_confidence = 0.7
            
            # 根据查询类型调整
            if query_type == QueryType.EXACT_CODE:
                base_confidence = 0.95
            elif query_type == QueryType.FUZZY_CODE:
                base_confidence = 0.8
            elif query_type == QueryType.HYBRID_COMPLEX:
                base_confidence = 0.85
            
            # 根据特征调整
            if query_features.get('extracted_codes'):
                base_confidence += 0.1
            
            if query_features.get('extracted_attributes'):
                base_confidence += 0.05 * len(query_features['extracted_attributes'])
            
            return min(base_confidence, 1.0)
            
        except Exception as e:
            logger.warning(f"路由置信度计算失败: {str(e)}")
            return 0.5
    
    def _has_fallback_strategy(self, query_type: QueryType) -> bool:
        """检查是否有降级策略"""
        config = self.routing_config.get(query_type, {})
        return config.get('enable_fallback', False)
    
    def _estimate_search_performance(self, search_strategy: SearchStrategy, query_features: Dict[str, Any]) -> Dict[str, Any]:
        """估算搜索性能"""
        try:
            # 基础性能估算
            performance = {
                'estimated_time_ms': 100,  # 基础时间
                'expected_recall': 0.8,
                'expected_precision': 0.7,
                'resource_usage': 'medium'
            }
            
            # 根据策略调整
            if search_strategy == SearchStrategy.EXACT_MATCH_ONLY:
                performance.update({
                    'estimated_time_ms': 50,
                    'expected_recall': 0.9,
                    'expected_precision': 0.95,
                    'resource_usage': 'low'
                })
            elif search_strategy == SearchStrategy.FULL_MULTI_DIMENSIONAL:
                performance.update({
                    'estimated_time_ms': 300,
                    'expected_recall': 0.95,
                    'expected_precision': 0.85,
                    'resource_usage': 'high'
                })
            
            return performance
            
        except Exception as e:
            logger.warning(f"性能估算失败: {str(e)}")
            return {'estimated_time_ms': 200}
    
    def _generate_fallback_decision(self, query: str) -> Dict[str, Any]:
        """生成降级决策"""
        return {
            'timestamp': timezone.now().isoformat(),
            'original_query': query,
            'processed_query': query,
            'query_type': QueryType.NATURAL_LANGUAGE.value,
            'search_strategy': SearchStrategy.SEMANTIC_ONLY.value,
            'search_params': {
                'query': query,
                'top_k': 10,
                'enable_semantic_search': True,
                'search_weights': {'semantic': 1.0}
            },
            'confidence_score': 0.3,
            'fallback_used': True
        }
    
    def _update_query_stats(self, query_type: QueryType, search_strategy: SearchStrategy):
        """更新查询统计"""
        try:
            self.query_stats['total_queries'] += 1
            
            # 更新查询类型分布
            type_key = query_type.value
            if type_key not in self.query_stats['query_type_distribution']:
                self.query_stats['query_type_distribution'][type_key] = 0
            self.query_stats['query_type_distribution'][type_key] += 1
            
            # 更新策略使用统计
            strategy_key = search_strategy.value
            if strategy_key not in self.query_stats['strategy_usage']:
                self.query_stats['strategy_usage'][strategy_key] = 0
            self.query_stats['strategy_usage'][strategy_key] += 1
            
        except Exception as e:
            logger.warning(f"更新查询统计失败: {str(e)}")
    
    def get_routing_statistics(self) -> Dict[str, Any]:
        """获取路由统计信息"""
        return {
            'timestamp': timezone.now().isoformat(),
            'query_statistics': self.query_stats,
            'routing_config': {k.value: v for k, v in self.routing_config.items()},
            'supported_query_types': [qt.value for qt in QueryType],
            'supported_strategies': [ss.value for ss in SearchStrategy]
        }
