"""
AI分析任务模块

处理AI智能分析、知识库更新等任务
"""

import logging
import json
import time
from typing import Dict, List, Any, Optional
from celery import shared_task
from django.utils import timezone
from django.db import transaction

from products.models import (
    ImportRowData, AIAnalysisHistory, KnowledgeEntry, 
    KnowledgeBase, ReviewQueue, CodeMappingRule
)

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='products.tasks.analyze_with_ai')
def analyze_with_ai(self, row_id: int, raw_data: Dict[str, Any]):
    """
    使用AI分析产品代码
    
    Args:
        row_id: 行数据ID
        raw_data: 原始数据
    """
    try:
        # 获取行数据
        row_data = ImportRowData.objects.get(id=row_id)
        row_data.status = 'ai_analyzing'
        row_data.save()
        
        logger.info(f"开始AI分析: 行{row_data.row_number}")
        
        # 模拟AI分析过程
        start_time = time.time()
        
        # 构建分析上下文
        context = build_analysis_context(raw_data)
        
        # 调用AI分析服务（这里模拟）
        ai_result = simulate_ai_analysis(raw_data, context)
        
        processing_time = time.time() - start_time
        
        # 记录AI分析历史
        analysis_history = AIAnalysisHistory.objects.create(
            input_code=raw_data.get('产品编码', ''),
            input_description=raw_data.get('产品描述', ''),
            context_data=context,
            analysis_type='code_matching',
            model_used='gpt-4-simulated',
            prompt_template='产品代码分析模板',
            ai_response=ai_result,
            confidence=ai_result.get('confidence', 0.0),
            processing_time=processing_time,
            tokens_used=150,  # 模拟token使用
            cost=0.003,       # 模拟成本
            related_row=row_data
        )
        
        # 更新行数据
        row_data.status = 'ai_analyzed'
        row_data.ai_analysis = ai_result
        row_data.ai_confidence = ai_result.get('confidence', 0.0)
        row_data.ai_reasoning = ai_result.get('reasoning', '')
        row_data.save()
        
        # 根据置信度决定是否需要人工审核
        if ai_result.get('confidence', 0.0) >= 0.8:
            # 高置信度，但仍需人工审核（按照需求）
            create_review_queue_item(row_data, ai_result)
        else:
            # 低置信度，必须人工审核
            create_review_queue_item(row_data, ai_result, priority='high')
        
        logger.info(f"AI分析完成: 行{row_data.row_number}, 置信度: {ai_result.get('confidence', 0.0):.2f}")
        
        return {
            'success': True,
            'row_id': row_id,
            'confidence': ai_result.get('confidence', 0.0),
            'requires_review': True  # 强制人工审核
        }
        
    except ImportRowData.DoesNotExist:
        logger.error(f"行数据不存在: {row_id}")
        return {'success': False, 'error': '行数据不存在'}
        
    except Exception as e:
        logger.error(f"AI分析失败: {row_id}, 错误: {str(e)}")
        
        # 更新行状态为失败
        try:
            row_data = ImportRowData.objects.get(id=row_id)
            row_data.status = 'failed'
            row_data.error_message = f'AI分析失败: {str(e)}'
            row_data.save()
        except:
            pass
            
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.batch_analyze_rows')
def batch_analyze_rows(self, row_ids: List[int]):
    """
    批量AI分析多行数据
    
    Args:
        row_ids: 行数据ID列表
    """
    try:
        results = []
        
        for row_id in row_ids:
            row_data = ImportRowData.objects.get(id=row_id)
            result = analyze_with_ai.delay(row_id, row_data.raw_data)
            results.append({
                'row_id': row_id,
                'task_id': result.id
            })
        
        return {
            'success': True,
            'batch_size': len(row_ids),
            'results': results
        }
        
    except Exception as e:
        logger.error(f"批量AI分析失败: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.update_knowledge_base')
def update_knowledge_base(self, analysis_result: Dict[str, Any], user_feedback: str = None):
    """
    更新知识库
    
    Args:
        analysis_result: AI分析结果
        user_feedback: 用户反馈
    """
    try:
        # 获取默认知识库
        kb, created = KnowledgeBase.objects.get_or_create(
            name='product_code_kb',
            defaults={
                'description': '产品代码匹配知识库',
                'version': '1.0'
            }
        )
        
        # 创建知识条目
        if user_feedback == 'correct' or analysis_result.get('confidence', 0.0) >= 0.9:
            entry = KnowledgeEntry.objects.create(
                knowledge_base=kb,
                source_type='ai_analysis',
                input_pattern=analysis_result.get('input_code', ''),
                output_mapping=analysis_result.get('suggested_mapping', {}),
                context_data=analysis_result.get('context', {}),
                confidence_score=analysis_result.get('confidence', 0.0),
                human_verified=user_feedback == 'correct'
            )
            
            # 更新知识库统计
            kb.total_entries = kb.entries.count()
            kb.save()
            
            logger.info(f"知识库已更新: 新增条目 {entry.id}")
        
        return {'success': True, 'knowledge_base': kb.name}
        
    except Exception as e:
        logger.error(f"更新知识库失败: {str(e)}")
        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.generate_ai_summary')
def generate_ai_summary(self, task_id: str):
    """
    生成AI分析摘要报告
    
    Args:
        task_id: 导入任务ID
    """
    try:
        from products.models import AsyncImportTask
        
        task = AsyncImportTask.objects.get(id=task_id)
        
        # 获取AI分析历史
        analyses = AIAnalysisHistory.objects.filter(
            related_row__task=task
        )
        
        # 生成摘要统计
        total_analyses = analyses.count()
        avg_confidence = analyses.aggregate(
            avg_confidence=models.Avg('confidence')
        )['avg_confidence'] or 0.0
        
        high_confidence_count = analyses.filter(confidence__gte=0.8).count()
        medium_confidence_count = analyses.filter(
            confidence__gte=0.6, confidence__lt=0.8
        ).count()
        low_confidence_count = analyses.filter(confidence__lt=0.6).count()
        
        # 导入models模块
        from django.db import models

        # 生成摘要
        summary = {
            'total_analyses': total_analyses,
            'average_confidence': round(avg_confidence, 3),
            'confidence_distribution': {
                'high': high_confidence_count,
                'medium': medium_confidence_count,
                'low': low_confidence_count
            },
            'total_cost': float(analyses.aggregate(
                total_cost=models.Sum('cost')
            )['total_cost'] or 0.0),
            'total_tokens': analyses.aggregate(
                total_tokens=models.Sum('tokens_used')
            )['total_tokens'] or 0,
            'avg_processing_time': analyses.aggregate(
                avg_time=models.Avg('processing_time')
            )['avg_time'] or 0.0
        }
        
        # 更新任务的AI分析摘要
        task.ai_analysis_summary = summary
        task.save()
        
        logger.info(f"AI分析摘要已生成: 任务 {task_id}")
        
        return {'success': True, 'summary': summary}
        
    except Exception as e:
        logger.error(f"生成AI摘要失败: {task_id}, 错误: {str(e)}")
        return {'success': False, 'error': str(e)}


def build_analysis_context(raw_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    构建AI分析上下文
    
    Args:
        raw_data: 原始数据
        
    Returns:
        分析上下文
    """
    context = {
        'brand': raw_data.get('品牌', '') or raw_data.get('brand', ''),
        'series': raw_data.get('系列', '') or raw_data.get('series', ''),
        'category_hints': [],
        'similar_patterns': []
    }
    
    # 查找相似的历史模式
    code = raw_data.get('产品编码', '') or raw_data.get('code', '')
    if code and len(code) >= 3:
        similar_rules = CodeMappingRule.objects.filter(
            original_code__icontains=code[:3]
        ).order_by('-confidence')[:5]
        
        context['similar_patterns'] = [
            {
                'code': rule.original_code,
                'category': rule.category,
                'confidence': rule.confidence
            }
            for rule in similar_rules
        ]
    
    return context


def simulate_ai_analysis(raw_data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    """
    模拟AI分析过程（实际环境中应该调用真实的AI服务）
    
    Args:
        raw_data: 原始数据
        context: 分析上下文
        
    Returns:
        AI分析结果
    """
    code = raw_data.get('产品编码', '') or raw_data.get('code', '')
    description = raw_data.get('产品描述', '') or raw_data.get('description', '')
    brand = context.get('brand', 'UNKNOWN')
    
    # 模拟分析逻辑
    confidence = 0.85  # 模拟置信度
    
    # 根据代码特征调整置信度
    if 'W' in code and 'H' in code:
        confidence += 0.05  # 包含尺寸信息
    if brand != 'UNKNOWN':
        confidence += 0.03  # 有品牌信息
    if len(description) > 10:
        confidence += 0.02  # 有详细描述
    
    confidence = min(confidence, 0.95)  # 最高95%
    
    # 生成建议映射
    suggested_mapping = {
        'standardized_code': f'STD_{code}',
        'category': '地柜' if 'H600' in code else '吊柜',
        'brand': brand,
        'confidence': confidence
    }
    
    # 生成推理过程
    reasoning = f"根据产品编码 '{code}' 和描述 '{description}' 分析，"
    reasoning += f"结合品牌信息 '{brand}'，"
    reasoning += f"建议标准化编码为 '{suggested_mapping['standardized_code']}'。"
    reasoning += f"分类判断为 '{suggested_mapping['category']}'，置信度 {confidence:.2f}。"
    
    return {
        'suggested_mapping': suggested_mapping,
        'confidence': confidence,
        'reasoning': reasoning,
        'analysis_time': time.time(),
        'model_version': 'gpt-4-simulated-v1.0'
    }


@shared_task(bind=True, name='products.tasks.enhanced_ai_analysis')
def enhanced_ai_analysis(self, row_id: int, raw_data: Dict[str, Any], use_rag: bool = True):
    """
    增强版AI分析任务（使用新的AI分析服务）

    Args:
        row_id: 行数据ID
        raw_data: 原始数据
        use_rag: 是否使用RAG知识库
    """
    try:
        from products.services.ai_analysis_manager import AIAnalysisManager

        # 获取行数据
        row_data = ImportRowData.objects.get(id=row_id)
        row_data.status = 'ai_analyzing'
        row_data.save()

        logger.info(f"开始增强版AI分析: 行{row_data.row_number}")

        # 使用AI分析管理器
        ai_manager = AIAnalysisManager()

        # 修复：正确读取原始Excel数据
        # 原始Excel列名：Description, code, II, III, IV, V, Remarks
        input_code = raw_data.get('code', '')
        description = raw_data.get('Description', '')  # 注意大写D

        # 构建完整的上下文，包含所有原始数据
        context = {
            'raw_data': raw_data,  # 传递完整原始数据
            'price_levels': {
                'II': raw_data.get('II', ''),
                'III': raw_data.get('III', ''),
                'IV': raw_data.get('IV', ''),
                'V': raw_data.get('V', '')
            },
            'remarks': raw_data.get('Remarks', ''),
            'row_id': row_id,
            'use_rag': use_rag,
            'template_type': 'royana_excel'  # 标识数据来源
        }

        logger.info(f"AI分析输入数据: code='{input_code}', description='{description[:50]}...', 价格等级数量={len([v for v in context['price_levels'].values() if v])}")

        # 执行分析
        result = ai_manager.analyze(
            input_code=input_code,
            description=description,
            context=context,
            analysis_type='royana_excel_analysis'  # 更具体的分析类型
        )

        # 更新行数据
        if result['success']:
            row_data.status = 'ai_analyzed'
            row_data.ai_analysis = result
            row_data.ai_confidence = result.get('confidence', 0.0)
            row_data.ai_reasoning = result.get('reasoning', '')
            row_data.save()

            # 根据置信度决定是否需要人工审核
            confidence = result.get('confidence', 0.0)
            if confidence >= 0.8:
                # 高置信度，但仍需人工审核（按照需求）
                create_review_queue_item(row_data, result, priority='normal')
            else:
                # 低置信度，高优先级人工审核
                create_review_queue_item(row_data, result, priority='high')

            logger.info(f"增强版AI分析完成: 行{row_data.row_number}, 置信度: {confidence:.3f}, 服务: {result.get('service_used', 'unknown')}")

        else:
            # 分析失败
            row_data.status = 'failed'
            row_data.error_message = f'AI分析失败: {result.get("error", "未知错误")}'
            row_data.save()

            logger.error(f"增强版AI分析失败: 行{row_data.row_number}, 错误: {result.get('error', 'unknown')}")

        return result

    except ImportRowData.DoesNotExist:
        logger.error(f"行数据不存在: {row_id}")
        return {'success': False, 'error': '行数据不存在'}

    except Exception as e:
        logger.error(f"增强版AI分析任务失败: {row_id}, 错误: {str(e)}")

        # 更新行状态为失败
        try:
            row_data = ImportRowData.objects.get(id=row_id)
            row_data.status = 'failed'
            row_data.error_message = f'AI分析异常: {str(e)}'
            row_data.save()
        except:
            pass

        return {'success': False, 'error': str(e)}


@shared_task(bind=True, name='products.tasks.batch_ai_analysis')
def batch_ai_analysis(self, row_ids: List[int], use_rag: bool = True):
    """
    批量AI分析任务

    Args:
        row_ids: 行数据ID列表
        use_rag: 是否使用RAG知识库
    """
    try:
        from products.services.ai_analysis_manager import AIAnalysisManager

        logger.info(f"开始批量AI分析: {len(row_ids)} 行")

        # 获取行数据
        rows = ImportRowData.objects.filter(id__in=row_ids)

        if not rows.exists():
            return {'success': False, 'error': '没有找到有效的行数据'}

        # 准备批量分析数据
        analysis_items = []
        row_mapping = {}

        for row in rows:
            row.status = 'ai_analyzing'
            row.save()

            item = {
                'code': row.raw_data.get('产品编码', '') or row.raw_data.get('code', ''),
                'description': row.raw_data.get('产品描述', '') or row.raw_data.get('description', ''),
                'context': {
                    'brand': row.raw_data.get('品牌', '') or row.raw_data.get('brand', ''),
                    'series': row.raw_data.get('系列', '') or row.raw_data.get('series', ''),
                    'row_id': row.id,
                    'use_rag': use_rag
                }
            }

            analysis_items.append(item)
            row_mapping[len(analysis_items) - 1] = row

        # 使用AI分析管理器进行批量分析
        ai_manager = AIAnalysisManager()
        results = ai_manager.batch_analyze(
            items=analysis_items,
            analysis_type='code_matching',
            parallel=True
        )

        # 处理结果
        successful_count = 0
        failed_count = 0

        for i, result in enumerate(results):
            row = row_mapping[i]

            if result['success']:
                row.status = 'ai_analyzed'
                row.ai_analysis = result
                row.ai_confidence = result.get('confidence', 0.0)
                row.ai_reasoning = result.get('reasoning', '')
                row.save()

                # 创建审核队列项
                confidence = result.get('confidence', 0.0)
                priority = 'normal' if confidence >= 0.8 else 'high'
                create_review_queue_item(row, result, priority=priority)

                successful_count += 1

            else:
                row.status = 'failed'
                row.error_message = f'AI分析失败: {result.get("error", "未知错误")}'
                row.save()

                failed_count += 1

        logger.info(f"批量AI分析完成: 成功{successful_count}, 失败{failed_count}")

        return {
            'success': True,
            'total_rows': len(row_ids),
            'successful_count': successful_count,
            'failed_count': failed_count,
            'results': results
        }

    except Exception as e:
        logger.error(f"批量AI分析任务失败: {str(e)}")
        return {'success': False, 'error': str(e)}


def create_review_queue_item(row_data: ImportRowData, ai_result: Dict[str, Any], priority: str = 'normal'):
    """
    创建审核队列项

    Args:
        row_data: 行数据
        ai_result: AI分析结果
        priority: 优先级
    """
    try:
        # 更新行状态
        row_data.status = 'waiting_review'
        row_data.review_required = True
        row_data.save()

        # 准备AI摘要数据
        confidence = ai_result.get('confidence', 0.0)
        mapping = ai_result.get('suggested_mapping', {})

        # 构建增强的AI摘要
        ai_summary = {
            'confidence': confidence,
            'suggested_mapping': mapping,
            'reasoning': ai_result.get('reasoning', ''),
            'service_used': ai_result.get('model_used', 'ai_analysis_service'),
            'risk_level': 'high' if confidence < 0.6 else 'medium',
            'analysis_type': ai_result.get('analysis_type', 'code_matching'),
            'processing_time': ai_result.get('processing_time', 0.0),
            'knowledge_used': ai_result.get('knowledge_used', 0)
        }

        # 如果是Royana Excel分析，添加额外信息
        if mapping.get('analysis_type') == 'royana_excel':
            ai_summary.update({
                'product_name': mapping.get('product_name', ''),
                'series': mapping.get('series', ''),
                'dimensions': {
                    'width': mapping.get('width', 0),
                    'height': mapping.get('height', 0),
                    'depth': mapping.get('depth', 0)
                },
                'price_levels': {
                    'II': mapping.get('price_level_ii', ''),
                    'III': mapping.get('price_level_iii', ''),
                    'IV': mapping.get('price_level_iv', ''),
                    'V': mapping.get('price_level_v', '')
                },
                'door_direction': mapping.get('door_direction', ''),
                'extracted_dimensions': ai_result.get('extracted_dimensions', {})
            })

        # 创建审核队列项
        ReviewQueue.objects.create(
            row_data=row_data,
            priority=priority,
            ai_summary=ai_summary,
            suggested_action='review_required',
            estimated_time=5  # 预估5分钟审核时间
        )

        logger.info(f"已创建审核队列项: 行{row_data.row_number}, 优先级: {priority}")

    except Exception as e:
        logger.error(f"创建审核队列项失败: {str(e)}")
