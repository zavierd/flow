"""
RAG知识库服务

提供知识库的构建、维护、检索和更新功能
创建日期：2025-07-28
"""

import logging
import json
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from django.db import transaction
from django.utils import timezone
from django.core.cache import cache

from products.models import KnowledgeBase, KnowledgeEntry, CodeMappingRule
from products.services.embedding_service import EmbeddingService
from products.services.vector_search_service import VectorSearchService

logger = logging.getLogger(__name__)


class RAGKnowledgeService:
    """RAG知识库服务类"""
    
    def __init__(self, knowledge_base_name: str = 'product_code_kb'):
        self.knowledge_base_name = knowledge_base_name
        self.embedding_service = EmbeddingService()
        self.vector_search_service = VectorSearchService()
        self._knowledge_base = None
    
    @property
    def knowledge_base(self) -> KnowledgeBase:
        """获取知识库实例"""
        if not self._knowledge_base:
            self._knowledge_base, created = KnowledgeBase.objects.get_or_create(
                name=self.knowledge_base_name,
                defaults={
                    'description': 'AI驱动的产品代码匹配知识库',
                    'version': '1.0',
                    'embedding_model': 'text-embedding-ada-002',
                    'chunk_size': 512,
                    'overlap_size': 50
                }
            )
            if created:
                logger.info(f"创建新知识库: {self.knowledge_base_name}")
        return self._knowledge_base
    
    def build_knowledge_base(self, force_rebuild: bool = False) -> Dict[str, Any]:
        """
        构建知识库
        
        Args:
            force_rebuild: 是否强制重建
            
        Returns:
            构建结果
        """
        try:
            logger.info(f"开始构建知识库: {self.knowledge_base_name}")
            
            if force_rebuild:
                # 清空现有条目
                self.knowledge_base.entries.all().delete()
                logger.info("已清空现有知识库条目")
            
            # 从多个数据源构建知识库
            sources_processed = {}
            
            # 1. 从映射规则构建
            mapping_count = self._build_from_mapping_rules()
            sources_processed['mapping_rules'] = mapping_count
            
            # 2. 从历史成功案例构建
            history_count = self._build_from_ai_history()
            sources_processed['ai_history'] = history_count
            
            # 3. 从用户反馈构建
            feedback_count = self._build_from_user_feedback()
            sources_processed['user_feedback'] = feedback_count
            
            # 更新知识库统计
            self._update_knowledge_base_stats()
            
            # 构建向量索引
            self._build_vector_index()
            
            total_entries = sum(sources_processed.values())
            
            logger.info(f"知识库构建完成: 总计 {total_entries} 个条目")
            
            return {
                'success': True,
                'knowledge_base': self.knowledge_base_name,
                'total_entries': total_entries,
                'sources_processed': sources_processed,
                'build_time': timezone.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"构建知识库失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def add_knowledge_entry(self, 
                          input_pattern: str,
                          output_mapping: Dict[str, Any],
                          source_type: str = 'manual_input',
                          context_data: Dict[str, Any] = None,
                          confidence_score: float = 0.8) -> KnowledgeEntry:
        """
        添加知识条目
        
        Args:
            input_pattern: 输入模式
            output_mapping: 输出映射
            source_type: 来源类型
            context_data: 上下文数据
            confidence_score: 置信度
            
        Returns:
            创建的知识条目
        """
        try:
            with transaction.atomic():
                # 生成语义标签
                semantic_tags = self._generate_semantic_tags(input_pattern, output_mapping)
                
                # 生成分类层次
                category_hierarchy = self._generate_category_hierarchy(output_mapping)
                
                # 生成嵌入向量
                embedding_vector = self.embedding_service.generate_embedding(
                    self._prepare_text_for_embedding(input_pattern, output_mapping, context_data)
                )
                
                # 创建知识条目
                entry = KnowledgeEntry.objects.create(
                    knowledge_base=self.knowledge_base,
                    source_type=source_type,
                    input_pattern=input_pattern,
                    output_mapping=output_mapping,
                    context_data=context_data or {},
                    semantic_tags=semantic_tags,
                    category_hierarchy=category_hierarchy,
                    confidence_score=confidence_score,
                    embedding_vector=embedding_vector,
                    embedding_model=self.knowledge_base.embedding_model
                )
                
                # 更新知识库统计
                self._update_knowledge_base_stats()
                
                logger.info(f"添加知识条目成功: {entry.id}")
                
                return entry
                
        except Exception as e:
            logger.error(f"添加知识条目失败: {str(e)}")
            raise
    
    def search_knowledge(self, 
                        query: str,
                        top_k: int = 5,
                        min_confidence: float = 0.6,
                        use_semantic_search: bool = True) -> List[Dict[str, Any]]:
        """
        搜索知识库
        
        Args:
            query: 查询文本
            top_k: 返回结果数量
            min_confidence: 最小置信度
            use_semantic_search: 是否使用语义搜索
            
        Returns:
            搜索结果列表
        """
        try:
            results = []
            
            if use_semantic_search:
                # 语义搜索
                semantic_results = self._semantic_search(query, top_k * 2)
                results.extend(semantic_results)
            
            # 关键词搜索
            keyword_results = self._keyword_search(query, top_k)
            results.extend(keyword_results)
            
            # 去重和排序
            unique_results = self._deduplicate_and_rank_results(results, min_confidence)
            
            # 返回前top_k个结果
            return unique_results[:top_k]
            
        except Exception as e:
            logger.error(f"搜索知识库失败: {str(e)}")
            return []
    
    def update_knowledge_quality(self, entry_id: int, success: bool, user_feedback: str = None):
        """
        更新知识质量
        
        Args:
            entry_id: 知识条目ID
            success: 是否成功
            user_feedback: 用户反馈
        """
        try:
            entry = KnowledgeEntry.objects.get(id=entry_id)
            
            # 更新使用统计
            entry.increment_usage()
            entry.update_success_rate(success)
            
            # 如果有用户反馈，可以进一步优化
            if user_feedback:
                self._process_user_feedback(entry, user_feedback, success)
            
            logger.info(f"更新知识质量: 条目{entry_id}, 成功率: {entry.success_rate:.3f}")
            
        except KnowledgeEntry.DoesNotExist:
            logger.error(f"知识条目不存在: {entry_id}")
        except Exception as e:
            logger.error(f"更新知识质量失败: {str(e)}")
    
    def maintain_knowledge_base(self) -> Dict[str, Any]:
        """
        维护知识库
        
        Returns:
            维护结果
        """
        try:
            maintenance_results = {}
            
            # 1. 清理低质量条目
            low_quality_count = self._cleanup_low_quality_entries()
            maintenance_results['cleaned_low_quality'] = low_quality_count
            
            # 2. 合并重复条目
            merged_count = self._merge_duplicate_entries()
            maintenance_results['merged_duplicates'] = merged_count
            
            # 3. 更新向量索引
            self._rebuild_vector_index()
            maintenance_results['vector_index_rebuilt'] = True
            
            # 4. 更新统计信息
            self._update_knowledge_base_stats()
            maintenance_results['stats_updated'] = True
            
            logger.info(f"知识库维护完成: {maintenance_results}")
            
            return {
                'success': True,
                'maintenance_results': maintenance_results,
                'maintenance_time': timezone.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"知识库维护失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _build_from_mapping_rules(self) -> int:
        """从映射规则构建知识条目"""
        count = 0
        
        # 获取高质量的映射规则
        high_quality_rules = CodeMappingRule.objects.filter(
            confidence__gte=0.8,
            success_rate__gte=0.8,
            usage_count__gte=3
        )
        
        for rule in high_quality_rules:
            try:
                # 检查是否已存在
                if not self.knowledge_base.entries.filter(
                    source_type='mapping_rule',
                    source_id=str(rule.id)
                ).exists():
                    
                    input_pattern = rule.original_code
                    output_mapping = {
                        'standardized_code': rule.standardized_code,
                        'category': rule.category,
                        'brand': rule.brand
                    }
                    
                    context_data = {
                        'confidence': rule.confidence,
                        'usage_count': rule.usage_count,
                        'success_rate': rule.success_rate
                    }
                    
                    entry = self.add_knowledge_entry(
                        input_pattern=input_pattern,
                        output_mapping=output_mapping,
                        source_type='mapping_rule',
                        context_data=context_data,
                        confidence_score=rule.confidence
                    )
                    
                    entry.source_id = str(rule.id)
                    entry.save()
                    
                    count += 1
                    
            except Exception as e:
                logger.error(f"处理映射规则失败: {rule.id}, 错误: {str(e)}")
        
        logger.info(f"从映射规则构建了 {count} 个知识条目")
        return count
    
    def _build_from_ai_history(self) -> int:
        """从AI分析历史构建知识条目"""
        count = 0
        
        try:
            from products.models import AIAnalysisHistory
            
            # 获取成功的AI分析历史
            successful_analyses = AIAnalysisHistory.objects.filter(
                user_feedback='correct',
                confidence__gte=0.7
            ).select_related('related_row')
            
            for analysis in successful_analyses:
                try:
                    # 检查是否已存在
                    if not self.knowledge_base.entries.filter(
                        source_type='ai_analysis',
                        source_id=str(analysis.id)
                    ).exists():
                        
                        input_pattern = analysis.input_code
                        output_mapping = analysis.ai_response.get('suggested_mapping', {})
                        
                        context_data = {
                            'model_used': analysis.model_used,
                            'processing_time': analysis.processing_time,
                            'tokens_used': analysis.tokens_used,
                            'original_description': analysis.input_description
                        }
                        
                        entry = self.add_knowledge_entry(
                            input_pattern=input_pattern,
                            output_mapping=output_mapping,
                            source_type='ai_analysis',
                            context_data=context_data,
                            confidence_score=analysis.confidence
                        )
                        
                        entry.source_id = str(analysis.id)
                        entry.human_verified = True  # 用户确认正确
                        entry.save()
                        
                        count += 1
                        
                except Exception as e:
                    logger.error(f"处理AI分析历史失败: {analysis.id}, 错误: {str(e)}")
            
        except ImportError:
            logger.warning("AIAnalysisHistory模型不存在，跳过AI历史构建")
        
        logger.info(f"从AI分析历史构建了 {count} 个知识条目")
        return count
    
    def _build_from_user_feedback(self) -> int:
        """从用户反馈构建知识条目"""
        count = 0
        
        try:
            from products.models import LearningFeedback
            
            # 获取正面的用户反馈
            positive_feedbacks = LearningFeedback.objects.filter(
                feedback_type='positive',
                processed=False
            )
            
            for feedback in positive_feedbacks:
                try:
                    if feedback.mapping_rule:
                        rule = feedback.mapping_rule
                        
                        # 检查是否已存在
                        if not self.knowledge_base.entries.filter(
                            source_type='user_feedback',
                            source_id=str(feedback.id)
                        ).exists():
                            
                            input_pattern = rule.original_code
                            output_mapping = {
                                'standardized_code': rule.standardized_code,
                                'category': rule.category,
                                'brand': rule.brand
                            }
                            
                            context_data = {
                                'feedback_content': feedback.feedback_content,
                                'user_id': feedback.user_id if hasattr(feedback, 'user_id') else None
                            }
                            
                            entry = self.add_knowledge_entry(
                                input_pattern=input_pattern,
                                output_mapping=output_mapping,
                                source_type='user_feedback',
                                context_data=context_data,
                                confidence_score=0.9  # 用户反馈的置信度较高
                            )
                            
                            entry.source_id = str(feedback.id)
                            entry.human_verified = True
                            entry.save()
                            
                            # 标记反馈为已处理
                            feedback.processed = True
                            feedback.save()
                            
                            count += 1
                            
                except Exception as e:
                    logger.error(f"处理用户反馈失败: {feedback.id}, 错误: {str(e)}")
            
        except ImportError:
            logger.warning("LearningFeedback模型不存在，跳过用户反馈构建")
        
        logger.info(f"从用户反馈构建了 {count} 个知识条目")
        return count

    def _generate_semantic_tags(self, input_pattern: str, output_mapping: Dict[str, Any]) -> List[str]:
        """生成语义标签"""
        tags = []

        # 从输入模式提取标签
        if 'W' in input_pattern and 'H' in input_pattern:
            tags.append('尺寸规格')

        if 'ROYANA' in input_pattern.upper():
            tags.append('ROYANA品牌')

        # 从输出映射提取标签
        if 'category' in output_mapping:
            category = output_mapping['category']
            tags.append(f'分类_{category}')

            if '柜' in category:
                tags.append('柜体产品')
            if '地柜' in category:
                tags.append('地柜类型')
            elif '吊柜' in category:
                tags.append('吊柜类型')

        if 'brand' in output_mapping:
            tags.append(f"品牌_{output_mapping['brand']}")

        return list(set(tags))  # 去重

    def _generate_category_hierarchy(self, output_mapping: Dict[str, Any]) -> List[str]:
        """生成分类层次"""
        hierarchy = []

        if 'category' in output_mapping:
            category = output_mapping['category']

            # 构建层次结构
            if '柜' in category:
                hierarchy.append('家具')
                hierarchy.append('柜体')

                if '地柜' in category:
                    hierarchy.append('地柜')
                elif '吊柜' in category:
                    hierarchy.append('吊柜')
                elif '高柜' in category:
                    hierarchy.append('高柜')
                else:
                    hierarchy.append(category)

        return hierarchy

    def _prepare_text_for_embedding(self, input_pattern: str, output_mapping: Dict[str, Any], context_data: Dict[str, Any] = None) -> str:
        """准备用于嵌入的文本"""
        text_parts = [input_pattern]

        # 添加输出映射信息
        if 'standardized_code' in output_mapping:
            text_parts.append(output_mapping['standardized_code'])

        if 'category' in output_mapping:
            text_parts.append(output_mapping['category'])

        if 'brand' in output_mapping:
            text_parts.append(output_mapping['brand'])

        # 添加上下文信息
        if context_data:
            if 'original_description' in context_data:
                text_parts.append(context_data['original_description'])

        return ' '.join(text_parts)

    def _semantic_search(self, query: str, top_k: int) -> List[Dict[str, Any]]:
        """语义搜索"""
        try:
            # 生成查询向量
            query_embedding = self.embedding_service.generate_embedding(query)

            # 获取所有有向量的条目
            entries_with_vectors = self.knowledge_base.entries.filter(
                embedding_vector__isnull=False
            ).values('id', 'input_pattern', 'output_mapping', 'confidence_score', 'embedding_vector')

            results = []

            for entry in entries_with_vectors:
                try:
                    # 计算相似度
                    entry_vector = np.array(entry['embedding_vector'])
                    similarity = self.vector_search_service.cosine_similarity(query_embedding, entry_vector)

                    results.append({
                        'entry_id': entry['id'],
                        'input_pattern': entry['input_pattern'],
                        'output_mapping': entry['output_mapping'],
                        'confidence_score': entry['confidence_score'],
                        'similarity_score': similarity,
                        'search_type': 'semantic'
                    })

                except Exception as e:
                    logger.error(f"计算相似度失败: {entry['id']}, 错误: {str(e)}")

            # 按相似度排序
            results.sort(key=lambda x: x['similarity_score'], reverse=True)

            return results[:top_k]

        except Exception as e:
            logger.error(f"语义搜索失败: {str(e)}")
            return []

    def _keyword_search(self, query: str, top_k: int) -> List[Dict[str, Any]]:
        """关键词搜索"""
        try:
            # 简单的关键词匹配
            entries = self.knowledge_base.entries.filter(
                input_pattern__icontains=query
            ).values('id', 'input_pattern', 'output_mapping', 'confidence_score')[:top_k]

            results = []
            for entry in entries:
                results.append({
                    'entry_id': entry['id'],
                    'input_pattern': entry['input_pattern'],
                    'output_mapping': entry['output_mapping'],
                    'confidence_score': entry['confidence_score'],
                    'similarity_score': 0.8,  # 关键词匹配的固定分数
                    'search_type': 'keyword'
                })

            return results

        except Exception as e:
            logger.error(f"关键词搜索失败: {str(e)}")
            return []

    def _deduplicate_and_rank_results(self, results: List[Dict[str, Any]], min_confidence: float) -> List[Dict[str, Any]]:
        """去重和排序结果"""
        # 按entry_id去重
        seen_ids = set()
        unique_results = []

        for result in results:
            entry_id = result['entry_id']
            if entry_id not in seen_ids and result['confidence_score'] >= min_confidence:
                seen_ids.add(entry_id)
                unique_results.append(result)

        # 综合排序：相似度 * 置信度
        unique_results.sort(
            key=lambda x: x['similarity_score'] * x['confidence_score'],
            reverse=True
        )

        return unique_results

    def _process_user_feedback(self, entry: KnowledgeEntry, feedback: str, success: bool):
        """处理用户反馈"""
        # 这里可以实现更复杂的反馈处理逻辑
        # 比如调整置信度、更新语义标签等

        if not success and '错误' in feedback:
            # 降低置信度
            entry.confidence_score *= 0.9
            entry.save(update_fields=['confidence_score'])

    def _cleanup_low_quality_entries(self) -> int:
        """清理低质量条目"""
        # 删除成功率过低的条目
        low_quality_entries = self.knowledge_base.entries.filter(
            success_rate__lt=0.3,
            usage_count__gte=10  # 至少使用过10次
        )

        count = low_quality_entries.count()
        low_quality_entries.delete()

        return count

    def _merge_duplicate_entries(self) -> int:
        """合并重复条目"""
        # 简单的重复检测：相同的input_pattern
        merged_count = 0

        # 获取所有input_pattern的分组
        from django.db.models import Count

        duplicates = self.knowledge_base.entries.values('input_pattern').annotate(
            count=Count('id')
        ).filter(count__gt=1)

        for duplicate in duplicates:
            pattern = duplicate['input_pattern']
            entries = self.knowledge_base.entries.filter(input_pattern=pattern).order_by('-confidence_score', '-usage_count')

            if entries.count() > 1:
                # 保留最好的一个，删除其他的
                best_entry = entries.first()
                others = entries[1:]

                # 合并统计信息
                total_usage = sum(e.usage_count for e in others) + best_entry.usage_count
                avg_success_rate = sum(e.success_rate * e.usage_count for e in entries) / total_usage if total_usage > 0 else best_entry.success_rate

                best_entry.usage_count = total_usage
                best_entry.success_rate = avg_success_rate
                best_entry.save()

                # 删除其他条目
                others.delete()
                merged_count += len(others)

        return merged_count

    def _build_vector_index(self):
        """构建向量索引"""
        logger.info("开始构建向量索引...")

        # 为没有向量的条目生成向量
        entries_without_vectors = self.knowledge_base.entries.filter(
            embedding_vector__isnull=True
        )

        for entry in entries_without_vectors:
            try:
                text = self._prepare_text_for_embedding(
                    entry.input_pattern,
                    entry.output_mapping,
                    entry.context_data
                )

                embedding_vector = self.embedding_service.generate_embedding(text)

                entry.embedding_vector = embedding_vector
                entry.embedding_model = self.knowledge_base.embedding_model
                entry.save(update_fields=['embedding_vector', 'embedding_model'])

            except Exception as e:
                logger.error(f"生成向量失败: 条目{entry.id}, 错误: {str(e)}")

        logger.info("向量索引构建完成")

    def _rebuild_vector_index(self):
        """重建向量索引"""
        logger.info("开始重建向量索引...")

        # 清空所有向量
        self.knowledge_base.entries.update(embedding_vector=None)

        # 重新构建
        self._build_vector_index()

    def _update_knowledge_base_stats(self):
        """更新知识库统计信息"""
        total_entries = self.knowledge_base.entries.count()

        if total_entries > 0:
            # 计算平均质量分数
            avg_confidence = self.knowledge_base.entries.aggregate(
                avg_confidence=models.Avg('confidence_score')
            )['avg_confidence'] or 0.0

            avg_success_rate = self.knowledge_base.entries.aggregate(
                avg_success_rate=models.Avg('success_rate')
            )['avg_success_rate'] or 0.0

            # 综合质量分数
            quality_score = (avg_confidence * 0.6 + avg_success_rate * 0.4) * 100
        else:
            quality_score = 0.0

        self.knowledge_base.total_entries = total_entries
        self.knowledge_base.quality_score = quality_score
        self.knowledge_base.save(update_fields=['total_entries', 'quality_score'])


# 导入Django模型用于聚合查询
from django.db import models
