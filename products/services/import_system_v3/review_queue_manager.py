"""
审核队列管理器 - V3智能审核系统核心模块
负责审核队列的创建、管理和优化

核心功能:
- 审核队列项创建
- 智能优先级计算
- 自动任务分配
- 审核结果处理
"""

import logging
from typing import Dict, List, Any, Optional
from django.utils import timezone

logger = logging.getLogger(__name__)


class ReviewQueueManager:
    """
    审核队列管理器
    
    Features:
    - 智能审核队列管理
    - 自动优先级计算
    - 批量审核支持
    - 任务分配优化
    """
    
    def __init__(self, brand_code: str = 'royana'):
        """
        初始化审核队列管理器
        
        Args:
            brand_code: 品牌代码
        """
        self.brand_code = brand_code.lower()
    
    def process_review_queue(self, analyzed_data: List[Dict[str, Any]], detail_collector=None) -> Dict[str, Any]:
        """
        处理审核队列
        
        Args:
            analyzed_data: AI分析后的产品数据
            detail_collector: 详细过程收集器
            
        Returns:
            审核处理结果
        """
        from products.models import ReviewQueue, AsyncImportTask
        
        result = {
            'has_pending_reviews': False,
            'approved_data': [],
            'pending_review_data': [],
            'review_queue_items': [],
            'total_items': len(analyzed_data),
            'approved_count': 0,
            'pending_count': 0
        }
        
        try:
            # 获取或创建异步导入任务
            async_task = self._get_or_create_async_import_task()
            
            # 添加调试日志
            logger.debug(f"process_review_queue: 处理 {len(analyzed_data)} 个分析数据")
            for idx, item in enumerate(analyzed_data):
                logger.debug(f"数据 {idx}: _requires_review={item.get('_requires_review', False)}, 产品编码={item.get('产品编码', 'N/A')}")
            
            for item in analyzed_data:
                # 检查是否需要审核
                if item.get('_requires_review', False):
                    # 需要审核的数据
                    result['pending_review_data'].append(item)
                    result['pending_count'] += 1
                    result['has_pending_reviews'] = True
                    
                    # 添加调试日志 - 检查传递给create_review_queue_item的数据
                    logger.info(f"process_review_queue: 传递给create_review_queue_item的item数据: {list(item.keys())}")
                    logger.info(f"process_review_queue: item中的_ai_confidence: {item.get('_ai_confidence', 'NOT_FOUND')}")
                    
                    # 创建审核队列记录
                    review_queue_item = self.create_review_queue_item(async_task, item)
                    result['review_queue_items'].append(review_queue_item)
                    
                    # 记录到详细过程收集器
                    if detail_collector:
                        detail_collector.add_step(
                            f"📋 产品进入审核队列: {item.get('产品编码', 'N/A')}",
                            'warning',
                            f"原因: {item.get('_review_reason', '需要人工审核')}"
                        )
                
                else:
                    # 不需要审核的数据，直接通过
                    result['approved_data'].append(item)
                    result['approved_count'] += 1
            
            # 更新异步任务状态
            if result['has_pending_reviews']:
                async_task.status = 'waiting_review'
                async_task.update_statistics(
                    processed_rows=result['total_items'],
                    ai_analysis_rows=result['total_items'],
                    pending_review_rows=result['total_items'] - result['approved_count']
                )
            else:
                async_task.update_statistics(
                    processed_rows=result['total_items'],
                    ai_analysis_rows=result['total_items'],
                    approved_rows=result['approved_count'],
                    success_rows=result['approved_count']
                )
            
            logger.info(f"审核队列处理完成: 需审核 {result['pending_count']} 个，直接通过 {result['approved_count']} 个")
            
            # 如果有待审核的任务，尝试自动分配
            if result['has_pending_reviews']:
                try:
                    from .task_assignment_manager import get_assignment_manager
                    assignment_manager = get_assignment_manager()
                    assignment_result = assignment_manager.auto_assign_pending_tasks(
                        max_assignments=result['pending_count']
                    )
                    
                    result['auto_assignment'] = assignment_result
                    
                    if assignment_result['assigned_count'] > 0:
                        logger.info(f"自动分配了 {assignment_result['assigned_count']} 个审核任务")
                    else:
                        logger.warning("未能自动分配任何审核任务")
                
                except Exception as e:
                    logger.error(f"自动分配审核任务失败: {e}")
                    result['auto_assignment_error'] = str(e)
            
            return result
            
        except Exception as e:
            logger.error(f"处理审核队列失败: {e}")
            raise
    
    def create_review_queue_item(self, async_task: 'AsyncImportTask', item: Dict[str, Any]) -> 'ReviewQueue':
        """
        创建审核队列项
        
        Args:
            async_task: 异步导入任务
            item: 需要审核的产品数据
            
        Returns:
            创建的审核队列项
        """
        from products.models import ReviewQueue, ImportRowData
        
        try:
            # 获取真正的原始Excel数据（在AI分析之前保存的）
            original_raw_data = item.get('_original_raw_data', {})
            
            # 如果没有原始数据，强制从当前数据中提取基础Excel字段
            if not original_raw_data:
                # 只保留基础的Excel字段，排除所有AI生成的字段
                basic_excel_fields = ['Description', 'code', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ', 'Remarks']
                original_raw_data = {}
                
                for field in basic_excel_fields:
                    if field in item:
                        original_raw_data[field] = item[field]
                
                logger.warning(f"未找到_original_raw_data，从当前数据提取基础Excel字段: {list(original_raw_data.keys())}")
            
            # 确保原始数据不为空
            if not original_raw_data:
                logger.error(f"无法获取原始Excel数据，产品编码: {item.get('code', 'N/A')}")
                # 创建最小的原始数据结构
                original_raw_data = {
                    'code': item.get('code', ''),
                    'Description': item.get('Description', ''),
                    'Remarks': item.get('Remarks', '')
                }
            
            # 准备AI分析结果（只包含AI分析的元数据，不包含数据本身）
            ai_analysis_result = {
                'dimension_check': item.get('_dimension_check', {}),
                'ai_analysis_result': item.get('_ai_analysis_result', {}),
                'intelligent_processing': item.get('_intelligent_processing', {}),
                'review_reason': item.get('_review_reason', '需要人工审核'),
                'confidence_score': item.get('_ai_confidence', item.get('_confidence_score', 0.0)),  # 修复：优先使用_ai_confidence
                'analysis_path': item.get('_analysis_path', 'unknown'),
                'service_status': item.get('_service_status', 'unknown')
            }
            
            # 确定优先级
            priority = self.determine_review_priority(item)
            
            # 获取下一个可用的行号
            next_row_number = ImportRowData.objects.filter(task=async_task).count() + 1
            
            row_data_obj = ImportRowData.objects.create(
                task=async_task,  # 使用AsyncImportTask对象
                row_number=next_row_number,  # 使用动态行号
                raw_data=original_raw_data,  # 存储真正的原始Excel数据
                ai_analysis=ai_analysis_result,  # 存储AI分析结果
                ai_confidence=item.get('_ai_confidence', item.get('_confidence_score', 0.0)),  # 修复：设置AI置信度字段
                status='waiting_review'  # 使用正确的状态值
            )
            
            # 创建审核队列记录
            product_code = original_raw_data.get('code', 'N/A')
            
            # 提取AI置信度 - 优化后的简洁逻辑
            confidence_value = self.extract_confidence_value(item, product_code)
            
            review_queue_item = ReviewQueue.objects.create(
                row_data=row_data_obj,
                priority=priority,
                ai_summary={
                    'product_code': product_code,
                    'review_reason': item.get('review_reason', item.get('_review_reason', '需要人工审核')),
                    'dimension_completeness': item.get('dimension_check', item.get('_dimension_check', {})).get('completeness_score', 0.0),
                    'requires_attention': True,
                    # 修复：添加置信度到ai_summary中，以便在Admin界面正确显示
                    'confidence': confidence_value * 100,  # 转换为百分比
                    'analysis_path': item.get('analysis_path', item.get('_analysis_path', 'unknown')),
                    'service_status': item.get('service_status', item.get('_service_status', 'unknown'))
                }
            )
            
            logger.info(f"create_review_queue_item: 创建ReviewQueue，ai_summary.confidence = {confidence_value * 100}")
            
            logger.debug(f"创建审核队列项: {review_queue_item.id} - {item.get('产品编码', 'N/A')}")
            return review_queue_item
            
        except Exception as e:
            logger.error(f"创建审核队列项失败: {e}")
            raise
    
    def determine_review_priority(self, item: Dict[str, Any]) -> str:
        """
        确定审核优先级（使用智能优先级计算）
        
        Args:
            item: 产品数据
            
        Returns:
            优先级字符串
        """
        try:
            # 使用智能任务分配管理器计算优先级
            from .task_assignment_manager import get_assignment_manager
            assignment_manager = get_assignment_manager()
            priority = assignment_manager.calculate_task_priority(item)
            
            logger.debug(f"智能优先级计算结果: {item.get('产品编码', 'N/A')} -> {priority}")
            return priority
            
        except Exception as e:
            logger.warning(f"智能优先级计算失败，使用备用逻辑: {e}")
            
            # 备用优先级逻辑
            review_reason = item.get('_review_reason', '')
            dimension_check = item.get('_dimension_check', {})
            
            # 高优先级：尺寸完全缺失
            if dimension_check.get('completeness_score', 1.0) == 0.0:
                return 'high'
            
            # 中优先级：尺寸部分缺失
            elif dimension_check.get('completeness_score', 1.0) < 0.7:
                return 'normal'
            
            # 低优先级：其他需要审核的情况
            else:
                return 'low'
    
    def generate_pending_review_result(self, review_result: Dict[str, Any], detail_collector=None) -> Dict[str, Any]:
        """
        生成待审核结果
        
        Args:
            review_result: 审核处理结果
            detail_collector: 详细过程收集器
            
        Returns:
            待审核的最终结果
        """
        try:
            # 记录到详细过程收集器
            if detail_collector:
                detail_collector.add_step(
                    "⏸️ 导入流程暂停",
                    'warning',
                    f"检测到 {review_result['pending_count']} 个产品需要人工审核<br>"
                    f"已自动通过 {review_result['approved_count']} 个产品<br>"
                    f"请前往审核队列进行人工审核"
                )
            
            # 生成审核队列摘要
            review_summary = []
            for queue_item in review_result['review_queue_items']:
                review_summary.append({
                    'queue_id': str(queue_item.id),
                    'product_code': queue_item.ai_summary.get('product_code', 'N/A'),
                    'review_reason': queue_item.ai_summary.get('review_reason', '需要人工审核'),
                    'priority': queue_item.get_priority_display(),
                    'created_at': queue_item.created_at.isoformat()
                })
            
            return {
                'success': True,
                'status': 'pending_review',
                'message': f'导入流程已暂停，{review_result["pending_count"]} 个产品需要人工审核',
                'review_info': {
                    'pending_count': review_result['pending_count'],
                    'approved_count': review_result['approved_count'],
                    'total_items': review_result['total_items'],
                    'review_queue_items': review_summary
                },
                'next_steps': [
                    '1. 前往审核队列查看待审核产品',
                    '2. 对每个产品进行审核（通过/修改/拒绝）',
                    '3. 审核完成后系统将自动继续导入流程'
                ]
            }
            
        except Exception as e:
            logger.error(f"生成待审核结果失败: {e}")
            raise
    
    def extract_confidence_value(self, item: Dict[str, Any], product_code: str) -> float:
        """
        提取AI置信度值 - 优化后的简洁方法
        保持所有原有的提取逻辑，确保功能完全不变
        """
        try:
            # 主要提取路径：直接从_ai_confidence字段
            if '_ai_confidence' in item:
                return float(item['_ai_confidence'])
            
            # 备用提取路径：从嵌套结构中提取
            if 'ai_analysis_result' in item and isinstance(item['ai_analysis_result'], dict):
                if '_ai_confidence' in item['ai_analysis_result']:
                    return float(item['ai_analysis_result']['_ai_confidence'])
            
            if '_ai_analysis_result' in item and isinstance(item['_ai_analysis_result'], dict):
                if '_ai_confidence' in item['_ai_analysis_result']:
                    return float(item['_ai_analysis_result']['_ai_confidence'])
            
            # 其他可能的字段名
            if 'confidence_score' in item:
                return float(item['confidence_score'])
            
            if '_confidence_score' in item:
                return float(item['_confidence_score'])
            
            # 如果都没找到，记录警告
            logger.warning(f"产品 {product_code} 未找到置信度字段")
            return 0.0
            
        except Exception as e:
            logger.error(f"提取产品 {product_code} 置信度时出错: {e}")
            return 0.0
    
    def _get_or_create_async_import_task(self) -> 'AsyncImportTask':
        """获取或创建异步导入任务"""
        from products.models import AsyncImportTask
        from django.contrib.auth.models import User
        
        try:
            # 创建新的异步导入任务
            admin_user = User.objects.filter(is_superuser=True).first()
            if not admin_user:
                # 如果没有管理员用户，创建一个系统用户
                admin_user = User.objects.create_user(
                    username='system_import',
                    email='system@example.com',
                    is_staff=True
                )
            
            async_task = AsyncImportTask.objects.create(
                name=f"样本册导入_{timezone.now().strftime('%Y%m%d_%H%M%S')}",
                import_type='ai_data',
                total_rows=0,  # 将在后续更新
                created_by=admin_user,  # 添加created_by字段
                import_config={
                    'brand_code': self.brand_code,
                    'import_type': 'sample_catalog',
                    'orchestrator_version': 'v3',
                    'created_by': admin_user.username
                }
            )
            
            logger.info(f"创建异步导入任务: {async_task.name}")
            return async_task
            
        except Exception as e:
            logger.error(f"获取或创建异步导入任务失败: {e}")
            raise