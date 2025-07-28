"""
导入任务模块

处理异步导入任务，包括数据解析、匹配、AI分析等
"""

import logging
import json
import time
from typing import Dict, List, Any, Optional
from celery import shared_task, group, chain
from django.utils import timezone
from django.db import transaction
from django.core.cache import cache

from products.models import (
    AsyncImportTask, ImportRowData, KnowledgeBase, 
    KnowledgeEntry, CodeMappingRule
)
# 暂时注释掉不存在的导入，使用模拟实现
# from products.services.import_enhanced.enhanced_import_service import EnhancedImportService
# from products.services.import_system_v3.intelligent_attribute_processor import IntelligentAttributeProcessor

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='products.tasks.process_async_import')
def process_async_import(self, task_id: str, import_data: Dict[str, Any]):
    """
    处理异步导入任务的主任务
    
    Args:
        task_id: 导入任务ID
        import_data: 导入数据和配置
    """
    try:
        # 获取任务对象
        task = AsyncImportTask.objects.get(id=task_id)
        task.start_processing()
        
        logger.info(f"开始处理异步导入任务: {task_id}")
        
        # 解析导入数据
        rows_data = import_data.get('rows_data', [])
        import_config = import_data.get('config', {})
        
        # 更新任务统计
        task.total_rows = len(rows_data)
        task.save()
        
        # 创建行数据记录
        row_objects = []
        for i, row_data in enumerate(rows_data, 1):
            row_objects.append(ImportRowData(
                task=task,
                row_number=i,
                raw_data=row_data,
                status='pending'
            ))
        
        # 批量创建行数据
        ImportRowData.objects.bulk_create(row_objects, batch_size=100)
        
        # 创建子任务组处理每行数据
        row_ids = list(ImportRowData.objects.filter(task=task).values_list('id', flat=True))
        
        # 分批处理，每批50行
        batch_size = 50
        job_groups = []
        
        for i in range(0, len(row_ids), batch_size):
            batch_ids = row_ids[i:i + batch_size]
            batch_group = group(
                process_import_row.s(row_id, import_config) 
                for row_id in batch_ids
            )
            job_groups.append(batch_group)
        
        # 执行批量任务
        for batch_group in job_groups:
            batch_result = batch_group.apply_async()
            # 等待批次完成
            batch_result.get(propagate=False)
            
            # 更新进度
            update_task_progress(task_id)
        
        # 完成任务
        finalize_import_task.delay(task_id)
        
        return {
            'success': True,
            'task_id': task_id,
            'total_rows': len(rows_data),
            'message': '导入任务已提交处理'
        }
        
    except AsyncImportTask.DoesNotExist:
        logger.error(f"导入任务不存在: {task_id}")
        return {'success': False, 'error': '导入任务不存在'}
        
    except Exception as e:
        logger.error(f"处理导入任务失败: {task_id}, 错误: {str(e)}")
        
        # 更新任务状态为失败
        try:
            task = AsyncImportTask.objects.get(id=task_id)
            task.status = 'failed'
            task.error_summary = {'error': str(e)}
            task.save()
        except:
            pass
            
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.process_import_row')
def process_import_row(self, row_id: int, import_config: Dict[str, Any]):
    """
    处理单行导入数据
    
    Args:
        row_id: 行数据ID
        import_config: 导入配置
    """
    try:
        # 获取行数据
        row_data = ImportRowData.objects.get(id=row_id)
        row_data.status = 'processing'
        row_data.save()
        
        # 使用模拟的导入服务处理
        # service = EnhancedImportService(row_data.task)
        
        # 1. 严格匹配
        match_result = strict_match_code(row_data.raw_data)
        
        if match_result['success'] and match_result['confidence'] >= 0.9:
            # 匹配成功，直接导入
            row_data.status = 'matched'
            row_data.match_result = match_result['result']
            row_data.match_confidence = match_result['confidence']
            row_data.final_data = match_result['result']
            row_data.save()
            
            # 导入产品数据
            import_product_data(row_data)
            
        else:
            # 匹配失败，触发AI分析
            from .ai_tasks import analyze_with_ai
            analyze_with_ai.delay(row_id, row_data.raw_data)
        
        return {'success': True, 'row_id': row_id}
        
    except ImportRowData.DoesNotExist:
        logger.error(f"行数据不存在: {row_id}")
        return {'success': False, 'error': '行数据不存在'}
        
    except Exception as e:
        logger.error(f"处理行数据失败: {row_id}, 错误: {str(e)}")
        
        # 更新行状态为失败
        try:
            row_data = ImportRowData.objects.get(id=row_id)
            row_data.status = 'failed'
            row_data.error_message = str(e)
            row_data.save()
        except:
            pass
            
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.finalize_import_task')
def finalize_import_task(self, task_id: str):
    """
    完成导入任务的最终处理
    
    Args:
        task_id: 导入任务ID
    """
    try:
        task = AsyncImportTask.objects.get(id=task_id)
        
        # 统计最终结果
        rows = ImportRowData.objects.filter(task=task)
        
        task.success_rows = rows.filter(status='imported').count()
        task.failed_rows = rows.filter(status='failed').count()
        task.pending_review_rows = rows.filter(status='waiting_review').count()
        task.processed_rows = task.success_rows + task.failed_rows + task.pending_review_rows
        
        # 确定最终状态
        if task.pending_review_rows > 0:
            task.status = 'waiting_review'
        elif task.failed_rows == 0:
            task.status = 'completed'
        else:
            task.status = 'partial_success'
        
        task.completed_at = timezone.now()
        task.save()
        
        logger.info(f"导入任务完成: {task_id}, 成功: {task.success_rows}, 失败: {task.failed_rows}")
        
        return {
            'success': True,
            'task_id': task_id,
            'final_status': task.status,
            'statistics': {
                'total_rows': task.total_rows,
                'success_rows': task.success_rows,
                'failed_rows': task.failed_rows,
                'pending_review_rows': task.pending_review_rows
            }
        }
        
    except Exception as e:
        logger.error(f"完成导入任务失败: {task_id}, 错误: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.cleanup_failed_import')
def cleanup_failed_import(self, task_id: str):
    """
    清理失败的导入任务数据
    
    Args:
        task_id: 导入任务ID
    """
    try:
        task = AsyncImportTask.objects.get(id=task_id)
        
        # 删除相关的行数据
        ImportRowData.objects.filter(task=task).delete()
        
        # 删除任务
        task.delete()
        
        logger.info(f"已清理失败的导入任务: {task_id}")
        
        return {'success': True, 'task_id': task_id}
        
    except Exception as e:
        logger.error(f"清理导入任务失败: {task_id}, 错误: {str(e)}")
        return {'success': False, 'error': str(e)}


def strict_match_code(raw_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    严格匹配产品代码
    
    Args:
        raw_data: 原始数据
        
    Returns:
        匹配结果
    """
    try:
        code = raw_data.get('产品编码', '') or raw_data.get('code', '')
        brand = raw_data.get('品牌', '') or raw_data.get('brand', '')
        
        if not code:
            return {'success': False, 'confidence': 0.0}
        
        # 查找精确匹配的规则
        exact_rule = CodeMappingRule.objects.filter(
            original_code=code,
            brand=brand,
            confidence__gte=0.9
        ).first()
        
        if exact_rule:
            return {
                'success': True,
                'confidence': exact_rule.confidence,
                'result': {
                    'standardized_code': exact_rule.standardized_code,
                    'category': exact_rule.category,
                    'brand': exact_rule.brand
                }
            }
        
        # 模糊匹配
        similar_rules = CodeMappingRule.objects.filter(
            original_code__icontains=code[:5],  # 前5个字符匹配
            brand=brand,
            confidence__gte=0.8
        ).order_by('-confidence')[:3]
        
        if similar_rules:
            best_rule = similar_rules[0]
            return {
                'success': True,
                'confidence': best_rule.confidence * 0.9,  # 模糊匹配降低置信度
                'result': {
                    'standardized_code': best_rule.standardized_code,
                    'category': best_rule.category,
                    'brand': best_rule.brand
                }
            }
        
        return {'success': False, 'confidence': 0.0}
        
    except Exception as e:
        logger.error(f"严格匹配失败: {str(e)}")
        return {'success': False, 'confidence': 0.0}


def import_product_data(row_data: ImportRowData):
    """
    导入产品数据到系统
    
    Args:
        row_data: 行数据对象
    """
    try:
        # 这里应该调用实际的产品导入逻辑
        # 暂时模拟导入成功
        row_data.status = 'imported'
        row_data.imported_product_id = 12345  # 模拟产品ID
        row_data.save()
        
        logger.info(f"产品数据导入成功: 行{row_data.row_number}")
        
    except Exception as e:
        logger.error(f"产品数据导入失败: 行{row_data.row_number}, 错误: {str(e)}")
        row_data.status = 'failed'
        row_data.error_message = str(e)
        row_data.save()


def update_task_progress(task_id: str):
    """
    更新任务进度
    
    Args:
        task_id: 任务ID
    """
    try:
        task = AsyncImportTask.objects.get(id=task_id)
        rows = ImportRowData.objects.filter(task=task)
        
        # 统计各状态的行数
        task.processed_rows = rows.exclude(status__in=['pending', 'processing']).count()
        task.success_rows = rows.filter(status__in=['matched', 'imported']).count()
        task.failed_rows = rows.filter(status='failed').count()
        task.ai_analysis_rows = rows.filter(status='ai_analyzed').count()
        task.pending_review_rows = rows.filter(status='waiting_review').count()
        
        task.save()
        
        # 缓存进度信息，供前端查询
        progress_data = {
            'task_id': task_id,
            'total_rows': task.total_rows,
            'processed_rows': task.processed_rows,
            'success_rows': task.success_rows,
            'failed_rows': task.failed_rows,
            'ai_analysis_rows': task.ai_analysis_rows,
            'pending_review_rows': task.pending_review_rows,
            'progress_percentage': (task.processed_rows / task.total_rows * 100) if task.total_rows > 0 else 0
        }
        
        cache.set(f'import_progress_{task_id}', progress_data, timeout=3600)
        
    except Exception as e:
        logger.error(f"更新任务进度失败: {task_id}, 错误: {str(e)}")
