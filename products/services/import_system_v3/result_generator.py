"""
结果生成器 - V3导入系统结果处理核心模块
负责导入结果的生成、统计和清理

核心功能:
- 最终结果生成
- 统计信息汇总
- 资源清理
- 成功/失败处理
"""

import logging
import threading
import time
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


class ResultGenerator:
    """
    结果生成器
    
    Features:
    - 智能结果汇总
    - 统计信息生成
    - 资源管理
    - 异步清理
    """
    
    def __init__(self, task_id: str, brand_analyzer=None, data_logger=None, detail_collector=None):
        """
        初始化结果生成器
        
        Args:
            task_id: 任务ID
            brand_analyzer: 品牌分析器
            data_logger: 数据日志记录器
            detail_collector: 详细过程收集器
        """
        self.task_id = str(task_id)
        self.brand_analyzer = brand_analyzer
        self.data_logger = data_logger
        self.detail_collector = detail_collector
        
        # 初始化统计信息
        self.stats = {
            'total_rows': 0,
            'parsed_rows': 0,
            'analyzed_rows': 0,
            'imported_rows': 0,
            'error_rows': 0,
            'pending_review_rows': 0,
            'auto_approved_rows': 0,
            'total_review_items': 0,
            'review_required': 0,
            'direct_processed': 0,
            'errors': []
        }
    
    def update_stats(self, **kwargs):
        """更新统计信息"""
        for key, value in kwargs.items():
            if key in self.stats:
                self.stats[key] = value
    
    def add_error(self, error_type: str, code: str, message: str):
        """添加错误信息"""
        self.stats['errors'].append({
            'type': error_type,
            'code': code,
            'message': message
        })
    
    def generate_final_result(self, import_result: Dict[str, Any], task=None) -> Dict[str, Any]:
        """生成最终结果"""
        success = import_result.get('success', False) and self.stats['imported_rows'] > 0
        
        # 添加最终完成步骤
        if self.detail_collector:
            if success:
                self.detail_collector.add_step(
                    "🎉 导入任务完成",
                    'success',
                    f"总耗时: {self.detail_collector.get_summary()['total_time']:.1f}秒<br>" +
                    f"处理步骤: {len(self.detail_collector.get_all_steps())} 个<br>" +
                    f"最终结果: 成功导入 {self.stats['imported_rows']} 个产品"
                )
            else:
                self.detail_collector.add_step(
                    "❌ 导入任务失败",
                    'error',
                    f"总耗时: {self.detail_collector.get_summary()['total_time']:.1f}秒<br>" +
                    f"处理步骤: {len(self.detail_collector.get_all_steps())} 个<br>" +
                    f"错误数量: {len(self.stats['errors'])} 个"
                )
        
        # 更新任务状态
        if task:
            self._update_task_status(task, success)
        
        # 获取详细过程摘要
        process_summary = self.detail_collector.get_summary() if self.detail_collector else {}
        
        result = {
            'success': success,
            'message': self._generate_result_message(),
            'stats': self.stats,
            'brand_info': self.brand_analyzer.get_brand_info() if self.brand_analyzer else {},
            'import_result': import_result,
            'process_summary': process_summary,
            'total_steps': len(self.detail_collector.get_all_steps()) if self.detail_collector else 0
        }
        
        logger.info(f"最终结果生成完成：成功={success}")
        
        # 记录批处理摘要
        if self.data_logger:
            processing_time = process_summary.get('total_time', 0)
            self.data_logger.log_batch_summary(
                self.stats.get('total_rows', 0),
                self.stats.get('imported_rows', 0),
                self.stats.get('error_rows', 0),
                processing_time
            )
        
        # 延迟清理收集器和日志记录器（给前端时间获取最后的步骤）
        self._schedule_resource_cleanup()
        
        return result
    
    def generate_pending_review_result(self, review_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        生成待审核结果
        
        Args:
            review_result: 审核处理结果
            
        Returns:
            待审核的最终结果
        """
        try:
            # 更新统计信息
            self.stats['pending_review_rows'] = review_result['pending_count']
            self.stats['auto_approved_rows'] = review_result['approved_count']
            self.stats['total_review_items'] = len(review_result['review_queue_items'])
            
            # 记录到详细过程收集器
            if self.detail_collector:
                self.detail_collector.add_step(
                    "⏸️ 导入流程暂停",
                    'warning',
                    f"检测到 {review_result['pending_count']} 个产品需要人工审核<br>"
                    f"已自动通过 {review_result['approved_count']} 个产品<br>"
                    f"请前往审核队列进行人工审核"
                )
            
            # 生成审核队列摘要 - 限制数量避免响应过大
            review_summary = []
            queue_items = review_result['review_queue_items']
            # 只返回前20个审核项的摘要，避免响应过大
            limited_items = queue_items[:20] if len(queue_items) > 20 else queue_items

            for queue_item in limited_items:
                review_summary.append({
                    'queue_id': str(queue_item.id),
                    'product_code': queue_item.ai_summary.get('product_code', 'N/A'),
                    'review_reason': queue_item.ai_summary.get('review_reason', '需要人工审核'),
                    'priority': queue_item.get_priority_display(),
                    'created_at': queue_item.created_at.isoformat()
                })

            logger.info(f"限制review_queue_items数量: {len(queue_items)} -> {len(review_summary)}")
            
            # 🔧 修复504超时：限制detail_process的大小，避免响应过大
            detail_steps = []
            if self.detail_collector:
                all_steps = self.detail_collector.get_all_steps()
                # 只返回最后10个步骤，避免响应过大
                detail_steps = all_steps[-10:] if len(all_steps) > 10 else all_steps
                logger.info(f"限制detail_process步骤数量: {len(all_steps)} -> {len(detail_steps)}")

            return {
                'success': True,
                'status': 'pending_review',
                'message': f'导入流程已暂停，{review_result["pending_count"]} 个产品需要人工审核',
                'stats': self.stats,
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
                ],
                'detail_process': detail_steps,
                'total_steps': len(self.detail_collector.get_all_steps()) if self.detail_collector else 0
            }
            
        except Exception as e:
            logger.error(f"生成待审核结果失败: {e}")
            raise
    
    def _generate_result_message(self) -> str:
        """生成结果消息"""
        brand_name = self.brand_analyzer.brand_name if self.brand_analyzer else "未知品牌"
        
        if self.stats['imported_rows'] > 0:
            return (f"导入完成！品牌：{brand_name}，"
                   f"成功导入 {self.stats['imported_rows']} 个产品，"
                   f"失败 {self.stats['error_rows']} 个")
        else:
            return f"导入失败，没有成功导入任何产品。错误数量：{self.stats['error_rows']}"
    
    def _update_task_status(self, task, success: bool, error_message: str = None):
        """更新任务状态"""
        try:
            if success:
                task.status = 'completed'
            else:
                task.status = 'failed'
                if error_message:
                    task.error_message = error_message
                else:
                    task.error_message = '导入过程中出现错误'
            
            task.save()
            logger.debug(f"任务状态更新为: {task.status}")
        except Exception as e:
            logger.error(f"更新任务状态失败: {e}")
    
    def _schedule_resource_cleanup(self):
        """计划资源清理"""
        def cleanup_resources():
            try:
                time.sleep(10)  # 10秒后清理
                
                # 清理详细过程收集器
                if self.detail_collector:
                    from .detail_process_collector import remove_collector
                    remove_collector(self.task_id)
                
                # 清理数据日志记录器
                if self.data_logger:
                    from .data_process_logger import remove_data_logger
                    remove_data_logger(self.task_id)
                
                logger.info(f"资源清理完成: 任务 {self.task_id}")
                
            except Exception as e:
                logger.error(f"资源清理失败: 任务 {self.task_id}, 错误: {e}")
        
        cleanup_thread = threading.Thread(target=cleanup_resources)
        cleanup_thread.daemon = True
        cleanup_thread.start()
    
    def get_statistics_summary(self) -> Dict[str, Any]:
        """获取统计摘要"""
        total_processed = self.stats.get('parsed_rows', 0)
        success_rate = (self.stats.get('imported_rows', 0) / total_processed * 100) if total_processed > 0 else 0
        
        return {
            'total_processed': total_processed,
            'success_count': self.stats.get('imported_rows', 0),
            'error_count': self.stats.get('error_rows', 0),
            'pending_review_count': self.stats.get('pending_review_rows', 0),
            'success_rate': round(success_rate, 2),
            'processing_paths': {
                'analyzed': self.stats.get('analyzed_rows', 0),
                'review_required': self.stats.get('review_required', 0),
                'direct_processed': self.stats.get('direct_processed', 0)
            }
        }