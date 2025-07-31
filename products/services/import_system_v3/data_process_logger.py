"""
数据处理过程详细日志记录器
专门用于记录每条数据的详细处理过程，便于调试和追踪
"""

import logging
import json
from typing import Dict, List, Any, Optional
from datetime import datetime
import threading

class DataProcessLogger:
    """数据处理过程日志记录器"""
    
    def __init__(self, task_id: str):
        """
        初始化日志记录器
        
        Args:
            task_id: 任务ID
        """
        self.task_id = task_id
        self.logger = logging.getLogger('products.services.import_system_v3.data_process_logger')
        self.current_row = 0
        self.lock = threading.Lock()
        
        # 设置日志级别
        self.logger.setLevel(logging.DEBUG)
        
        # 如果没有处理器，添加控制台处理器
        if not self.logger.handlers:
            console_handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '[%(asctime)s] 📋 %(name)s - %(message)s'
            )
            console_handler.setFormatter(formatter)
            self.logger.addHandler(console_handler)
    
    def log_row_start(self, row_index: int, raw_data: Dict[str, Any]):
        """记录行处理开始"""
        with self.lock:
            self.current_row = row_index
            
        self.logger.info(f"=" * 80)
        self.logger.info(f"🚀 开始处理第 {row_index + 1} 行数据")
        self.logger.info(f"📋 原始数据: {json.dumps(raw_data, ensure_ascii=False, indent=2)}")
        self.logger.info(f"-" * 80)
    
    def log_parsing_step(self, step_name: str, input_data: Any, output_data: Any, 
                        success: bool = True, error: str = None):
        """记录解析步骤"""
        status = "✅" if success else "❌"
        self.logger.info(f"{status} 解析步骤: {step_name}")
        
        if isinstance(input_data, dict) and len(str(input_data)) > 200:
            self.logger.debug(f"   📥 输入数据: {json.dumps(input_data, ensure_ascii=False)[:200]}...")
        else:
            self.logger.debug(f"   📥 输入数据: {json.dumps(input_data, ensure_ascii=False) if input_data else 'None'}")
        
        if success:
            if isinstance(output_data, dict) and len(str(output_data)) > 200:
                self.logger.debug(f"   📤 输出数据: {json.dumps(output_data, ensure_ascii=False)[:200]}...")
            else:
                self.logger.debug(f"   📤 输出数据: {json.dumps(output_data, ensure_ascii=False) if output_data else 'None'}")
        else:
            self.logger.error(f"   💥 错误信息: {error}")
    
    def log_ai_analysis(self, product_code: str, analysis_input: Dict[str, Any], 
                       analysis_result: Dict[str, Any]):
        """记录AI分析过程"""
        self.logger.info(f"🤖 AI分析: {product_code}")
        
        # 记录输入数据
        self.logger.debug(f"   📥 AI分析输入:")
        for key, value in analysis_input.items():
            if not key.startswith('_'):
                self.logger.debug(f"      • {key}: {value}")
        
        # 记录分析结果
        if analysis_result.get('_error'):
            self.logger.error(f"   ❌ AI分析失败: {analysis_result.get('_error_message', '未知错误')}")
        else:
            self.logger.info(f"   ✅ AI分析成功")
            
            # 记录识别的属性
            if 'attributes' in analysis_result:
                self.logger.debug(f"   🔍 识别的属性:")
                for attr_name, attr_value in analysis_result['attributes'].items():
                    self.logger.debug(f"      • {attr_name}: {attr_value}")
            
            # 记录置信度
            if 'confidence' in analysis_result:
                confidence = analysis_result['confidence']
                confidence_icon = "🟢" if confidence > 0.8 else "🟡" if confidence > 0.5 else "🔴"
                self.logger.debug(f"   {confidence_icon} 分析置信度: {confidence:.2%}")
    
    def log_attribute_processing(self, product_code: str, attributes: Dict[str, Any], 
                                processing_result: Dict[str, Any]):
        """记录属性处理过程"""
        self.logger.info(f"🔍 属性处理: {product_code}")
        
        # 记录原始属性
        self.logger.debug(f"   📥 原始属性:")
        for key, value in attributes.items():
            if not key.startswith('_'):
                self.logger.debug(f"      • {key}: {value}")
        
        # 记录处理结果
        learning_result = processing_result.get('learning_result', {})
        if learning_result.get('total_discovered', 0) > 0:
            self.logger.info(f"   🆕 发现新属性: {learning_result['total_discovered']} 个")
            
            new_attributes = learning_result.get('new_attributes', {})
            for attr_name, attr_info in new_attributes.items():
                confidence = attr_info.get('confidence', 0)
                confidence_icon = "🟢" if confidence > 0.8 else "🟡" if confidence > 0.5 else "🔴"
                self.logger.debug(f"      {confidence_icon} {attr_name}: {attr_info.get('description', 'N/A')} (置信度: {confidence:.2%})")
        
        # 记录自动更新
        if processing_result.get('auto_update_applied'):
            self.logger.info(f"   🔄 自动应用属性映射更新")
    
    def log_dimension_extraction(self, product_code: str, extraction_input: str, 
                                dimensions: Dict[str, Any], extraction_details: Dict[str, Any]):
        """记录尺寸提取过程"""
        self.logger.info(f"📏 尺寸提取: {product_code}")
        
        # 记录输入
        self.logger.debug(f"   📥 提取源: {extraction_input}")
        
        # 记录提取结果
        dims = dimensions.get('dimensions', {})
        confidence = extraction_details.get('confidence', 0)
        sources = extraction_details.get('sources', [])
        
        confidence_icon = "🟢" if confidence > 0.8 else "🟡" if confidence > 0.5 else "🔴"
        self.logger.debug(f"   {confidence_icon} 提取置信度: {confidence:.2%}")
        
        if dims:
            self.logger.debug(f"   📐 提取的尺寸:")
            for dim_name, value in dims.items():
                if value > 0:
                    self.logger.debug(f"      • {dim_name}: {value}mm")
        
        if sources:
            self.logger.debug(f"   🔍 提取来源:")
            for source in sources:
                self.logger.debug(f"      • {source}")
    
    def log_data_transformation(self, product_code: str, original_data: Dict[str, Any], 
                               transformed_data: Dict[str, Any], field_mappings: Dict[str, str]):
        """记录数据转换过程"""
        self.logger.info(f"🔄 数据转换: {product_code}")
        
        # 记录字段映射
        self.logger.debug(f"   🗺️ 字段映射:")
        for source_field, target_field in field_mappings.items():
            original_value = original_data.get(source_field, 'N/A')
            transformed_value = transformed_data.get(target_field, 'N/A')
            
            if original_value != transformed_value:
                self.logger.debug(f"      • {source_field} → {target_field}: {original_value} → {transformed_value}")
            else:
                self.logger.debug(f"      • {source_field} → {target_field}: {original_value}")
    
    def log_database_operation(self, product_code: str, operation: str, table: str, 
                              data: Dict[str, Any], success: bool, error: str = None):
        """记录数据库操作"""
        status = "✅" if success else "❌"
        self.logger.info(f"{status} 数据库操作: {operation} - {product_code}")
        
        self.logger.debug(f"   🗄️ 目标表: {table}")
        
        if success:
            # 记录关键字段
            key_fields = ['id', 'code', 'name', 'title', 'spu_id', 'sku_id']
            self.logger.debug(f"   📝 保存的关键数据:")
            for field in key_fields:
                if field in data:
                    self.logger.debug(f"      • {field}: {data[field]}")
        else:
            self.logger.error(f"   💥 操作失败: {error}")
    
    def log_row_complete(self, row_index: int, success: bool, final_data: Dict[str, Any] = None, 
                        error: str = None):
        """记录行处理完成"""
        status = "✅ 成功" if success else "❌ 失败"
        self.logger.info(f"-" * 80)
        self.logger.info(f"🏁 第 {row_index + 1} 行处理完成: {status}")
        
        if success and final_data:
            product_code = final_data.get('产品编码') or final_data.get('code') or f'行_{row_index + 1}'
            self.logger.info(f"   📦 最终产品: {product_code}")
            
            # 记录最终的关键信息
            key_info = {}
            for key in ['产品编码', 'code', '产品名称', 'name', 'title', 'category', 'brand']:
                if key in final_data and final_data[key]:
                    key_info[key] = final_data[key]
            
            if key_info:
                self.logger.debug(f"   📋 关键信息: {json.dumps(key_info, ensure_ascii=False)}")
        
        if error:
            self.logger.error(f"   💥 错误详情: {error}")
        
        self.logger.info(f"=" * 80)
        self.logger.info("")  # 空行分隔
    
    def log_batch_summary(self, total_rows: int, success_count: int, error_count: int, 
                         processing_time: float):
        """记录批处理摘要"""
        self.logger.info(f"📊 批处理摘要 - 任务ID: {self.task_id}")
        self.logger.info(f"   📈 总行数: {total_rows}")
        self.logger.info(f"   ✅ 成功: {success_count}")
        self.logger.info(f"   ❌ 失败: {error_count}")
        self.logger.info(f"   📊 成功率: {(success_count/total_rows*100):.1f}%" if total_rows > 0 else "   📊 成功率: 0%")
        self.logger.info(f"   ⏱️ 处理时间: {processing_time:.2f}秒")
        self.logger.info(f"   🚀 平均速度: {(total_rows/processing_time):.2f}行/秒" if processing_time > 0 else "   🚀 平均速度: N/A")


# 全局日志记录器管理
_loggers = {}
_loggers_lock = threading.Lock()

def get_data_logger(task_id: str) -> DataProcessLogger:
    """获取或创建数据处理日志记录器"""
    with _loggers_lock:
        if task_id not in _loggers:
            _loggers[task_id] = DataProcessLogger(task_id)
        return _loggers[task_id]

def remove_data_logger(task_id: str):
    """移除数据处理日志记录器"""
    with _loggers_lock:
        if task_id in _loggers:
            del _loggers[task_id]
