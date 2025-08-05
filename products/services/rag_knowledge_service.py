"""
RAG知识库服务

提供知识库的构建、维护、检索和更新功能
创建日期：2025-07-28
"""

import logging
import json
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from django.db import transaction, models
from django.utils import timezone
from django.contrib.auth.models import User
from django.core.cache import cache

from products.models import KnowledgeBase, KnowledgeEntry, CodeMappingRule
from products.services.embedding_service import EmbeddingService
from products.services.vector_search_service import VectorSearchService
from products.services.enhanced_embedding_service import EnhancedEmbeddingService
from products.services.enhanced_vector_search_service import EnhancedVectorSearchService
from products.services.structured_data_service import StructuredDataService
from products.services.semantic_tag_manager import SemanticTagManager
from products.services.robustness_enhancement_service import RobustnessEnhancementService

logger = logging.getLogger(__name__)


class RAGKnowledgeService:
    """RAG知识库服务类"""
    
    def __init__(self, knowledge_base_name: str = 'product_code_kb', use_enhanced: bool = True):
        self.knowledge_base_name = knowledge_base_name
        self.use_enhanced = use_enhanced

        # 选择使用增强版还是基础版服务
        if use_enhanced:
            self.embedding_service = EnhancedEmbeddingService()
            self.vector_search_service = EnhancedVectorSearchService(knowledge_base_name)
            self.structured_data_service = StructuredDataService()
            self.semantic_tag_manager = SemanticTagManager(knowledge_base_name)
            self.robustness_service = RobustnessEnhancementService(knowledge_base_name)
        else:
            self.embedding_service = EmbeddingService()
            self.vector_search_service = VectorSearchService()
            self.structured_data_service = None
            self.semantic_tag_manager = None
            self.robustness_service = None

        self._knowledge_base = None

        logger.info(f"RAG知识服务初始化完成 - 增强模式: {use_enhanced}")
    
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
                embedding_text = self._prepare_text_for_embedding(input_pattern, output_mapping, context_data)

                if self.use_enhanced:
                    # 使用增强版嵌入服务
                    product_code = output_mapping.get('产品编码', output_mapping.get('standardized_code', output_mapping.get('code')))
                    embedding_vector = self.embedding_service.generate_product_embedding(
                        embedding_text,
                        product_code,
                        output_mapping
                    )
                else:
                    # 使用基础嵌入服务
                    embedding_vector = self.embedding_service.generate_embedding(embedding_text)
                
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
    
    def submit_learning_feedback(self,
                               review_id: int,
                               corrected_data: Dict[str, Any],
                               user: User) -> Dict[str, Any]:
        """
        提交学习反馈到RAG数据库

        Args:
            review_id: 审核ID
            corrected_data: 纠正后的数据
            user: 审核用户

        Returns:
            提交结果
        """
        try:
            from products.models import ReviewQueue, LearningFeedback

            # 获取审核记录
            review = ReviewQueue.objects.select_related(
                'row_data', 'row_data__task'
            ).get(id=review_id)

            # 构建学习数据
            learning_data = self._build_learning_data(review, corrected_data, user)

            # 获取或创建映射规则
            mapping_rule = self._get_or_create_mapping_rule(review, corrected_data)

            # 创建学习反馈记录
            feedback = LearningFeedback.objects.create(
                mapping_rule=mapping_rule,
                feedback_type='correction',
                user=user,
                comments=f"审核ID {review_id} 的纠正反馈",
                suggested_correction=corrected_data
            )

            # 更新知识库
            knowledge_result = self._update_knowledge_base_with_feedback(learning_data)

            # 更新向量索引
            if self.use_enhanced:
                vector_result = self._update_vector_index_with_feedback(learning_data)
            else:
                vector_result = {'success': True, 'message': '向量索引未启用'}

            # 计算学习价值
            learning_value = self._calculate_learning_quality(learning_data)

            result = {
                'success': True,
                'feedback_id': feedback.id,
                'learning_value': learning_value,
                'knowledge_update': knowledge_result,
                'vector_update': vector_result,
                'submitted_at': feedback.created_at.isoformat()
            }

            logger.info(f"RAG学习反馈提交成功: 审核ID {review_id}, 反馈ID {feedback.id}")

            return result

        except Exception as e:
            logger.error(f"RAG学习反馈提交失败: {e}")
            return {
                'success': False,
                'error': str(e),
                'review_id': review_id
            }

    def _get_or_create_mapping_rule(self, review: 'ReviewQueue', corrected_data: Dict[str, Any]) -> 'CodeMappingRule':
        """获取或创建映射规则"""
        try:
            from products.models import CodeMappingRule

            # 从审核数据中提取产品编码
            product_code = corrected_data.get('产品编码') or review.row_data.raw_data.get('产品编码', '')

            # 尝试找到现有的映射规则
            existing_rule = CodeMappingRule.objects.filter(
                input_pattern__icontains=product_code[:10] if product_code else 'unknown'
            ).first()

            if existing_rule:
                return existing_rule

            # 创建新的映射规则
            rule = CodeMappingRule.objects.create(
                input_pattern=product_code or 'unknown_pattern',
                output_mapping=corrected_data,
                confidence=0.8,
                source='learned',
                metadata={
                    'created_from_review': review.id,
                    'created_at': review.created_at.isoformat(),
                    'reviewer': review.assigned_to.username if review.assigned_to else 'system'
                }
            )

            return rule

        except Exception as e:
            logger.error(f"创建映射规则失败: {e}")
            # 返回一个默认规则，避免创建LearningFeedback失败
            from products.models import CodeMappingRule
            rule, created = CodeMappingRule.objects.get_or_create(
                input_pattern='default_fallback',
                defaults={
                    'output_mapping': {},
                    'confidence': 0.5,
                    'source': 'fallback'
                }
            )
            return rule

    def _build_learning_data(self,
                           review: 'ReviewQueue',
                           corrected_data: Dict[str, Any],
                           user: User) -> Dict[str, Any]:
        """构建学习数据"""
        original_data = review.row_data.raw_data
        ai_analysis = review.ai_summary

        learning_data = {
            'correction_records': [],
            'pattern_improvements': [],
            'context_data': {},
            'quality_metrics': {}
        }

        # 构建纠正记录
        for field, corrected_value in corrected_data.items():
            ai_value = ai_analysis.get(field, '')
            original_value = original_data.get(field, '')

            if corrected_value != ai_value:
                learning_data['correction_records'].append({
                    'field': field,
                    'original_value': original_value,
                    'ai_value': ai_value,
                    'corrected_value': corrected_value,
                    'correction_type': self._classify_correction_type(field, ai_value, corrected_value),
                    'confidence_improvement': self._estimate_confidence_improvement(field, ai_value, corrected_value)
                })

        # 识别模式改进
        learning_data['pattern_improvements'] = self._identify_pattern_improvements(
            original_data, ai_analysis, corrected_data
        )

        # 构建上下文数据
        learning_data['context_data'] = {
            'product_series': corrected_data.get('产品系列') or ai_analysis.get('产品系列', ''),
            'product_type': corrected_data.get('类型代码') or ai_analysis.get('类型代码', ''),
            'code_pattern': self._extract_code_pattern(corrected_data.get('产品编码') or ai_analysis.get('产品编码', '')),
            'dimension_pattern': self._extract_dimension_pattern(corrected_data, ai_analysis, original_data)
        }

        # 计算质量指标
        learning_data['quality_metrics'] = {
            'correction_count': len(learning_data['correction_records']),
            'pattern_count': len(learning_data['pattern_improvements']),
            'data_completeness': self._calculate_data_completeness(corrected_data),
            'correction_accuracy': self._estimate_correction_accuracy(learning_data['correction_records'])
        }

        return learning_data

    def _calculate_learning_quality(self, learning_data: Dict[str, Any]) -> float:
        """计算学习质量分数"""
        metrics = learning_data.get('quality_metrics', {})

        # 基础分数
        base_score = 0.5

        # 纠正数量加分
        correction_bonus = min(metrics.get('correction_count', 0) * 0.1, 0.3)

        # 模式改进加分
        pattern_bonus = min(metrics.get('pattern_count', 0) * 0.15, 0.2)

        # 数据完整性加分
        completeness_bonus = metrics.get('data_completeness', 0) * 0.2

        # 纠正准确性加分
        accuracy_bonus = metrics.get('correction_accuracy', 0) * 0.3

        total_score = base_score + correction_bonus + pattern_bonus + completeness_bonus + accuracy_bonus

        return min(total_score, 1.0)

    def search_knowledge(self,
                        query: str,
                        top_k: int = 5,
                        min_confidence: float = 0.6,
                        use_semantic_search: bool = True,
                        use_hybrid_search: bool = True) -> List[Dict[str, Any]]:
        """
        搜索知识库 - 增强版混合检索策略

        实现多路召回机制：
        1. 精确code匹配（最高优先级）
        2. 语义相似度搜索
        3. 关键词搜索
        4. 元数据过滤搜索

        Args:
            query: 查询文本
            top_k: 返回结果数量
            min_confidence: 最小置信度
            use_semantic_search: 是否使用语义搜索
            use_hybrid_search: 是否使用混合检索策略

        Returns:
            搜索结果列表
        """
        try:
            if self.use_enhanced:
                # 使用增强版向量搜索
                return self.vector_search_service.multi_aspect_search(
                    query=query,
                    query_type='auto',
                    top_k=top_k,
                    enable_reranking=True
                )
            elif use_hybrid_search:
                return self._hybrid_search(query, top_k, min_confidence, use_semantic_search)
            else:
                # 原有的简单搜索逻辑
                return self._simple_search(query, top_k, min_confidence, use_semantic_search)
        except Exception as e:
            logger.error(f"知识库搜索失败: {e}")
            return []

    def _classify_correction_type(self, field: str, ai_value: str, corrected_value: str) -> str:
        """分类纠正类型"""
        if not ai_value and corrected_value:
            return 'addition'
        elif ai_value and not corrected_value:
            return 'removal'
        elif ai_value != corrected_value:
            return 'modification'
        else:
            return 'no_change'

    def _estimate_confidence_improvement(self, field: str, ai_value: str, corrected_value: str) -> float:
        """估算置信度改进"""
        # 简化的置信度改进估算
        if field in ['产品编码', '产品系列']:
            return 0.2  # 关键字段改进较大
        elif field in ['类型代码', '产品名称']:
            return 0.15
        else:
            return 0.1

    def _identify_pattern_improvements(self,
                                     original_data: Dict,
                                     ai_analysis: Dict,
                                     corrected_data: Dict) -> List[Dict[str, Any]]:
        """识别模式改进"""
        improvements = []

        # 编码解析模式改进
        if '产品编码' in corrected_data:
            improvements.append({
                'type': 'code_parsing',
                'description': '编码解析规则优化',
                'impact_estimate': 12
            })

        # 尺寸提取模式改进
        dimension_fields = ['宽度', '高度', '深度']
        if any(field in corrected_data for field in dimension_fields):
            improvements.append({
                'type': 'dimension_extraction',
                'description': '尺寸信息提取准确性提升',
                'impact_estimate': 8
            })

        return improvements

    def _extract_code_pattern(self, code: str) -> str:
        """提取编码模式"""
        if not code:
            return ''

        import re
        # 移除数字，保留字母和分隔符模式
        pattern = re.sub(r'\d+', 'X', code)
        return pattern

    def _extract_dimension_pattern(self,
                                 corrected_data: Dict,
                                 ai_analysis: Dict,
                                 original_data: Dict) -> Dict[str, Any]:
        """提取尺寸模式"""
        pattern = {}

        for source in [corrected_data, ai_analysis, original_data]:
            for dim in ['宽度', '高度', '深度']:
                if dim in source and dim not in pattern:
                    try:
                        pattern[dim] = float(source[dim])
                    except (ValueError, TypeError):
                        pass

        return pattern

    def _calculate_data_completeness(self, data: Dict[str, Any]) -> float:
        """计算数据完整性"""
        required_fields = ['产品名称', '产品编码', '产品系列', '类型代码']
        completed_fields = sum(1 for field in required_fields if data.get(field))

        return completed_fields / len(required_fields)

    def _estimate_correction_accuracy(self, correction_records: List[Dict]) -> float:
        """估算纠正准确性"""
        if not correction_records:
            return 1.0

        # 简化的准确性估算
        accuracy_scores = []
        for record in correction_records:
            if record['correction_type'] == 'modification':
                accuracy_scores.append(0.9)
            elif record['correction_type'] == 'addition':
                accuracy_scores.append(0.95)
            else:
                accuracy_scores.append(0.8)

        return sum(accuracy_scores) / len(accuracy_scores)

    def _update_knowledge_base_with_feedback(self, learning_data: Dict[str, Any]) -> Dict[str, Any]:
        """使用反馈更新知识库"""
        try:
            from products.models import KnowledgeEntry

            # 为每个纠正记录创建知识条目
            created_entries = []

            for record in learning_data.get('correction_records', []):
                entry = KnowledgeEntry.objects.create(
                    knowledge_base=self.knowledge_base,
                    entry_type='user_correction',
                    content=f"字段 {record['field']}: {record['ai_value']} -> {record['corrected_value']}",
                    metadata={
                        'field': record['field'],
                        'correction_type': record['correction_type'],
                        'confidence_improvement': record['confidence_improvement'],
                        'context': learning_data.get('context_data', {})
                    },
                    quality_score=0.9,  # 用户纠正的质量分数较高
                    source='user_feedback'
                )
                created_entries.append(entry.id)

            return {
                'success': True,
                'entries_created': len(created_entries),
                'entry_ids': created_entries
            }

        except Exception as e:
            logger.error(f"更新知识库失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def _update_vector_index_with_feedback(self, learning_data: Dict[str, Any]) -> Dict[str, Any]:
        """使用反馈更新向量索引"""
        try:
            if not self.use_enhanced:
                return {'success': True, 'message': '向量索引未启用'}

            # 构建向量化文本
            vectorization_texts = []

            for record in learning_data.get('correction_records', []):
                text = f"{record['field']} {record['corrected_value']} {learning_data.get('context_data', {}).get('product_series', '')}"
                vectorization_texts.append(text)

            # 更新向量索引
            if vectorization_texts:
                update_result = self.vector_search_service.add_documents(
                    texts=vectorization_texts,
                    metadatas=[learning_data.get('context_data', {})] * len(vectorization_texts)
                )

                return {
                    'success': True,
                    'vectors_added': len(vectorization_texts),
                    'update_result': update_result
                }
            else:
                return {
                    'success': True,
                    'vectors_added': 0,
                    'message': '无需更新向量'
                }

        except Exception as e:
            logger.error(f"更新向量索引失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }

        except Exception as e:
            logger.error(f"搜索知识库失败: {str(e)}")
            return []

    def _hybrid_search(self, query: str, top_k: int, min_confidence: float, use_semantic_search: bool) -> List[Dict[str, Any]]:
        """
        混合检索策略实现

        多路召回 + 融合排序
        """
        all_results = []

        # 第一路：精确code匹配（最高权重）
        code_results = self._exact_code_search(query, top_k)
        for result in code_results:
            result['search_type'] = 'exact_code'
            result['base_score'] = result.get('score', 1.0)
            result['weighted_score'] = result['base_score'] * 2.0  # code匹配权重最高
        all_results.extend(code_results)

        # 第二路：语义相似度搜索
        if use_semantic_search:
            semantic_results = self._semantic_search(query, top_k * 2)
            for result in semantic_results:
                result['search_type'] = 'semantic'
                result['base_score'] = result.get('score', 0.0)
                result['weighted_score'] = result['base_score'] * 1.5  # 语义搜索权重较高
            all_results.extend(semantic_results)

        # 第三路：关键词搜索
        keyword_results = self._keyword_search(query, top_k)
        for result in keyword_results:
            result['search_type'] = 'keyword'
            result['base_score'] = result.get('score', 0.0)
            result['weighted_score'] = result['base_score'] * 1.0  # 关键词搜索基础权重
        all_results.extend(keyword_results)

        # 第四路：元数据过滤搜索
        metadata_results = self._metadata_search(query, top_k)
        for result in metadata_results:
            result['search_type'] = 'metadata'
            result['base_score'] = result.get('score', 0.0)
            result['weighted_score'] = result['base_score'] * 0.8  # 元数据搜索权重较低
        all_results.extend(metadata_results)

        # 去重和融合排序
        unique_results = self._deduplicate_and_rank_results_hybrid(all_results, min_confidence)

        # 返回前top_k个结果
        return unique_results[:top_k]

    def _simple_search(self, query: str, top_k: int, min_confidence: float, use_semantic_search: bool) -> List[Dict[str, Any]]:
        """
        简单搜索策略（原有逻辑）
        """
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
        """
        生成语义标签 - 增强版，支持完整产品数据的标签提取

        基于"整行数据作为整体"策略，从完整的产品信息中提取丰富的语义标签
        """
        tags = []

        try:
            # 1. 从产品编码提取标签
            product_code = output_mapping.get('产品编码', output_mapping.get('standardized_code', output_mapping.get('code', '')))
            if product_code:
                tags.append(f'编码_{product_code[:3]}')  # 编码前缀

                # 检测编码模式
                if '-' in product_code:
                    tags.append('标准编码格式')
                if any(char.isdigit() for char in product_code):
                    tags.append('包含数字编码')
                if 'L/R' in product_code.upper():
                    tags.append('左右开门')

            # 2. 从产品描述提取标签
            product_desc = output_mapping.get('产品描述', output_mapping.get('description', ''))
            if product_desc:
                # 柜体类型标签
                if '底柜' in product_desc or '地柜' in product_desc:
                    tags.append('底柜类型')
                elif '墙柜' in product_desc or '吊柜' in product_desc:
                    tags.append('墙柜类型')
                elif '高柜' in product_desc:
                    tags.append('高柜类型')

                # 门板类型标签
                if '单门' in product_desc:
                    tags.append('单门设计')
                elif '双门' in product_desc:
                    tags.append('双门设计')

                # 功能特征标签
                if '抽屉' in product_desc:
                    tags.append('带抽屉')
                if '隔板' in product_desc:
                    tags.append('带隔板')

            # 3. 从尺寸信息提取标签
            width = output_mapping.get('宽度', output_mapping.get('width'))
            height = output_mapping.get('高度', output_mapping.get('height'))
            depth = output_mapping.get('深度', output_mapping.get('depth'))

            if any([width, height, depth]):
                tags.append('有尺寸规格')

                # 尺寸范围标签
                if width:
                    if width <= 30:
                        tags.append('窄宽度')
                    elif width <= 60:
                        tags.append('标准宽度')
                    else:
                        tags.append('宽幅设计')

                if height:
                    if height <= 50:
                        tags.append('低高度')
                    elif height <= 80:
                        tags.append('标准高度')
                    else:
                        tags.append('高身设计')

            # 4. 从品牌和系列提取标签
            brand = output_mapping.get('品牌', output_mapping.get('brand', ''))
            series = output_mapping.get('系列', output_mapping.get('series', ''))

            if brand:
                tags.append(f'品牌_{brand}')
                if 'ROYANA' in brand.upper():
                    tags.append('ROYANA品牌')

            if series:
                tags.append(f'系列_{series}')
                # 常见系列标签
                series_upper = series.upper()
                if 'NOVO' in series_upper:
                    tags.append('NOVO系列')
                elif 'LUNA' in series_upper:
                    tags.append('LUNA系列')
                elif 'HERITAGE' in series_upper:
                    tags.append('HERITAGE系列')

            # 5. 从价格信息提取标签
            has_price = False
            price_levels = ['Ⅰ', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ', 'I', 'II', 'III', 'IV', 'V']
            for level in price_levels:
                price_key_variants = [f'价格等级{level}', f'等级{level}', f'price_level_{level}']
                for key in price_key_variants:
                    price = output_mapping.get(key)
                    if price and (isinstance(price, (int, float)) and price > 0):
                        has_price = True
                        break
                if has_price:
                    break

            if has_price:
                tags.append('有价格信息')

            # 6. 从配置信息提取标签
            door_direction = output_mapping.get('门板方向', output_mapping.get('door_direction', ''))
            if door_direction:
                tags.append(f'开门_{door_direction}')

            config_code = output_mapping.get('配置代码', output_mapping.get('config_code', ''))
            if config_code and config_code != '-':
                tags.append('有配置代码')

            # 7. 从输入模式提取标签（保留原有逻辑）
            if input_pattern:
                if 'W' in input_pattern and 'H' in input_pattern:
                    tags.append('尺寸规格模式')
                if 'ROYANA' in input_pattern.upper():
                    tags.append('ROYANA编码')

            # 8. 数据完整性标签
            required_fields = ['产品编码', '产品描述', '宽度', '高度', '深度']
            complete_fields = sum(1 for field in required_fields if output_mapping.get(field))

            if complete_fields >= 4:
                tags.append('数据完整')
            elif complete_fields >= 2:
                tags.append('数据部分完整')
            else:
                tags.append('数据不完整')

            return list(set(tags))  # 去重

        except Exception as e:
            logger.error(f"生成语义标签失败: {str(e)}")
            # 降级处理：返回基础标签
            basic_tags = []
            if output_mapping.get('brand'):
                basic_tags.append(f"品牌_{output_mapping['brand']}")
            if output_mapping.get('category'):
                basic_tags.append(f"分类_{output_mapping['category']}")
            return basic_tags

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
        """
        为嵌入生成准备文本 - 实现"整行数据作为整体"的策略

        将完整的产品行数据作为一个语义单元进行处理，同时强化code字段的权重

        Args:
            input_pattern: 输入模式
            output_mapping: 输出映射（包含完整的产品信息）
            context_data: 上下文数据

        Returns:
            用于生成嵌入的完整语义单元文本
        """
        try:
            # 构建完整的产品语义单元
            text_parts = []

            # 1. 产品核心信息（最重要的语义信息）
            if output_mapping:
                # 提取产品描述和编码作为核心标识
                product_desc = output_mapping.get('产品描述', output_mapping.get('description', ''))
                product_code = output_mapping.get('产品编码', output_mapping.get('standardized_code', output_mapping.get('code', '')))

                if product_desc and product_code:
                    # 强化code字段：重复code以增加权重
                    text_parts.append(f"产品: {product_desc} [编码: {product_code}] [CODE: {product_code}]")
                elif product_desc:
                    text_parts.append(f"产品: {product_desc}")
                elif product_code:
                    # 强化code字段：重复code以增加权重
                    text_parts.append(f"编码: {product_code} [CODE: {product_code}]")

            # 2. 完整的产品规格信息
            if output_mapping:
                spec_parts = []

                # 尺寸信息
                width = output_mapping.get('宽度', output_mapping.get('width'))
                height = output_mapping.get('高度', output_mapping.get('height'))
                depth = output_mapping.get('深度', output_mapping.get('depth'))
                if any([width, height, depth]):
                    dimensions = []
                    if width: dimensions.append(f"宽{width}cm")
                    if height: dimensions.append(f"高{height}cm")
                    if depth: dimensions.append(f"深{depth}cm")
                    spec_parts.append(f"尺寸: {' '.join(dimensions)}")

                # 系列和类型
                series = output_mapping.get('系列', output_mapping.get('series'))
                cabinet_type = output_mapping.get('柜体类型', output_mapping.get('cabinet_type', output_mapping.get('category')))
                brand = output_mapping.get('品牌', output_mapping.get('brand'))

                if series: spec_parts.append(f"系列: {series}")
                if cabinet_type: spec_parts.append(f"类型: {cabinet_type}")
                if brand: spec_parts.append(f"品牌: {brand}")

                # 配置信息
                door_direction = output_mapping.get('门板方向', output_mapping.get('door_direction'))
                config_code = output_mapping.get('配置代码', output_mapping.get('config_code'))
                if door_direction: spec_parts.append(f"开门: {door_direction}")
                if config_code: spec_parts.append(f"配置: {config_code}")

                if spec_parts:
                    text_parts.append(f"规格: {'; '.join(spec_parts)}")

            # 3. 价格等级信息（强化code的上下文）
            if output_mapping:
                price_parts = []
                # 支持多种价格字段格式
                price_levels = ['Ⅰ', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ', 'I', 'II', 'III', 'IV', 'V']
                for level in price_levels:
                    price_key_variants = [
                        f'价格等级{level}', f'等级{level}', f'price_level_{level}',
                        f'level_{level}', f'price_{level}'
                    ]
                    price = None
                    for key in price_key_variants:
                        price = output_mapping.get(key)
                        if price and (isinstance(price, (int, float)) and price > 0):
                            break

                    if price and price > 0:
                        price_parts.append(f"{level}级:{price}元")

                if price_parts:
                    text_parts.append(f"价格: {'; '.join(price_parts)}")

            # 4. 备注和特殊说明
            remarks = output_mapping.get('备注', output_mapping.get('remarks')) if output_mapping else None
            if remarks:
                text_parts.append(f"备注: {remarks}")

            # 5. 原始输入模式（用于模式匹配）
            if input_pattern and input_pattern not in str(text_parts):
                text_parts.append(f"原始: {input_pattern}")

            # 6. 上下文数据（辅助信息）
            if context_data:
                context_text = []
                for key, value in context_data.items():
                    if isinstance(value, (str, int, float)) and value:
                        context_text.append(f"{key}:{value}")

                if context_text:
                    text_parts.append(f"上下文: {'; '.join(context_text)}")

            # 构建完整的语义单元文本
            full_text = " | ".join(text_parts)

            # 记录日志用于调试
            logger.debug(f"构建产品语义单元: {full_text[:200]}...")

            return full_text

        except Exception as e:
            logger.error(f"准备嵌入文本失败: {str(e)}")
            # 降级处理：返回基础信息
            fallback_parts = []
            if input_pattern:
                fallback_parts.append(input_pattern)
            if output_mapping and output_mapping.get('产品编码'):
                code = output_mapping['产品编码']
                fallback_parts.append(f"CODE: {code}")
            return " | ".join(fallback_parts) if fallback_parts else ""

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

    def _exact_code_search(self, query: str, top_k: int) -> List[Dict[str, Any]]:
        """
        精确code匹配搜索 - 最高优先级

        专门针对产品编码进行精确匹配和模糊匹配
        """
        try:
            results = []

            # 提取可能的产品编码
            potential_codes = self._extract_potential_codes(query)

            if not potential_codes:
                return results

            # 对每个可能的编码进行搜索
            for code in potential_codes:
                # 精确匹配
                exact_matches = self.knowledge_base.entries.filter(
                    models.Q(input_pattern__icontains=code) |
                    models.Q(output_mapping__产品编码__icontains=code) |
                    models.Q(output_mapping__standardized_code__icontains=code) |
                    models.Q(output_mapping__code__icontains=code)
                ).values('id', 'input_pattern', 'output_mapping', 'confidence_score', 'semantic_tags')

                for entry in exact_matches:
                    # 计算匹配分数
                    score = self._calculate_code_match_score(code, entry)

                    result = {
                        'id': entry['id'],
                        'input_pattern': entry['input_pattern'],
                        'output_mapping': entry['output_mapping'],
                        'confidence_score': entry['confidence_score'],
                        'semantic_tags': entry['semantic_tags'],
                        'score': score,
                        'match_type': 'exact_code',
                        'matched_code': code
                    }
                    results.append(result)

            # 按分数排序
            results.sort(key=lambda x: x['score'], reverse=True)

            return results[:top_k]

        except Exception as e:
            logger.error(f"精确code搜索失败: {str(e)}")
            return []

    def _metadata_search(self, query: str, top_k: int) -> List[Dict[str, Any]]:
        """
        元数据过滤搜索

        基于语义标签、分类层次等元数据进行搜索
        """
        try:
            results = []

            # 提取查询中的元数据信息
            metadata_filters = self._extract_metadata_filters(query)

            if not metadata_filters:
                return results

            # 构建查询条件
            query_conditions = models.Q()

            # 品牌过滤
            if 'brand' in metadata_filters:
                brand = metadata_filters['brand']
                query_conditions |= models.Q(semantic_tags__contains=[f'品牌_{brand}'])
                query_conditions |= models.Q(output_mapping__brand__icontains=brand)
                query_conditions |= models.Q(output_mapping__品牌__icontains=brand)

            # 系列过滤
            if 'series' in metadata_filters:
                series = metadata_filters['series']
                query_conditions |= models.Q(semantic_tags__contains=[f'系列_{series}'])
                query_conditions |= models.Q(output_mapping__series__icontains=series)
                query_conditions |= models.Q(output_mapping__系列__icontains=series)

            # 柜体类型过滤
            if 'cabinet_type' in metadata_filters:
                cabinet_type = metadata_filters['cabinet_type']
                query_conditions |= models.Q(semantic_tags__contains=[f'{cabinet_type}类型'])
                query_conditions |= models.Q(output_mapping__category__icontains=cabinet_type)
                query_conditions |= models.Q(output_mapping__柜体类型__icontains=cabinet_type)

            # 尺寸范围过滤
            if 'size_range' in metadata_filters:
                size_range = metadata_filters['size_range']
                for size_tag in size_range:
                    query_conditions |= models.Q(semantic_tags__contains=[size_tag])

            # 执行查询
            if query_conditions:
                entries = self.knowledge_base.entries.filter(query_conditions).values(
                    'id', 'input_pattern', 'output_mapping', 'confidence_score', 'semantic_tags'
                )

                for entry in entries:
                    # 计算元数据匹配分数
                    score = self._calculate_metadata_match_score(metadata_filters, entry)

                    result = {
                        'id': entry['id'],
                        'input_pattern': entry['input_pattern'],
                        'output_mapping': entry['output_mapping'],
                        'confidence_score': entry['confidence_score'],
                        'semantic_tags': entry['semantic_tags'],
                        'score': score,
                        'match_type': 'metadata',
                        'matched_filters': metadata_filters
                    }
                    results.append(result)

            # 按分数排序
            results.sort(key=lambda x: x['score'], reverse=True)

            return results[:top_k]

        except Exception as e:
            logger.error(f"元数据搜索失败: {str(e)}")
            return []

    def _extract_potential_codes(self, query: str) -> List[str]:
        """
        从查询中提取可能的产品编码
        """
        import re

        codes = []

        # 常见的产品编码模式
        patterns = [
            r'[A-Z]-[A-Z]+\d+-\d+(?:-[LR]/[LR])?',  # N-U30-7256-L/R
            r'[A-Z]+\d+(?:-\d+)*',  # U30-7256
            r'[A-Z]-[A-Z]+\d+',  # N-U30
            r'\b[A-Z]{1,3}\d{2,6}\b',  # 简单编码
        ]

        for pattern in patterns:
            matches = re.findall(pattern, query.upper())
            codes.extend(matches)

        # 去重并保持顺序
        unique_codes = []
        for code in codes:
            if code not in unique_codes:
                unique_codes.append(code)

        return unique_codes

    def _extract_metadata_filters(self, query: str) -> Dict[str, Any]:
        """
        从查询中提取元数据过滤条件
        """
        filters = {}
        query_lower = query.lower()

        # 品牌识别
        brands = ['royana', '罗亚纳', 'novo', 'luna', 'heritage', 'galaxy', 'toscana']
        for brand in brands:
            if brand in query_lower:
                filters['brand'] = brand.upper() if brand.isalpha() else brand
                break

        # 系列识别
        series_keywords = {
            'novo': ['novo', 'n-'],
            'luna': ['luna', 'l-'],
            'heritage': ['heritage', 'h-'],
            'galaxy': ['galaxy', 'g-'],
            'toscana': ['toscana', 't-']
        }

        for series, keywords in series_keywords.items():
            if any(keyword in query_lower for keyword in keywords):
                filters['series'] = series.upper()
                break

        # 柜体类型识别
        cabinet_types = {
            '底柜': ['底柜', '地柜', 'base'],
            '墙柜': ['墙柜', '吊柜', 'wall'],
            '高柜': ['高柜', 'tall']
        }

        for cabinet_type, keywords in cabinet_types.items():
            if any(keyword in query_lower for keyword in keywords):
                filters['cabinet_type'] = cabinet_type
                break

        # 尺寸范围识别
        size_ranges = []
        if any(word in query_lower for word in ['小', '窄', 'narrow']):
            size_ranges.append('窄宽度')
        if any(word in query_lower for word in ['大', '宽', 'wide']):
            size_ranges.append('宽幅设计')
        if any(word in query_lower for word in ['高', 'tall']):
            size_ranges.append('高身设计')
        if any(word in query_lower for word in ['低', 'short']):
            size_ranges.append('低高度')

        if size_ranges:
            filters['size_range'] = size_ranges

        return filters

    def _calculate_code_match_score(self, code: str, entry: Dict[str, Any]) -> float:
        """
        计算code匹配分数
        """
        score = 0.0

        # 检查各个字段中的匹配情况
        input_pattern = entry.get('input_pattern', '')
        output_mapping = entry.get('output_mapping', {})

        # 精确匹配得分最高
        if code in input_pattern:
            score += 1.0

        # 检查output_mapping中的各种code字段
        code_fields = ['产品编码', 'standardized_code', 'code']
        for field in code_fields:
            field_value = output_mapping.get(field, '')
            if isinstance(field_value, str) and code in field_value:
                score += 0.8
                break

        # 部分匹配
        if score == 0:
            # 检查部分匹配
            for field in code_fields:
                field_value = output_mapping.get(field, '')
                if isinstance(field_value, str):
                    # 计算相似度
                    similarity = self._calculate_string_similarity(code, field_value)
                    if similarity > 0.7:
                        score += similarity * 0.6
                        break

        # 结合置信度
        confidence = entry.get('confidence_score', 0.0)
        score = score * 0.8 + confidence * 0.2

        return min(score, 1.0)

    def _calculate_metadata_match_score(self, filters: Dict[str, Any], entry: Dict[str, Any]) -> float:
        """
        计算元数据匹配分数
        """
        score = 0.0
        total_filters = len(filters)

        if total_filters == 0:
            return 0.0

        semantic_tags = entry.get('semantic_tags', [])
        output_mapping = entry.get('output_mapping', {})

        matched_filters = 0

        # 检查每个过滤条件
        for filter_type, filter_value in filters.items():
            if filter_type == 'brand':
                if any(f'品牌_{filter_value}' in tag for tag in semantic_tags):
                    matched_filters += 1
                elif output_mapping.get('brand') == filter_value or output_mapping.get('品牌') == filter_value:
                    matched_filters += 1

            elif filter_type == 'series':
                if any(f'系列_{filter_value}' in tag for tag in semantic_tags):
                    matched_filters += 1
                elif output_mapping.get('series') == filter_value or output_mapping.get('系列') == filter_value:
                    matched_filters += 1

            elif filter_type == 'cabinet_type':
                if any(f'{filter_value}类型' in tag for tag in semantic_tags):
                    matched_filters += 1
                elif filter_value in str(output_mapping.get('category', '')):
                    matched_filters += 1

            elif filter_type == 'size_range':
                if any(size_tag in semantic_tags for size_tag in filter_value):
                    matched_filters += 1

        # 计算匹配比例
        match_ratio = matched_filters / total_filters

        # 结合置信度
        confidence = entry.get('confidence_score', 0.0)
        score = match_ratio * 0.7 + confidence * 0.3

        return score

    def _calculate_string_similarity(self, str1: str, str2: str) -> float:
        """
        计算字符串相似度（简单实现）
        """
        if not str1 or not str2:
            return 0.0

        # 简单的字符匹配相似度
        str1_set = set(str1.lower())
        str2_set = set(str2.lower())

        intersection = len(str1_set & str2_set)
        union = len(str1_set | str2_set)

        return intersection / union if union > 0 else 0.0

    def _deduplicate_and_rank_results_hybrid(self, results: List[Dict[str, Any]], min_confidence: float) -> List[Dict[str, Any]]:
        """
        混合搜索结果去重和融合排序

        使用RRF（Reciprocal Rank Fusion）算法融合不同搜索源的结果
        """
        try:
            # 按搜索类型分组
            results_by_type = {}
            for result in results:
                search_type = result.get('search_type', 'unknown')
                if search_type not in results_by_type:
                    results_by_type[search_type] = []
                results_by_type[search_type].append(result)

            # 对每种搜索类型的结果进行排序
            for search_type, type_results in results_by_type.items():
                type_results.sort(key=lambda x: x.get('weighted_score', 0.0), reverse=True)

            # 收集所有唯一的条目ID
            unique_entries = {}

            # RRF融合算法
            k = 60  # RRF参数

            for search_type, type_results in results_by_type.items():
                for rank, result in enumerate(type_results, 1):
                    entry_id = result['id']

                    if entry_id not in unique_entries:
                        unique_entries[entry_id] = {
                            'entry': result,
                            'rrf_score': 0.0,
                            'search_types': [],
                            'max_weighted_score': 0.0,
                            'confidence_score': result.get('confidence_score', 0.0)
                        }

                    # 计算RRF分数
                    rrf_contribution = 1.0 / (k + rank)
                    unique_entries[entry_id]['rrf_score'] += rrf_contribution
                    unique_entries[entry_id]['search_types'].append(search_type)

                    # 记录最高的加权分数
                    weighted_score = result.get('weighted_score', 0.0)
                    if weighted_score > unique_entries[entry_id]['max_weighted_score']:
                        unique_entries[entry_id]['max_weighted_score'] = weighted_score
                        unique_entries[entry_id]['entry'] = result  # 使用最高分数的结果作为代表

            # 计算最终分数并过滤
            final_results = []

            for entry_id, entry_data in unique_entries.items():
                # 综合分数计算
                rrf_score = entry_data['rrf_score']
                max_weighted_score = entry_data['max_weighted_score']
                confidence_score = entry_data['confidence_score']
                search_diversity = len(set(entry_data['search_types']))  # 搜索类型多样性

                # 最终分数 = RRF分数 * 0.4 + 最高加权分数 * 0.4 + 置信度 * 0.1 + 多样性奖励 * 0.1
                final_score = (
                    rrf_score * 0.4 +
                    max_weighted_score * 0.4 +
                    confidence_score * 0.1 +
                    (search_diversity / 4.0) * 0.1  # 最多4种搜索类型
                )

                # 应用置信度过滤
                if confidence_score >= min_confidence:
                    result = entry_data['entry'].copy()
                    result['final_score'] = final_score
                    result['rrf_score'] = rrf_score
                    result['search_diversity'] = search_diversity
                    result['search_types_matched'] = entry_data['search_types']

                    final_results.append(result)

            # 按最终分数排序
            final_results.sort(key=lambda x: x['final_score'], reverse=True)

            logger.debug(f"混合搜索融合完成: {len(results)} -> {len(final_results)} 个结果")

            return final_results

        except Exception as e:
            logger.error(f"混合结果融合失败: {str(e)}")
            # 降级到简单去重
            return self._deduplicate_and_rank_results(results, min_confidence)

    def add_structured_knowledge(self,
                               input_pattern: str,
                               output_mapping: Dict[str, Any],
                               context_data: Dict[str, Any] = None,
                               use_structured_storage: bool = None) -> Optional[KnowledgeEntry]:
        """
        添加结构化知识条目

        使用结构化数据服务来创建高质量的知识条目

        Args:
            input_pattern: 输入模式
            output_mapping: 输出映射
            context_data: 上下文数据
            use_structured_storage: 是否使用结构化存储（默认跟随增强模式）

        Returns:
            创建的知识条目或None
        """
        try:
            # 决定是否使用结构化存储
            if use_structured_storage is None:
                use_structured_storage = self.use_enhanced

            if use_structured_storage and self.structured_data_service:
                # 使用结构化数据服务
                knowledge_entry = self.structured_data_service.create_structured_knowledge_entry(
                    knowledge_base=self.knowledge_base,
                    input_pattern=input_pattern,
                    raw_output_mapping=output_mapping,
                    context_data=context_data
                )

                if knowledge_entry:
                    # 生成增强的嵌入向量
                    if self.use_enhanced:
                        product_code = output_mapping.get('产品编码', output_mapping.get('standardized_code', output_mapping.get('code')))
                        embedding_text = self._prepare_text_for_embedding(input_pattern, knowledge_entry.output_mapping, context_data)
                        embedding_vector = self.embedding_service.generate_product_embedding(
                            embedding_text,
                            product_code,
                            knowledge_entry.output_mapping
                        )
                    else:
                        embedding_text = self._prepare_text_for_embedding(input_pattern, knowledge_entry.output_mapping, context_data)
                        embedding_vector = self.embedding_service.generate_embedding(embedding_text)

                    # 更新嵌入向量
                    knowledge_entry.embedding_vector = embedding_vector
                    knowledge_entry.save(update_fields=['embedding_vector'])

                    logger.info(f"创建结构化知识条目: {knowledge_entry.id}")
                    return knowledge_entry
                else:
                    logger.warning("结构化数据服务创建知识条目失败，使用基础方法")
                    return self.add_knowledge_entry(input_pattern, output_mapping, context_data)
            else:
                # 使用基础方法
                return self.add_knowledge(input_pattern, output_mapping, context_data)

        except Exception as e:
            logger.error(f"添加结构化知识失败: {str(e)}")
            # 降级到基础方法
            return self.add_knowledge_entry(input_pattern, output_mapping, context_data)

    def optimize_knowledge_base_tags(self) -> Dict[str, Any]:
        """
        优化知识库的语义标签

        Returns:
            优化结果统计
        """
        try:
            if not self.use_enhanced or not self.semantic_tag_manager:
                logger.warning("语义标签优化需要增强模式")
                return {'error': '需要增强模式'}

            # 分析当前标签分布
            tag_analysis = self.semantic_tag_manager.analyze_tag_distribution()

            # 批量优化标签
            optimization_rules = {
                'remove_duplicates': True,
                'add_missing_categories': True,
                'improve_consistency': True
            }

            update_stats = self.semantic_tag_manager.batch_update_tags(optimization_rules)

            # 重新分析优化后的分布
            updated_analysis = self.semantic_tag_manager.analyze_tag_distribution()

            result = {
                'before_optimization': tag_analysis,
                'update_statistics': update_stats,
                'after_optimization': updated_analysis,
                'improvement_metrics': self._calculate_improvement_metrics(tag_analysis, updated_analysis)
            }

            logger.info(f"知识库标签优化完成: {update_stats}")
            return result

        except Exception as e:
            logger.error(f"优化知识库标签失败: {str(e)}")
            return {'error': str(e)}

    def find_knowledge_gaps(self) -> Dict[str, Any]:
        """
        发现知识库中的知识缺口

        Returns:
            知识缺口分析报告
        """
        try:
            if not self.use_enhanced or not self.semantic_tag_manager:
                logger.warning("知识缺口分析需要增强模式")
                return {'error': '需要增强模式'}

            # 分析标签分布
            tag_analysis = self.semantic_tag_manager.analyze_tag_distribution()

            # 识别知识缺口
            gaps = {
                'underrepresented_categories': [],
                'missing_tag_combinations': [],
                'low_quality_entries': [],
                'incomplete_data_patterns': []
            }

            # 分析分类覆盖率
            category_distribution = tag_analysis.get('category_distribution', {})
            for category, weight in self.semantic_tag_manager.tag_weights.items():
                if category not in category_distribution or len(category_distribution[category]) < 3:
                    gaps['underrepresented_categories'].append({
                        'category': category,
                        'weight': weight,
                        'current_tags': len(category_distribution.get(category, [])),
                        'recommended_minimum': 3
                    })

            # 分析数据质量
            quality_metrics = tag_analysis.get('quality_metrics', {})
            if quality_metrics.get('diversity_score', 0) < 0.5:
                gaps['low_quality_entries'].append({
                    'issue': 'low_tag_diversity',
                    'current_score': quality_metrics.get('diversity_score', 0),
                    'recommended_minimum': 0.5
                })

            # 生成改进建议
            improvement_suggestions = self._generate_knowledge_gap_suggestions(gaps)

            return {
                'knowledge_gaps': gaps,
                'improvement_suggestions': improvement_suggestions,
                'priority_actions': self._prioritize_gap_actions(gaps)
            }

        except Exception as e:
            logger.error(f"知识缺口分析失败: {str(e)}")
            return {'error': str(e)}

    def _calculate_improvement_metrics(self, before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, float]:
        """
        计算改进指标
        """
        metrics = {}

        try:
            # 标签数量变化
            before_total = before.get('total_tags', 0)
            after_total = after.get('total_tags', 0)
            metrics['tag_count_change'] = (after_total - before_total) / before_total if before_total > 0 else 0

            # 唯一标签变化
            before_unique = before.get('unique_tags', 0)
            after_unique = after.get('unique_tags', 0)
            metrics['unique_tag_change'] = (after_unique - before_unique) / before_unique if before_unique > 0 else 0

            # 质量指标变化
            before_quality = before.get('quality_metrics', {})
            after_quality = after.get('quality_metrics', {})

            for metric in ['diversity_score', 'uniformity_score', 'category_coverage']:
                before_val = before_quality.get(metric, 0)
                after_val = after_quality.get(metric, 0)
                metrics[f'{metric}_improvement'] = after_val - before_val

        except Exception as e:
            logger.error(f"计算改进指标失败: {str(e)}")

        return metrics

    def _generate_knowledge_gap_suggestions(self, gaps: Dict[str, Any]) -> List[str]:
        """
        生成知识缺口改进建议
        """
        suggestions = []

        # 针对代表性不足的分类
        for gap in gaps.get('underrepresented_categories', []):
            category = gap['category']
            suggestions.append(f"增加 {category} 分类的数据条目，当前仅有 {gap['current_tags']} 个标签")

        # 针对低质量条目
        for gap in gaps.get('low_quality_entries', []):
            if gap['issue'] == 'low_tag_diversity':
                suggestions.append(f"提高标签多样性，当前分数 {gap['current_score']:.2f}，建议达到 {gap['recommended_minimum']}")

        return suggestions

    def _prioritize_gap_actions(self, gaps: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        优先级排序缺口修复行动
        """
        actions = []

        # 高优先级：重要分类缺失
        for gap in gaps.get('underrepresented_categories', []):
            if gap['weight'] > 0.8:  # 高权重分类
                actions.append({
                    'priority': 'high',
                    'action': f"补充 {gap['category']} 分类数据",
                    'impact': 'high',
                    'effort': 'medium'
                })

        # 中优先级：数据质量问题
        for gap in gaps.get('low_quality_entries', []):
            actions.append({
                'priority': 'medium',
                'action': f"改善 {gap['issue']}",
                'impact': 'medium',
                'effort': 'low'
            })

        return actions

    def add_knowledge_with_robustness(self,
                                    input_pattern: str,
                                    output_mapping: Dict[str, Any],
                                    context_data: Dict[str, Any] = None) -> Optional[KnowledgeEntry]:
        """
        使用鲁棒性增强的方式添加知识

        Args:
            input_pattern: 输入模式
            output_mapping: 输出映射
            context_data: 上下文数据

        Returns:
            创建的知识条目或None
        """
        if not self.use_enhanced or not self.robustness_service:
            # 降级到基础方法
            return self.add_knowledge_entry(input_pattern, output_mapping, context_data)

        # 使用容错处理包装添加操作
        def _add_operation():
            return self.add_structured_knowledge(input_pattern, output_mapping, context_data)

        result = self.robustness_service.with_fault_tolerance(_add_operation)

        # 如果容错处理失败，验证和修复数据后重试
        if result is None:
            logger.warning("容错添加失败，尝试数据修复后重试")

            # 创建临时条目进行验证
            temp_entry = KnowledgeEntry(
                knowledge_base=self.knowledge_base,
                input_pattern=input_pattern,
                output_mapping=output_mapping,
                context_data=context_data or {}
            )

            # 验证和修复
            is_valid, errors = self.robustness_service.validate_knowledge_entry(temp_entry)
            if not is_valid:
                success, repairs = self.robustness_service.repair_knowledge_entry(temp_entry)
                if success:
                    logger.info(f"数据修复成功: {repairs}")
                    # 使用修复后的数据重试
                    return self.add_structured_knowledge(
                        temp_entry.input_pattern,
                        temp_entry.output_mapping,
                        temp_entry.context_data
                    )

        return result

    def search_knowledge_with_robustness(self,
                                       query: str,
                                       top_k: int = 5,
                                       min_confidence: float = 0.6,
                                       use_semantic_search: bool = True,
                                       use_hybrid_search: bool = True) -> List[Dict[str, Any]]:
        """
        使用鲁棒性增强的方式搜索知识

        Args:
            query: 查询文本
            top_k: 返回结果数量
            min_confidence: 最小置信度
            use_semantic_search: 是否使用语义搜索
            use_hybrid_search: 是否使用混合检索策略

        Returns:
            搜索结果列表
        """
        if not self.use_enhanced or not self.robustness_service:
            # 降级到基础方法
            return self.search_knowledge(query, top_k, min_confidence, use_semantic_search, use_hybrid_search)

        # 使用容错处理包装搜索操作
        def _search_operation():
            return self.search_knowledge(query, top_k, min_confidence, use_semantic_search, use_hybrid_search)

        result = self.robustness_service.with_fault_tolerance(_search_operation)

        # 如果容错处理失败，尝试简化搜索
        if result is None or len(result) == 0:
            logger.warning("容错搜索失败，尝试简化搜索")

            # 尝试仅使用关键词搜索
            def _fallback_search():
                return self._keyword_search(query, top_k)

            fallback_result = self.robustness_service.with_fault_tolerance(_fallback_search)

            if fallback_result:
                logger.info("降级搜索成功")
                return fallback_result
            else:
                logger.error("所有搜索方法都失败")
                return []

        return result or []

    def system_health_check(self) -> Dict[str, Any]:
        """
        执行系统健康检查

        Returns:
            健康检查报告
        """
        if not self.use_enhanced or not self.robustness_service:
            return {
                'status': 'basic_mode',
                'message': '基础模式，健康检查功能有限',
                'timestamp': timezone.now().isoformat()
            }

        return self.robustness_service.health_check()

    def auto_repair_knowledge_base(self) -> Dict[str, Any]:
        """
        自动修复知识库

        Returns:
            修复报告
        """
        if not self.use_enhanced or not self.robustness_service:
            return {
                'status': 'not_available',
                'message': '自动修复功能需要增强模式'
            }

        return self.robustness_service.auto_repair_system()

    def validate_knowledge_base_integrity(self) -> Dict[str, Any]:
        """
        验证知识库完整性

        Returns:
            完整性验证报告
        """
        try:
            validation_report = {
                'timestamp': timezone.now().isoformat(),
                'total_entries': 0,
                'valid_entries': 0,
                'invalid_entries': 0,
                'validation_details': [],
                'recommendations': []
            }

            # 获取所有知识条目
            entries = self.knowledge_base.entries.all()
            validation_report['total_entries'] = entries.count()

            invalid_count = 0
            validation_details = []

            for entry in entries:
                if self.use_enhanced and self.robustness_service:
                    is_valid, errors = self.robustness_service.validate_knowledge_entry(entry)
                else:
                    # 基础验证
                    is_valid = bool(entry.input_pattern and entry.output_mapping)
                    errors = [] if is_valid else ["基础验证失败"]

                if not is_valid:
                    invalid_count += 1
                    validation_details.append({
                        'entry_id': entry.id,
                        'errors': errors
                    })

            validation_report['valid_entries'] = validation_report['total_entries'] - invalid_count
            validation_report['invalid_entries'] = invalid_count
            validation_report['validation_details'] = validation_details[:20]  # 限制返回数量

            # 生成建议
            if invalid_count > 0:
                validation_report['recommendations'].append(
                    f"发现 {invalid_count} 个无效条目，建议运行自动修复"
                )

            if validation_report['total_entries'] == 0:
                validation_report['recommendations'].append("知识库为空，建议添加知识条目")

            integrity_score = validation_report['valid_entries'] / validation_report['total_entries'] if validation_report['total_entries'] > 0 else 0
            validation_report['integrity_score'] = integrity_score

            if integrity_score < 0.9:
                validation_report['recommendations'].append("知识库完整性较低，建议进行数据清理")

            logger.info(f"知识库完整性验证完成: {integrity_score:.2%}")

            return validation_report

        except Exception as e:
            logger.error(f"知识库完整性验证失败: {str(e)}")
            return {
                'status': 'error',
                'error': str(e),
                'timestamp': timezone.now().isoformat()
            }

    def get_system_metrics(self) -> Dict[str, Any]:
        """
        获取系统指标

        Returns:
            系统指标报告
        """
        try:
            metrics = {
                'timestamp': timezone.now().isoformat(),
                'knowledge_base_stats': {},
                'performance_metrics': {},
                'error_statistics': {},
                'health_status': 'unknown'
            }

            # 知识库统计
            total_entries = self.knowledge_base.entries.count()
            metrics['knowledge_base_stats'] = {
                'total_entries': total_entries,
                'entries_with_embeddings': self.knowledge_base.entries.exclude(embedding_vector__isnull=True).count(),
                'entries_with_tags': self.knowledge_base.entries.exclude(semantic_tags__isnull=True).count(),
                'average_confidence': self.knowledge_base.entries.aggregate(
                    avg_confidence=models.Avg('confidence_score')
                )['avg_confidence'] or 0.0
            }

            # 性能指标
            if self.use_enhanced and self.robustness_service:
                error_stats = self.robustness_service.error_stats
                metrics['error_statistics'] = error_stats

                # 计算错误率
                if total_entries > 0:
                    error_rate = error_stats['total_errors'] / total_entries
                    metrics['performance_metrics']['error_rate'] = error_rate

                    if error_rate < 0.01:
                        metrics['health_status'] = 'excellent'
                    elif error_rate < 0.05:
                        metrics['health_status'] = 'good'
                    elif error_rate < 0.1:
                        metrics['health_status'] = 'fair'
                    else:
                        metrics['health_status'] = 'poor'
                else:
                    metrics['health_status'] = 'no_data'

            return metrics

        except Exception as e:
            logger.error(f"获取系统指标失败: {str(e)}")
            return {
                'status': 'error',
                'error': str(e),
                'timestamp': timezone.now().isoformat()
            }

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
