"""
RAG知识库相关的异步任务

处理知识库构建、维护、搜索等任务
"""

import logging
from typing import Dict, List, Any
from celery import shared_task
from django.utils import timezone

from products.services.rag_knowledge_service import RAGKnowledgeService
from products.models import KnowledgeBase, KnowledgeEntry

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='products.tasks.build_knowledge_base')
def build_knowledge_base(self, kb_name: str = 'product_code_kb', force_rebuild: bool = False):
    """
    构建知识库任务
    
    Args:
        kb_name: 知识库名称
        force_rebuild: 是否强制重建
    """
    try:
        logger.info(f"开始构建知识库: {kb_name}")
        
        rag_service = RAGKnowledgeService(kb_name)
        result = rag_service.build_knowledge_base(force_rebuild=force_rebuild)
        
        if result['success']:
            logger.info(f"知识库构建成功: {kb_name}, 总条目: {result['total_entries']}")
        else:
            logger.error(f"知识库构建失败: {kb_name}, 错误: {result['error']}")
        
        return result
        
    except Exception as e:
        logger.error(f"构建知识库任务失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.maintain_knowledge_base')
def maintain_knowledge_base(self, kb_name: str = 'product_code_kb'):
    """
    维护知识库任务
    
    Args:
        kb_name: 知识库名称
    """
    try:
        logger.info(f"开始维护知识库: {kb_name}")
        
        rag_service = RAGKnowledgeService(kb_name)
        result = rag_service.maintain_knowledge_base()
        
        if result['success']:
            logger.info(f"知识库维护成功: {kb_name}")
        else:
            logger.error(f"知识库维护失败: {kb_name}, 错误: {result['error']}")
        
        return result
        
    except Exception as e:
        logger.error(f"维护知识库任务失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.update_knowledge_entry')
def update_knowledge_entry(self, entry_id: int, success: bool, user_feedback: str = None):
    """
    更新知识条目质量
    
    Args:
        entry_id: 知识条目ID
        success: 是否成功
        user_feedback: 用户反馈
    """
    try:
        logger.info(f"更新知识条目质量: {entry_id}")
        
        # 获取知识条目
        entry = KnowledgeEntry.objects.get(id=entry_id)
        kb_name = entry.knowledge_base.name
        
        rag_service = RAGKnowledgeService(kb_name)
        rag_service.update_knowledge_quality(entry_id, success, user_feedback)
        
        logger.info(f"知识条目质量更新成功: {entry_id}")
        
        return {
            'success': True,
            'entry_id': entry_id,
            'updated_at': timezone.now().isoformat()
        }
        
    except KnowledgeEntry.DoesNotExist:
        logger.error(f"知识条目不存在: {entry_id}")
        return {
            'success': False,
            'error': f'知识条目不存在: {entry_id}'
        }
    except Exception as e:
        logger.error(f"更新知识条目质量失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.batch_add_knowledge_entries')
def batch_add_knowledge_entries(self, entries_data: List[Dict[str, Any]], kb_name: str = 'product_code_kb'):
    """
    批量添加知识条目
    
    Args:
        entries_data: 知识条目数据列表
        kb_name: 知识库名称
    """
    try:
        logger.info(f"开始批量添加知识条目: {len(entries_data)} 个")
        
        rag_service = RAGKnowledgeService(kb_name)
        
        added_entries = []
        failed_entries = []
        
        for i, entry_data in enumerate(entries_data):
            try:
                entry = rag_service.add_knowledge_entry(
                    input_pattern=entry_data['input_pattern'],
                    output_mapping=entry_data['output_mapping'],
                    source_type=entry_data.get('source_type', 'batch_import'),
                    context_data=entry_data.get('context_data', {}),
                    confidence_score=entry_data.get('confidence_score', 0.8)
                )
                
                added_entries.append({
                    'index': i,
                    'entry_id': entry.id,
                    'input_pattern': entry.input_pattern
                })
                
            except Exception as e:
                logger.error(f"添加知识条目失败: 索引{i}, 错误: {str(e)}")
                failed_entries.append({
                    'index': i,
                    'error': str(e),
                    'data': entry_data
                })
        
        result = {
            'success': True,
            'total_entries': len(entries_data),
            'added_count': len(added_entries),
            'failed_count': len(failed_entries),
            'added_entries': added_entries,
            'failed_entries': failed_entries,
            'processed_at': timezone.now().isoformat()
        }
        
        logger.info(f"批量添加知识条目完成: 成功{len(added_entries)}, 失败{len(failed_entries)}")
        
        return result
        
    except Exception as e:
        logger.error(f"批量添加知识条目任务失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.rebuild_vector_index')
def rebuild_vector_index(self, kb_name: str = 'product_code_kb'):
    """
    重建向量索引任务
    
    Args:
        kb_name: 知识库名称
    """
    try:
        logger.info(f"开始重建向量索引: {kb_name}")
        
        rag_service = RAGKnowledgeService(kb_name)
        
        # 获取知识库
        kb = rag_service.knowledge_base
        
        # 清空现有向量
        entries_updated = kb.entries.filter(embedding_vector__isnull=False).update(
            embedding_vector=None
        )
        
        logger.info(f"清空了 {entries_updated} 个条目的向量")
        
        # 重建向量索引
        rag_service._build_vector_index()
        
        # 统计结果
        total_entries = kb.entries.count()
        with_vectors = kb.entries.filter(embedding_vector__isnull=False).count()
        
        result = {
            'success': True,
            'kb_name': kb_name,
            'total_entries': total_entries,
            'vectorized_entries': with_vectors,
            'rebuilt_at': timezone.now().isoformat()
        }
        
        logger.info(f"向量索引重建完成: {kb_name}, 向量化条目: {with_vectors}/{total_entries}")
        
        return result
        
    except Exception as e:
        logger.error(f"重建向量索引任务失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.knowledge_base_health_check')
def knowledge_base_health_check(self, kb_name: str = 'product_code_kb'):
    """
    知识库健康检查任务
    
    Args:
        kb_name: 知识库名称
    """
    try:
        logger.info(f"开始知识库健康检查: {kb_name}")
        
        # 获取知识库
        try:
            kb = KnowledgeBase.objects.get(name=kb_name)
        except KnowledgeBase.DoesNotExist:
            return {
                'success': False,
                'error': f'知识库不存在: {kb_name}'
            }
        
        # 检查项目
        health_checks = {}
        
        # 1. 基本统计
        total_entries = kb.entries.count()
        health_checks['total_entries'] = total_entries
        
        # 2. 向量完整性检查
        with_vectors = kb.entries.filter(embedding_vector__isnull=False).count()
        vector_coverage = (with_vectors / total_entries * 100) if total_entries > 0 else 0
        health_checks['vector_coverage'] = {
            'with_vectors': with_vectors,
            'total_entries': total_entries,
            'coverage_percentage': round(vector_coverage, 2)
        }
        
        # 3. 质量分布检查
        high_quality = kb.entries.filter(confidence_score__gte=0.8).count()
        medium_quality = kb.entries.filter(confidence_score__gte=0.6, confidence_score__lt=0.8).count()
        low_quality = kb.entries.filter(confidence_score__lt=0.6).count()
        
        health_checks['quality_distribution'] = {
            'high_quality': high_quality,
            'medium_quality': medium_quality,
            'low_quality': low_quality
        }
        
        # 4. 使用统计检查
        unused_entries = kb.entries.filter(usage_count=0).count()
        frequently_used = kb.entries.filter(usage_count__gte=10).count()
        
        health_checks['usage_statistics'] = {
            'unused_entries': unused_entries,
            'frequently_used': frequently_used
        }
        
        # 5. 数据完整性检查
        missing_output_mapping = kb.entries.filter(output_mapping__isnull=True).count()
        empty_input_pattern = kb.entries.filter(input_pattern='').count()
        
        health_checks['data_integrity'] = {
            'missing_output_mapping': missing_output_mapping,
            'empty_input_pattern': empty_input_pattern
        }
        
        # 6. 整体健康评分
        health_score = 100
        
        # 向量覆盖率影响
        if vector_coverage < 90:
            health_score -= (90 - vector_coverage) * 0.5
        
        # 低质量条目影响
        if total_entries > 0:
            low_quality_ratio = low_quality / total_entries
            if low_quality_ratio > 0.2:
                health_score -= (low_quality_ratio - 0.2) * 100
        
        # 数据完整性影响
        if missing_output_mapping > 0 or empty_input_pattern > 0:
            health_score -= 10
        
        health_score = max(0, min(100, health_score))
        
        result = {
            'success': True,
            'kb_name': kb_name,
            'health_score': round(health_score, 2),
            'health_checks': health_checks,
            'checked_at': timezone.now().isoformat(),
            'recommendations': []
        }
        
        # 生成建议
        if vector_coverage < 90:
            result['recommendations'].append('建议重建向量索引以提高覆盖率')
        
        if low_quality / total_entries > 0.3 if total_entries > 0 else False:
            result['recommendations'].append('建议清理低质量条目')
        
        if unused_entries > total_entries * 0.5 if total_entries > 0 else False:
            result['recommendations'].append('建议清理未使用的条目')
        
        if missing_output_mapping > 0 or empty_input_pattern > 0:
            result['recommendations'].append('建议修复数据完整性问题')
        
        logger.info(f"知识库健康检查完成: {kb_name}, 健康评分: {health_score}")
        
        return result
        
    except Exception as e:
        logger.error(f"知识库健康检查任务失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }


@shared_task(bind=True, name='products.tasks.cleanup_knowledge_base')
def cleanup_knowledge_base(self, kb_name: str = 'product_code_kb', cleanup_config: Dict[str, Any] = None):
    """
    清理知识库任务
    
    Args:
        kb_name: 知识库名称
        cleanup_config: 清理配置
    """
    try:
        logger.info(f"开始清理知识库: {kb_name}")
        
        if not cleanup_config:
            cleanup_config = {
                'remove_low_quality': True,
                'min_confidence': 0.3,
                'remove_unused': True,
                'min_usage_count': 0,
                'merge_duplicates': True
            }
        
        rag_service = RAGKnowledgeService(kb_name)
        kb = rag_service.knowledge_base
        
        cleanup_results = {}
        
        # 1. 清理低质量条目
        if cleanup_config.get('remove_low_quality', False):
            min_confidence = cleanup_config.get('min_confidence', 0.3)
            low_quality_entries = kb.entries.filter(
                confidence_score__lt=min_confidence,
                usage_count__gte=5  # 至少使用过5次才考虑删除
            )
            
            deleted_count = low_quality_entries.count()
            low_quality_entries.delete()
            cleanup_results['removed_low_quality'] = deleted_count
            
            logger.info(f"清理低质量条目: {deleted_count} 个")
        
        # 2. 清理未使用条目
        if cleanup_config.get('remove_unused', False):
            min_usage = cleanup_config.get('min_usage_count', 0)
            unused_entries = kb.entries.filter(usage_count__lte=min_usage)
            
            # 保留人工验证的条目
            unused_entries = unused_entries.filter(human_verified=False)
            
            deleted_count = unused_entries.count()
            unused_entries.delete()
            cleanup_results['removed_unused'] = deleted_count
            
            logger.info(f"清理未使用条目: {deleted_count} 个")
        
        # 3. 合并重复条目
        if cleanup_config.get('merge_duplicates', False):
            merged_count = rag_service._merge_duplicate_entries()
            cleanup_results['merged_duplicates'] = merged_count
            
            logger.info(f"合并重复条目: {merged_count} 个")
        
        # 4. 更新统计信息
        rag_service._update_knowledge_base_stats()
        cleanup_results['stats_updated'] = True
        
        result = {
            'success': True,
            'kb_name': kb_name,
            'cleanup_results': cleanup_results,
            'cleanup_config': cleanup_config,
            'cleaned_at': timezone.now().isoformat()
        }
        
        logger.info(f"知识库清理完成: {kb_name}")
        
        return result
        
    except Exception as e:
        logger.error(f"清理知识库任务失败: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }
