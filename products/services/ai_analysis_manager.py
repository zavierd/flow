"""
AI分析管理器

管理多个AI分析服务，提供负载均衡、故障转移和性能监控
创建日期：2025-07-28
"""

import logging
import time
from typing import Dict, List, Any, Optional
from django.core.cache import cache
from django.utils import timezone

from products.services.ai_analysis_service import AIAnalysisService
from products.models import ModelPerformanceMetrics

logger = logging.getLogger(__name__)


class AIAnalysisManager:
    """AI分析管理器"""
    
    def __init__(self):
        self.services = {}
        self.service_configs = {
            'deepseek-primary': {
                'model_name': 'deepseek-chat',
                'use_rag': True,
                'priority': 1,
                'max_concurrent': 5,
                'timeout': 30
            },
            'deepseek-fallback': {
                'model_name': 'deepseek-chat',
                'use_rag': False,
                'priority': 2,
                'max_concurrent': 3,
                'timeout': 20
            },
            'rule-based': {
                'model_name': 'rule-based',
                'use_rag': False,
                'priority': 3,
                'max_concurrent': 10,
                'timeout': 5
            }
        }
        
        # 初始化服务
        self._initialize_services()
        
        # 性能监控
        self.performance_cache_timeout = 300  # 5分钟
        
        logger.info(f"AI分析管理器初始化完成，服务数量: {len(self.services)}")
    
    def _initialize_services(self):
        """初始化AI分析服务"""
        for service_name, config in self.service_configs.items():
            try:
                if config['model_name'] == 'rule-based':
                    # 规则基础服务
                    service = RuleBasedAnalysisService()
                else:
                    # AI模型服务
                    service = AIAnalysisService(
                        model_name=config['model_name'],
                        use_rag=config['use_rag']
                    )
                
                self.services[service_name] = {
                    'service': service,
                    'config': config,
                    'status': 'active',
                    'current_load': 0,
                    'last_health_check': timezone.now()
                }
                
                logger.info(f"初始化AI服务: {service_name}")
                
            except Exception as e:
                logger.error(f"初始化AI服务失败: {service_name}, 错误: {str(e)}")
                self.services[service_name] = {
                    'service': None,
                    'config': config,
                    'status': 'failed',
                    'current_load': 0,
                    'last_health_check': timezone.now(),
                    'error': str(e)
                }
    
    def analyze(self, 
               input_code: str,
               description: str = '',
               context: Dict[str, Any] = None,
               preferred_service: str = None,
               analysis_type: str = 'code_matching') -> Dict[str, Any]:
        """
        执行AI分析（智能路由）
        
        Args:
            input_code: 输入代码
            description: 描述
            context: 上下文
            preferred_service: 首选服务
            analysis_type: 分析类型
            
        Returns:
            分析结果
        """
        start_time = time.time()
        
        try:
            # 选择最佳服务
            service_name, service_info = self._select_best_service(preferred_service)
            
            if not service_info or not service_info['service']:
                return {
                    'success': False,
                    'error': '没有可用的AI分析服务',
                    'processing_time': time.time() - start_time
                }
            
            # 增加负载计数
            self._increment_load(service_name)
            
            try:
                # 执行分析
                result = service_info['service'].analyze_product_code(
                    input_code=input_code,
                    description=description,
                    context=context,
                    analysis_type=analysis_type
                )
                
                # 添加服务信息
                result['service_used'] = service_name
                result['service_priority'] = service_info['config']['priority']
                
                # 更新性能指标
                self._update_service_metrics(service_name, result, time.time() - start_time)
                
                return result
                
            finally:
                # 减少负载计数
                self._decrement_load(service_name)
        
        except Exception as e:
            logger.error(f"AI分析管理器执行失败: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'processing_time': time.time() - start_time
            }
    
    def batch_analyze(self,
                     items: List[Dict[str, Any]],
                     analysis_type: str = 'code_matching',
                     parallel: bool = True) -> List[Dict[str, Any]]:
        """
        批量分析
        
        Args:
            items: 待分析项目
            analysis_type: 分析类型
            parallel: 是否并行处理
            
        Returns:
            分析结果列表
        """
        if not parallel or len(items) <= 5:
            # 串行处理
            return [
                self.analyze(
                    input_code=item.get('code', ''),
                    description=item.get('description', ''),
                    context=item.get('context', {}),
                    analysis_type=analysis_type
                )
                for item in items
            ]
        
        # 并行处理（分配到多个服务）
        results = []
        available_services = self._get_available_services()
        
        if not available_services:
            logger.error("没有可用的AI分析服务进行批量处理")
            return [{'success': False, 'error': '没有可用服务'} for _ in items]
        
        # 分配任务到不同服务
        service_batches = self._distribute_tasks(items, available_services)
        
        # 执行批量分析
        for service_name, batch_items in service_batches.items():
            service_info = self.services[service_name]
            
            try:
                batch_results = service_info['service'].batch_analyze(
                    items=batch_items,
                    analysis_type=analysis_type
                )
                
                # 添加服务信息
                for result in batch_results:
                    result['service_used'] = service_name
                
                results.extend(batch_results)
                
            except Exception as e:
                logger.error(f"批量分析失败: {service_name}, 错误: {str(e)}")
                # 添加失败结果
                for _ in batch_items:
                    results.append({
                        'success': False,
                        'error': str(e),
                        'service_used': service_name
                    })
        
        return results
    
    def get_service_status(self) -> Dict[str, Any]:
        """获取所有服务状态"""
        status = {}
        
        for service_name, service_info in self.services.items():
            status[service_name] = {
                'status': service_info['status'],
                'current_load': service_info['current_load'],
                'max_concurrent': service_info['config']['max_concurrent'],
                'priority': service_info['config']['priority'],
                'last_health_check': service_info['last_health_check'].isoformat(),
                'error': service_info.get('error')
            }
        
        return status
    
    def health_check(self) -> Dict[str, Any]:
        """健康检查所有服务"""
        results = {}
        
        for service_name, service_info in self.services.items():
            try:
                if service_info['service']:
                    # 执行简单的测试分析
                    test_result = service_info['service'].analyze_product_code(
                        input_code='TEST_CODE',
                        description='健康检查测试',
                        context={'test': True}
                    )
                    
                    is_healthy = test_result.get('success', False)
                    
                    results[service_name] = {
                        'healthy': is_healthy,
                        'response_time': test_result.get('processing_time', 0),
                        'last_check': timezone.now().isoformat()
                    }
                    
                    # 更新服务状态
                    service_info['status'] = 'active' if is_healthy else 'degraded'
                    service_info['last_health_check'] = timezone.now()
                    
                else:
                    results[service_name] = {
                        'healthy': False,
                        'error': service_info.get('error', '服务未初始化'),
                        'last_check': timezone.now().isoformat()
                    }
                    
            except Exception as e:
                logger.error(f"健康检查失败: {service_name}, 错误: {str(e)}")
                results[service_name] = {
                    'healthy': False,
                    'error': str(e),
                    'last_check': timezone.now().isoformat()
                }
                
                service_info['status'] = 'failed'
        
        return results
    
    def _select_best_service(self, preferred_service: str = None) -> tuple:
        """选择最佳服务"""
        if preferred_service and preferred_service in self.services:
            service_info = self.services[preferred_service]
            if (service_info['status'] == 'active' and 
                service_info['current_load'] < service_info['config']['max_concurrent']):
                return preferred_service, service_info
        
        # 按优先级和负载选择
        available_services = []
        
        for service_name, service_info in self.services.items():
            if (service_info['status'] == 'active' and 
                service_info['current_load'] < service_info['config']['max_concurrent']):
                
                load_ratio = service_info['current_load'] / service_info['config']['max_concurrent']
                score = service_info['config']['priority'] + load_ratio * 10
                
                available_services.append((score, service_name, service_info))
        
        if not available_services:
            return None, None
        
        # 选择得分最低的（优先级高，负载低）
        available_services.sort(key=lambda x: x[0])
        return available_services[0][1], available_services[0][2]
    
    def _get_available_services(self) -> List[str]:
        """获取可用服务列表"""
        available = []
        
        for service_name, service_info in self.services.items():
            if (service_info['status'] == 'active' and 
                service_info['current_load'] < service_info['config']['max_concurrent']):
                available.append(service_name)
        
        return available
    
    def _distribute_tasks(self, items: List[Dict[str, Any]], services: List[str]) -> Dict[str, List[Dict[str, Any]]]:
        """分配任务到不同服务"""
        distribution = {service: [] for service in services}
        
        # 简单的轮询分配
        for i, item in enumerate(items):
            service = services[i % len(services)]
            distribution[service].append(item)
        
        return distribution
    
    def _increment_load(self, service_name: str):
        """增加服务负载"""
        if service_name in self.services:
            self.services[service_name]['current_load'] += 1
    
    def _decrement_load(self, service_name: str):
        """减少服务负载"""
        if service_name in self.services:
            self.services[service_name]['current_load'] = max(
                0, self.services[service_name]['current_load'] - 1
            )
    
    def _update_service_metrics(self, service_name: str, result: Dict[str, Any], processing_time: float):
        """更新服务性能指标"""
        cache_key = f'ai_service_metrics_{service_name}'
        
        # 暂时禁用缓存以避免Redis连接问题
        # metrics = cache.get(cache_key, {
        #     'total_requests': 0,
        #     'successful_requests': 0,
        #     'total_processing_time': 0.0,
        #     'avg_confidence': 0.0,
        #     'confidence_sum': 0.0
        # })
        metrics = {
            'total_requests': 0,
            'successful_requests': 0,
            'total_processing_time': 0.0,
            'avg_confidence': 0.0,
            'confidence_sum': 0.0
        }
        
        # 更新指标
        metrics['total_requests'] += 1
        metrics['total_processing_time'] += processing_time
        
        if result.get('success'):
            metrics['successful_requests'] += 1
            confidence = result.get('confidence', 0.0)
            metrics['confidence_sum'] += confidence
            metrics['avg_confidence'] = metrics['confidence_sum'] / metrics['successful_requests']
        
        # 暂时禁用缓存
        # cache.set(cache_key, metrics, timeout=self.performance_cache_timeout)


