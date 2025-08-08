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
            
            # 🔧 修复：准备AI分析结果，使用正确的嵌套结构
            ai_analysis_result = {
                'dimension_check': item.get('_dimension_check', {}),
                'ai_analysis_result': {
                    '_ai_analysis_result': item.get('_ai_analysis_result', {}),  # 正确的嵌套路径
                    '_ai_confidence': item.get('_ai_confidence', item.get('_confidence_score', 0.0)),
                    '_ai_analyzed': item.get('_ai_analyzed', False),
                    '_original_raw_data': original_raw_data
                },
                'intelligent_processing': item.get('_intelligent_processing', {}),
                'review_reason': item.get('_review_reason', '需要人工审核'),
                'confidence_score': item.get('_ai_confidence', item.get('_confidence_score', 0.0)),
                'analysis_path': item.get('_analysis_path', 'unknown'),
                'service_status': item.get('_service_status', 'unknown'),
                # 🔧 新增：批量处理信息
                'batch_processing_enabled': item.get('_batch_processing_enabled', False),
                'child_data_info': item.get('_child_data_info', []),
                'similar_products_count': item.get('_similar_products_count', 0)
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

            # 🔧 新增：处理主子数据关系
            data_type, master_review, similarity_group_id, similarity_score = self._determine_master_child_relationship(item, async_task)

            review_queue_item = ReviewQueue.objects.create(
                row_data=row_data_obj,
                priority=priority,
                # 🔧 新增：设置主子关系字段
                data_type=data_type,
                master_review=master_review,
                similarity_group_id=similarity_group_id,
                similarity_score=similarity_score,
                ai_summary={
                    'product_code': product_code,
                    'review_reason': item.get('review_reason', item.get('_review_reason', '需要人工审核')),
                    'dimension_completeness': item.get('dimension_check', item.get('_dimension_check', {})).get('completeness_score', 0.0),
                    'requires_attention': True,
                    # 修复：添加置信度到ai_summary中，以便在Admin界面正确显示
                    'confidence': confidence_value * 100,  # 转换为百分比
                    'analysis_path': item.get('analysis_path', item.get('_analysis_path', 'unknown')),
                    'service_status': item.get('service_status', item.get('_service_status', 'unknown')),
                    # 🔧 新增：主子关系信息
                    'data_type': data_type,
                    'master_product_code': master_review.ai_summary.get('product_code') if master_review else None
                }
            )
            
            logger.info(f"create_review_queue_item: 创建ReviewQueue，ai_summary.confidence = {confidence_value * 100}")

            # 🔧 新增：记录主子关系信息
            if data_type == 'master':
                logger.info(f"创建主数据审核项: {product_code} (组ID: {similarity_group_id})")
            elif data_type == 'child':
                master_code = master_review.ai_summary.get('product_code') if master_review else 'N/A'
                logger.info(f"创建子数据审核项: {product_code} -> 主数据: {master_code} (相似度: {similarity_score:.3f})")
            else:
                logger.info(f"创建独立数据审核项: {product_code}")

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

    def _determine_master_child_relationship(self, item: Dict[str, Any], async_task: 'AsyncImportTask') -> tuple:
        """
        确定主子数据关系

        Args:
            item: 产品数据
            async_task: 异步导入任务

        Returns:
            tuple: (data_type, master_review, similarity_group_id, similarity_score)
        """
        from products.models import ReviewQueue
        import hashlib

        try:
            analysis_path = item.get('_analysis_path', '')
            representative_product = item.get('_representative_product', '')
            current_product_code = item.get('code', '')

            logger.debug(f"分析主子关系: {current_product_code}, 路径: {analysis_path}, 代表产品: {representative_product}")

            # 🔧 优先处理：基于产品编码的智能分组
            if current_product_code:
                # 检查是否已有相同或相似产品编码的审核记录
                existing_reviews = ReviewQueue.objects.filter(
                    row_data__task=async_task,
                    is_active=True
                ).order_by('id')

                # 情况1：完全相同的产品编码
                exact_match = existing_reviews.filter(
                    row_data__raw_data__code=current_product_code
                ).first()

                if exact_match:
                    logger.info(f"发现完全相同编码: {current_product_code}")

                    # 如果第一个记录是独立数据，升级为主数据
                    if exact_match.data_type == 'standalone':
                        similarity_group_id = hashlib.md5(f"{current_product_code}_{async_task.id}".encode()).hexdigest()[:16]
                        exact_match.data_type = 'master'
                        exact_match.similarity_group_id = similarity_group_id
                        exact_match.save()
                        logger.info(f"将相同编码产品 {exact_match.id} 升级为主数据")

                    # 当前产品为子数据
                    return ('child', exact_match if exact_match.data_type == 'master' else exact_match.master_review,
                           exact_match.similarity_group_id, 1.0)  # 相同编码相似度100%

                # 情况2：查找相似的产品编码
                similar_master = self._find_similar_product_master(current_product_code, existing_reviews)
                if similar_master:
                    similarity_score = self._calculate_code_similarity(current_product_code, similar_master['code'])
                    logger.info(f"发现相似编码: {current_product_code} -> {similar_master['code']} (相似度: {similarity_score:.3f})")
                    return ('child', similar_master['review'], similar_master['group_id'], similarity_score)

            # 情况3：相似产品批量审核路径（保持兼容性）
            if analysis_path == 'similar_product_batch_review' and representative_product:
                logger.info(f"识别为相似产品子数据: {current_product_code} -> 主数据: {representative_product}")

                similarity_group_id = hashlib.md5(f"{representative_product}_{async_task.id}".encode()).hexdigest()[:16]
                existing_master = ReviewQueue.objects.filter(
                    row_data__task=async_task,
                    row_data__raw_data__code=representative_product,
                    is_active=True
                ).order_by('id').first()

                if existing_master:
                    if existing_master.data_type != 'master':
                        existing_master.data_type = 'master'
                        existing_master.similarity_group_id = similarity_group_id
                        existing_master.save()

                    similarity_score = self._extract_similarity_score(item)
                    return ('child', existing_master, similarity_group_id, similarity_score)

            # 情况4：新的主数据
            if current_product_code:
                logger.info(f"创建新的主数据: {current_product_code}")
                similarity_group_id = hashlib.md5(f"{current_product_code}_{async_task.id}".encode()).hexdigest()[:16]
                return ('master', None, similarity_group_id, None)

            # 情况5：独立数据（无产品编码或其他情况）
            logger.info(f"识别为独立数据: {current_product_code} (路径: {analysis_path})")
            return ('standalone', None, '', None)

        except Exception as e:
            logger.error(f"确定主子关系失败: {e}")
            # 出错时默认为独立数据
            return ('standalone', None, '', None)

    def _extract_similarity_score(self, item: Dict[str, Any]) -> float:
        """从相似产品数据中提取相似度分数"""
        try:
            # 尝试从不同字段提取相似度
            similarity_score = item.get('_similarity_score')
            if similarity_score is not None:
                return float(similarity_score)

            # 从AI分析引用中提取
            ai_reference = item.get('_ai_analysis_reference', {})
            if ai_reference and '_ai_confidence' in ai_reference:
                return float(ai_reference['_ai_confidence'])

            # 默认相似度
            return 0.85

        except (ValueError, TypeError):
            return 0.85

    def _find_similar_product_master(self, current_code: str, existing_reviews) -> Dict[str, Any]:
        """
        查找相似的产品主数据

        Args:
            current_code: 当前产品编码
            existing_reviews: 现有审核记录查询集

        Returns:
            相似产品信息字典，包含review、code、group_id
        """
        try:
            # 设置相似度阈值
            similarity_threshold = 0.75
            best_match = None
            best_score = 0.0

            # 遍历现有的主数据记录
            for review in existing_reviews.filter(data_type='master'):
                existing_code = review.row_data.raw_data.get('code', '')
                if not existing_code:
                    continue

                # 计算相似度
                similarity = self._calculate_code_similarity(current_code, existing_code)

                if similarity >= similarity_threshold and similarity > best_score:
                    best_score = similarity
                    best_match = {
                        'review': review,
                        'code': existing_code,
                        'group_id': review.similarity_group_id,
                        'similarity': similarity
                    }

            return best_match

        except Exception as e:
            logger.error(f"查找相似产品失败: {e}")
            return None

    def _calculate_code_similarity(self, code1: str, code2: str) -> float:
        """
        计算两个产品编码的相似度

        专门针对产品编码结构优化的相似度算法：
        - 相同编码: 1.0
        - 相同系列+类型，不同尺寸: 0.8-0.9
        - 相同系列，不同类型: 0.6-0.8
        - 其他情况: 基于字符相似度
        """
        try:
            if not code1 or not code2:
                return 0.0

            # 完全相同
            if code1.lower() == code2.lower():
                return 1.0

            # 解析编码结构
            parts1 = self._parse_product_code(code1)
            parts2 = self._parse_product_code(code2)

            similarity = 0.0

            # 系列匹配 (T-, N-, L- 等)
            if parts1['series'] == parts2['series']:
                similarity += 0.3

                # 类型匹配 (H, U, W 等)
                if parts1['type'] == parts2['type']:
                    similarity += 0.3

                    # 尺寸相似度
                    size_sim = self._calculate_size_similarity(parts1['size'], parts2['size'])
                    similarity += size_sim * 0.2

                    # 配置相似度
                    config_sim = self._calculate_config_similarity(parts1['config'], parts2['config'])
                    similarity += config_sim * 0.1

                    # 方向匹配
                    if parts1['direction'] == parts2['direction']:
                        similarity += 0.1
                else:
                    # 不同类型但相同系列
                    similarity += 0.2

            # 基础字符相似度作为补充
            from difflib import SequenceMatcher
            char_similarity = SequenceMatcher(None, code1.lower(), code2.lower()).ratio()
            similarity = max(similarity, char_similarity * 0.6)

            return min(1.0, similarity)

        except Exception as e:
            logger.warning(f"编码相似度计算失败: {e}")
            # 降级到简单字符串相似度
            from difflib import SequenceMatcher
            return SequenceMatcher(None, code1.lower(), code2.lower()).ratio()

    def _parse_product_code(self, code: str) -> Dict[str, str]:
        """
        解析产品编码结构

        示例: T-H30A-21556-L/R
        - series: T (系列)
        - type: H (类型)
        - size: 30A (尺寸+配置)
        - config: 21556 (配置编码)
        - direction: L/R (方向)
        """
        import re

        parts = {
            'series': '',
            'type': '',
            'size': '',
            'config': '',
            'direction': ''
        }

        try:
            # 标准化编码
            normalized = code.upper().strip()

            # 使用正则表达式解析
            # 匹配模式: 系列-类型尺寸-配置-方向
            pattern = r'^([A-Z])-([A-Z]+)(\d+[A-Z]*)-(\d+)-?([LR/]*)?$'
            match = re.match(pattern, normalized)

            if match:
                parts['series'] = match.group(1)
                parts['type'] = match.group(2)[0] if match.group(2) else ''  # 取第一个字符作为主类型
                parts['size'] = match.group(3)
                parts['config'] = match.group(4)
                parts['direction'] = match.group(5) if match.group(5) else ''
            else:
                # 简单分割作为备用
                segments = normalized.split('-')
                if len(segments) >= 2:
                    parts['series'] = segments[0]
                    if len(segments[1]) > 0:
                        parts['type'] = segments[1][0]
                        parts['size'] = segments[1][1:] if len(segments[1]) > 1 else ''
                if len(segments) >= 3:
                    parts['config'] = segments[2]
                if len(segments) >= 4:
                    parts['direction'] = segments[3]

        except Exception as e:
            logger.warning(f"编码解析失败: {code}, 错误: {e}")

        return parts

    def _calculate_size_similarity(self, size1: str, size2: str) -> float:
        """计算尺寸相似度"""
        try:
            if not size1 or not size2:
                return 0.0

            if size1 == size2:
                return 1.0

            # 提取数字部分进行比较
            import re
            nums1 = re.findall(r'\d+', size1)
            nums2 = re.findall(r'\d+', size2)

            if nums1 and nums2:
                num1, num2 = int(nums1[0]), int(nums2[0])
                # 计算相对差异
                diff_ratio = abs(num1 - num2) / max(num1, num2)
                return max(0.0, 1.0 - diff_ratio)

            return 0.0

        except Exception:
            return 0.0

    def _calculate_config_similarity(self, config1: str, config2: str) -> float:
        """计算配置相似度"""
        try:
            if not config1 or not config2:
                return 0.0

            if config1 == config2:
                return 1.0

            # 基于字符相似度
            from difflib import SequenceMatcher
            return SequenceMatcher(None, config1, config2).ratio()

        except Exception:
            return 0.0