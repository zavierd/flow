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
        查找相似产品 - 基于分组信息的正确实现

        根据您的原始需求：
        1. 代表产品已完成AI分析，存储在ReviewQueue中
        2. 相似产品在同一导入任务中，等待批处理应用代表产品的纠正结果

        Args:
            review_id: 基准审核ID（代表产品）
            similarity_threshold: 相似度阈值
            max_results: 最大结果数量

        Returns:
            相似产品列表和统计信息
        """
        try:
            from products.models import ImportRowData
            from difflib import SequenceMatcher

            # 获取基准审核记录（代表产品）
            base_review = ReviewQueue.objects.select_related(
                'row_data', 'row_data__task'
            ).get(id=review_id)

            base_data = base_review.row_data.raw_data
            base_ai_analysis = base_review.ai_summary
            base_task = base_review.row_data.task

            # 验证这是代表产品
            analysis_path = base_ai_analysis.get('analysis_path', '')
            if analysis_path != 'representative_product_review':
                logger.warning(f"审核ID {review_id} 不是代表产品，analysis_path: {analysis_path}")

            # 提取基准产品的关键特征
            base_code = base_data.get('code', '')
            base_description = base_data.get('Description', '')

            logger.info(f"查找相似产品 - 代表产品: {base_code}, 任务: {base_task.name}")

            similar_products = []

            # 核心逻辑：在同一导入任务中查找所有未处理的数据
            # 这些数据应该是与代表产品相似的产品，等待批处理
            import_rows = ImportRowData.objects.filter(
                task=base_task,  # 同一导入任务
                status__in=['pending', 'waiting_review', 'ai_analyzing'],  # 未完成处理的状态
            ).exclude(
                id=base_review.row_data.id  # 排除代表产品自己
            ).exclude(
                ai_analysis__isnull=False,  # 排除已有AI分析的数据（其他代表产品）
                ai_analysis__analysis_path='representative_product_review'
            )

            logger.info(f"在同一导入任务中找到 {import_rows.count()} 条待处理数据")

            # 对每个产品计算与代表产品的相似度
            for row in import_rows:
                try:
                    row_code = row.raw_data.get('code', '')
                    row_description = row.raw_data.get('Description', '')

                    # 使用更智能的相似度计算
                    similarity_score = self._calculate_product_similarity(
                        base_code, base_description,
                        row_code, row_description
                    )

                    if similarity_score >= similarity_threshold:
                        # 为相似产品创建或获取ReviewQueue记录
                        review_queue, created = ReviewQueue.objects.get_or_create(
                            row_data=row,
                            defaults={
                                'product_code': row_code,
                                'ai_summary': base_ai_analysis,  # 使用代表产品的AI分析
                                'queue_status': 'pending',
                                'priority': 'medium'
                            }
                        )
                        
                        similar_products.append({
                            'id': row.id,
                            'review_id': review_queue.id,  # 添加review_id字段
                            'product_code': row_code,      # 添加product_code字段
                            'type': 'import_row',
                            'code': row_code,
                            'description': row_description[:100] if row_description else '',
                            'similarity': similarity_score,
                            'similarity_score': similarity_score,  # 添加similarity_score字段
                            'status': row.status,
                            'status_display': row.get_status_display(),
                            'created_at': row.created_at.isoformat(),
                            'row_number': row.row_number,
                            'review_created': created
                        })

                        logger.info(f"发现相似产品: {row_code} (行号: {row.row_number}, 相似度: {similarity_score:.3f})")

                except Exception as e:
                    logger.error(f"处理导入行数据失败 - ID: {row.id}, 错误: {str(e)}")
                    continue

            # 按相似度排序并限制结果数量
            similar_products.sort(key=lambda x: x['similarity'], reverse=True)
            similar_products = similar_products[:max_results]

            result = {
                'success': True,
                'base_review_id': review_id,
                'base_task_name': base_task.name,
                'similarity_threshold': similarity_threshold,
                'total_found': len(similar_products),
                'similar_products': similar_products,
                'statistics': self._generate_enhanced_similarity_statistics(similar_products),
                'analysis_info': {
                    'is_representative_product': analysis_path == 'representative_product_review',
                    'total_rows_in_task': ImportRowData.objects.filter(task=base_task).count(),
                    'pending_rows': import_rows.count()
                }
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

        # 兼容两种字段名：similarity_score 和 similarity
        scores = []
        for p in similar_products:
            score = p.get('similarity_score') or p.get('similarity', 0)
            scores.append(score)

        if not scores:
            return {}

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

    def _generate_enhanced_similarity_statistics(self, similar_products: List[Dict]) -> Dict[str, Any]:
        """生成增强的相似度统计信息（支持混合数据源）"""
        if not similar_products:
            return {
                'total_count': 0,
                'avg_similarity': 0.0,
                'similarity_distribution': {},
                'status_distribution': {},
                'source_distribution': {}
            }

        # 计算平均相似度
        avg_similarity = sum(p['similarity'] for p in similar_products) / len(similar_products)

        # 相似度分布
        similarity_ranges = {
            '0.9-1.0': 0,
            '0.8-0.9': 0,
            '0.7-0.8': 0,
            '0.6-0.7': 0,
            'below_0.6': 0
        }

        for product in similar_products:
            score = product['similarity']
            if score >= 0.9:
                similarity_ranges['0.9-1.0'] += 1
            elif score >= 0.8:
                similarity_ranges['0.8-0.9'] += 1
            elif score >= 0.7:
                similarity_ranges['0.7-0.8'] += 1
            elif score >= 0.6:
                similarity_ranges['0.6-0.7'] += 1
            else:
                similarity_ranges['below_0.6'] += 1

        # 状态分布
        status_distribution = {}
        for product in similar_products:
            status = product['status']
            status_distribution[status] = status_distribution.get(status, 0) + 1

        # 数据源分布
        source_distribution = {}
        for product in similar_products:
            source = product['type']
            source_distribution[source] = source_distribution.get(source, 0) + 1

        return {
            'total_count': len(similar_products),
            'avg_similarity': round(avg_similarity, 3),
            'similarity_distribution': similarity_ranges,
            'status_distribution': status_distribution,
            'source_distribution': source_distribution
        }

    def _calculate_product_similarity(self, base_code: str, base_description: str,
                                    target_code: str, target_description: str) -> float:
        """
        计算产品相似度 - 针对您的产品数据优化

        基于产品编码和描述的智能相似度计算，特别适用于：
        - T-H30A-20456-L/R 类型的产品编码
        - 开门高柜等产品描述
        """
        from difflib import SequenceMatcher
        import re

        # 1. 产品编码相似度（权重70%）
        code_similarity = 0.0
        if base_code and target_code:
            # 提取编码的核心部分（去除L/R等变体）
            base_core = re.sub(r'-[LR]/?[LR]?$', '', base_code.upper())
            target_core = re.sub(r'-[LR]/?[LR]?$', '', target_code.upper())

            # 计算核心编码相似度
            code_similarity = SequenceMatcher(None, base_core, target_core).ratio()

            # 如果核心编码完全相同，给予额外加分
            if base_core == target_core:
                code_similarity = min(1.0, code_similarity + 0.1)

        # 2. 产品描述相似度（权重30%）
        desc_similarity = 0.0
        if base_description and target_description:
            # 提取关键词进行比较
            base_keywords = self._extract_product_keywords(base_description)
            target_keywords = self._extract_product_keywords(target_description)

            # 计算关键词重叠度
            if base_keywords and target_keywords:
                common_keywords = base_keywords.intersection(target_keywords)
                total_keywords = base_keywords.union(target_keywords)
                desc_similarity = len(common_keywords) / len(total_keywords) if total_keywords else 0.0

        # 综合相似度
        total_similarity = code_similarity * 0.7 + desc_similarity * 0.3

        return round(total_similarity, 3)

    def _extract_product_keywords(self, description: str) -> set:
        """从产品描述中提取关键词"""
        import re

        if not description:
            return set()

        # 转换为小写并提取关键词
        desc_lower = description.lower()

        # 定义关键词模式
        keywords = set()

        # 产品类型关键词
        type_patterns = [
            r'高柜', r'地柜', r'吊柜', r'tall unit', r'base unit', r'wall unit',
            r'开门', r'抽屉', r'door', r'drawer'
        ]

        # 尺寸关键词
        size_patterns = [
            r'h\.?\d+', r'w\.?\d+', r'd\.?\d+',  # H.2040, W.600, D.560
            r'\d+cm', r'\d+mm'  # 30cm, 560mm
        ]

        # 系列关键词
        series_patterns = [
            r'塔洛斯', r'罗亚纳', r'talos', r'royana'
        ]

        all_patterns = type_patterns + size_patterns + series_patterns

        for pattern in all_patterns:
            matches = re.findall(pattern, desc_lower)
            keywords.update(matches)

        return keywords

    def apply_corrections_to_similar_products(self,
                                            base_review_id: int,
                                            target_product_ids: List[int],
                                            correction_data: Dict[str, Any],
                                            strategy: str = 'auto',
                                            config: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        将代表产品的纠正结果应用到相似产品

        这是您原始需求的核心功能：
        1. 获取代表产品的纠正结果
        2. 将纠正结果应用到同组的相似产品
        3. 更新相似产品的状态和数据
        4. 记录批处理结果

        Args:
            base_review_id: 代表产品的审核ID
            target_product_ids: 要应用纠正的相似产品ID列表
            correction_data: 用户的纠正数据
            strategy: 批处理策略 ('auto', 'selective', 'manual')
            config: 批处理配置

        Returns:
            批处理结果
        """
        try:
            from products.models import ImportRowData
            from django.utils import timezone

            config = config or {}

            # 获取代表产品的审核记录
            base_review = ReviewQueue.objects.select_related(
                'row_data', 'row_data__task'
            ).get(id=base_review_id)

            # 验证这是代表产品
            analysis_path = base_review.ai_summary.get('analysis_path', '')
            if analysis_path != 'representative_product_review':
                return {
                    'success': False,
                    'error': f'审核ID {base_review_id} 不是代表产品'
                }

            logger.info(f"开始批处理 - 代表产品: {base_review_id}, 目标产品: {len(target_product_ids)} 个")

            # 批处理结果统计
            results = {
                'success': True,
                'base_review_id': base_review_id,
                'strategy': strategy,
                'total_targets': len(target_product_ids),
                'processed': 0,
                'success_count': 0,
                'error_count': 0,
                'skipped_count': 0,
                'details': [],
                'start_time': timezone.now().isoformat()
            }

            # 处理每个目标产品
            for product_id in target_product_ids:
                try:
                    result = self._apply_correction_to_single_product(
                        base_review, product_id, correction_data, config
                    )

                    results['details'].append(result)
                    results['processed'] += 1

                    if result['success']:
                        results['success_count'] += 1
                        logger.info(f"成功处理产品 {product_id}: {result.get('message', '')}")
                    else:
                        results['error_count'] += 1
                        logger.error(f"处理产品 {product_id} 失败: {result.get('error', '')}")

                except Exception as e:
                    error_msg = f"处理产品 {product_id} 时发生异常: {str(e)}"
                    logger.error(error_msg)

                    results['details'].append({
                        'product_id': product_id,
                        'success': False,
                        'error': error_msg
                    })
                    results['error_count'] += 1
                    results['processed'] += 1

            # 完成时间和总结
            results['end_time'] = timezone.now().isoformat()
            results['success_rate'] = (results['success_count'] / results['total_targets'] * 100) if results['total_targets'] > 0 else 0

            logger.info(f"批处理完成 - 成功: {results['success_count']}, 失败: {results['error_count']}, 成功率: {results['success_rate']:.1f}%")

            return results

        except Exception as e:
            logger.error(f"批处理执行失败: {e}")
            return {
                'success': False,
                'error': str(e),
                'base_review_id': base_review_id
            }

    def _apply_correction_to_single_product(self,
                                          base_review: 'ReviewQueue',
                                          target_product_id: int,
                                          correction_data: Dict[str, Any],
                                          config: Dict[str, Any]) -> Dict[str, Any]:
        """
        将纠正结果应用到单个相似产品

        Args:
            base_review: 代表产品的审核记录
            target_product_id: 目标产品ID
            correction_data: 纠正数据
            config: 配置参数

        Returns:
            单个产品的处理结果
        """
        try:
            from products.models import ImportRowData
            from django.utils import timezone

            # 获取目标产品数据
            target_row = ImportRowData.objects.get(id=target_product_id)

            # 验证目标产品在同一任务中
            if target_row.task != base_review.row_data.task:
                return {
                    'product_id': target_product_id,
                    'success': False,
                    'error': '目标产品不在同一导入任务中'
                }

            # 获取原始数据
            original_data = target_row.raw_data.copy()

            # 应用纠正数据到目标产品
            corrected_data = self._merge_correction_data(
                original_data, correction_data, base_review, target_row
            )

            # 创建AI分析结果
            ai_analysis_result = self._create_ai_analysis_for_similar_product(
                base_review, target_row, corrected_data
            )

            # 更新目标产品的数据
            target_row.ai_analysis = ai_analysis_result
            target_row.ai_confidence = base_review.ai_confidence
            target_row.status = 'ai_analyzed'
            target_row.updated_at = timezone.now()
            target_row.save()

            # 创建审核队列记录（如果需要）
            if config.get('create_review_queue', True):
                review_queue = self._create_review_queue_for_similar_product(
                    target_row, base_review, ai_analysis_result
                )
                review_queue_id = review_queue.id if review_queue else None
            else:
                review_queue_id = None

            return {
                'product_id': target_product_id,
                'success': True,
                'message': '成功应用纠正结果',
                'review_queue_id': review_queue_id,
                'original_code': original_data.get('code', ''),
                'corrected_code': corrected_data.get('产品编码', ''),
                'confidence': base_review.ai_confidence
            }

        except ImportRowData.DoesNotExist:
            return {
                'product_id': target_product_id,
                'success': False,
                'error': '目标产品不存在'
            }
        except Exception as e:
            logger.error(f"应用纠正到产品 {target_product_id} 失败: {e}")
            return {
                'product_id': target_product_id,
                'success': False,
                'error': str(e)
            }

    def _merge_correction_data(self,
                             original_data: Dict[str, Any],
                             correction_data: Dict[str, Any],
                             base_review: 'ReviewQueue',
                             target_row: 'ImportRowData') -> Dict[str, Any]:
        """
        合并纠正数据到目标产品

        智能合并策略：
        1. 保留目标产品的特有属性（如尺寸差异）
        2. 应用代表产品的纠正结果（如系列、类型等）
        3. 根据产品编码差异调整相关字段
        """
        try:
            # 获取基础纠正数据
            base_ai_result = base_review.row_data.ai_analysis.get('ai_analysis_result', {}).get('_ai_analysis_result', {})

            # 开始合并
            merged_data = base_ai_result.copy()

            # 分析目标产品的编码，提取差异信息
            target_code = original_data.get('code', '')
            base_code = base_ai_result.get('产品编码', '')

            if target_code and base_code:
                # 提取编码差异（如宽度、款式等）
                code_diff = self._analyze_code_differences(base_code, target_code)

                # 根据编码差异调整数据
                if 'width' in code_diff:
                    merged_data['宽度'] = code_diff['width']
                    # 更新产品描述中的宽度信息
                    if '宽度' in merged_data.get('产品描述', ''):
                        merged_data['产品描述'] = merged_data['产品描述'].replace(
                            f"宽度{base_ai_result.get('宽度', '')}cm",
                            f"宽度{code_diff['width']}cm"
                        )

                if 'style' in code_diff:
                    merged_data['备注'] = f"{code_diff['style']}款设计"

                # 保持目标产品的编码
                merged_data['产品编码'] = target_code

            # 应用用户的纠正数据
            if correction_data:
                for field, value in correction_data.items():
                    if value is not None and value != '':
                        merged_data[field] = value

            return merged_data

        except Exception as e:
            logger.error(f"合并纠正数据失败: {e}")
            # 返回基础数据作为后备
            return base_review.row_data.ai_analysis.get('ai_analysis_result', {}).get('_ai_analysis_result', {})

    def _analyze_code_differences(self, base_code: str, target_code: str) -> Dict[str, Any]:
        """
        分析产品编码差异

        例如：
        - T-H30A-20456-L/R vs T-H50A-20456-L/R -> 宽度差异 30 vs 50
        - T-H30A-20456-L/R vs T-H30B-20456-L/R -> 款式差异 A vs B
        """
        import re

        differences = {}

        try:
            # 提取宽度信息 (H30, H50, H60等)
            base_width_match = re.search(r'H(\d+)', base_code)
            target_width_match = re.search(r'H(\d+)', target_code)

            if base_width_match and target_width_match:
                base_width = int(base_width_match.group(1))
                target_width = int(target_width_match.group(1))

                if base_width != target_width:
                    differences['width'] = target_width

            # 提取款式信息 (A, B等)
            base_style_match = re.search(r'H\d+([AB])', base_code)
            target_style_match = re.search(r'H\d+([AB])', target_code)

            if base_style_match and target_style_match:
                base_style = base_style_match.group(1)
                target_style = target_style_match.group(1)

                if base_style != target_style:
                    differences['style'] = target_style

        except Exception as e:
            logger.error(f"分析编码差异失败: {e}")

        return differences

    def _create_ai_analysis_for_similar_product(self,
                                              base_review: 'ReviewQueue',
                                              target_row: 'ImportRowData',
                                              corrected_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        为相似产品创建AI分析结果
        """
        try:
            from django.utils import timezone

            # 基于代表产品的分析结果创建
            base_analysis = base_review.row_data.ai_analysis.copy()

            # 更新分析路径，标记为批处理产品
            base_analysis['analysis_path'] = 'similar_product_batch_processed'
            base_analysis['representative_product_id'] = base_review.id
            base_analysis['batch_processed_at'] = timezone.now().isoformat()
            base_analysis['review_reason'] = '基于代表产品的批处理结果'

            # 更新AI分析结果
            if 'ai_analysis_result' in base_analysis:
                base_analysis['ai_analysis_result']['_ai_analysis_result'] = corrected_data
                base_analysis['ai_analysis_result']['_ai_analyzed'] = True
                base_analysis['ai_analysis_result']['_ai_confidence'] = base_review.ai_confidence
                base_analysis['ai_analysis_result']['_batch_processed'] = True

            return base_analysis

        except Exception as e:
            logger.error(f"创建相似产品AI分析失败: {e}")
            return {}

    def _create_review_queue_for_similar_product(self,
                                               target_row: 'ImportRowData',
                                               base_review: 'ReviewQueue',
                                               ai_analysis_result: Dict[str, Any]) -> 'ReviewQueue':
        """
        为相似产品创建审核队列记录（可选）
        """
        try:
            from django.utils import timezone

            # 创建AI摘要
            ai_summary = {
                'confidence': base_review.ai_confidence,
                'product_code': ai_analysis_result.get('ai_analysis_result', {}).get('_ai_analysis_result', {}).get('产品编码', ''),
                'analysis_path': 'similar_product_batch_processed',
                'representative_product_id': base_review.id,
                'batch_processed': True,
                'requires_attention': False,  # 批处理的产品通常不需要人工审核
                'service_status': 'batch_processed'
            }

            # 创建审核队列记录
            review_queue = ReviewQueue.objects.create(
                row_data=target_row,
                queue_status='completed',  # 直接标记为完成
                priority='low',
                ai_summary=ai_summary,
                ai_confidence=base_review.ai_confidence,
                assigned_to=base_review.assigned_to,
                assigned_at=timezone.now(),
                created_at=timezone.now()
            )

            logger.info(f"为相似产品 {target_row.id} 创建审核队列记录 {review_queue.id}")

            return review_queue

        except Exception as e:
            logger.error(f"创建相似产品审核队列失败: {e}")
            return None