class RuleBasedAnalysisService:
    """基于规则的分析服务（降级方案）"""
    
    def __init__(self):
        self.model_name = 'rule-based'
        logger.info("规则基础分析服务初始化完成")
    
    def analyze_product_code(self, 
                           input_code: str,
                           description: str = '',
                           context: Dict[str, Any] = None,
                           analysis_type: str = 'code_matching') -> Dict[str, Any]:
        """基于规则的产品代码分析"""
        start_time = time.time()
        
        try:
            # 简单的规则分析
            mapping = self._rule_based_mapping(input_code, description)
            confidence = self._calculate_rule_confidence(input_code, mapping)
            
            return {
                'success': True,
                'input_code': input_code,
                'analysis_type': analysis_type,
                'suggested_mapping': mapping,
                'confidence': confidence,
                'reasoning': f'基于规则分析产品代码: {input_code}',
                'knowledge_used': 0,
                'processing_time': time.time() - start_time,
                'model_used': self.model_name
            }
            
        except Exception as e:
            return {
                'success': False,
                'input_code': input_code,
                'error': str(e),
                'confidence': 0.0,
                'processing_time': time.time() - start_time
            }
    
    def batch_analyze(self, items: List[Dict[str, Any]], analysis_type: str = 'code_matching') -> List[Dict[str, Any]]:
        """批量规则分析"""
        return [
            self.analyze_product_code(
                input_code=item.get('code', ''),
                description=item.get('description', ''),
                context=item.get('context', {}),
                analysis_type=analysis_type
            )
            for item in items
        ]
    
    def _rule_based_mapping(self, input_code: str, description: str) -> Dict[str, Any]:
        """基于规则的映射"""
        mapping = {
            'standardized_code': f'STD_{input_code}',
            'brand': 'UNKNOWN',
            'category': '未知'
        }
        
        # 品牌识别
        if 'ROYANA' in input_code.upper():
            mapping['brand'] = 'ROYANA'
        elif 'NOVO' in input_code.upper():
            mapping['brand'] = 'NOVO'
        
        # 分类识别
        if 'H600' in input_code or 'H700' in input_code:
            mapping['category'] = '地柜'
        elif 'H800' in input_code or 'H900' in input_code:
            mapping['category'] = '吊柜'
        elif 'H2000' in input_code or 'H2100' in input_code:
            mapping['category'] = '高柜'
        
        # 尺寸提取
        import re
        size_pattern = r'W(\d+).*H(\d+).*D?(\d+)?'
        size_match = re.search(size_pattern, input_code)
        if size_match:
            mapping['width'] = int(size_match.group(1))
            mapping['height'] = int(size_match.group(2))
            if size_match.group(3):
                mapping['depth'] = int(size_match.group(3))
        
        return mapping
    
    def _calculate_rule_confidence(self, input_code: str, mapping: Dict[str, Any]) -> float:
        """计算规则分析的置信度"""
        confidence = 0.3  # 基础置信度
        
        # 品牌识别加分
        if mapping.get('brand') != 'UNKNOWN':
            confidence += 0.2
        
        # 分类识别加分
        if mapping.get('category') != '未知':
            confidence += 0.2
        
        # 尺寸信息加分
        if 'width' in mapping and 'height' in mapping:
            confidence += 0.2
        
        return min(confidence, 0.8)  # 规则分析最高80%
