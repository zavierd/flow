"""
增强的批处理服务

实现相似产品检测、批量处理和智能决策的完整后端逻辑
创建日期：2025-01-08
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.models import User
from django.db.models import Q, Count, Avg
import json

from products.models import (
    ReviewQueue, ImportRowData, AIAnalysisHistory,
    LearningFeedback, AsyncImportTask
)
from products.services.product_data_storage_service import ProductDataStorageService
from products.services.rag_knowledge_service import RAGKnowledgeService

logger = logging.getLogger(__name__)


class EnhancedBatchProcessingService:
    """增强的批处理服务类"""
    
    def __init__(self):
        self.logger = logger
        self.storage_service = ProductDataStorageService()
        self.rag_service = RAGKnowledgeService()
    
    def find_similar_products(self, 
                            review_id: int,
                            similarity_threshold: float = 0.8,
                            max_results: int = 50) -> Dict[str, Any]:
        """
        查找相似产品
        
        Args:
            review_id: 基准审核ID
            similarity_threshold: 相似度阈值
            max_results: 最大结果数量
            
        Returns:
            相似产品列表和统计信息
        """
        try:
            # 获取基准审核记录
            base_review = ReviewQueue.objects.select_related(
                'row_data', 'row_data__task'
            ).get(id=review_id)
            
            base_data = base_review.row_data.raw_data
            base_ai_analysis = base_review.ai_summary
            
            # 构建相似性查询条件
            similar_reviews = self._build_similarity_query(
                base_data, base_ai_analysis, similarity_threshold
            )
            
            # 计算相似度分数
            similar_products = []
            for review in similar_reviews[:max_results]:
                similarity_score = self._calculate_similarity_score(
                    base_data, base_ai_analysis,
                    review.row_data.raw_data, review.ai_summary
                )
                
                if similarity_score >= similarity_threshold:
                    similar_products.append({
                        'review_id': review.id,
                        'product_code': review.ai_summary.get('product_code', ''),
                        'product_name': review.row_data.raw_data.get('产品描述', ''),
                        'similarity_score': similarity_score,
                        'status': review.queue_status,
                        'created_at': review.created_at.isoformat(),
                        'raw_data': review.row_data.raw_data
                    })
            
            # 按相似度排序
            similar_products.sort(key=lambda x: x['similarity_score'], reverse=True)
            
            result = {
                'success': True,
                'base_review_id': review_id,
                'similarity_threshold': similarity_threshold,
                'total_found': len(similar_products),
                'similar_products': similar_products,
                'statistics': self._generate_similarity_statistics(similar_products)
            }
            
            logger.info(f"找到 {len(similar_products)} 个相似产品，阈值: {similarity_threshold}")
            
            return result
            
        except Exception as e:
            logger.error(f"查找相似产品失败: {e}")
            return {
                'success': False,
                'error': str(e),
                'base_review_id': review_id
            }
    
    def execute_batch_processing(self,
                               base_review_id: int,
                               similar_review_ids: List[int],
                               batch_strategy: str,
                               user: User,
                               apply_corrections: bool = True,
                               store_to_database: bool = True) -> Dict[str, Any]:
        """
        执行批处理
        
        Args:
            base_review_id: 基准审核ID
            similar_review_ids: 相似产品审核ID列表
            batch_strategy: 批处理策略 (auto/selective/manual)
            user: 执行用户
            apply_corrections: 是否应用纠正
            store_to_database: 是否存储到数据库
            
        Returns:
            批处理结果
        """
        start_time = timezone.now()
        
        try:
            with transaction.atomic():
                # 获取基准审核的纠正数据
                base_review = ReviewQueue.objects.get(id=base_review_id)
                base_corrections = base_review.user_suggestions or {}
                
                results = {
                    'success': True,
                    'base_review_id': base_review_id,
                    'batch_strategy': batch_strategy,
                    'total_count': len(similar_review_ids),
                    'processed_count': 0,
                    'success_count': 0,
                    'failed_count': 0,
                    'skipped_count': 0,
                    'success_items': [],
                    'failed_items': [],
                    'skipped_items': [],
                    'storage_results': [],
                    'rag_feedback_results': []
                }
                
                # 处理每个相似产品
                for review_id in similar_review_ids:
                    try:
                        process_result = self._process_similar_product(
                            review_id, base_corrections, batch_strategy, 
                            user, apply_corrections, store_to_database
                        )
                        
                        results['processed_count'] += 1
                        
                        if process_result['success']:
                            results['success_count'] += 1
                            results['success_items'].append(process_result)
                            
                            # 收集存储结果
                            if process_result.get('storage_result'):
                                results['storage_results'].append(process_result['storage_result'])
                            
                            # 收集RAG反馈结果
                            if process_result.get('rag_result'):
                                results['rag_feedback_results'].append(process_result['rag_result'])
                        
                        elif process_result.get('skipped'):
                            results['skipped_count'] += 1
                            results['skipped_items'].append(process_result)
                        
                        else:
                            results['failed_count'] += 1
                            results['failed_items'].append(process_result)
                            
                    except Exception as e:
                        logger.error(f"处理相似产品 {review_id} 失败: {e}")
                        results['failed_count'] += 1
                        results['failed_items'].append({
                            'review_id': review_id,
                            'error': str(e)
                        })
                
                # 计算处理时间
                processing_time = (timezone.now() - start_time).total_seconds()
                results['processing_time'] = processing_time
                
                # 生成处理摘要
                results['summary'] = self._generate_batch_summary(results)
                
                logger.info(f"批处理完成: 成功 {results['success_count']}, 失败 {results['failed_count']}, 跳过 {results['skipped_count']}")
                
                return results
                
        except Exception as e:
            logger.error(f"批处理执行失败: {e}")
            return {
                'success': False,
                'error': str(e),
                'base_review_id': base_review_id
            }
    
    def _build_similarity_query(self, 
                              base_data: Dict, 
                              base_ai_analysis: Dict,
                              threshold: float) -> List[ReviewQueue]:
        """构建相似性查询"""
        # 提取关键特征
        base_series = base_ai_analysis.get('产品系列', '') or base_data.get('产品系列', '')
        base_type = base_ai_analysis.get('类型代码', '') or base_data.get('类型代码', '')
        
        # 构建查询条件
        query = Q(queue_status__in=['pending', 'assigned', 'in_review'])
        
        if base_series:
            query &= (
                Q(ai_summary__contains=base_series) |
                Q(row_data__raw_data__contains=base_series)
            )
        
        if base_type:
            query &= (
                Q(ai_summary__contains=base_type) |
                Q(row_data__raw_data__contains=base_type)
            )
        
        return ReviewQueue.objects.filter(query).select_related(
            'row_data', 'row_data__task'
        )
    
    def _calculate_similarity_score(self, 
                                  base_data: Dict, 
                                  base_ai: Dict,
                                  compare_data: Dict, 
                                  compare_ai: Dict) -> float:
        """计算相似度分数"""
        score = 0.0
        total_weight = 0.0
        
        # 产品系列相似度 (权重: 0.3)
        series_weight = 0.3
        base_series = base_ai.get('产品系列', '') or base_data.get('产品系列', '')
        compare_series = compare_ai.get('产品系列', '') or compare_data.get('产品系列', '')
        if base_series and compare_series:
            if base_series == compare_series:
                score += series_weight
            elif base_series.lower() in compare_series.lower() or compare_series.lower() in base_series.lower():
                score += series_weight * 0.7
        total_weight += series_weight
        
        # 类型代码相似度 (权重: 0.25)
        type_weight = 0.25
        base_type = base_ai.get('类型代码', '') or base_data.get('类型代码', '')
        compare_type = compare_ai.get('类型代码', '') or compare_data.get('类型代码', '')
        if base_type and compare_type:
            if base_type == compare_type:
                score += type_weight
            elif base_type.lower() in compare_type.lower() or compare_type.lower() in base_type.lower():
                score += type_weight * 0.8
        total_weight += type_weight
        
        # 产品名称相似度 (权重: 0.2)
        name_weight = 0.2
        base_name = base_ai.get('产品名称', '') or base_data.get('产品描述', '')
        compare_name = compare_ai.get('产品名称', '') or compare_data.get('产品描述', '')
        if base_name and compare_name:
            name_similarity = self._calculate_text_similarity(base_name, compare_name)
            score += name_weight * name_similarity
        total_weight += name_weight
        
        # 尺寸相似度 (权重: 0.15)
        dimension_weight = 0.15
        dimension_similarity = self._calculate_dimension_similarity(base_data, compare_data)
        score += dimension_weight * dimension_similarity
        total_weight += dimension_weight
        
        # 编码模式相似度 (权重: 0.1)
        code_weight = 0.1
        base_code = base_ai.get('产品编码', '') or base_data.get('产品编码', '')
        compare_code = compare_ai.get('产品编码', '') or compare_data.get('产品编码', '')
        if base_code and compare_code:
            code_similarity = self._calculate_code_similarity(base_code, compare_code)
            score += code_weight * code_similarity
        total_weight += code_weight
        
        return score / total_weight if total_weight > 0 else 0.0
    
    def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """计算文本相似度"""
        if not text1 or not text2:
            return 0.0
        
        # 简单的字符级相似度计算
        text1_lower = text1.lower()
        text2_lower = text2.lower()
        
        if text1_lower == text2_lower:
            return 1.0
        
        # 计算公共子串
        common_chars = set(text1_lower) & set(text2_lower)
        total_chars = set(text1_lower) | set(text2_lower)
        
        return len(common_chars) / len(total_chars) if total_chars else 0.0
    
    def _calculate_dimension_similarity(self, data1: Dict, data2: Dict) -> float:
        """计算尺寸相似度"""
        # 提取尺寸信息
        dims1 = self._extract_dimensions(data1)
        dims2 = self._extract_dimensions(data2)
        
        if not dims1 or not dims2:
            return 0.5  # 无法比较时给中等分数
        
        # 计算尺寸差异
        similarity = 0.0
        count = 0
        
        for dim in ['width', 'height', 'depth']:
            if dims1.get(dim) and dims2.get(dim):
                diff = abs(dims1[dim] - dims2[dim])
                max_dim = max(dims1[dim], dims2[dim])
                if max_dim > 0:
                    similarity += 1 - (diff / max_dim)
                    count += 1
        
        return similarity / count if count > 0 else 0.5
    
    def _extract_dimensions(self, data: Dict) -> Dict[str, float]:
        """从数据中提取尺寸"""
        dimensions = {}
        
        for key, dim_name in [('宽度', 'width'), ('高度', 'height'), ('深度', 'depth')]:
            if key in data:
                try:
                    dimensions[dim_name] = float(data[key])
                except (ValueError, TypeError):
                    pass
        
        return dimensions
    
    def _calculate_code_similarity(self, code1: str, code2: str) -> float:
        """计算编码相似度"""
        if not code1 or not code2:
            return 0.0
        
        # 提取编码模式
        pattern1 = self._extract_code_pattern(code1)
        pattern2 = self._extract_code_pattern(code2)
        
        if pattern1 == pattern2:
            return 1.0
        
        # 计算模式相似度
        return self._calculate_text_similarity(pattern1, pattern2)
    
    def _extract_code_pattern(self, code: str) -> str:
        """提取编码模式"""
        # 简化的编码模式提取
        import re
        
        # 移除数字，保留字母和分隔符
        pattern = re.sub(r'\d+', 'X', code)
        return pattern
    
    def _process_similar_product(self,
                               review_id: int,
                               base_corrections: Dict[str, Any],
                               batch_strategy: str,
                               user: User,
                               apply_corrections: bool,
                               store_to_database: bool) -> Dict[str, Any]:
        """处理单个相似产品"""
        try:
            review = ReviewQueue.objects.get(id=review_id)
            
            # 检查是否应该跳过
            if review.queue_status == 'completed':
                return {
                    'success': False,
                    'skipped': True,
                    'review_id': review_id,
                    'reason': '已完成审核'
                }
            
            result = {
                'success': True,
                'review_id': review_id,
                'applied_corrections': False,
                'stored_to_database': False
            }
            
            # 应用纠正
            if apply_corrections:
                # 根据策略应用纠正
                adapted_corrections = self._adapt_corrections_for_product(
                    base_corrections, review, batch_strategy
                )
                
                review.user_suggestions = adapted_corrections
                review.queue_status = 'completed'
                review.completed_at = timezone.now()
                review.save()
                
                result['applied_corrections'] = True
                result['corrections'] = adapted_corrections
            
            # 存储到数据库
            if store_to_database and apply_corrections:
                storage_result = self.storage_service.store_reviewed_product(
                    review_id, adapted_corrections, user
                )
                result['storage_result'] = storage_result
                result['stored_to_database'] = storage_result['success']
            
            # 提交RAG学习反馈
            if apply_corrections:
                rag_result = self.rag_service.submit_learning_feedback(
                    review_id, adapted_corrections, user
                )
                result['rag_result'] = rag_result
            
            return result
            
        except Exception as e:
            logger.error(f"处理相似产品 {review_id} 失败: {e}")
            return {
                'success': False,
                'review_id': review_id,
                'error': str(e)
            }
    
    def _adapt_corrections_for_product(self,
                                     base_corrections: Dict[str, Any],
                                     review: ReviewQueue,
                                     strategy: str) -> Dict[str, Any]:
        """为特定产品适配纠正数据"""
        adapted = base_corrections.copy()
        
        # 根据策略调整纠正数据
        if strategy == 'auto':
            # 自动适配：保持大部分纠正，但调整产品特定信息
            product_data = review.row_data.raw_data
            
            # 保留原始的产品编码
            if '产品编码' in product_data:
                adapted['产品编码'] = product_data['产品编码']
            
            # 保留原始的尺寸信息（如果存在）
            for dim_key in ['宽度', '高度', '深度']:
                if dim_key in product_data:
                    adapted[dim_key] = product_data[dim_key]
        
        elif strategy == 'selective':
            # 选择性适配：只应用通用的纠正
            generic_fields = ['产品系列', '类型代码', '开门方向']
            adapted = {k: v for k, v in base_corrections.items() if k in generic_fields}
        
        # manual策略：直接使用基础纠正
        
        return adapted
    
    def _generate_similarity_statistics(self, similar_products: List[Dict]) -> Dict[str, Any]:
        """生成相似度统计"""
        if not similar_products:
            return {}
        
        scores = [p['similarity_score'] for p in similar_products]
        
        return {
            'count': len(similar_products),
            'avg_similarity': sum(scores) / len(scores),
            'max_similarity': max(scores),
            'min_similarity': min(scores),
            'high_similarity_count': len([s for s in scores if s >= 0.9]),
            'medium_similarity_count': len([s for s in scores if 0.7 <= s < 0.9]),
            'low_similarity_count': len([s for s in scores if s < 0.7])
        }
    
    def _generate_batch_summary(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """生成批处理摘要"""
        return {
            'total_processed': results['processed_count'],
            'success_rate': results['success_count'] / results['processed_count'] if results['processed_count'] > 0 else 0,
            'processing_time': results['processing_time'],
            'avg_time_per_item': results['processing_time'] / results['processed_count'] if results['processed_count'] > 0 else 0,
            'products_stored': len(results['storage_results']),
            'rag_feedbacks_submitted': len(results['rag_feedback_results'])
        }
