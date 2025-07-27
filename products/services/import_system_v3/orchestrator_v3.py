"""
导入系统3.0主编排器
支持品牌选择和AI智能分析的新一代导入系统
"""

import logging
from typing import Dict, List, Optional, Any
from django.db import transaction
from django.contrib.auth.models import User

from products.models import ImportTask
from .brand_analyzer import BrandAnalyzer
from .ai_product_analyzer import AIProductAnalyzer
from .data_transformer import DataTransformer
from .intelligent_attribute_processor import create_intelligent_processor
# 移除已删除的v2导入服务依赖

logger = logging.getLogger(__name__)

class ImportOrchestratorV3:
    """
    导入系统3.0主编排器
    
    Features:
    - 品牌选择支持
    - AI智能分析
    - 样本册数据处理
    - 标准化数据转换
    - 兼容现有导入流程
    """
    
    def __init__(self, task: ImportTask, brand_code: str = 'royana'):
        """
        初始化编排器
        
        Args:
            task: 导入任务
            brand_code: 品牌代码
        """
        self.task = task
        self.brand_code = brand_code.lower()
        
        # 初始化组件
        self.brand_analyzer = BrandAnalyzer(brand_code)
        self.data_transformer = DataTransformer()
        self.intelligent_processor = create_intelligent_processor(brand_code, auto_update=False)
        self.ai_analyzer = None  # 延迟初始化
        self.import_service = None  # 延迟初始化
        
        # 处理统计
        self.stats = {
            'total_rows': 0,
            'parsed_rows': 0,
            'analyzed_rows': 0,
            'imported_rows': 0,
            'error_rows': 0,
            'errors': []
        }
        
        logger.info(f"导入系统3.0初始化完成 - 任务: {task.id}, 品牌: {self.brand_analyzer.brand_name}")
    
    def process_sample_data_import(self, raw_data: str) -> Dict[str, Any]:
        """
        处理样本册数据导入
        
        Args:
            raw_data: 原始样本册数据
            
        Returns:
            导入结果
        """
        logger.info("开始处理样本册数据导入")
        
        try:
            # 第一步：解析原始数据
            logger.info("🔧 第一步：解析样本册数据")
            parsed_data = self._parse_sample_data(raw_data)
            
            # 第二步：AI智能分析
            logger.info("🤖 第二步：AI智能分析")
            analyzed_data = self._ai_analyze_products(parsed_data)
            
            # 第三步：数据转换
            logger.info("🔄 第三步：转换为标准格式")
            standard_csv = self._convert_to_standard_format(analyzed_data)
            
            # 第四步：执行导入
            logger.info("📦 第四步：执行产品导入")
            import_result = self._execute_import(standard_csv)
            
            # 生成最终结果
            final_result = self._generate_final_result(import_result)
            
            logger.info("样本册数据导入完成")
            return final_result
            
        except Exception as e:
            logger.error(f"样本册数据导入失败: {e}")
            self._update_task_status('failed', str(e))
            return {
                'success': False,
                'error': str(e),
                'stats': self.stats
            }
    
    def _parse_sample_data(self, raw_data: str) -> List[Dict[str, Any]]:
        """解析样本册数据"""
        try:
            # 解析原始数据
            parsed_data = self.data_transformer.parse_sample_data(raw_data)
            self.stats['total_rows'] = len(parsed_data)
            
            # 标准化字段名称
            normalized_data = self.data_transformer.normalize_field_names(parsed_data)
            
            # 验证必填字段
            validated_data = self.data_transformer.validate_required_fields(normalized_data)
            self.stats['parsed_rows'] = len(validated_data)
            
            if not validated_data:
                raise ValueError("没有有效的产品数据")
            
            logger.info(f"数据解析完成：总行数 {self.stats['total_rows']}, 有效行数 {self.stats['parsed_rows']}")
            return validated_data
            
        except Exception as e:
            logger.error(f"数据解析失败: {e}")
            raise
    
    def _ai_analyze_products(self, parsed_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """AI智能分析产品"""
        try:
            # 初始化AI分析器
            if not self.ai_analyzer:
                self.ai_analyzer = AIProductAnalyzer(self.brand_code)
            
            # 批量分析产品
            analyzed_data = self.ai_analyzer.analyze_product_batch(parsed_data)

            # 智能属性处理
            logger.info("🤖 启动智能属性识别和处理...")
            for item in analyzed_data:
                if not item.get('_error'):
                    try:
                        # 使用智能属性处理器分析新属性
                        processing_result = self.intelligent_processor.process_product_attributes(item)

                        # 记录处理结果
                        if processing_result.get('auto_update_applied'):
                            logger.info(f"🔄 自动应用属性更新: {item.get('产品编码', 'N/A')}")

                        # 添加处理摘要到产品数据
                        item['_intelligent_processing'] = processing_result.get('processing_summary', {})

                    except Exception as e:
                        logger.warning(f"智能属性处理失败: {e}")

            # 统计分析结果
            success_count = len([item for item in analyzed_data if not item.get('_error')])
            error_count = len([item for item in analyzed_data if item.get('_error')])
            
            self.stats['analyzed_rows'] = success_count
            self.stats['error_rows'] += error_count
            
            # 收集错误信息
            for item in analyzed_data:
                if item.get('_error'):
                    self.stats['errors'].append({
                        'type': 'ai_analysis_error',
                        'code': item.get('产品编码 (Code)', 'N/A'),
                        'message': item.get('_error_message', '未知错误')
                    })
            
            logger.info(f"AI分析完成：成功 {success_count} 个，失败 {error_count} 个")
            return analyzed_data
            
        except Exception as e:
            logger.error(f"AI分析失败: {e}")
            raise
    
    def _convert_to_standard_format(self, analyzed_data: List[Dict[str, Any]]) -> str:
        """转换为标准CSV格式"""
        try:
            # 过滤掉错误的数据
            valid_data = [item for item in analyzed_data if not item.get('_error')]
            
            if not valid_data:
                raise ValueError("没有有效的分析数据可以导入")
            
            # 转换为标准CSV格式
            standard_csv = self.data_transformer.convert_to_standard_format(valid_data)
            
            logger.info(f"标准格式转换完成，{len(valid_data)} 行数据")
            return standard_csv
            
        except Exception as e:
            logger.error(f"格式转换失败: {e}")
            raise
    
    def _execute_import(self, standard_csv: str) -> Dict[str, Any]:
        """执行产品导入"""
        try:
            # 初始化导入服务 - 使用现有的AI数据导入服务
            if not self.import_service:
                from products.services.ai_data_import_service import AIDataImportService
                self.import_service = AIDataImportService(self.task)

            # 执行导入
            import_result = self.import_service.process_ai_data_import(standard_csv)
            
            # 更新统计信息
            self.stats['imported_rows'] = import_result.get('success_rows', 0)
            self.stats['error_rows'] += import_result.get('error_rows', 0)
            
            # 合并错误信息
            if import_result.get('errors'):
                for error in import_result['errors']:
                    self.stats['errors'].append({
                        'type': 'import_error',
                        'message': str(error)
                    })
            
            logger.info(f"产品导入完成：成功 {self.stats['imported_rows']} 个")
            return import_result
            
        except Exception as e:
            logger.error(f"产品导入失败: {e}")
            raise


    def _generate_final_result(self, import_result: Dict[str, Any]) -> Dict[str, Any]:
        """生成最终结果"""
        success = import_result.get('success', False) and self.stats['imported_rows'] > 0
        
        # 更新任务状态
        if success:
            self._update_task_status('completed')
        else:
            self._update_task_status('failed', '导入过程中出现错误')
        
        result = {
            'success': success,
            'message': self._generate_result_message(),
            'stats': self.stats,
            'brand_info': self.brand_analyzer.get_brand_info(),
            'import_result': import_result
        }
        
        logger.info(f"最终结果生成完成：成功={success}")
        return result
    
    def _generate_result_message(self) -> str:
        """生成结果消息"""
        if self.stats['imported_rows'] > 0:
            return (f"导入完成！品牌：{self.brand_analyzer.brand_name}，"
                   f"成功导入 {self.stats['imported_rows']} 个产品，"
                   f"失败 {self.stats['error_rows']} 个")
        else:
            return f"导入失败，没有成功导入任何产品。错误数量：{self.stats['error_rows']}"
    
    def _update_task_status(self, status: str, error_message: str = None):
        """更新任务状态"""
        try:
            self.task.status = status
            if error_message:
                self.task.error_message = error_message
            self.task.save()
            logger.debug(f"任务状态更新为: {status}")
        except Exception as e:
            logger.error(f"更新任务状态失败: {e}")
    
    def get_brand_info(self) -> Dict[str, Any]:
        """获取品牌信息"""
        return self.brand_analyzer.get_brand_info()
    
    def get_sample_template(self) -> str:
        """获取样本数据模板"""
        return self.data_transformer.get_sample_template()
