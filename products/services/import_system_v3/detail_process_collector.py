"""
详细过程收集器
用于收集和管理导入过程中的详细步骤信息
"""

import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
import threading

logger = logging.getLogger(__name__)

class DetailProcessCollector:
    """详细过程收集器"""
    
    def __init__(self, task_id: str):
        """
        初始化收集器
        
        Args:
            task_id: 任务ID
        """
        self.task_id = task_id
        self.steps = []
        self.current_step = 0
        self.lock = threading.Lock()
        self.start_time = datetime.now()
        
    def add_step(self, message: str, step_type: str = 'info', details: Optional[str] = None, 
                 data: Optional[Dict[str, Any]] = None):
        """
        添加处理步骤
        
        Args:
            message: 步骤消息
            step_type: 步骤类型 (info, success, error, warning)
            details: 详细信息
            data: 相关数据
        """
        with self.lock:
            self.current_step += 1
            timestamp = datetime.now()
            
            step = {
                'step_id': self.current_step,
                'timestamp': timestamp.isoformat(),
                'elapsed_time': (timestamp - self.start_time).total_seconds(),
                'message': message,
                'type': step_type,
                'details': details,
                'data': data
            }
            
            self.steps.append(step)
            logger.info(f"[步骤 {self.current_step}] {message}")
            
            if details:
                logger.debug(f"详细信息: {details}")
    
    def add_data_parsing_step(self, raw_data: str, parsed_count: int, errors: List[str] = None):
        """添加数据解析步骤"""
        lines = raw_data.strip().split('\n')
        total_lines = len(lines)
        
        details = f"原始数据行数: {total_lines}<br>"
        details += f"成功解析行数: {parsed_count}<br>"
        details += f"解析成功率: {(parsed_count/total_lines*100):.1f}%"
        
        if errors:
            details += f"<br>解析错误: {len(errors)} 个"
            
        data = {
            'total_lines': total_lines,
            'parsed_count': parsed_count,
            'success_rate': parsed_count/total_lines*100 if total_lines > 0 else 0,
            'errors': errors or []
        }
        
        self.add_step(
            "📊 数据解析完成",
            'success' if parsed_count > 0 else 'warning',
            details,
            data
        )
    
    def add_attribute_processing_step(self, product_code: str, attributes: Dict[str, Any], 
                                    processing_result: Dict[str, Any]):
        """添加属性处理步骤"""
        details = f"产品编码: {product_code}<br>"
        details += f"识别属性数量: {len(attributes)}<br>"
        
        if attributes:
            details += "识别的属性:<br>"
            for key, value in attributes.items():
                details += f"  • {key}: {value}<br>"
        
        # 添加处理结果信息
        if processing_result:
            learning_result = processing_result.get('learning_result', {})
            if learning_result.get('total_discovered', 0) > 0:
                details += f"<br>新发现属性: {learning_result['total_discovered']} 个"
                
        data = {
            'product_code': product_code,
            'attributes': attributes,
            'processing_result': processing_result
        }
        
        self.add_step(
            f"🔍 属性处理: {product_code}",
            'info',
            details,
            data
        )
    
    def add_dimension_extraction_step(self, product_code: str, dimensions: Dict[str, Any], 
                                    extraction_details: Dict[str, Any]):
        """添加尺寸提取步骤"""
        dims = dimensions.get('dimensions', {})
        sources = extraction_details.get('sources', [])
        confidence = extraction_details.get('confidence', 0)
        
        details = f"产品编码: {product_code}<br>"
        details += f"提取置信度: {confidence:.1%}<br>"
        
        if dims:
            details += "提取的尺寸:<br>"
            for dim_name, value in dims.items():
                if value > 0:
                    details += f"  • {dim_name}: {value}mm<br>"
        
        if sources:
            details += "提取来源:<br>"
            for source in sources:
                details += f"  • {source}<br>"
        
        data = {
            'product_code': product_code,
            'dimensions': dims,
            'confidence': confidence,
            'sources': sources
        }
        
        self.add_step(
            f"📏 尺寸提取: {product_code}",
            'success' if confidence > 0.5 else 'warning',
            details,
            data
        )
    
    def add_ai_analysis_step(self, product_code: str, analysis_result: Dict[str, Any]):
        """添加AI分析步骤"""
        details = f"产品编码: {product_code}<br>"
        
        # 分析结果详情
        if 'category' in analysis_result:
            details += f"识别分类: {analysis_result['category']}<br>"
        
        if 'attributes' in analysis_result:
            attrs = analysis_result['attributes']
            details += f"AI识别属性: {len(attrs)} 个<br>"
            for key, value in attrs.items():
                details += f"  • {key}: {value}<br>"
        
        if 'confidence' in analysis_result:
            details += f"分析置信度: {analysis_result['confidence']:.1%}<br>"
        
        data = {
            'product_code': product_code,
            'analysis_result': analysis_result
        }
        
        self.add_step(
            f"🤖 AI分析: {product_code}",
            'success',
            details,
            data
        )
    
    def add_data_transformation_step(self, original_format: str, target_format: str, 
                                   transformation_details: Dict[str, Any]):
        """添加数据转换步骤"""
        details = f"源格式: {original_format}<br>"
        details += f"目标格式: {target_format}<br>"
        
        if 'field_mappings' in transformation_details:
            mappings = transformation_details['field_mappings']
            details += f"字段映射: {len(mappings)} 个<br>"
            for source, target in mappings.items():
                details += f"  • {source} → {target}<br>"
        
        data = {
            'original_format': original_format,
            'target_format': target_format,
            'transformation_details': transformation_details
        }
        
        self.add_step(
            "🔄 数据格式转换",
            'info',
            details,
            data
        )
    
    def add_database_operation_step(self, operation: str, table: str, count: int, 
                                  success: bool, error_msg: str = None):
        """添加数据库操作步骤"""
        details = f"操作类型: {operation}<br>"
        details += f"目标表: {table}<br>"
        details += f"影响行数: {count}<br>"
        details += f"操作状态: {'成功' if success else '失败'}"
        
        if error_msg:
            details += f"<br>错误信息: {error_msg}"
        
        data = {
            'operation': operation,
            'table': table,
            'count': count,
            'success': success,
            'error_msg': error_msg
        }
        
        self.add_step(
            f"🗄️ 数据库操作: {operation}",
            'success' if success else 'error',
            details,
            data
        )
    
    def get_all_steps(self) -> List[Dict[str, Any]]:
        """获取所有步骤"""
        with self.lock:
            return self.steps.copy()
    
    def get_latest_steps(self, count: int = 10) -> List[Dict[str, Any]]:
        """获取最新的步骤"""
        with self.lock:
            return self.steps[-count:] if len(self.steps) > count else self.steps.copy()
    
    def get_summary(self) -> Dict[str, Any]:
        """获取处理摘要"""
        with self.lock:
            total_time = (datetime.now() - self.start_time).total_seconds()
            
            step_counts = {}
            for step in self.steps:
                step_type = step['type']
                step_counts[step_type] = step_counts.get(step_type, 0) + 1
            
            return {
                'task_id': self.task_id,
                'total_steps': len(self.steps),
                'total_time': total_time,
                'step_counts': step_counts,
                'start_time': self.start_time.isoformat(),
                'end_time': datetime.now().isoformat()
            }


# 全局收集器管理
_collectors = {}
_collectors_lock = threading.Lock()

def get_collector(task_id: str) -> DetailProcessCollector:
    """获取或创建收集器"""
    with _collectors_lock:
        if task_id not in _collectors:
            _collectors[task_id] = DetailProcessCollector(task_id)
        return _collectors[task_id]

def remove_collector(task_id: str):
    """移除收集器"""
    with _collectors_lock:
        if task_id in _collectors:
            del _collectors[task_id]

def get_all_collectors() -> Dict[str, DetailProcessCollector]:
    """获取所有收集器"""
    with _collectors_lock:
        return _collectors.copy()
