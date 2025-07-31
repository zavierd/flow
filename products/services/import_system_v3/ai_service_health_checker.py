"""
AI服务健康检查器
实现AI服务可用性检测、降级机制和熔断模式
"""

import logging
import time
import threading
from typing import Dict, Any, Optional, Callable
from datetime import datetime, timedelta
from django.core.cache import cache
from django.conf import settings
import os

logger = logging.getLogger(__name__)

class AIServiceHealthChecker:
    """AI服务健康检查器"""
    
    def __init__(self):
        """初始化健康检查器"""
        self.service_status = {
            'deepseek': {
                'available': True,
                'last_check': None,
                'consecutive_failures': 0,
                'last_error': None,
                'circuit_breaker_open': False,
                'circuit_breaker_open_time': None
            }
        }
        
        # 配置参数
        self.check_interval = 300  # 5分钟检查一次
        self.max_consecutive_failures = 3  # 连续失败3次后开启熔断
        self.circuit_breaker_timeout = 600  # 熔断器开启10分钟后尝试恢复
        self.health_check_timeout = 10  # 健康检查超时时间
        
        # 缓存键
        self.cache_key_prefix = 'ai_service_health'
        
        # 启动后台健康检查
        self._start_background_health_check()
        
        logger.info("AI服务健康检查器初始化完成")
    
    def check_deepseek_health(self) -> Dict[str, Any]:
        """
        检查DeepSeek服务健康状态
        
        Returns:
            健康检查结果
        """
        service_name = 'deepseek'
        result = {
            'service': service_name,
            'available': False,
            'response_time': None,
            'error': None,
            'timestamp': datetime.now()
        }
        
        try:
            # 检查API密钥
            api_key = getattr(settings, 'DEEPSEEK_API_KEY', None) or os.getenv('DEEPSEEK_API_KEY')
            if not api_key:
                result['error'] = 'API密钥未配置'
                return result
            
            # 检查OpenAI库
            try:
                from openai import OpenAI
            except ImportError:
                result['error'] = 'OpenAI库未安装'
                return result
            
            # 执行健康检查API调用
            start_time = time.time()
            
            client = OpenAI(
                api_key=api_key,
                base_url="https://api.deepseek.com",
                timeout=self.health_check_timeout
            )
            
            # 发送简单的测试请求
            response = client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": "test"}],
                max_tokens=5
            )
            
            response_time = time.time() - start_time
            
            if response and response.choices:
                result['available'] = True
                result['response_time'] = response_time
                logger.debug(f"DeepSeek健康检查成功，响应时间: {response_time:.2f}s")
            else:
                result['error'] = 'API响应异常'
                
        except Exception as e:
            result['error'] = str(e)
            logger.warning(f"DeepSeek健康检查失败: {e}")
        
        # 更新服务状态
        self._update_service_status(service_name, result)
        
        return result
    
    def _update_service_status(self, service_name: str, check_result: Dict[str, Any]):
        """
        更新服务状态
        
        Args:
            service_name: 服务名称
            check_result: 检查结果
        """
        status = self.service_status[service_name]
        
        if check_result['available']:
            # 服务可用
            status['available'] = True
            status['consecutive_failures'] = 0
            status['last_error'] = None
            
            # 如果熔断器开启，尝试关闭
            if status['circuit_breaker_open']:
                status['circuit_breaker_open'] = False
                status['circuit_breaker_open_time'] = None
                logger.info(f"{service_name}服务恢复，熔断器已关闭")
                
        else:
            # 服务不可用
            status['available'] = False
            status['consecutive_failures'] += 1
            status['last_error'] = check_result['error']
            
            # 检查是否需要开启熔断器
            if (status['consecutive_failures'] >= self.max_consecutive_failures and 
                not status['circuit_breaker_open']):
                status['circuit_breaker_open'] = True
                status['circuit_breaker_open_time'] = datetime.now()
                logger.error(f"{service_name}服务连续失败{status['consecutive_failures']}次，开启熔断器")
        
        status['last_check'] = datetime.now()
        
        # 缓存状态
        cache_key = f"{self.cache_key_prefix}_{service_name}"
        cache.set(cache_key, status, timeout=3600)  # 缓存1小时
    
    def is_service_available(self, service_name: str = 'deepseek') -> bool:
        """
        检查服务是否可用
        
        Args:
            service_name: 服务名称
            
        Returns:
            是否可用
        """
        if service_name not in self.service_status:
            return False
        
        status = self.service_status[service_name]
        
        # 如果熔断器开启，检查是否可以尝试恢复
        if status['circuit_breaker_open']:
            if (status['circuit_breaker_open_time'] and 
                datetime.now() - status['circuit_breaker_open_time'] > timedelta(seconds=self.circuit_breaker_timeout)):
                # 熔断器超时，尝试恢复
                logger.info(f"{service_name}熔断器超时，尝试恢复服务")
                self.check_deepseek_health()
            else:
                # 熔断器仍然开启
                return False
        
        return status['available']
    
    def get_service_status(self, service_name: str = 'deepseek') -> Dict[str, Any]:
        """
        获取服务状态
        
        Args:
            service_name: 服务名称
            
        Returns:
            服务状态信息
        """
        if service_name not in self.service_status:
            return {'error': f'未知服务: {service_name}'}
        
        status = self.service_status[service_name].copy()
        
        # 添加额外信息
        status['circuit_breaker_remaining_time'] = None
        if status['circuit_breaker_open'] and status['circuit_breaker_open_time']:
            elapsed = datetime.now() - status['circuit_breaker_open_time']
            remaining = self.circuit_breaker_timeout - elapsed.total_seconds()
            status['circuit_breaker_remaining_time'] = max(0, remaining)
        
        return status
    
    def force_health_check(self, service_name: str = 'deepseek') -> Dict[str, Any]:
        """
        强制执行健康检查
        
        Args:
            service_name: 服务名称
            
        Returns:
            检查结果
        """
        logger.info(f"强制执行{service_name}健康检查")
        
        if service_name == 'deepseek':
            return self.check_deepseek_health()
        else:
            return {'error': f'不支持的服务: {service_name}'}
    
    def _start_background_health_check(self):
        """启动后台健康检查"""
        def background_check():
            while True:
                try:
                    time.sleep(self.check_interval)
                    self.check_deepseek_health()
                except Exception as e:
                    logger.error(f"后台健康检查失败: {e}")
        
        # 启动后台线程
        thread = threading.Thread(target=background_check, daemon=True)
        thread.start()
        logger.info("后台健康检查线程已启动")
    
    def get_fallback_strategy(self, service_name: str = 'deepseek') -> str:
        """
        获取降级策略
        
        Args:
            service_name: 服务名称
            
        Returns:
            降级策略
        """
        if not self.is_service_available(service_name):
            return 'use_fallback_parser'
        else:
            return 'use_ai_service'


# 全局健康检查器实例
_health_checker = None

def get_health_checker() -> AIServiceHealthChecker:
    """获取健康检查器实例"""
    global _health_checker
    if _health_checker is None:
        _health_checker = AIServiceHealthChecker()
    return _health_checker

def is_ai_service_available(service_name: str = 'deepseek') -> bool:
    """检查AI服务是否可用"""
    return get_health_checker().is_service_available(service_name)

def get_ai_service_status(service_name: str = 'deepseek') -> Dict[str, Any]:
    """获取AI服务状态"""
    return get_health_checker().get_service_status(service_name)

def force_ai_health_check(service_name: str = 'deepseek') -> Dict[str, Any]:
    """强制执行AI健康检查"""
    return get_health_checker().force_health_check(service_name)
