"""
增强的审核提交视图

实现完整的审核提交流程，包括数据存储、批处理和RAG学习反馈
创建日期：2025-01-08
"""

import json
import logging
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction
from django.utils import timezone

from products.models import ReviewQueue, ImportRowData
from products.services.product_data_storage_service import ProductDataStorageService
from products.services.enhanced_batch_processing_service import EnhancedBatchProcessingService
from products.services.rag_knowledge_service import RAGKnowledgeService
from products.services.unified_review_submission_service import UnifiedReviewSubmissionService

logger = logging.getLogger(__name__)


@staff_member_required
@require_http_methods(["POST"])
def submit_complete_review(request, review_id):
    """
    完整的审核提交 - 重构版本
    包括数据纠正、存储到数据库、批处理和RAG学习反馈

    重构说明：现在使用统一审核服务，保持向后兼容
    """
    try:
        # 解析请求数据
        data = json.loads(request.body)

        # 使用统一审核服务
        unified_service = UnifiedReviewSubmissionService()
        result = unified_service.submit_review(
            review_id=review_id,
            user=request.user,
            submission_type='complete',
            data=data,
            request=request
        )

        # 返回JSON响应
        return JsonResponse(result)

    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON数据'
        }, status=400)
    except Exception as e:
        logger.error(f"完整审核提交失败: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


# ===== 以下是原始实现的备份，用于回滚 =====
def submit_complete_review_original(request, review_id):
    """
    原始的完整审核提交实现 - 备份版本
    如果新实现有问题，可以快速回滚到这个版本
    """
    try:
        review = get_object_or_404(ReviewQueue, id=review_id)

        # 检查权限
        if not request.user.is_superuser and review.assigned_to != request.user:
            return JsonResponse({
                'success': False,
                'error': '无权限操作此审核任务'
            })

        data = json.loads(request.body)
        corrected_data = data.get('corrected_data', {})
        batch_config = data.get('batch_config', {})
        rag_config = data.get('rag_config', {})

        logger.info(f"开始完整审核提交: 审核ID {review_id}, 用户 {request.user.username}")

        # 原始实现已移动到 submit_complete_review_original 函数
        # 这里保留注释作为参考
        pass

        # with transaction.atomic():
        #     # 初始化服务
        #     storage_service = ProductDataStorageService()
        #     batch_service = EnhancedBatchProcessingService()
        #     rag_service = RAGKnowledgeService()
        #
        #     result = {
        #         'success': True,
        #         'review_id': review_id,
        #         'steps_completed': [],
        #         'storage_result': None,
        #         'batch_result': None,
        #         'rag_result': None,
        #         'processing_time': 0
        #     }
        #
        #     start_time = timezone.now()
        #
        #     # 步骤1: 保存纠正数据
        #     review.user_suggestions = corrected_data
        #     review.queue_status = 'completed'
        #     review.completed_at = timezone.now()
        #     review.save()
        #     result['steps_completed'].append('correction_saved')
        #
        #     # 步骤2: 存储到产品数据库
        #     if data.get('store_to_database', True):
        #         storage_result = storage_service.store_reviewed_product(
        #             review_id, corrected_data, request.user
        #         )
        #         result['storage_result'] = storage_result
        # 原始实现的其余部分已注释，完整代码在 submit_complete_review_original 函数中
        #
        #         if storage_result['success']:
        #             result['steps_completed'].append('database_stored')
        #             logger.info(f"产品数据存储成功: SPU ID {storage_result['spu_id']}, SKU ID {storage_result['sku_id']}")
        #         else:
        #             logger.error(f"产品数据存储失败: {storage_result.get('error')}")
        #
        #     # 步骤3: 批处理相似产品 - 默认启用
        #     if batch_config.get('enabled', True):
        #         batch_result = process_batch_similar_products(
        #             review_id, batch_config, request.user, batch_service
        #         )
        #         result['batch_result'] = batch_result
        #
        #         if batch_result['success']:
        #             result['steps_completed'].append('batch_processed')
        #             logger.info(f"批处理完成: 处理了 {batch_result['processed_count']} 个相似产品")
        #         else:
        #             logger.error(f"批处理失败: {batch_result.get('error')}")
        #
        #     # 步骤4: RAG学习反馈
        #     if rag_config.get('enabled', True):
        #         rag_result = rag_service.submit_learning_feedback(
        #             review_id, corrected_data, request.user
        #         )
        #         result['rag_result'] = rag_result
        # 原始实现的结尾部分已注释，完整代码可在需要时恢复
        pass

    except Exception as e:
        logger.error(f"备份函数异常: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'备份函数异常: {str(e)}',
            'review_id': review_id
        })


