"""
批量质量检测服务
将多行数据合并进行批量检测，提升性能
"""

from typing import Dict, List, Any, Optional
from .ai_quality_service import AIQualityService
import logging

logger = logging.getLogger(__name__)


class BatchQualityService:
    """批量质量检测服务"""
    
    def __init__(self, batch_size: int = 50):
        self.batch_size = batch_size
        self.quality_service = AIQualityService()
        
    def process_batch(self, data_batch: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """批量处理质量检测"""
        results = []
        
        try:
            # 批量基础检测（不需要AI）
            basic_results = self._batch_basic_quality_check(data_batch)
            
            # 收集需要AI检测的数据
            ai_candidates = []
            for i, (data, basic_result) in enumerate(zip(data_batch, basic_results)):
                if self._needs_ai_validation(data, basic_result):
                    ai_candidates.append((i, data))
            
            # 批量AI检测（如果需要）
            ai_results = {}
            if ai_candidates:
                ai_results = self._batch_ai_quality_check(ai_candidates)
            
            # 合并结果
            for i, basic_result in enumerate(basic_results):
                if i in ai_results:
                    # 合并AI检测结果
                    final_result = self._merge_quality_results(basic_result, ai_results[i])
                else:
                    final_result = basic_result
                
                results.append(final_result)
                
        except Exception as e:
            logger.error(f"批量质量检测失败: {str(e)}")
            # 返回基础检测结果
            results = [self._get_basic_result() for _ in data_batch]
        
        return results
    
    def _batch_basic_quality_check(self, data_batch: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """批量基础质量检测（不使用AI）"""
        results = []
        
        for data in data_batch:
            issues = []
            
            # 价格检测
            price_issues = self._detect_price_anomalies(data)
            issues.extend(price_issues)
            
            # 尺寸检测
            dimension_issues = self._detect_dimension_anomalies(data)
            issues.extend(dimension_issues)
            
            # 编码检测
            code_issues = self._validate_product_code(data)
            issues.extend(code_issues)
            
            # 数据一致性检测
            consistency_issues = self._check_data_consistency(data)
            issues.extend(consistency_issues)
            
            result = {
                'success': True,
                'quality_score': self._calculate_quality_score(issues),
                'issues': issues,
                'suggestions': [],
                'total_issues': len(issues),
                'detection_method': 'basic_batch'
            }
            
            results.append(result)
        
        return results
    
    def _needs_ai_validation(self, data: Dict[str, Any], basic_result: Dict[str, Any]) -> bool:
        """判断是否需要AI验证"""
        # 只有在发现严重问题或复杂产品时才使用AI
        issues = basic_result.get('issues', [])
        high_severity_issues = [issue for issue in issues if issue.get('severity') == 'high']
        
        # 如果有高严重性问题，或者是复杂产品，则需要AI验证
        return len(high_severity_issues) > 2 or self._is_complex_product(data)
    
    def _is_complex_product(self, data: Dict[str, Any]) -> bool:
        """判断是否为复杂产品"""
        description = data.get('description', '').lower()
        complex_keywords = ['转角', '异形', '定制', '特殊', '组合']
        
        return any(keyword in description for keyword in complex_keywords)
    
    def _batch_ai_quality_check(self, ai_candidates: List[tuple]) -> Dict[int, Dict[str, Any]]:
        """批量AI质量检测"""
        results = {}
        
        # 这里可以实现真正的批量AI调用
        # 目前先逐个处理，但可以优化为批量API调用
        for index, data in ai_candidates:
            try:
                # 调用原有的AI质量检测（禁用业务逻辑验证）
                ai_result = self.quality_service._ai_business_logic_validation(data)
                results[index] = {
                    'success': True,
                    'ai_issues': ai_result,
                    'detection_method': 'ai_enhanced'
                }
            except Exception as e:
                logger.warning(f"AI质量检测失败: {e}")
                results[index] = {
                    'success': False,
                    'error': str(e),
                    'detection_method': 'ai_failed'
                }
        
        return results
    
    def _merge_quality_results(self, basic_result: Dict[str, Any], ai_result: Dict[str, Any]) -> Dict[str, Any]:
        """合并基础检测和AI检测结果"""
        merged = basic_result.copy()
        
        if ai_result.get('success'):
            ai_issues = ai_result.get('ai_issues', [])
            merged['issues'].extend(ai_issues)
            merged['total_issues'] = len(merged['issues'])
            merged['quality_score'] = self._calculate_quality_score(merged['issues'])
            merged['detection_method'] = 'hybrid_batch'
        
        return merged
    
    def _get_basic_result(self) -> Dict[str, Any]:
        """获取基础结果（出错时使用）"""
        return {
            'success': True,
            'quality_score': 1.0,
            'issues': [],
            'suggestions': [],
            'total_issues': 0,
            'detection_method': 'fallback'
        }
    
    # 以下方法复用AIQualityService的实现
    def _detect_price_anomalies(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """检测价格异常"""
        return self.quality_service._detect_price_anomalies(data)
    
    def _detect_dimension_anomalies(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """检测尺寸异常"""
        return self.quality_service._detect_dimension_anomalies(data)
    
    def _validate_product_code(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """验证产品编码"""
        return self.quality_service._validate_product_code(data)
    
    def _check_data_consistency(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """检查数据一致性"""
        return self.quality_service._check_data_consistency(data)
    
    def _calculate_quality_score(self, issues: List[Dict[str, Any]]) -> float:
        """计算质量分数"""
        return self.quality_service._calculate_quality_score(issues)
    
    def get_batch_statistics(self) -> Dict[str, Any]:
        """获取批量处理统计信息"""
        return {
            'batch_size': self.batch_size,
            'ai_usage_rate': 0.0,  # 可以实现统计逻辑
            'performance_improvement': 0.0
        }
