"""
审核相关的AJAX视图
处理审核过程中的异步请求
"""

import json
import logging
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db import transaction

from products.models import ReviewQueue
from products.services.ai_analysis_service import AIAnalysisService

logger = logging.getLogger(__name__)


@staff_member_required
@require_http_methods(["POST"])
def save_suggestions(request, review_id):
    """保存用户建议"""
    try:
        review = get_object_or_404(ReviewQueue, id=review_id)
        
        # 检查权限
        if not request.user.is_superuser and review.assigned_to != request.user:
            return JsonResponse({
                'success': False,
                'error': '无权限操作此审核任务'
            })
        
        data = json.loads(request.body)
        suggestions = data.get('suggestions', {})
        
        # 保存用户建议
        review.user_suggestions = suggestions
        review.save()
        
        logger.info(f"用户 {request.user.username} 保存了审核建议 - 任务ID: {review_id}")
        
        return JsonResponse({
            'success': True,
            'message': '建议保存成功'
        })
        
    except Exception as e:
        logger.error(f"保存建议失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'保存失败: {str(e)}'
        })


@staff_member_required
@require_http_methods(["POST"])
def reanalyze_with_suggestions(request, review_id):
    """结合用户建议重新进行AI解析"""
    logger.info(f"开始重新分析任务 {review_id}，用户: {request.user.username}")

    try:
        review = get_object_or_404(ReviewQueue, id=review_id)
        logger.info(f"找到审核任务: {review.id}")

        # 检查权限
        if not request.user.is_superuser and review.assigned_to != request.user:
            logger.warning(f"用户 {request.user.username} 无权限操作任务 {review_id}")
            return JsonResponse({
                'success': False,
                'error': '无权限操作此审核任务'
            })

        logger.info(f"权限检查通过，开始解析请求数据")
        data = json.loads(request.body)
        suggestions = data.get('suggestions', {})
        logger.info(f"用户建议: {suggestions}")
        
        # 保存用户建议
        review.user_suggestions = suggestions
        logger.info(f"保存用户建议完成")

        # 获取原始数据
        raw_data = review.row_data.raw_data
        logger.info(f"获取原始数据: {raw_data}")

        # 构建增强的上下文信息
        enhanced_context = {
            'original_data': raw_data,
            'user_suggestions': suggestions,
            'previous_analysis': review.ai_summary
        }
        logger.info(f"构建上下文信息完成")

        # 调用AI重新分析
        logger.info(f"初始化AI分析服务")
        ai_service = AIAnalysisService()
        logger.info(f"AI分析服务初始化完成")

        # 构建输入文本（结合原始数据和用户建议）
        input_text = ""
        if raw_data:
            input_text = " ".join([str(v) for v in raw_data.values() if v])

        # 添加用户建议到输入文本
        if suggestions:
            suggestion_text = " ".join([str(v) for v in suggestions.values() if v])
            input_text = f"{input_text} {suggestion_text}"

        # 重新分析 - 修复：使用正确的Excel字段名
        input_code = raw_data.get('code', '')
        description = raw_data.get('Description', '')
        logger.info(f"准备AI分析 - 输入编码: {input_code}, 描述: {description}")

        analysis_result = ai_service.analyze_product_code(
            input_code=input_code,
            description=description,
            context=enhanced_context
        )
        logger.info(f"AI分析完成，结果: {analysis_result}")
        
        if analysis_result.get('success'):
            # 更新AI分析结果 - 修复：使用正确的数据结构
            ai_summary = {
                'confidence': analysis_result.get('confidence', 0.0),
                'suggested_mapping': analysis_result.get('suggested_mapping', {}),
                'reasoning': analysis_result.get('reasoning', ''),
                'model_used': analysis_result.get('model_used', 'ai_analysis_service'),
                'analysis_type': analysis_result.get('analysis_type', 'reanalysis'),
                'processing_time': analysis_result.get('processing_time', 0.0),
                'knowledge_used': analysis_result.get('knowledge_used', 0)
            }

            review.ai_summary = ai_summary
            review.save()

            logger.info(f"用户 {request.user.username} 重新分析了任务 {review_id}")

            return JsonResponse({
                'success': True,
                'message': '重新分析成功',
                'ai_result': ai_summary,
                'confidence': analysis_result.get('confidence', 0.0)
            })
        else:
            return JsonResponse({
                'success': False,
                'error': analysis_result.get('error', 'AI分析失败')
            })
            
    except Exception as e:
        logger.error(f"重新分析失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'分析失败: {str(e)}'
        })


@staff_member_required
@require_http_methods(["POST"])
def submit_final_result(request, review_id):
    """提交最终结果并处理相似数据"""
    try:
        review = get_object_or_404(ReviewQueue, id=review_id)
        
        # 检查权限
        if not request.user.is_superuser and review.assigned_to != request.user:
            return JsonResponse({
                'success': False,
                'error': '无权限操作此审核任务'
            })
        
        data = json.loads(request.body)
        suggestions = data.get('suggestions', {})
        apply_to_similar = data.get('apply_to_similar', False)
        
        with transaction.atomic():
            # 构建最终结果
            final_result = {
                'original_data': review.row_data.raw_data,
                'ai_analysis': review.ai_summary,
                'user_suggestions': suggestions,
                'final_decision': suggestions,  # 用户建议作为最终决策
                'processed_at': timezone.now().isoformat(),
                'processed_by': request.user.username
            }
            
            # 保存最终结果
            review.final_result = final_result
            review.user_suggestions = suggestions
            review.queue_status = 'completed'
            review.is_template = apply_to_similar
            review.save()
            
            similar_count = 0
            
            # 如果选择应用到相似数据
            if apply_to_similar:
                similar_count = process_similar_data(review, suggestions)
            
            logger.info(f"用户 {request.user.username} 提交了最终结果 - 任务ID: {review_id}, 处理相似数据: {similar_count}")
            
            return JsonResponse({
                'success': True,
                'message': '提交成功',
                'similar_count': similar_count
            })
            
    except Exception as e:
        logger.error(f"提交最终结果失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'提交失败: {str(e)}'
        })


def process_similar_data(template_review, suggestions):
    """处理相似数据"""
    try:
        from difflib import SequenceMatcher

        # 获取模板数据的关键特征
        template_data = template_review.row_data.raw_data
        template_description = template_data.get('Description', '') or template_data.get('产品描述', '') or template_data.get('name', '')
        template_code = template_data.get('code', '') or template_data.get('产品编码', '')

        if not template_description and not template_code:
            logger.warning(f"模板数据缺少描述和编码信息: {template_data}")
            return 0

        # 查找相似的待审核数据
        pending_reviews = ReviewQueue.objects.filter(
            queue_status__in=['pending', 'assigned'],
            row_data__task=template_review.row_data.task
        ).exclude(id=template_review.id)

        similar_count = 0
        similarity_threshold = 0.6  # 降低相似度阈值，因为Royana产品应该被识别为相似

        logger.info(f"开始处理相似数据 - 模板: {template_code}, 描述: {template_description[:50]}...")
        logger.info(f"待处理的审核数量: {pending_reviews.count()}")

        for review in pending_reviews:
            try:
                review_data = review.row_data.raw_data
                review_description = review_data.get('Description', '') or review_data.get('产品描述', '') or review_data.get('name', '')
                review_code = review_data.get('code', '') or review_data.get('产品编码', '')

                if not review_description and not review_code:
                    logger.debug(f"跳过审核 {review.id}: 缺少描述和编码信息")
                    continue

                # 计算综合相似度
                description_similarity = 0
                code_similarity = 0

                if template_description and review_description:
                    description_similarity = SequenceMatcher(
                        None,
                        template_description.lower(),
                        review_description.lower()
                    ).ratio()

                if template_code and review_code:
                    code_similarity = SequenceMatcher(
                        None,
                        template_code.lower(),
                        review_code.lower()
                    ).ratio()

                    # 特殊规则：Royana品牌产品编码前缀相似性检查
                    if template_code.startswith('N-') and review_code.startswith('N-'):
                        # 检查产品系列相似性 (如 N-U30, N-U45, N-U90 都是同一系列)
                        template_prefix = template_code.split('-')[1][:1] if len(template_code.split('-')) > 1 else ''
                        review_prefix = review_code.split('-')[1][:1] if len(review_code.split('-')) > 1 else ''

                        if template_prefix == review_prefix:  # 同一产品类型 (如都是U系列)
                            code_similarity = max(code_similarity, 0.8)

                # 综合相似度计算 (编码权重0.7，描述权重0.3)
                total_similarity = code_similarity * 0.7 + description_similarity * 0.3

                logger.debug(f"相似度分析 - 审核 {review.id}: 编码相似度={code_similarity:.3f}, 描述相似度={description_similarity:.3f}, 总相似度={total_similarity:.3f}")

                if total_similarity >= similarity_threshold:
                    logger.info(f"发现相似产品 - 审核 {review.id}: {review_code}, 相似度={total_similarity:.3f}")
                    # 应用相同的处理规则
                    apply_template_to_review(review, template_review, suggestions)
                    similar_count += 1

            except Exception as e:
                logger.error(f"处理相似数据失败 - 审核ID: {review.id}, 错误: {str(e)}")
                continue

        logger.info(f"相似数据处理完成 - 共处理 {similar_count} 个相似产品")
        return similar_count

    except Exception as e:
        logger.error(f"批量处理相似数据失败: {str(e)}")
        return 0


def apply_template_to_review(target_review, template_review, suggestions):
    """将模板规则应用到目标审核"""
    try:
        # 构建基于模板的最终结果
        final_result = {
            'original_data': target_review.row_data.raw_data,
            'template_applied': True,
            'template_id': template_review.id,
            'applied_suggestions': suggestions,
            'processed_at': timezone.now().isoformat(),
            'processed_by': 'system_auto'
        }
        
        # 更新目标审核
        target_review.final_result = final_result
        target_review.user_suggestions = suggestions
        target_review.queue_status = 'completed'
        target_review.review_notes = f"基于模板 #{template_review.id} 自动处理"
        target_review.save()
        
        logger.info(f"自动应用模板 {template_review.id} 到审核 {target_review.id}")
        
    except Exception as e:
        logger.error(f"应用模板失败 - 目标审核ID: {target_review.id}, 错误: {str(e)}")
        raise


@staff_member_required
@require_http_methods(["POST"])
def preview_similar_data(request, review_id):
    """预览相似数据"""
    try:
        review = get_object_or_404(ReviewQueue, id=review_id)

        # 检查权限
        if not request.user.is_superuser and review.assigned_to != request.user:
            return JsonResponse({
                'success': False,
                'error': '无权限操作此审核任务'
            })

        # 获取相似数据（不实际处理）
        similar_items = find_similar_data(review)

        return JsonResponse({
            'success': True,
            'similar_items': similar_items
        })

    except Exception as e:
        logger.error(f"预览相似数据失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'预览失败: {str(e)}'
        })