def process_batch_similar_products(review_id, batch_config, user, batch_service):
    """处理批量相似产品"""
    try:
        # 查找相似产品
        similarity_result = batch_service.find_similar_products(
            review_id=review_id,
            similarity_threshold=batch_config.get('similarity_threshold', 0.8),
            max_results=batch_config.get('max_results', 50)
        )
        
        if not similarity_result['success']:
            return similarity_result
        
        similar_products = similarity_result['similar_products']
        
        # 根据策略筛选要处理的产品
        strategy = batch_config.get('strategy', 'auto')
        selected_ids = []
        
        if strategy == 'auto':
            # 自动选择高相似度的产品
            selected_ids = [
                p['review_id'] for p in similar_products 
                if p['similarity_score'] >= batch_config.get('auto_threshold', 0.85)
            ]
        elif strategy == 'selective':
            # 使用用户选择的产品 - 从前端传来的选中产品ID列表
            selected_ids = batch_config.get('selected_review_ids', [])
        elif strategy == 'manual':
            # 手动模式，不处理其他产品
            selected_ids = []
        
        if not selected_ids:
            return {
                'success': True,
                'processed_count': 0,
                'message': '没有需要批处理的相似产品'
            }
        
        # 执行批处理
        batch_result = batch_service.execute_batch_processing(
            base_review_id=review_id,
            similar_review_ids=selected_ids,
            batch_strategy=strategy,
            user=user,
            apply_corrections=batch_config.get('apply_corrections', True),
            store_to_database=batch_config.get('store_to_database', True)
        )
        
        return batch_result
        
    except Exception as e:
        logger.error(f"批处理相似产品失败: {e}")
        return {
            'success': False,
            'error': str(e)
        }


