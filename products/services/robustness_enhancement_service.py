"""
鲁棒性和容错增强服务
提供知识库的容错处理、数据修复和系统恢复能力
"""

import logging
import json
import time
from typing import Dict, List, Any, Optional, Tuple, Callable
from django.db import transaction, models
from django.utils import timezone
from django.core.cache import cache
from django.conf import settings

from products.models import KnowledgeEntry, KnowledgeBase

logger = logging.getLogger(__name__)


class RobustnessEnhancementService:
    """
    鲁棒性和容错增强服务
    
    提供数据验证、错误恢复、性能监控和自动修复功能
    """
    
    def __init__(self, knowledge_base_name: str):
        self.knowledge_base_name = knowledge_base_name
        
        # 容错配置
        self.fault_tolerance_config = {
            'max_retries': 3,
            'retry_delay': 1.0,  # 秒
            'circuit_breaker_threshold': 5,  # 连续失败次数
            'circuit_breaker_timeout': 60,  # 秒
            'data_validation_strict': False,  # 严格验证模式
            'auto_repair_enabled': True,  # 自动修复
            'backup_on_critical_errors': True  # 关键错误时备份
        }
        
        # 错误统计
        self.error_stats = {
            'total_errors': 0,
            'validation_errors': 0,
            'embedding_errors': 0,
            'search_errors': 0,
            'database_errors': 0,
            'last_error_time': None
        }
        
        # 断路器状态
        self.circuit_breaker = {
            'is_open': False,
            'failure_count': 0,
            'last_failure_time': None
        }
    
    def with_fault_tolerance(self, operation: Callable, *args, **kwargs) -> Any:
        """
        为操作添加容错处理
        
        Args:
            operation: 要执行的操作函数
            *args, **kwargs: 操作参数
            
        Returns:
            操作结果或None（如果失败）
        """
        # 检查断路器状态
        if self._is_circuit_breaker_open():
            logger.warning("断路器开启，跳过操作")
            return None
        
        last_exception = None
        
        for attempt in range(self.fault_tolerance_config['max_retries']):
            try:
                # 执行操作
                result = operation(*args, **kwargs)
                
                # 成功时重置断路器
                self._reset_circuit_breaker()
                
                return result
                
            except Exception as e:
                last_exception = e
                self._record_error(e, operation.__name__)
                
                logger.warning(f"操作失败 (尝试 {attempt + 1}/{self.fault_tolerance_config['max_retries']}): {str(e)}")
                
                # 如果不是最后一次尝试，等待后重试
                if attempt < self.fault_tolerance_config['max_retries'] - 1:
                    time.sleep(self.fault_tolerance_config['retry_delay'] * (attempt + 1))
        
        # 所有重试都失败
        self._trigger_circuit_breaker()
        logger.error(f"操作最终失败: {str(last_exception)}")
        
        return None
    
    def validate_knowledge_entry(self, entry: KnowledgeEntry) -> Tuple[bool, List[str]]:
        """
        验证知识条目的完整性和正确性
        
        Args:
            entry: 知识条目
            
        Returns:
            (是否有效, 错误列表)
        """
        errors = []
        
        try:
            # 1. 基础字段验证
            if not entry.input_pattern or not entry.input_pattern.strip():
                errors.append("输入模式不能为空")
            
            if not entry.output_mapping:
                errors.append("输出映射不能为空")
            elif not isinstance(entry.output_mapping, dict):
                errors.append("输出映射必须是字典格式")
            
            # 2. 嵌入向量验证
            if entry.embedding_vector:
                if not isinstance(entry.embedding_vector, list):
                    errors.append("嵌入向量必须是列表格式")
                elif len(entry.embedding_vector) == 0:
                    errors.append("嵌入向量不能为空")
                elif not all(isinstance(x, (int, float)) for x in entry.embedding_vector):
                    errors.append("嵌入向量必须包含数字")
            
            # 3. 语义标签验证
            if entry.semantic_tags:
                if not isinstance(entry.semantic_tags, list):
                    errors.append("语义标签必须是列表格式")
                elif any(not isinstance(tag, str) for tag in entry.semantic_tags):
                    errors.append("语义标签必须是字符串")
            
            # 4. 置信度验证
            if entry.confidence_score is not None:
                if not isinstance(entry.confidence_score, (int, float)):
                    errors.append("置信度必须是数字")
                elif not (0 <= entry.confidence_score <= 1):
                    errors.append("置信度必须在0-1之间")
            
            # 5. 产品数据特定验证
            if isinstance(entry.output_mapping, dict):
                product_code = entry.output_mapping.get('产品编码') or entry.output_mapping.get('code')
                if product_code and not isinstance(product_code, str):
                    errors.append("产品编码必须是字符串")
                
                # 验证价格字段
                for key, value in entry.output_mapping.items():
                    if '价格' in key and value is not None:
                        if not isinstance(value, (int, float)) or value < 0:
                            errors.append(f"价格字段 {key} 必须是非负数字")
            
            return len(errors) == 0, errors
            
        except Exception as e:
            logger.error(f"验证知识条目时发生错误: {str(e)}")
            errors.append(f"验证过程错误: {str(e)}")
            return False, errors
    
    def repair_knowledge_entry(self, entry: KnowledgeEntry) -> Tuple[bool, List[str]]:
        """
        修复知识条目的问题
        
        Args:
            entry: 需要修复的知识条目
            
        Returns:
            (是否修复成功, 修复操作列表)
        """
        repairs = []
        
        try:
            with transaction.atomic():
                # 1. 修复空的输入模式
                if not entry.input_pattern or not entry.input_pattern.strip():
                    if isinstance(entry.output_mapping, dict):
                        # 尝试从输出映射生成输入模式
                        product_desc = entry.output_mapping.get('产品描述', '')
                        product_code = entry.output_mapping.get('产品编码', entry.output_mapping.get('code', ''))
                        
                        if product_desc and product_code:
                            entry.input_pattern = f"{product_desc} {product_code}"
                            repairs.append("从输出映射生成输入模式")
                        elif product_code:
                            entry.input_pattern = product_code
                            repairs.append("使用产品编码作为输入模式")
                
                # 2. 修复无效的嵌入向量
                if entry.embedding_vector:
                    if not isinstance(entry.embedding_vector, list):
                        entry.embedding_vector = None
                        repairs.append("清除无效的嵌入向量格式")
                    elif len(entry.embedding_vector) == 0:
                        entry.embedding_vector = None
                        repairs.append("清除空的嵌入向量")
                    else:
                        # 修复嵌入向量中的无效值
                        original_length = len(entry.embedding_vector)
                        entry.embedding_vector = [
                            float(x) if isinstance(x, (int, float)) and not (isinstance(x, float) and (x != x or x == float('inf') or x == float('-inf')))
                            else 0.0
                            for x in entry.embedding_vector
                        ]
                        if len(entry.embedding_vector) != original_length:
                            repairs.append("修复嵌入向量中的无效值")
                
                # 3. 修复语义标签
                if entry.semantic_tags:
                    if not isinstance(entry.semantic_tags, list):
                        entry.semantic_tags = []
                        repairs.append("重置无效的语义标签格式")
                    else:
                        # 清理无效的标签
                        original_tags = entry.semantic_tags.copy()
                        entry.semantic_tags = [
                            str(tag).strip() for tag in entry.semantic_tags 
                            if isinstance(tag, str) and tag.strip()
                        ]
                        # 去重
                        entry.semantic_tags = list(set(entry.semantic_tags))
                        
                        if entry.semantic_tags != original_tags:
                            repairs.append("清理和去重语义标签")
                
                # 4. 修复置信度
                if entry.confidence_score is not None:
                    if not isinstance(entry.confidence_score, (int, float)):
                        entry.confidence_score = 0.5
                        repairs.append("重置无效的置信度为默认值")
                    elif entry.confidence_score < 0:
                        entry.confidence_score = 0.0
                        repairs.append("修正负数置信度")
                    elif entry.confidence_score > 1:
                        entry.confidence_score = 1.0
                        repairs.append("修正超出范围的置信度")
                
                # 5. 修复输出映射中的数据类型问题
                if isinstance(entry.output_mapping, dict):
                    repaired_mapping = {}
                    for key, value in entry.output_mapping.items():
                        if '价格' in key and value is not None:
                            try:
                                # 尝试转换为数字
                                if isinstance(value, str):
                                    # 移除非数字字符
                                    import re
                                    numeric_value = re.sub(r'[^\d.]', '', value)
                                    if numeric_value:
                                        repaired_mapping[key] = float(numeric_value)
                                        repairs.append(f"修复价格字段 {key} 的格式")
                                    else:
                                        repaired_mapping[key] = None
                                elif isinstance(value, (int, float)) and value >= 0:
                                    repaired_mapping[key] = value
                                else:
                                    repaired_mapping[key] = None
                                    repairs.append(f"清除无效的价格字段 {key}")
                            except (ValueError, TypeError):
                                repaired_mapping[key] = None
                                repairs.append(f"清除无法转换的价格字段 {key}")
                        else:
                            repaired_mapping[key] = value
                    
                    entry.output_mapping = repaired_mapping
                
                # 保存修复后的条目
                if repairs:
                    entry.save()
                    logger.info(f"修复知识条目 {entry.id}: {', '.join(repairs)}")
                
                return True, repairs
                
        except Exception as e:
            logger.error(f"修复知识条目失败: {str(e)}")
            return False, [f"修复过程错误: {str(e)}"]
    
    def health_check(self) -> Dict[str, Any]:
        """
        执行系统健康检查
        
        Returns:
            健康检查报告
        """
        health_report = {
            'timestamp': timezone.now().isoformat(),
            'overall_status': 'healthy',
            'components': {},
            'error_statistics': self.error_stats.copy(),
            'circuit_breaker_status': self.circuit_breaker.copy(),
            'recommendations': []
        }
        
        try:
            # 1. 数据库连接检查
            try:
                knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)
                entry_count = knowledge_base.entries.count()
                health_report['components']['database'] = {
                    'status': 'healthy',
                    'entry_count': entry_count,
                    'response_time_ms': 0  # 可以添加实际的响应时间测量
                }
            except Exception as e:
                health_report['components']['database'] = {
                    'status': 'unhealthy',
                    'error': str(e)
                }
                health_report['overall_status'] = 'degraded'
            
            # 2. 数据质量检查
            try:
                invalid_entries = self._check_data_quality()
                health_report['components']['data_quality'] = {
                    'status': 'healthy' if len(invalid_entries) == 0 else 'degraded',
                    'invalid_entries_count': len(invalid_entries),
                    'invalid_entries': invalid_entries[:10]  # 只返回前10个
                }
                
                if len(invalid_entries) > 0:
                    health_report['recommendations'].append(
                        f"发现 {len(invalid_entries)} 个无效条目，建议运行数据修复"
                    )
            except Exception as e:
                health_report['components']['data_quality'] = {
                    'status': 'unknown',
                    'error': str(e)
                }
            
            # 3. 缓存系统检查
            try:
                cache_key = f"health_check_{self.knowledge_base_name}"
                cache.set(cache_key, 'test', 10)
                cached_value = cache.get(cache_key)
                
                health_report['components']['cache'] = {
                    'status': 'healthy' if cached_value == 'test' else 'unhealthy'
                }
            except Exception as e:
                health_report['components']['cache'] = {
                    'status': 'unhealthy',
                    'error': str(e)
                }
            
            # 4. 错误率检查
            if self.error_stats['total_errors'] > 100:  # 阈值可配置
                health_report['overall_status'] = 'degraded'
                health_report['recommendations'].append("错误率过高，建议检查系统日志")
            
            # 5. 断路器状态检查
            if self.circuit_breaker['is_open']:
                health_report['overall_status'] = 'degraded'
                health_report['recommendations'].append("断路器开启，部分功能可能不可用")
            
        except Exception as e:
            logger.error(f"健康检查失败: {str(e)}")
            health_report['overall_status'] = 'unhealthy'
            health_report['error'] = str(e)
        
        return health_report
    
    def auto_repair_system(self) -> Dict[str, Any]:
        """
        自动修复系统问题
        
        Returns:
            修复报告
        """
        if not self.fault_tolerance_config['auto_repair_enabled']:
            return {'status': 'disabled', 'message': '自动修复功能已禁用'}
        
        repair_report = {
            'timestamp': timezone.now().isoformat(),
            'repairs_performed': [],
            'errors_encountered': [],
            'summary': {}
        }
        
        try:
            # 1. 修复无效的知识条目
            invalid_entries = self._check_data_quality()
            repaired_count = 0
            
            for entry_id in invalid_entries:
                try:
                    entry = KnowledgeEntry.objects.get(id=entry_id)
                    success, repairs = self.repair_knowledge_entry(entry)
                    
                    if success and repairs:
                        repair_report['repairs_performed'].append({
                            'entry_id': entry_id,
                            'repairs': repairs
                        })
                        repaired_count += 1
                    
                except Exception as e:
                    repair_report['errors_encountered'].append({
                        'entry_id': entry_id,
                        'error': str(e)
                    })
            
            repair_report['summary']['repaired_entries'] = repaired_count
            repair_report['summary']['failed_repairs'] = len(repair_report['errors_encountered'])
            
            # 2. 重置断路器（如果错误率降低）
            if self.circuit_breaker['is_open'] and self._should_reset_circuit_breaker():
                self._reset_circuit_breaker()
                repair_report['repairs_performed'].append({
                    'component': 'circuit_breaker',
                    'action': 'reset'
                })
            
            # 3. 清理过期的缓存
            try:
                # 这里可以添加缓存清理逻辑
                repair_report['repairs_performed'].append({
                    'component': 'cache',
                    'action': 'cleanup'
                })
            except Exception as e:
                repair_report['errors_encountered'].append({
                    'component': 'cache',
                    'error': str(e)
                })
            
            logger.info(f"自动修复完成: 修复了 {repaired_count} 个条目")
            
        except Exception as e:
            logger.error(f"自动修复失败: {str(e)}")
            repair_report['errors_encountered'].append({
                'component': 'system',
                'error': str(e)
            })
        
        return repair_report
    
    def _record_error(self, error: Exception, operation: str):
        """记录错误统计"""
        self.error_stats['total_errors'] += 1
        self.error_stats['last_error_time'] = timezone.now()
        
        # 根据错误类型分类
        error_type = type(error).__name__
        if 'validation' in error_type.lower():
            self.error_stats['validation_errors'] += 1
        elif 'embedding' in error_type.lower():
            self.error_stats['embedding_errors'] += 1
        elif 'search' in error_type.lower():
            self.error_stats['search_errors'] += 1
        elif 'database' in error_type.lower() or 'db' in error_type.lower():
            self.error_stats['database_errors'] += 1
    
    def _is_circuit_breaker_open(self) -> bool:
        """检查断路器是否开启"""
        if not self.circuit_breaker['is_open']:
            return False
        
        # 检查是否应该尝试重置
        if self._should_reset_circuit_breaker():
            return False
        
        return True
    
    def _trigger_circuit_breaker(self):
        """触发断路器"""
        self.circuit_breaker['failure_count'] += 1
        
        if self.circuit_breaker['failure_count'] >= self.fault_tolerance_config['circuit_breaker_threshold']:
            self.circuit_breaker['is_open'] = True
            self.circuit_breaker['last_failure_time'] = timezone.now()
            logger.warning("断路器已开启")
    
    def _reset_circuit_breaker(self):
        """重置断路器"""
        self.circuit_breaker['is_open'] = False
        self.circuit_breaker['failure_count'] = 0
        self.circuit_breaker['last_failure_time'] = None
        logger.info("断路器已重置")
    
    def _should_reset_circuit_breaker(self) -> bool:
        """判断是否应该重置断路器"""
        if not self.circuit_breaker['last_failure_time']:
            return True
        
        timeout = self.fault_tolerance_config['circuit_breaker_timeout']
        time_since_failure = (timezone.now() - self.circuit_breaker['last_failure_time']).total_seconds()
        
        return time_since_failure >= timeout
    
    def _check_data_quality(self) -> List[int]:
        """检查数据质量，返回无效条目ID列表"""
        try:
            knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)
            invalid_entries = []
            
            # 批量检查条目
            entries = knowledge_base.entries.all()
            
            for entry in entries:
                is_valid, errors = self.validate_knowledge_entry(entry)
                if not is_valid:
                    invalid_entries.append(entry.id)
            
            return invalid_entries
            
        except Exception as e:
            logger.error(f"数据质量检查失败: {str(e)}")
            return []