def find_similar_data(template_review):
    """查找相似数据（用于预览）"""
    try:
        from difflib import SequenceMatcher

        # 获取模板数据的关键特征
        template_data = template_review.row_data.raw_data
        template_description = template_data.get('Description', '') or template_data.get('产品描述', '') or template_data.get('name', '')
        template_code = template_data.get('code', '') or template_data.get('产品编码', '')

        if not template_description and not template_code:
            return []

        # 查找相似的待审核数据
        pending_reviews = ReviewQueue.objects.filter(
            queue_status__in=['pending', 'assigned'],
            row_data__task=template_review.row_data.task
        ).exclude(id=template_review.id)

        similar_items = []
        similarity_threshold = 0.6

        for review in pending_reviews:
            try:
                review_data = review.row_data.raw_data
                review_description = review_data.get('Description', '') or review_data.get('产品描述', '') or review_data.get('name', '')
                review_code = review_data.get('code', '') or review_data.get('产品编码', '')

                if not review_description and not review_code:
                    continue

                # 计算相似度
                description_similarity = 0
                code_similarity = 0

                if template_description and review_description:
                    description_similarity = SequenceMatcher(
                        None,
                        template_description.lower(),
                        review_description.lower()
                    ).ratio()

                if template_code and review_code:
                    code_similarity = SequenceMatcher(
                        None,
                        template_code.lower(),
                        review_code.lower()
                    ).ratio()

                    # 特殊规则：Royana品牌产品编码前缀相似性检查
                    if template_code.startswith('N-') and review_code.startswith('N-'):
                        template_prefix = template_code.split('-')[1][:1] if len(template_code.split('-')) > 1 else ''
                        review_prefix = review_code.split('-')[1][:1] if len(review_code.split('-')) > 1 else ''

                        if template_prefix == review_prefix:
                            code_similarity = max(code_similarity, 0.8)

                # 综合相似度计算
                total_similarity = code_similarity * 0.7 + description_similarity * 0.3

                if total_similarity >= similarity_threshold:
                    similar_items.append({
                        'id': review.id,
                        'code': review_code,
                        'description': review_description[:100] + ('...' if len(review_description) > 100 else ''),
                        'similarity': total_similarity
                    })

            except Exception as e:
                logger.error(f"分析相似数据失败 - 审核ID: {review.id}, 错误: {str(e)}")
                continue

        # 按相似度排序
        similar_items.sort(key=lambda x: x['similarity'], reverse=True)

        return similar_items[:10]  # 最多返回10个

    except Exception as e:
        logger.error(f"查找相似数据失败: {str(e)}")
        return []