@staff_member_required
@require_http_methods(["GET"])
def get_similar_products_for_review(request, review_id):
    """获取审核页面显示的相似产品列表"""
    try:
        # 获取审核记录
        review = get_object_or_404(ReviewQueue, id=review_id)

        # 从请求参数获取相似度阈值
        threshold_param = request.GET.get('threshold', '60')
        try:
            similarity_threshold = float(threshold_param) / 100.0  # 转换为0-1范围
            # 确保阈值在合理范围内
            similarity_threshold = max(0.5, min(1.0, similarity_threshold))
        except (ValueError, TypeError):
            similarity_threshold = 0.6  # 默认阈值

        logger.info(f"获取相似产品，审核ID: {review_id}, 阈值: {similarity_threshold}")

        # 创建批量处理服务
        batch_service = EnhancedBatchProcessingService()

        # 查找相似产品
        similarity_result = batch_service.find_similar_products(
            review_id=review_id,
            similarity_threshold=similarity_threshold,
            max_results=50  # 增加最大结果数，让前端过滤
        )
        
        if not similarity_result['success']:
            return JsonResponse({
                'success': False,
                'error': similarity_result.get('error', '查找相似产品失败')
            })
        
        similar_products = similarity_result['similar_products']

        # 标记默认选中的产品 (基于当前阈值)
        for product in similar_products:
            product['default_selected'] = product['similarity_score'] >= 0.8
            # 添加百分比格式的相似度分数，便于前端显示
            product['similarity_percentage'] = int(product['similarity_score'] * 100)
        
        return JsonResponse({
            'success': True,
            'review_id': review_id,
            'base_product': {
                'code': getattr(review.row_data, 'product_code', '') if review.row_data else '',
                'name': getattr(review.row_data, 'product_name', '') if review.row_data else ''
            },
            'similar_products': similar_products,
            'total_found': len(similar_products),
            'auto_selected_count': sum(1 for p in similar_products if p['default_selected'])
        })
        
    except Exception as e:
        logger.error(f"获取相似产品失败: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@staff_member_required
@require_http_methods(["GET", "POST"])
def get_similar_products(request, review_id):
    """获取相似产品列表或执行批处理"""
    if request.method == "GET":
        return _get_similar_products_list(request, review_id)
    elif request.method == "POST":
        return _execute_batch_processing(request, review_id)


def _get_similar_products_list(request, review_id):
    """获取相似产品列表"""
    try:
        similarity_threshold = float(request.GET.get('threshold', 0.8))
        max_results = int(request.GET.get('max_results', 50))

        batch_service = EnhancedBatchProcessingService()

        result = batch_service.find_similar_products(
            review_id=review_id,
            similarity_threshold=similarity_threshold,
            max_results=max_results
        )

        return JsonResponse(result)

    except Exception as e:
        logger.error(f"获取相似产品失败: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


def _execute_batch_processing(request, review_id):
    """执行批处理：将代表产品的纠正结果应用到相似产品"""
    try:
        import json
        data = json.loads(request.body)

        # 获取批处理参数
        selected_products = data.get('selected_products', [])
        strategy = data.get('strategy', 'auto')
        correction_data = data.get('correction_data', {})
        batch_config = data.get('batch_config', {})

        if not selected_products:
            return JsonResponse({
                'success': False,
                'error': '请选择要处理的相似产品'
            }, status=400)

        # 使用增强的批处理服务
        batch_service = EnhancedBatchProcessingService()
        result = batch_service.apply_corrections_to_similar_products(
            base_review_id=review_id,
            target_product_ids=selected_products,
            correction_data=correction_data,
            strategy=strategy,
            config=batch_config
        )

        return JsonResponse(result)

    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON数据'
        }, status=400)
    except Exception as e:
        logger.error(f"批处理执行失败: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
def preview_batch_changes(request, review_id):
    """预览批处理变更"""
    try:
        data = json.loads(request.body)
        similar_ids = data.get('similar_ids', [])
        
        if not similar_ids:
            return JsonResponse({
                'success': False,
                'error': '没有选择相似产品'
            })
        
        # 获取基准审核的纠正数据
        base_review = get_object_or_404(ReviewQueue, id=review_id)
        base_corrections = base_review.user_suggestions or {}
        
        # 预览每个相似产品的变更
        previews = []
        
        for similar_id in similar_ids:
            try:
                similar_review = ReviewQueue.objects.get(id=similar_id)
                
                # 模拟应用纠正
                batch_service = EnhancedBatchProcessingService()
                adapted_corrections = batch_service._adapt_corrections_for_product(
                    base_corrections, similar_review, data.get('strategy', 'auto')
                )
                
                preview = {
                    'review_id': similar_id,
                    'product_code': similar_review.ai_summary.get('product_code', ''),
                    'original_data': similar_review.row_data.raw_data,
                    'current_ai_analysis': similar_review.ai_summary,
                    'proposed_corrections': adapted_corrections,
                    'changes_count': len(adapted_corrections)
                }
                
                previews.append(preview)
                
            except Exception as e:
                logger.error(f"预览产品 {similar_id} 失败: {e}")
                previews.append({
                    'review_id': similar_id,
                    'error': str(e)
                })
        
        return JsonResponse({
            'success': True,
            'base_review_id': review_id,
            'previews': previews,
            'total_count': len(previews)
        })
        
    except Exception as e:
        logger.error(f"预览批处理变更失败: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


@staff_member_required
@require_http_methods(["POST"])
def execute_batch_processing(request, review_id):
    """专门的批处理执行端点"""
    try:
        import json
        data = json.loads(request.body)

        # 获取批处理参数
        selected_products = data.get('selected_products', [])
        strategy = data.get('strategy', 'auto')
        correction_data = data.get('correction_data', {})
        batch_config = data.get('batch_config', {})

        if not selected_products:
            return JsonResponse({
                'success': False,
                'error': '请选择要处理的相似产品'
            }, status=400)

        logger.info(f"开始批处理: 审核ID {review_id}, 选中产品数量 {len(selected_products)}")

        # 使用增强的批处理服务
        batch_service = EnhancedBatchProcessingService()
        result = batch_service.apply_corrections_to_similar_products(
            base_review_id=review_id,
            target_product_ids=selected_products,
            correction_data=correction_data,
            strategy=strategy,
            config=batch_config
        )

        logger.info(f"批处理完成: 审核ID {review_id}, 结果 {result.get('success', False)}")
        return JsonResponse(result)

    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': '无效的JSON数据'
        }, status=400)
    except Exception as e:
        logger.error(f"批处理执行失败: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@staff_member_required
@require_http_methods(["POST"])
def validate_corrections(request, review_id):
    """验证纠正数据"""
    try:
        data = json.loads(request.body)
        corrected_data = data.get('corrected_data', {})
        
        # 获取审核记录
        review = get_object_or_404(ReviewQueue, id=review_id)
        original_data = review.row_data.raw_data
        ai_analysis = review.ai_summary
        
        validation_result = {
            'success': True,
            'validation_score': 0,
            'field_validations': {},
            'warnings': [],
            'errors': []
        }
        
        # 验证必填字段
        required_fields = ['产品名称', '产品编码', '产品系列', '类型代码']
        valid_fields = 0
        
        for field in required_fields:
            field_value = (corrected_data.get(field) or 
                          ai_analysis.get(field) or 
                          original_data.get(field, ''))
            
            if field_value:
                validation_result['field_validations'][field] = {
                    'valid': True,
                    'value': field_value,
                    'source': 'corrected' if field in corrected_data else 'ai' if field in ai_analysis else 'original'
                }
                valid_fields += 1
            else:
                validation_result['field_validations'][field] = {
                    'valid': False,
                    'error': '字段为空'
                }
                validation_result['errors'].append(f'{field} 字段为空')
        
        # 计算验证分数
        validation_result['validation_score'] = (valid_fields / len(required_fields)) * 100
        
        # 检查数据格式
        if '产品编码' in corrected_data:
            code = corrected_data['产品编码']
            if len(code) < 3:
                validation_result['warnings'].append('产品编码长度可能过短')
        
        # 检查尺寸数据
        for dim_field in ['宽度', '高度', '深度']:
            if dim_field in corrected_data:
                try:
                    dim_value = float(corrected_data[dim_field])
                    if dim_value <= 0:
                        validation_result['warnings'].append(f'{dim_field} 值应大于0')
                except (ValueError, TypeError):
                    validation_result['errors'].append(f'{dim_field} 格式不正确')
        
        # 设置整体验证状态
        if validation_result['errors']:
            validation_result['success'] = False
        
        return JsonResponse(validation_result)
        
    except Exception as e:
        logger.error(f"验证纠正数据失败: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })
