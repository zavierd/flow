"""
人工审核服务

提供审核队列管理、审核流程控制和审核结果处理
创建日期：2025-07-28
"""

import logging
from typing import Dict, List, Any, Optional
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.models import User
from django.db.models import Q, Count, Avg

from products.models import (
    ReviewQueue, ImportRowData, AIAnalysisHistory,
    LearningFeedback, AsyncImportTask, CodeMappingRule,
    DimensionExtractionRule, BrandMappingRule
)
from products.services.import_system_v3.dynamic_mapping_updater import get_dynamic_updater

logger = logging.getLogger(__name__)


class ReviewService:
    """人工审核服务类"""
    
    def __init__(self):
        self.logger = logger
        
    def get_review_queue(self, 
                        user: User = None,
                        priority: str = None,
                        status: str = None,
                        assigned_only: bool = False,
                        limit: int = 20,
                        offset: int = 0) -> Dict[str, Any]:
        """
        获取审核队列
        
        Args:
            user: 当前用户
            priority: 优先级过滤
            status: 状态过滤
            assigned_only: 只显示分配给当前用户的
            limit: 限制数量
            offset: 偏移量
            
        Returns:
            审核队列数据
        """
        try:
            queryset = ReviewQueue.objects.select_related(
                'row_data', 'row_data__task', 'assigned_to'
            ).filter(is_active=True)
            
            # 应用过滤条件
            if priority:
                queryset = queryset.filter(priority=priority)
            
            if status:
                queryset = queryset.filter(queue_status=status)
            
            if assigned_only and user:
                queryset = queryset.filter(assigned_to=user)
            
            # 排序：优先级 > 创建时间
            queryset = queryset.order_by(
                '-priority', 'created_at'
            )
            
            # 分页
            total_count = queryset.count()
            items = queryset[offset:offset + limit]
            
            # 转换为字典格式
            queue_items = []
            for item in items:
                queue_items.append({
                    'id': item.id,
                    'row_number': item.row_data.row_number,
                    'task_name': item.row_data.task.name,
                    'priority': item.priority,
                    'queue_status': item.queue_status,
                    'assigned_to': item.assigned_to.username if item.assigned_to else None,
                    'assigned_at': item.assigned_at.isoformat() if item.assigned_at else None,
                    'created_at': item.created_at.isoformat(),
                    'estimated_time': item.estimated_time,
                    'raw_data': item.row_data.raw_data,
                    'ai_summary': item.ai_summary,
                    'suggested_action': item.suggested_action,
                    'ai_confidence': item.row_data.ai_confidence or 0.0,
                    'ai_reasoning': item.row_data.ai_reasoning or ''
                })
            
            return {
                'success': True,
                'items': queue_items,
                'total_count': total_count,
                'has_more': offset + limit < total_count,
                'next_offset': offset + limit if offset + limit < total_count else None
            }
            
        except Exception as e:
            logger.error(f"获取审核队列失败: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'items': [],
                'total_count': 0
            }
    
    def assign_review(self, review_id: int, user: User) -> Dict[str, Any]:
        """
        分配审核任务
        
        Args:
            review_id: 审核ID
            user: 分配给的用户
            
        Returns:
            操作结果
        """
        try:
            with transaction.atomic():
                review = ReviewQueue.objects.select_for_update().get(
                    id=review_id, is_active=True
                )
                
                if review.queue_status != 'pending':
                    return {
                        'success': False,
                        'error': f'审核任务状态不正确: {review.queue_status}'
                    }
                
                # 分配给用户
                review.assign_to_user(user)
                
                logger.info(f"审核任务已分配: {review_id} -> {user.username}")
                
                return {
                    'success': True,
                    'message': '审核任务分配成功',
                    'review_id': review_id,
                    'assigned_to': user.username
                }
                
        except ReviewQueue.DoesNotExist:
            return {
                'success': False,
                'error': '审核任务不存在'
            }
        except Exception as e:
            logger.error(f"分配审核任务失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def start_review(self, review_id: int, user: User) -> Dict[str, Any]:
        """
        开始审核
        
        Args:
            review_id: 审核ID
            user: 审核用户
            
        Returns:
            操作结果
        """
        try:
            with transaction.atomic():
                review = ReviewQueue.objects.select_for_update().get(
                    id=review_id, is_active=True
                )
                
                # 检查权限
                if review.assigned_to != user:
                    return {
                        'success': False,
                        'error': '无权限审核此任务'
                    }
                
                if review.queue_status != 'assigned':
                    return {
                        'success': False,
                        'error': f'审核任务状态不正确: {review.queue_status}'
                    }
                
                # 开始审核
                review.start_review()
                
                logger.info(f"开始审核: {review_id} by {user.username}")
                
                return {
                    'success': True,
                    'message': '审核已开始',
                    'review_id': review_id
                }
                
        except ReviewQueue.DoesNotExist:
            return {
                'success': False,
                'error': '审核任务不存在'
            }
        except Exception as e:
            logger.error(f"开始审核失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def submit_review(self, 
                     review_id: int,
                     user: User,
                     decision: str,
                     corrected_data: Dict[str, Any] = None,
                     feedback: str = '',
                     confidence_rating: float = None) -> Dict[str, Any]:
        """
        提交审核结果
        
        Args:
            review_id: 审核ID
            user: 审核用户
            decision: 审核决定 (approve/reject/modify)
            corrected_data: 修正后的数据
            feedback: 审核反馈
            confidence_rating: 对AI分析的置信度评分
            
        Returns:
            操作结果
        """
        try:
            with transaction.atomic():
                review = ReviewQueue.objects.select_for_update().get(
                    id=review_id, is_active=True
                )
                
                # 检查权限
                if review.assigned_to != user:
                    return {
                        'success': False,
                        'error': '无权限审核此任务'
                    }
                
                if review.queue_status != 'in_review':
                    return {
                        'success': False,
                        'error': f'审核任务状态不正确: {review.queue_status}'
                    }
                
                # 更新行数据状态
                row_data = review.row_data
                
                if decision == 'approve':
                    # 批准：使用AI建议的映射
                    row_data.status = 'approved'
                    row_data.final_mapping = row_data.ai_analysis.get('suggested_mapping', {})
                    
                elif decision == 'modify':
                    # 修改：使用人工修正的数据
                    row_data.status = 'modified'
                    row_data.final_mapping = corrected_data or {}
                    
                elif decision == 'reject':
                    # 拒绝：标记为需要重新处理
                    row_data.status = 'rejected'
                    row_data.final_mapping = {}
                
                # 保存审核信息
                row_data.reviewed_by = user
                row_data.reviewed_at = timezone.now()
                row_data.review_feedback = feedback
                row_data.save()
                
                # 完成审核
                review.complete_review()

                # 🔧 新增：处理主子数据关系
                child_processed_count = 0
                if review.data_type == 'master':
                    # 如果是主数据，自动处理所有子数据
                    child_processed_count = self._process_child_reviews(
                        review, user, decision, corrected_data, feedback
                    )

                # 记录学习反馈
                self._record_learning_feedback(
                    review, user, decision, corrected_data,
                    feedback, confidence_rating
                )

                # 更新产品代码映射规则数据库
                if decision in ['approve', 'modify']:
                    self._update_mapping_rules(
                        review, decision, corrected_data, user
                    )

                    # 更新解析器数据库
                    self._update_parser_databases(
                        review, decision, corrected_data, user
                    )

                logger.info(f"审核完成: {review_id} by {user.username}, 决定: {decision}")

                # 🔧 新增：在返回结果中包含子数据处理信息
                result = {
                    'success': True,
                    'message': '审核提交成功',
                    'review_id': review_id,
                    'decision': decision
                }

                if child_processed_count > 0:
                    result['child_processed_count'] = child_processed_count
                    result['message'] += f'，同时处理了 {child_processed_count} 个相似产品'

                return result
                
        except ReviewQueue.DoesNotExist:
            return {
                'success': False,
                'error': '审核任务不存在'
            }
        except Exception as e:
            logger.error(f"提交审核失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_review_statistics(self, user: User = None) -> Dict[str, Any]:
        """
        获取审核统计信息
        
        Args:
            user: 用户（可选，获取个人统计）
            
        Returns:
            统计信息
        """
        try:
            base_queryset = ReviewQueue.objects.filter(is_active=True)
            
            if user:
                base_queryset = base_queryset.filter(assigned_to=user)
            
            # 基础统计
            total_reviews = base_queryset.count()
            pending_reviews = base_queryset.filter(queue_status='pending').count()
            in_progress_reviews = base_queryset.filter(queue_status='in_review').count()
            completed_reviews = base_queryset.filter(queue_status='completed').count()
            
            # 优先级分布
            priority_stats = base_queryset.values('priority').annotate(
                count=Count('id')
            ).order_by('priority')
            
            # 平均处理时间（模拟）
            avg_processing_time = base_queryset.aggregate(
                avg_time=Avg('estimated_time')
            )['avg_time'] or 0
            
            return {
                'success': True,
                'total_reviews': total_reviews,
                'pending_reviews': pending_reviews,
                'in_progress_reviews': in_progress_reviews,
                'completed_reviews': completed_reviews,
                'completion_rate': (completed_reviews / total_reviews * 100) if total_reviews > 0 else 0,
                'priority_distribution': {
                    item['priority']: item['count'] for item in priority_stats
                },
                'average_processing_time': round(avg_processing_time, 2)
            }
            
        except Exception as e:
            logger.error(f"获取审核统计失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _record_learning_feedback(self,
                                 review: ReviewQueue,
                                 user: User,
                                 decision: str,
                                 corrected_data: Dict[str, Any],
                                 feedback: str,
                                 confidence_rating: float):
        """记录学习反馈"""
        try:
            # 获取相关的AI分析历史
            ai_analysis = AIAnalysisHistory.objects.filter(
                input_code=review.row_data.raw_data.get('产品编码', ''),
                created_at__lte=review.created_at
            ).order_by('-created_at').first()
            
            # 创建学习反馈记录
            LearningFeedback.objects.create(
                ai_analysis=ai_analysis,
                reviewer=user,
                feedback_type='human_review',
                original_confidence=review.row_data.ai_confidence or 0.0,
                human_confidence=confidence_rating or 0.0,
                is_correct=(decision == 'approve'),
                corrected_mapping=corrected_data or {},
                feedback_notes=feedback,
                improvement_suggestions=self._generate_improvement_suggestions(
                    decision, review.ai_summary, corrected_data
                )
            )
            
        except Exception as e:
            logger.error(f"记录学习反馈失败: {str(e)}")
    
    def _generate_improvement_suggestions(self,
                                        decision: str,
                                        ai_summary: Dict[str, Any],
                                        corrected_data: Dict[str, Any]) -> List[str]:
        """生成改进建议"""
        suggestions = []
        
        if decision == 'reject':
            suggestions.append('AI分析结果完全不正确，需要改进模型')
        elif decision == 'modify':
            suggestions.append('AI分析部分正确，但需要人工修正')
            if corrected_data:
                suggestions.append(f'主要修正字段: {", ".join(corrected_data.keys())}')
        else:
            suggestions.append('AI分析结果正确，可以增强模型置信度')
        
        return suggestions

    def _update_mapping_rules(self,
                             review: ReviewQueue,
                             decision: str,
                             corrected_data: Dict[str, Any],
                             user: User):
        """
        更新产品代码映射规则数据库

        Args:
            review: 审核队列项
            decision: 审核决定 (approve/modify)
            corrected_data: 修正后的数据
            user: 审核用户
        """
        try:
            # 提取映射关系
            mapping_data = self._extract_mapping_from_data(
                review, decision, corrected_data
            )

            if not mapping_data:
                logger.warning(f"无法从审核数据中提取映射关系: {review.id}")
                return

            # 创建或更新映射规则
            for mapping in mapping_data:
                self._create_or_update_mapping_rule(mapping, user)

            logger.info(f"成功更新映射规则数据库: {len(mapping_data)} 条规则")

        except Exception as e:
            logger.error(f"更新映射规则失败: {str(e)}")

    def _extract_mapping_from_data(self,
                                  review: ReviewQueue,
                                  decision: str,
                                  corrected_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        从审核数据中提取产品代码映射关系

        Args:
            review: 审核队列项
            decision: 审核决定
            corrected_data: 修正后的数据

        Returns:
            映射关系列表
        """
        mappings = []

        try:
            # 获取原始数据和最终数据
            raw_data = review.row_data.raw_data

            if decision == 'approve':
                # 使用AI建议的映射
                final_data = review.row_data.ai_analysis.get('suggested_mapping', {})
            else:  # modify
                # 使用人工修正的数据
                final_data = corrected_data or {}

            # 提取产品编码映射
            original_code = raw_data.get('产品编码', '').strip()
            if not original_code:
                return mappings

            # 从最终数据中提取标准化信息
            standardized_code = final_data.get('产品编码', original_code)
            brand = final_data.get('品牌', raw_data.get('品牌', ''))
            category = final_data.get('分类', raw_data.get('分类', ''))

            # 计算置信度
            confidence = self._calculate_mapping_confidence(
                review, decision, final_data
            )

            # 构建映射数据
            mapping = {
                'original_code': original_code,
                'standardized_code': standardized_code,
                'brand': brand,
                'category': category,
                'confidence': confidence,
                'source': 'learned',  # 从人工审核学习获得
                'pattern_info': {
                    'review_id': review.id,
                    'decision': decision,
                    'ai_confidence': review.row_data.ai_confidence or 0.0,
                    'review_date': timezone.now().isoformat()
                },
                'validation_rules': {
                    'min_confidence': 0.7,
                    'requires_human_verification': decision == 'modify'
                }
            }

            mappings.append(mapping)

        except Exception as e:
            logger.error(f"提取映射数据失败: {str(e)}")

        return mappings

    def _calculate_mapping_confidence(self,
                                    review: ReviewQueue,
                                    decision: str,
                                    final_data: Dict[str, Any]) -> float:
        """
        计算映射规则的置信度

        Args:
            review: 审核队列项
            decision: 审核决定
            final_data: 最终数据

        Returns:
            置信度分数 (0-1)
        """
        base_confidence = 0.8  # 基础置信度

        # 根据审核决定调整
        if decision == 'approve':
            # 直接批准，置信度较高
            confidence = base_confidence + 0.15
        else:  # modify
            # 需要修改，置信度中等
            confidence = base_confidence

        # 根据AI原始置信度调整
        ai_confidence = review.row_data.ai_confidence or 0.0
        if ai_confidence > 0.8:
            confidence += 0.05
        elif ai_confidence < 0.5:
            confidence -= 0.1

        # 根据数据完整性调整
        required_fields = ['产品编码', '品牌', '分类']
        complete_fields = sum(1 for field in required_fields if final_data.get(field))
        completeness_ratio = complete_fields / len(required_fields)
        confidence *= completeness_ratio

        # 确保在合理范围内
        return max(0.1, min(1.0, confidence))

    def _create_or_update_mapping_rule(self,
                                     mapping_data: Dict[str, Any],
                                     user: User):
        """
        创建或更新映射规则

        Args:
            mapping_data: 映射数据
            user: 审核用户
        """
        try:
            original_code = mapping_data['original_code']
            brand = mapping_data['brand']

            # 检查是否已存在相同的映射规则
            existing_rule = CodeMappingRule.objects.filter(
                original_code=original_code,
                brand=brand
            ).first()

            if existing_rule:
                # 更新现有规则
                self._update_existing_rule(existing_rule, mapping_data, user)
            else:
                # 创建新规则
                self._create_new_rule(mapping_data, user)

        except Exception as e:
            logger.error(f"创建或更新映射规则失败: {str(e)}")

    def _update_existing_rule(self,
                            rule: CodeMappingRule,
                            mapping_data: Dict[str, Any],
                            user: User):
        """
        更新现有的映射规则

        Args:
            rule: 现有规则
            mapping_data: 新的映射数据
            user: 审核用户
        """
        # 更新置信度（取加权平均）
        old_weight = rule.usage_count
        new_weight = 1
        total_weight = old_weight + new_weight

        if total_weight > 0:
            rule.confidence = (
                (rule.confidence * old_weight + mapping_data['confidence'] * new_weight)
                / total_weight
            )

        # 更新其他字段
        rule.standardized_code = mapping_data['standardized_code']
        rule.category = mapping_data['category']

        # 增加使用次数
        rule.increment_usage(success=True)

        # 更新模式信息
        if 'pattern_info' in mapping_data:
            rule.pattern_info.update(mapping_data['pattern_info'])

        rule.save()

        logger.info(f"更新映射规则: {rule.original_code} → {rule.standardized_code}")

    def _create_new_rule(self,
                        mapping_data: Dict[str, Any],
                        user: User):
        """
        创建新的映射规则

        Args:
            mapping_data: 映射数据
            user: 审核用户
        """
        rule = CodeMappingRule.objects.create(
            original_code=mapping_data['original_code'],
            standardized_code=mapping_data['standardized_code'],
            brand=mapping_data['brand'],
            category=mapping_data['category'],
            confidence=mapping_data['confidence'],
            source=mapping_data['source'],
            usage_count=1,
            success_rate=1.0,
            pattern_info=mapping_data.get('pattern_info', {}),
            validation_rules=mapping_data.get('validation_rules', {})
        )

        logger.info(f"创建新映射规则: {rule.original_code} → {rule.standardized_code}")

    def _update_parser_databases(self, review: ReviewQueue, decision: str,
                                corrected_data: Dict[str, Any], user: User):
        """
        更新解析器数据库（事务性操作）

        Args:
            review: 审核记录
            decision: 审核决定 ('approve' 或 'modify')
            corrected_data: 修正后的数据
            user: 审核用户
        """
        from django.db import transaction
        import time

        start_time = time.time()
        context = {
            'review_id': review.id,
            'decision': decision,
            'user_id': user.id if user else None
        }

        try:
            logger.info(f"开始更新解析器数据库 - 审核ID: {review.id}, 决定: {decision}")

            # 获取AI分析结果和原始数据
            ai_analysis = review.ai_analysis
            original_data = review.row_data.raw_data if review.row_data else {}

            # 确定最终数据
            if decision == 'approve':
                final_data = ai_analysis.suggested_mapping if ai_analysis else {}
            else:  # modify
                final_data = corrected_data or {}

            # 提取解析器更新所需的数据
            parser_update_data = self._extract_parser_update_data(
                original_data, final_data, ai_analysis, decision
            )

            if not parser_update_data:
                logger.info("没有需要更新的解析器数据")
                return

            # 使用数据库事务确保原子性
            with transaction.atomic():
                # 创建保存点，用于部分回滚
                savepoint = transaction.savepoint()

                try:
                    # 记录更新开始
                    update_results = {
                        'dimension_extractor': False,
                        'brand_analyzer': False,
                        'dynamic_mapping': False,
                        'errors': []
                    }

                    # 更新尺寸提取器规则
                    try:
                        self._update_dimension_extractor_rules(parser_update_data)
                        update_results['dimension_extractor'] = True
                        logger.info("尺寸提取器规则更新成功")
                    except Exception as e:
                        error_context = {**context, 'component': 'dimension_extractor', 'data': parser_update_data.get('dimension_rules', {})}
                        error_result = self._handle_parser_update_error(e, error_context)
                        update_results['errors'].append(f"尺寸提取器更新失败: {e}")
                        logger.error(f"尺寸提取器规则更新失败: {error_result}")

                    # 更新品牌分析器规则
                    try:
                        self._update_brand_analyzer_rules(parser_update_data)
                        update_results['brand_analyzer'] = True
                        logger.info("品牌分析器规则更新成功")
                    except Exception as e:
                        error_context = {**context, 'component': 'brand_analyzer', 'data': parser_update_data.get('brand_mappings', {})}
                        error_result = self._handle_parser_update_error(e, error_context)
                        update_results['errors'].append(f"品牌分析器更新失败: {e}")
                        logger.error(f"品牌分析器规则更新失败: {error_result}")

                    # 更新动态映射规则（文件操作，不在事务中）
                    try:
                        self._update_dynamic_mapping_rules(parser_update_data)
                        update_results['dynamic_mapping'] = True
                        logger.info("动态映射规则更新成功")
                    except Exception as e:
                        error_context = {**context, 'component': 'dynamic_mapping', 'data': parser_update_data.get('dynamic_mappings', {})}
                        error_result = self._handle_parser_update_error(e, error_context)
                        update_results['errors'].append(f"动态映射更新失败: {e}")
                        logger.error(f"动态映射规则更新失败: {error_result}")

                    # 检查更新结果
                    successful_updates = sum([
                        update_results['dimension_extractor'],
                        update_results['brand_analyzer'],
                        update_results['dynamic_mapping']
                    ])

                    if successful_updates == 0:
                        # 所有更新都失败，回滚事务
                        transaction.savepoint_rollback(savepoint)
                        logger.error("所有解析器更新都失败，回滚事务")
                        return

                    elif successful_updates < 3:
                        # 部分更新失败，记录警告但不回滚
                        logger.warning(f"部分解析器更新失败 - 成功: {successful_updates}/3")
                        logger.warning(f"失败详情: {update_results['errors']}")

                    # 记录更新统计
                    self._record_parser_update_statistics(
                        review.id, decision, update_results, parser_update_data
                    )

                    # 记录性能指标
                    end_time = time.time()
                    self._log_parser_update_performance(start_time, end_time, update_results, context)

                    # 提交事务
                    transaction.savepoint_commit(savepoint)
                    logger.info(f"解析器数据库更新完成 - 审核ID: {review.id}, 成功: {successful_updates}/3, 耗时: {end_time - start_time:.2f}秒")

                except Exception as e:
                    # 回滚到保存点
                    transaction.savepoint_rollback(savepoint)
                    error_context = {**context, 'component': 'transaction', 'operation': 'commit'}
                    error_result = self._handle_parser_update_error(e, error_context)
                    logger.error(f"解析器更新事务失败，已回滚 - 审核ID: {review.id}, 错误详情: {error_result}")
                    raise

        except Exception as e:
            end_time = time.time()
            error_context = {**context, 'component': 'main_process', 'duration': end_time - start_time}
            error_result = self._handle_parser_update_error(e, error_context)
            logger.error(f"更新解析器数据库失败 - 审核ID: {review.id}, 错误详情: {error_result}")
            # 不抛出异常，避免影响主审核流程

    def _extract_parser_update_data(self, original_data: Dict[str, Any],
                                   final_data: Dict[str, Any],
                                   ai_analysis: Any, decision: str) -> Dict[str, Any]:
        """
        从审核数据中提取解析器更新所需的数据

        Args:
            original_data: 原始数据
            final_data: 最终数据
            ai_analysis: AI分析结果
            decision: 审核决定

        Returns:
            解析器更新数据
        """
        try:
            update_data = {
                'dimension_rules': {},
                'brand_mappings': {},
                'dynamic_mappings': {},
                'metadata': {
                    'decision': decision,
                    'timestamp': timezone.now().isoformat(),
                    'confidence': getattr(ai_analysis, 'confidence', 0.0) if ai_analysis else 0.0
                }
            }

            # 提取尺寸相关规则
            if '产品编码' in original_data and any(dim in final_data for dim in ['宽度', '高度', '深度']):
                update_data['dimension_rules'] = {
                    'product_code': original_data.get('产品编码', ''),
                    'dimensions': {
                        'width': final_data.get('宽度', 0),
                        'height': final_data.get('高度', 0),
                        'depth': final_data.get('深度', 0)
                    },
                    'extraction_source': 'human_review' if decision == 'modify' else 'ai_approved'
                }

            # 提取品牌映射规则
            if '品牌' in final_data or '系列' in final_data:
                update_data['brand_mappings'] = {
                    'product_code': original_data.get('产品编码', ''),
                    'brand': final_data.get('品牌', ''),
                    'series': final_data.get('系列', ''),
                    'category': final_data.get('分类', ''),
                    'mapping_source': 'human_review' if decision == 'modify' else 'ai_approved'
                }

            # 提取动态映射规则
            dynamic_fields = ['类型代码', '配置代码', '开门方向']
            dynamic_data = {field: final_data.get(field) for field in dynamic_fields if field in final_data}
            if dynamic_data:
                update_data['dynamic_mappings'] = {
                    'product_code': original_data.get('产品编码', ''),
                    'mappings': dynamic_data,
                    'mapping_source': 'human_review' if decision == 'modify' else 'ai_approved'
                }

            return update_data

        except Exception as e:
            logger.error(f"提取解析器更新数据失败: {e}")
            return {}

    def _update_dimension_extractor_rules(self, update_data: Dict[str, Any]):
        """
        更新尺寸提取器规则

        Args:
            update_data: 更新数据
        """
        try:
            dimension_rules = update_data.get('dimension_rules', {})
            if not dimension_rules:
                return

            product_code = dimension_rules.get('product_code', '')
            dimensions = dimension_rules.get('dimensions', {})
            extraction_source = dimension_rules.get('extraction_source', 'ai_approved')

            logger.info(f"更新尺寸提取器规则: {product_code}")

            # 分析产品编码模式
            code_pattern = self._analyze_code_pattern(product_code, dimensions)
            if code_pattern:
                self._create_or_update_dimension_rule(
                    code_pattern, dimensions, extraction_source, update_data.get('metadata', {})
                )

            # 如果有描述信息，也可以分析描述模式
            # 这里暂时专注于编码模式

            logger.info("尺寸提取器规则更新完成")

        except Exception as e:
            logger.error(f"更新尺寸提取器规则失败: {e}")

    def _analyze_code_pattern(self, product_code: str, dimensions: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        分析产品编码模式

        Args:
            product_code: 产品编码
            dimensions: 尺寸信息

        Returns:
            分析出的模式信息
        """
        try:
            if not product_code or not any(dimensions.values()):
                return None

            # 分析ROYANA标准格式: N-U30-7256-L
            import re
            royana_match = re.match(r'([NTLHG])-([A-Z]+)(\d{2,3})-(\d{4,5})-?([LR/]*)', product_code)
            if royana_match:
                series, cabinet_type, width_code, dimension_code, door_swing = royana_match.groups()

                # 构建模式信息
                pattern_info = {
                    'pattern_type': 'royana_standard',
                    'regex_pattern': r'([NTLHG])-([A-Z]+)(\d{2,3})-(\d{4,5})-?([LR/]*)',
                    'width_extraction': f'group_3_as_width_cm',  # 第3组作为宽度(cm)
                    'dimension_code_mapping': {
                        dimension_code: {
                            'width': dimensions.get('width', 0),
                            'height': dimensions.get('height', 0),
                            'depth': dimensions.get('depth', 0)
                        }
                    },
                    'cabinet_type_mapping': {
                        cabinet_type: {
                            'default_height': dimensions.get('height', 0),
                            'default_depth': dimensions.get('depth', 0)
                        }
                    }
                }

                return pattern_info

            # 可以添加其他品牌的模式分析
            return None

        except Exception as e:
            logger.error(f"分析编码模式失败: {e}")
            return None

    def _create_or_update_dimension_rule(self, pattern_info: Dict[str, Any],
                                       dimensions: Dict[str, Any],
                                       extraction_source: str,
                                       metadata: Dict[str, Any]):
        """
        创建或更新尺寸提取规则

        Args:
            pattern_info: 模式信息
            dimensions: 尺寸信息
            extraction_source: 提取来源
            metadata: 元数据
        """
        try:
            pattern_type = pattern_info.get('pattern_type', 'unknown')
            regex_pattern = pattern_info.get('regex_pattern', '')

            # 生成规则名称
            rule_name = f"{pattern_type}_dimension_extraction"

            # 查找现有规则
            existing_rule = DimensionExtractionRule.objects.filter(
                rule_name=rule_name,
                brand='royana',  # 暂时硬编码，后续可以从数据中提取
                rule_type='code_pattern'
            ).first()

            # 计算置信度
            confidence = self._calculate_dimension_rule_confidence(
                extraction_source, metadata.get('confidence', 0.0)
            )

            if existing_rule:
                # 更新现有规则
                self._update_existing_dimension_rule(
                    existing_rule, pattern_info, dimensions, confidence
                )
            else:
                # 创建新规则
                self._create_new_dimension_rule(
                    rule_name, pattern_info, dimensions, confidence, extraction_source, metadata
                )

        except Exception as e:
            logger.error(f"创建或更新尺寸提取规则失败: {e}")

    def _calculate_dimension_rule_confidence(self, extraction_source: str, ai_confidence: float) -> float:
        """
        计算尺寸提取规则的置信度

        Args:
            extraction_source: 提取来源
            ai_confidence: AI置信度

        Returns:
            计算出的置信度
        """
        base_confidence = 0.7

        # 根据来源调整置信度
        if extraction_source == 'human_review':
            base_confidence += 0.2  # 人工审核的置信度更高
        elif extraction_source == 'ai_approved':
            base_confidence += 0.1

        # 考虑AI置信度
        if ai_confidence > 0.8:
            base_confidence += 0.05
        elif ai_confidence < 0.5:
            base_confidence -= 0.1

        # 确保在合理范围内
        return max(0.1, min(1.0, base_confidence))

    def _update_existing_dimension_rule(self, rule: DimensionExtractionRule,
                                      pattern_info: Dict[str, Any],
                                      dimensions: Dict[str, Any],
                                      new_confidence: float):
        """
        更新现有的尺寸提取规则

        Args:
            rule: 现有规则
            pattern_info: 模式信息
            dimensions: 尺寸信息
            new_confidence: 新置信度
        """
        try:
            # 更新模式信息（合并）
            current_pattern = rule.pattern
            if isinstance(current_pattern, str):
                import json
                try:
                    current_pattern = json.loads(current_pattern)
                except:
                    current_pattern = {}

            # 合并维度代码映射
            if 'dimension_code_mapping' in pattern_info:
                if 'dimension_code_mapping' not in current_pattern:
                    current_pattern['dimension_code_mapping'] = {}
                current_pattern['dimension_code_mapping'].update(
                    pattern_info['dimension_code_mapping']
                )

            # 合并柜体类型映射
            if 'cabinet_type_mapping' in pattern_info:
                if 'cabinet_type_mapping' not in current_pattern:
                    current_pattern['cabinet_type_mapping'] = {}
                current_pattern['cabinet_type_mapping'].update(
                    pattern_info['cabinet_type_mapping']
                )

            # 更新规则
            rule.pattern = json.dumps(current_pattern, ensure_ascii=False)
            rule.update_confidence(new_confidence)
            rule.increment_usage(success=True)

            # 更新示例尺寸
            rule.extracted_dimensions = dimensions
            rule.save()

            logger.info(f"更新尺寸提取规则: {rule.rule_name}")

        except Exception as e:
            logger.error(f"更新现有尺寸提取规则失败: {e}")

    def _create_new_dimension_rule(self, rule_name: str, pattern_info: Dict[str, Any],
                                 dimensions: Dict[str, Any], confidence: float,
                                 extraction_source: str, metadata: Dict[str, Any]):
        """
        创建新的尺寸提取规则

        Args:
            rule_name: 规则名称
            pattern_info: 模式信息
            dimensions: 尺寸信息
            confidence: 置信度
            extraction_source: 提取来源
            metadata: 元数据
        """
        try:
            import json

            rule = DimensionExtractionRule.objects.create(
                rule_name=rule_name,
                rule_type='code_pattern',
                dimension_type='all',
                pattern=json.dumps(pattern_info, ensure_ascii=False),
                brand='royana',
                extracted_dimensions=dimensions,
                confidence=confidence,
                usage_count=1,
                success_count=1,
                success_rate=1.0,
                source='learned',
                metadata={
                    'extraction_source': extraction_source,
                    'created_from_review': True,
                    'ai_confidence': metadata.get('confidence', 0.0),
                    'timestamp': metadata.get('timestamp', timezone.now().isoformat())
                }
            )

            logger.info(f"创建新尺寸提取规则: {rule.rule_name}")

        except Exception as e:
            logger.error(f"创建新尺寸提取规则失败: {e}")

    def _update_brand_analyzer_rules(self, update_data: Dict[str, Any]):
        """
        更新品牌分析器规则

        Args:
            update_data: 更新数据
        """
        try:
            brand_mappings = update_data.get('brand_mappings', {})
            if not brand_mappings:
                return

            product_code = brand_mappings.get('product_code', '')
            brand = brand_mappings.get('brand', '')
            series = brand_mappings.get('series', '')
            category = brand_mappings.get('category', '')
            mapping_source = brand_mappings.get('mapping_source', 'ai_approved')

            logger.info(f"更新品牌分析器规则: {brand} - {series}")

            # 分析并更新各种映射规则
            self._update_series_code_mapping(product_code, series, brand, mapping_source, update_data.get('metadata', {}))
            self._update_cabinet_type_mapping(product_code, category, brand, mapping_source, update_data.get('metadata', {}))
            self._update_brand_recognition_mapping(product_code, brand, mapping_source, update_data.get('metadata', {}))

            logger.info("品牌分析器规则更新完成")

        except Exception as e:
            logger.error(f"更新品牌分析器规则失败: {e}")

    def _update_series_code_mapping(self, product_code: str, series: str, brand: str,
                                  mapping_source: str, metadata: Dict[str, Any]):
        """
        更新系列代码映射

        Args:
            product_code: 产品编码
            series: 系列名称
            brand: 品牌
            mapping_source: 映射来源
            metadata: 元数据
        """
        try:
            if not product_code or not series:
                return

            # 从产品编码中提取系列代码
            import re
            series_code_match = re.match(r'([NTLHG])-', product_code)
            if series_code_match:
                series_code = series_code_match.group(1)

                # 创建或更新系列代码映射规则
                self._create_or_update_brand_mapping_rule(
                    rule_name=f"{brand}_series_code_mapping",
                    mapping_type='series_code',
                    brand=brand,
                    source_code=series_code,
                    target_value=series,
                    mapping_context={
                        'product_code_example': product_code,
                        'extraction_pattern': r'([NTLHG])-',
                        'mapping_source': mapping_source
                    },
                    metadata=metadata
                )

        except Exception as e:
            logger.error(f"更新系列代码映射失败: {e}")

    def _update_cabinet_type_mapping(self, product_code: str, category: str, brand: str,
                                   mapping_source: str, metadata: Dict[str, Any]):
        """
        更新柜体类型映射

        Args:
            product_code: 产品编码
            category: 分类
            brand: 品牌
            mapping_source: 映射来源
            metadata: 元数据
        """
        try:
            if not product_code or not category:
                return

            # 从产品编码中提取柜体类型代码
            import re
            cabinet_type_match = re.match(r'[NTLHG]-([A-Z]+)', product_code)
            if cabinet_type_match:
                cabinet_type_code = cabinet_type_match.group(1)

                # 创建或更新柜体类型映射规则
                self._create_or_update_brand_mapping_rule(
                    rule_name=f"{brand}_cabinet_type_mapping",
                    mapping_type='cabinet_type',
                    brand=brand,
                    source_code=cabinet_type_code,
                    target_value=category,
                    mapping_context={
                        'product_code_example': product_code,
                        'extraction_pattern': r'[NTLHG]-([A-Z]+)',
                        'mapping_source': mapping_source
                    },
                    metadata=metadata
                )

        except Exception as e:
            logger.error(f"更新柜体类型映射失败: {e}")

    def _update_brand_recognition_mapping(self, product_code: str, brand: str,
                                        mapping_source: str, metadata: Dict[str, Any]):
        """
        更新品牌识别映射

        Args:
            product_code: 产品编码
            brand: 品牌
            mapping_source: 映射来源
            metadata: 元数据
        """
        try:
            if not product_code or not brand:
                return

            # 提取产品编码的品牌特征
            brand_pattern = self._extract_brand_pattern(product_code)
            if brand_pattern:
                # 创建或更新品牌识别映射规则
                self._create_or_update_brand_mapping_rule(
                    rule_name=f"{brand}_brand_recognition",
                    mapping_type='brand_recognition',
                    brand=brand,
                    source_code=brand_pattern,
                    target_value=brand,
                    mapping_context={
                        'product_code_example': product_code,
                        'pattern_description': f"识别{brand}品牌的编码模式",
                        'mapping_source': mapping_source
                    },
                    metadata=metadata
                )

        except Exception as e:
            logger.error(f"更新品牌识别映射失败: {e}")

    def _extract_brand_pattern(self, product_code: str) -> Optional[str]:
        """
        提取品牌模式

        Args:
            product_code: 产品编码

        Returns:
            品牌模式字符串
        """
        try:
            # ROYANA品牌的典型模式
            import re
            if re.match(r'[NTLHG]-[A-Z]+\d+-\d+-?[LR/]*', product_code):
                return 'royana_standard_pattern'

            # 可以添加其他品牌的模式识别
            return None

        except Exception as e:
            logger.error(f"提取品牌模式失败: {e}")
            return None

    def _create_or_update_brand_mapping_rule(self, rule_name: str, mapping_type: str,
                                           brand: str, source_code: str, target_value: str,
                                           mapping_context: Dict[str, Any], metadata: Dict[str, Any]):
        """
        创建或更新品牌映射规则

        Args:
            rule_name: 规则名称
            mapping_type: 映射类型
            brand: 品牌
            source_code: 源代码
            target_value: 目标值
            mapping_context: 映射上下文
            metadata: 元数据
        """
        try:
            # 查找现有规则
            existing_rule = BrandMappingRule.objects.filter(
                source_code=source_code,
                brand=brand,
                mapping_type=mapping_type
            ).first()

            # 计算置信度
            confidence = self._calculate_brand_mapping_confidence(
                mapping_context.get('mapping_source', 'ai_approved'),
                metadata.get('confidence', 0.0)
            )

            if existing_rule:
                # 更新现有规则
                existing_rule.target_value = target_value
                existing_rule.mapping_context.update(mapping_context)
                existing_rule.update_confidence(confidence)
                existing_rule.increment_usage(success=True)
                existing_rule.save()

                logger.info(f"更新品牌映射规则: {source_code} → {target_value}")
            else:
                # 创建新规则
                rule = BrandMappingRule.objects.create(
                    rule_name=rule_name,
                    mapping_type=mapping_type,
                    brand=brand,
                    source_code=source_code,
                    target_value=target_value,
                    mapping_context=mapping_context,
                    confidence=confidence,
                    usage_count=1,
                    success_count=1,
                    success_rate=1.0,
                    source='learned',
                    metadata={
                        'mapping_source': mapping_context.get('mapping_source', 'ai_approved'),
                        'created_from_review': True,
                        'ai_confidence': metadata.get('confidence', 0.0),
                        'timestamp': metadata.get('timestamp', timezone.now().isoformat())
                    }
                )

                logger.info(f"创建新品牌映射规则: {source_code} → {target_value}")

        except Exception as e:
            logger.error(f"创建或更新品牌映射规则失败: {e}")

    def _calculate_brand_mapping_confidence(self, mapping_source: str, ai_confidence: float) -> float:
        """
        计算品牌映射规则的置信度

        Args:
            mapping_source: 映射来源
            ai_confidence: AI置信度

        Returns:
            计算出的置信度
        """
        base_confidence = 0.75

        # 根据来源调整置信度
        if mapping_source == 'human_review':
            base_confidence += 0.15  # 人工审核的置信度更高
        elif mapping_source == 'ai_approved':
            base_confidence += 0.05

        # 考虑AI置信度
        if ai_confidence > 0.8:
            base_confidence += 0.05
        elif ai_confidence < 0.5:
            base_confidence -= 0.1

        # 确保在合理范围内
        return max(0.1, min(1.0, base_confidence))

    def _update_dynamic_mapping_rules(self, update_data: Dict[str, Any]):
        """
        更新动态映射规则

        Args:
            update_data: 更新数据
        """
        try:
            dynamic_mappings = update_data.get('dynamic_mappings', {})
            if not dynamic_mappings:
                return

            product_code = dynamic_mappings.get('product_code', '')
            mappings = dynamic_mappings.get('mappings', {})
            mapping_source = dynamic_mappings.get('mapping_source', 'ai_approved')

            logger.info(f"更新动态映射规则: {product_code}")

            # 从产品编码中智能提取品牌
            brand_code = self._extract_brand_from_code(product_code)

            # 使用动态映射更新器
            dynamic_updater = get_dynamic_updater()

            # 构建更详细的映射数据
            mappings_to_update = self._build_dynamic_mapping_data(
                product_code, mappings, mapping_source, update_data.get('metadata', {})
            )

            # 更新映射文件
            success = dynamic_updater.update_brand_mappings(
                brand_code, mappings_to_update, auto_backup=True
            )

            if success:
                # 记录更新成功的统计信息
                self._record_dynamic_mapping_success(product_code, mappings, brand_code)
                logger.info("动态映射规则更新完成")
            else:
                logger.warning("动态映射规则更新失败")

        except Exception as e:
            logger.error(f"更新动态映射规则失败: {e}")

    def _extract_brand_from_code(self, product_code: str) -> str:
        """
        从产品编码中提取品牌

        Args:
            product_code: 产品编码

        Returns:
            品牌代码
        """
        try:
            # ROYANA品牌的典型模式
            import re
            if re.match(r'[NTLHG]-[A-Z]+\d+-\d+-?[LR/]*', product_code):
                return 'royana'

            # 可以添加其他品牌的识别逻辑
            # 例如：LUNA品牌可能有不同的模式

            # 默认返回royana
            return 'royana'

        except Exception as e:
            logger.error(f"从产品编码提取品牌失败: {e}")
            return 'royana'

    def _build_dynamic_mapping_data(self, product_code: str, mappings: Dict[str, Any],
                                  mapping_source: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        构建动态映射数据

        Args:
            product_code: 产品编码
            mappings: 映射数据
            mapping_source: 映射来源
            metadata: 元数据

        Returns:
            构建的映射数据
        """
        try:
            # 基础映射数据
            mapping_data = {
                'product_code_mappings': {
                    product_code: mappings
                },
                'metadata': {
                    'source': mapping_source,
                    'timestamp': metadata.get('timestamp', timezone.now().isoformat()),
                    'confidence': metadata.get('confidence', 0.0),
                    'created_from_review': True
                }
            }

            # 添加特定字段的映射规则
            if '类型代码' in mappings:
                mapping_data['type_code_mappings'] = {
                    mappings['类型代码']: {
                        'product_code_example': product_code,
                        'mapping_source': mapping_source,
                        'confidence': self._calculate_field_confidence('类型代码', mapping_source, metadata)
                    }
                }

            if '配置代码' in mappings:
                mapping_data['config_code_mappings'] = {
                    mappings['配置代码']: {
                        'product_code_example': product_code,
                        'mapping_source': mapping_source,
                        'confidence': self._calculate_field_confidence('配置代码', mapping_source, metadata)
                    }
                }

            if '开门方向' in mappings:
                mapping_data['door_swing_mappings'] = {
                    self._extract_door_swing_code(product_code): mappings['开门方向']
                }

            return mapping_data

        except Exception as e:
            logger.error(f"构建动态映射数据失败: {e}")
            return {
                'product_code_mappings': {product_code: mappings},
                'metadata': metadata
            }

    def _extract_door_swing_code(self, product_code: str) -> str:
        """
        从产品编码中提取开门方向代码

        Args:
            product_code: 产品编码

        Returns:
            开门方向代码
        """
        try:
            import re
            # ROYANA编码中开门方向通常在最后
            door_match = re.search(r'-([LR/]+)$', product_code)
            if door_match:
                return door_match.group(1)

            # 如果没有明确的开门方向代码，返回空字符串
            return ''

        except Exception as e:
            logger.error(f"提取开门方向代码失败: {e}")
            return ''

    def _calculate_field_confidence(self, field_name: str, mapping_source: str,
                                  metadata: Dict[str, Any]) -> float:
        """
        计算特定字段的置信度

        Args:
            field_name: 字段名称
            mapping_source: 映射来源
            metadata: 元数据

        Returns:
            字段置信度
        """
        base_confidence = 0.7

        # 根据字段类型调整基础置信度
        field_confidence_map = {
            '类型代码': 0.8,  # 类型代码通常比较稳定
            '配置代码': 0.75,  # 配置代码中等稳定
            '开门方向': 0.85   # 开门方向相对简单
        }

        base_confidence = field_confidence_map.get(field_name, 0.7)

        # 根据来源调整
        if mapping_source == 'human_review':
            base_confidence += 0.1
        elif mapping_source == 'ai_approved':
            base_confidence += 0.05

        # 考虑AI置信度
        ai_confidence = metadata.get('confidence', 0.0)
        if ai_confidence > 0.8:
            base_confidence += 0.05
        elif ai_confidence < 0.5:
            base_confidence -= 0.05

        return max(0.1, min(1.0, base_confidence))

    def _record_dynamic_mapping_success(self, product_code: str, mappings: Dict[str, Any],
                                      brand_code: str):
        """
        记录动态映射更新成功的统计信息

        Args:
            product_code: 产品编码
            mappings: 映射数据
            brand_code: 品牌代码
        """
        try:
            # 这里可以记录到数据库或日志中，用于后续分析
            success_info = {
                'product_code': product_code,
                'brand_code': brand_code,
                'mappings_count': len(mappings),
                'mapping_fields': list(mappings.keys()),
                'timestamp': timezone.now().isoformat()
            }

            logger.info(f"动态映射更新成功统计: {success_info}")

            # 可以考虑将这些统计信息存储到专门的统计表中
            # 用于分析映射更新的效果和频率

        except Exception as e:
            logger.error(f"记录动态映射成功统计失败: {e}")

    def _record_parser_update_statistics(self, review_id: int, decision: str,
                                       update_results: Dict[str, Any],
                                       parser_update_data: Dict[str, Any]):
        """
        记录解析器更新统计信息

        Args:
            review_id: 审核ID
            decision: 审核决定
            update_results: 更新结果
            parser_update_data: 解析器更新数据
        """
        try:
            statistics = {
                'review_id': review_id,
                'decision': decision,
                'timestamp': timezone.now().isoformat(),
                'update_results': update_results,
                'data_summary': {
                    'has_dimension_rules': bool(parser_update_data.get('dimension_rules')),
                    'has_brand_mappings': bool(parser_update_data.get('brand_mappings')),
                    'has_dynamic_mappings': bool(parser_update_data.get('dynamic_mappings')),
                },
                'success_rate': sum([
                    update_results.get('dimension_extractor', False),
                    update_results.get('brand_analyzer', False),
                    update_results.get('dynamic_mapping', False)
                ]) / 3.0
            }

            logger.info(f"解析器更新统计: {statistics}")

            # 可以考虑将统计信息存储到专门的统计表中
            # 用于后续的效果分析和系统优化

        except Exception as e:
            logger.error(f"记录解析器更新统计失败: {e}")

    def _handle_parser_update_error(self, error: Exception, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理解析器更新错误

        Args:
            error: 异常对象
            context: 错误上下文信息

        Returns:
            错误处理结果
        """
        try:
            error_info = {
                'error_type': type(error).__name__,
                'error_message': str(error),
                'context': context,
                'timestamp': timezone.now().isoformat(),
                'severity': self._determine_error_severity(error, context)
            }

            # 根据错误严重程度决定处理方式
            if error_info['severity'] == 'critical':
                logger.critical(f"解析器更新严重错误: {error_info}")
                # 可以考虑发送告警通知
            elif error_info['severity'] == 'high':
                logger.error(f"解析器更新高级错误: {error_info}")
            elif error_info['severity'] == 'medium':
                logger.warning(f"解析器更新中级错误: {error_info}")
            else:
                logger.info(f"解析器更新低级错误: {error_info}")

            return {
                'handled': True,
                'error_info': error_info,
                'should_retry': self._should_retry_update(error, context),
                'recovery_suggestions': self._get_recovery_suggestions(error, context)
            }

        except Exception as e:
            logger.error(f"错误处理器本身发生错误: {e}")
            return {
                'handled': False,
                'error_info': {'error_message': str(error)},
                'should_retry': False,
                'recovery_suggestions': []
            }

    def _determine_error_severity(self, error: Exception, context: Dict[str, Any]) -> str:
        """
        确定错误严重程度

        Args:
            error: 异常对象
            context: 错误上下文

        Returns:
            错误严重程度 (critical, high, medium, low)
        """
        try:
            error_type = type(error).__name__
            error_message = str(error).lower()

            # 数据库相关错误通常比较严重
            if 'database' in error_message or 'connection' in error_message:
                return 'critical'

            # 数据完整性错误
            if 'integrity' in error_message or 'constraint' in error_message:
                return 'high'

            # 文件操作错误
            if 'file' in error_message or 'permission' in error_message:
                return 'medium'

            # 数据验证错误
            if 'validation' in error_message or 'invalid' in error_message:
                return 'medium'

            # 其他错误
            return 'low'

        except Exception:
            return 'medium'  # 默认中等严重程度

    def _should_retry_update(self, error: Exception, context: Dict[str, Any]) -> bool:
        """
        判断是否应该重试更新

        Args:
            error: 异常对象
            context: 错误上下文

        Returns:
            是否应该重试
        """
        try:
            error_message = str(error).lower()

            # 临时性错误可以重试
            temporary_errors = [
                'timeout', 'connection', 'network', 'temporary',
                'busy', 'locked', 'unavailable'
            ]

            for temp_error in temporary_errors:
                if temp_error in error_message:
                    return True

            # 数据完整性错误不应该重试
            permanent_errors = [
                'integrity', 'constraint', 'duplicate', 'invalid',
                'permission', 'not found', 'does not exist'
            ]

            for perm_error in permanent_errors:
                if perm_error in error_message:
                    return False

            # 默认不重试
            return False

        except Exception:
            return False

    def _get_recovery_suggestions(self, error: Exception, context: Dict[str, Any]) -> List[str]:
        """
        获取错误恢复建议

        Args:
            error: 异常对象
            context: 错误上下文

        Returns:
            恢复建议列表
        """
        try:
            suggestions = []
            error_message = str(error).lower()

            if 'database' in error_message:
                suggestions.extend([
                    "检查数据库连接状态",
                    "验证数据库权限配置",
                    "检查数据库服务是否正常运行"
                ])

            if 'constraint' in error_message or 'integrity' in error_message:
                suggestions.extend([
                    "检查数据完整性约束",
                    "验证外键关系是否正确",
                    "确认唯一约束是否冲突"
                ])

            if 'file' in error_message:
                suggestions.extend([
                    "检查文件路径是否存在",
                    "验证文件读写权限",
                    "确认磁盘空间是否充足"
                ])

            if 'permission' in error_message:
                suggestions.extend([
                    "检查用户权限配置",
                    "验证文件系统权限",
                    "确认数据库用户权限"
                ])

            if not suggestions:
                suggestions.append("联系系统管理员进行进一步诊断")

            return suggestions

        except Exception:
            return ["联系系统管理员进行进一步诊断"]

    def _log_parser_update_performance(self, start_time: float, end_time: float,
                                     update_results: Dict[str, Any], context: Dict[str, Any]):
        """
        记录解析器更新性能指标

        Args:
            start_time: 开始时间
            end_time: 结束时间
            update_results: 更新结果
            context: 上下文信息
        """
        try:
            duration = end_time - start_time
            performance_metrics = {
                'duration_seconds': duration,
                'successful_updates': sum([
                    update_results.get('dimension_extractor', False),
                    update_results.get('brand_analyzer', False),
                    update_results.get('dynamic_mapping', False)
                ]),
                'total_updates': 3,
                'success_rate': sum([
                    update_results.get('dimension_extractor', False),
                    update_results.get('brand_analyzer', False),
                    update_results.get('dynamic_mapping', False)
                ]) / 3.0,
                'context': context,
                'timestamp': timezone.now().isoformat()
            }

            # 性能警告阈值
            if duration > 10.0:  # 超过10秒
                logger.warning(f"解析器更新性能警告 - 耗时: {duration:.2f}秒, 指标: {performance_metrics}")
            elif duration > 5.0:  # 超过5秒
                logger.info(f"解析器更新性能提醒 - 耗时: {duration:.2f}秒, 指标: {performance_metrics}")
            else:
                logger.debug(f"解析器更新性能正常 - 耗时: {duration:.2f}秒, 指标: {performance_metrics}")

        except Exception as e:
            logger.error(f"记录性能指标失败: {e}")

    def _process_child_reviews(self,
                              master_review: 'ReviewQueue',
                              user: User,
                              decision: str,
                              corrected_data: Dict[str, Any],
                              feedback: str) -> int:
        """
        处理子数据审核 - 自动继承主数据的审核结果

        Args:
            master_review: 主数据审核记录
            user: 审核用户
            decision: 主数据的审核决定
            corrected_data: 主数据的修正数据
            feedback: 主数据的审核反馈

        Returns:
            处理的子数据数量
        """
        try:
            # 获取所有子数据
            child_reviews = ReviewQueue.objects.filter(
                master_review=master_review,
                data_type='child',
                is_active=True
            ).select_related('row_data')

            processed_count = 0

            for child_review in child_reviews:
                try:
                    # 更新子数据的行数据状态
                    row_data = child_review.row_data

                    if decision == 'approve':
                        # 批准：使用AI建议的映射
                        row_data.status = 'approved'
                        row_data.final_mapping = row_data.ai_analysis.get('suggested_mapping', {})

                    elif decision == 'modify':
                        # 修改：使用主数据修正的数据作为模板
                        row_data.status = 'modified'
                        # 子数据继承主数据的修正结果，但保留自己的产品编码等唯一信息
                        child_corrected_data = corrected_data.copy() if corrected_data else {}
                        # 保留子数据自己的产品编码
                        original_code = row_data.raw_data.get('code', '')
                        if original_code:
                            child_corrected_data['产品编码'] = original_code
                        row_data.final_mapping = child_corrected_data

                    elif decision == 'reject':
                        # 拒绝：标记为需要重新处理
                        row_data.status = 'rejected'
                        row_data.final_mapping = {}

                    # 保存子数据的审核信息
                    row_data.reviewed_by = user
                    row_data.reviewed_at = timezone.now()
                    row_data.review_feedback = f"[自动继承主数据] {feedback}"
                    row_data.save()

                    # 完成子数据审核
                    child_review.queue_status = 'completed'
                    child_review.assigned_to = user
                    child_review.assigned_at = timezone.now()
                    child_review.completed_at = timezone.now()
                    child_review.review_notes = f"自动继承主数据审核结果: {decision}"
                    child_review.save()

                    processed_count += 1

                    logger.info(f"子数据自动处理完成: {child_review.id} -> 继承主数据 {master_review.id} 的决定: {decision}")

                except Exception as e:
                    logger.error(f"处理子数据失败: {child_review.id}, 错误: {e}")
                    continue

            logger.info(f"主数据 {master_review.id} 的子数据处理完成，共处理 {processed_count} 个子数据")
            return processed_count

        except Exception as e:
            logger.error(f"处理子数据审核失败: {e}")
            return 0
