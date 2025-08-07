"""
统一审核提交服务

将4个重复的审核提交函数统一为一个服务，保持向后兼容性
创建日期：2025-01-08
重构目标：减少重复代码，提高可维护性
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import redirect
from django.contrib import messages

from products.models import ReviewQueue, ImportRowData
from products.services.review_service import ReviewService
from products.services.enhanced_review_service import EnhancedReviewService
from products.services.product_data_storage_service import ProductDataStorageService
from products.services.enhanced_batch_processing_service import EnhancedBatchProcessingService
from products.services.rag_knowledge_service import RAGKnowledgeService

logger = logging.getLogger(__name__)


class UnifiedReviewSubmissionService:
    """
    统一审核提交服务
    
    整合4个重复的审核提交函数：
    1. submit_complete_review - 完整审核流程
    2. submit_review - 基础表单提交
    3. api_submit_review - API接口
    4. enhanced_submit_review - 增强界面
    """
    
    # 提交类型配置
    SUBMISSION_TYPES = {
        'basic': {
            'requires_storage': False,
            'requires_batch': False,
            'requires_rag': False,
            'supports_expert': False,
            'input_format': 'form',
            'output_format': 'redirect',
            'service_class': ReviewService
        },
        'complete': {
            'requires_storage': True,
            'requires_batch': True,
            'requires_rag': True,
            'supports_expert': False,
            'input_format': 'json',
            'output_format': 'json',
            'service_class': ReviewService
        },
        'api': {
            'requires_storage': False,
            'requires_batch': False,
            'requires_rag': False,
            'supports_expert': False,
            'input_format': 'json',
            'output_format': 'json',
            'service_class': ReviewService
        },
        'enhanced': {
            'requires_storage': False,
            'requires_batch': False,
            'requires_rag': False,
            'supports_expert': True,
            'input_format': 'form',
            'output_format': 'redirect',
            'service_class': EnhancedReviewService
        }
    }
    
    def __init__(self):
        self.logger = logger
    
    def submit_review(self, 
                     review_id: int,
                     user: User,
                     submission_type: str,
                     data: Dict[str, Any],
                     request=None,
                     options: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        统一的审核提交接口
        
        Args:
            review_id: 审核ID
            user: 提交用户
            submission_type: 提交类型 ('basic', 'complete', 'api', 'enhanced')
            data: 提交数据
            request: HTTP请求对象 (用于重定向)
            options: 额外选项
            
        Returns:
            统一的响应格式
        """
        start_time = timezone.now()
        options = options or {}
        
        try:
            # 验证提交类型
            if submission_type not in self.SUBMISSION_TYPES:
                return self._error_response(
                    f'无效的提交类型: {submission_type}',
                    submission_type
                )
            
            config = self.SUBMISSION_TYPES[submission_type]
            
            # 权限检查
            permission_result = self._check_permissions(review_id, user, config)
            if not permission_result['success']:
                return permission_result
            
            review = permission_result['review']
            
            # 数据验证和标准化
            validated_data = self._validate_and_normalize_data(data, config)
            if 'error' in validated_data:
                return self._error_response(validated_data['error'], submission_type)
            
            # 执行审核提交
            with transaction.atomic():
                result = self._execute_submission(
                    review, user, validated_data, config, options
                )
                
                # 计算处理时间
                processing_time = (timezone.now() - start_time).total_seconds()
                result['processing_time'] = processing_time
                
                # 格式化响应
                return self._format_response(result, config, request)
                
        except Exception as e:
            self.logger.error(f"审核提交失败: review_id={review_id}, type={submission_type}, error={str(e)}")
            return self._error_response(str(e), submission_type)
    
    def _check_permissions(self, review_id: int, user: User, config: Dict[str, Any]) -> Dict[str, Any]:
        """检查权限"""
        try:
            review = ReviewQueue.objects.select_related('row_data').get(
                id=review_id, is_active=True
            )
            
            # 基础权限检查
            if not user.is_superuser and review.assigned_to_id != user.id:
                return {
                    'success': False,
                    'error': '无权限审核此任务'
                }
            
            # 增强权限检查 (enhanced类型需要特殊权限)
            if config.get('supports_expert') and not user.has_perm('products.change_reviewqueue'):
                return {
                    'success': False,
                    'error': '无权限进行增强审核'
                }
            
            return {
                'success': True,
                'review': review
            }
            
        except ReviewQueue.DoesNotExist:
            return {
                'success': False,
                'error': '审核任务不存在'
            }
    
    def _validate_and_normalize_data(self, data: Dict[str, Any], config: Dict[str, Any]) -> Dict[str, Any]:
        """验证和标准化数据"""
        normalized = {}
        
        # 验证决定
        decision = data.get('decision')
        if not decision:
            return {'error': '缺少审核决定'}
        
        # 标准化决定值
        valid_decisions = ['approve', 'reject', 'modify']
        if config.get('supports_expert'):
            valid_decisions.append('need_expert')
        
        if decision not in valid_decisions:
            return {'error': f'无效的审核决定: {decision}'}
        
        normalized['decision'] = decision
        normalized['corrected_data'] = data.get('corrected_data', {})
        normalized['feedback'] = data.get('feedback', '')
        
        # 处理置信度评分
        confidence_rating = data.get('confidence_rating')
        if confidence_rating:
            try:
                normalized['confidence_rating'] = float(confidence_rating)
            except (ValueError, TypeError):
                normalized['confidence_rating'] = None
        else:
            normalized['confidence_rating'] = None
        
        # 完整提交类型的额外数据
        if config.get('requires_storage'):
            normalized['batch_config'] = data.get('batch_config', {})
            normalized['rag_config'] = data.get('rag_config', {})
            normalized['store_to_database'] = data.get('store_to_database', True)
        
        # 增强类型的额外数据
        if config.get('supports_expert'):
            normalized['ai_feedback'] = data.get('ai_feedback', '')
        
        return normalized
    
    def _execute_submission(self, 
                          review: ReviewQueue,
                          user: User,
                          data: Dict[str, Any],
                          config: Dict[str, Any],
                          options: Dict[str, Any]) -> Dict[str, Any]:
        """执行审核提交"""
        result = {
            'success': True,
            'review_id': review.id,
            'decision': data['decision'],
            'steps_completed': []
        }
        
        # 步骤1: 基础审核提交
        service_class = config['service_class']
        service = service_class()
        
        basic_result = service.submit_review(
            review_id=review.id,
            user=user,
            decision=data['decision'],
            corrected_data=data['corrected_data'],
            feedback=data['feedback'],
            confidence_rating=data['confidence_rating']
        )
        
        if not basic_result['success']:
            result['success'] = False
            result['error'] = basic_result['error']
            return result
        
        result['steps_completed'].append('basic_review_submitted')
        result['message'] = basic_result['message']
        
        # 步骤2: 数据存储 (仅complete类型)
        if config.get('requires_storage') and data.get('store_to_database', True):
            storage_result = self._execute_storage(review.id, data['corrected_data'], user)
            result['storage_result'] = storage_result
            if storage_result['success']:
                result['steps_completed'].append('data_stored')
        
        # 步骤3: 批处理 (仅complete类型)
        if config.get('requires_batch') and data.get('batch_config', {}).get('enabled'):
            batch_result = self._execute_batch_processing(review.id, data, user)
            result['batch_result'] = batch_result
            if batch_result['success']:
                result['steps_completed'].append('batch_processed')
        
        # 步骤4: RAG学习反馈 (仅complete类型)
        if config.get('requires_rag') and data.get('rag_config', {}).get('enabled', True):
            rag_result = self._execute_rag_learning(review.id, data['corrected_data'], user)
            result['rag_result'] = rag_result
            if rag_result['success']:
                result['steps_completed'].append('rag_feedback_submitted')
        
        # 步骤5: AI反馈记录 (仅enhanced类型)
        if config.get('supports_expert') and data.get('ai_feedback'):
            self._record_ai_feedback(review.id, user, data['ai_feedback'])
            result['steps_completed'].append('ai_feedback_recorded')
        
        return result
    
    def _execute_storage(self, review_id: int, corrected_data: Dict[str, Any], user: User) -> Dict[str, Any]:
        """执行数据存储"""
        try:
            storage_service = ProductDataStorageService()
            return storage_service.store_reviewed_product(review_id, corrected_data, user)
        except Exception as e:
            self.logger.error(f"数据存储失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def _execute_batch_processing(self, review_id: int, data: Dict[str, Any], user: User) -> Dict[str, Any]:
        """执行批处理"""
        try:
            batch_service = EnhancedBatchProcessingService()
            batch_config = data.get('batch_config', {})
            
            return batch_service.apply_corrections_to_similar_products(
                base_review_id=review_id,
                target_product_ids=batch_config.get('selected_review_ids', []),
                correction_data=data['corrected_data'],
                strategy=batch_config.get('strategy', 'auto'),
                config=batch_config
            )
        except Exception as e:
            self.logger.error(f"批处理失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def _execute_rag_learning(self, review_id: int, corrected_data: Dict[str, Any], user: User) -> Dict[str, Any]:
        """执行RAG学习反馈"""
        try:
            rag_service = RAGKnowledgeService()
            return rag_service.submit_learning_feedback(review_id, corrected_data, user)
        except Exception as e:
            self.logger.error(f"RAG学习反馈失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def _record_ai_feedback(self, review_id: int, user: User, ai_feedback: str):
        """记录AI反馈"""
        # 这里可以实现AI反馈记录逻辑
        self.logger.info(f"AI反馈已记录: review_id={review_id}, user={user.username}")
    
    def _format_response(self, result: Dict[str, Any], config: Dict[str, Any], request=None) -> Dict[str, Any]:
        """格式化响应"""
        if config['output_format'] == 'json':
            return result
        elif config['output_format'] == 'redirect' and request:
            # 为重定向类型添加消息处理
            if result['success']:
                if hasattr(request, '_messages'):
                    messages.success(request, result.get('message', '审核提交成功'))
            else:
                if hasattr(request, '_messages'):
                    messages.error(request, result.get('error', '审核提交失败'))
            
            # 返回重定向信息
            result['redirect_url'] = self._get_redirect_url(result, config)
        
        return result
    
    def _get_redirect_url(self, result: Dict[str, Any], config: Dict[str, Any]) -> str:
        """获取重定向URL"""
        if result['success']:
            if config.get('supports_expert'):
                return '/admin/products/reviewqueue/'  # 增强界面返回队列
            else:
                return '/admin/products/reviewqueue/'  # 基础界面返回队列
        else:
            return f'/admin/products/reviewqueue/{result["review_id"]}/'  # 失败返回详情页
    
    def _error_response(self, error_message: str, submission_type: str) -> Dict[str, Any]:
        """生成错误响应"""
        config = self.SUBMISSION_TYPES.get(submission_type, {'output_format': 'json'})
        
        return {
            'success': False,
            'error': error_message,
            'output_format': config['output_format']
        }