@staff_member_required
@require_http_methods(["POST"])
def smart_suggestions(request, review_id):
    """获取智能建议"""
    try:
        review = get_object_or_404(ReviewQueue, id=review_id)

        # 解析请求数据
        data = json.loads(request.body)
        field_name = data.get('field_name')
        current_value = data.get('current_value', '')
        original_data = data.get('original_data', {})
        ai_suggestions = data.get('ai_suggestions', {})

        suggestions = []

        # 1. AI建议（如果存在）
        ai_field_map = {
            'suggested_name': 'suggested_name',
            'suggested_code': 'suggested_code',
            'suggested_category': 'suggested_category',
            'suggested_brand': 'suggested_brand'
        }

        ai_field = ai_field_map.get(field_name)
        if ai_field and ai_suggestions.get(ai_field):
            suggestions.append({
                'value': ai_suggestions[ai_field],
                'reason': 'AI智能分析建议',
                'confidence': ai_suggestions.get('confidence', 0)
            })

        # 2. 历史数据建议
        historical_suggestions = get_historical_suggestions(field_name, current_value, original_data)
        suggestions.extend(historical_suggestions)

        # 3. 规则建议
        rule_suggestions = get_rule_based_suggestions(field_name, original_data)
        suggestions.extend(rule_suggestions)

        # 去重并排序
        unique_suggestions = []
        seen_values = set()

        for suggestion in suggestions:
            if suggestion['value'] not in seen_values:
                seen_values.add(suggestion['value'])
                unique_suggestions.append(suggestion)

        # 按置信度排序
        unique_suggestions.sort(key=lambda x: x.get('confidence', 0), reverse=True)

        # 最多返回5个建议
        unique_suggestions = unique_suggestions[:5]

        return JsonResponse({
            'success': True,
            'suggestions': unique_suggestions
        })

    except Exception as e:
        logger.error(f"获取智能建议失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        })


def get_historical_suggestions(field_name, current_value, original_data):
    """基于历史数据获取建议"""
    suggestions = []

    try:
        # 查找相似的已完成审核记录
        completed_reviews = ReviewQueue.objects.filter(
            queue_status='completed',
            final_result__isnull=False
        ).exclude(final_result={})

        field_map = {
            'suggested_name': 'name',
            'suggested_code': 'code',
            'suggested_category': 'category',
            'suggested_brand': 'brand'
        }

        target_field = field_map.get(field_name)
        if not target_field:
            return suggestions

        # 收集历史值
        historical_values = []
        for review in completed_reviews:
            final_result = review.final_result or {}
            if target_field in final_result:
                historical_values.append(final_result[target_field])

        # 统计频率
        value_counts = Counter(historical_values)

        # 生成建议（取前3个最常用的）
        for value, count in value_counts.most_common(3):
            if value and value != current_value:
                confidence = min(90, 50 + (count * 10))  # 基于使用频率计算置信度
                suggestions.append({
                    'value': value,
                    'reason': f'历史数据 (使用{count}次)',
                    'confidence': confidence
                })

    except Exception as e:
        logger.error(f"获取历史建议失败: {str(e)}")

    return suggestions


def get_rule_based_suggestions(field_name, original_data):
    """基于规则获取建议"""
    suggestions = []

    try:
        if field_name == 'suggested_code':
            # 产品编码规则建议
            original_name = original_data.get('产品名称', '')
            if original_name:
                # 简单的编码生成规则
                code_suggestion = generate_product_code(original_name)
                if code_suggestion:
                    suggestions.append({
                        'value': code_suggestion,
                        'reason': '基于命名规则生成',
                        'confidence': 70
                    })

        elif field_name == 'suggested_category':
            # 分类规则建议
            original_name = original_data.get('产品名称', '')
            category_suggestion = infer_category_from_name(original_name)
            if category_suggestion:
                suggestions.append({
                    'value': category_suggestion,
                    'reason': '基于产品名称推断',
                    'confidence': 60
                })

    except Exception as e:
        logger.error(f"获取规则建议失败: {str(e)}")

    return suggestions


def generate_product_code(product_name):
    """基于产品名称生成编码"""
    if not product_name:
        return None

    # 简单的编码生成逻辑
    # 提取中文首字母或关键词
    keywords = ['柜', '门', '板', '架', '台']

    for keyword in keywords:
        if keyword in product_name:
            # 生成简单编码
            import hashlib
            hash_obj = hashlib.md5(product_name.encode())
            hash_hex = hash_obj.hexdigest()
            return f"{keyword.upper()}{hash_hex[:6].upper()}"

    return None


def infer_category_from_name(product_name):
    """从产品名称推断分类"""
    if not product_name:
        return None

    category_keywords = {
        '地柜': ['地柜', '底柜', '下柜'],
        '吊柜': ['吊柜', '上柜', '壁柜'],
        '高柜': ['高柜', '立柜', '储物柜'],
        '台面': ['台面', '桌面'],
        '门板': ['门板', '柜门'],
    }

    for category, keywords in category_keywords.items():
        for keyword in keywords:
            if keyword in product_name:
                return category

    return None


@require_http_methods(["POST"])
@staff_member_required
def save_ai_result(request, review_id):
    """保存AI解析结果"""
    try:
        # 获取审核记录
        review = get_object_or_404(ReviewQueue, id=review_id)

        # 权限检查
        if not request.user.is_superuser and review.assigned_to != request.user:
            return JsonResponse({
                'success': False,
                'error': '您没有权限修改此审核记录'
            })

        # 解析请求数据
        data = json.loads(request.body)
        ai_summary = data.get('ai_summary', {})

        # 验证数据格式
        if not isinstance(ai_summary, dict):
            return JsonResponse({
                'success': False,
                'error': 'AI解析结果必须是JSON对象格式'
            })

        # 保存到数据库
        review.ai_summary = ai_summary
        review.save(update_fields=['ai_summary', 'updated_at'])

        # 记录操作日志
        logger.info(f"用户 {request.user.username} 修改了审核记录 {review_id} 的AI解析结果")

        return JsonResponse({
            'success': True,
            'message': 'AI解析结果保存成功',
            'data': {
                'review_id': review_id,
                'ai_summary': ai_summary,
                'updated_at': review.updated_at.isoformat()
            }
        })

    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'JSON格式错误'
        })
    except Exception as e:
        logger.error(f"保存AI解析结果失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'保存失败: {str(e)}'
        })
