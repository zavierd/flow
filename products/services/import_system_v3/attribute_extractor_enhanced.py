"""
增强属性提取器 - V3智能属性管理核心模块
负责产品属性的提取、分析和处理

核心功能:
- 产品属性提取
- 智能属性映射
- 原始数据保存
- 属性学习更新
"""

import logging
from typing import Dict, List, Any, Optional
import re

logger = logging.getLogger(__name__)


class AttributeExtractorEnhanced:
    """
    增强属性提取器
    
    Features:
    - 多源属性提取
    - 智能属性映射
    - 学习结果集成
    - 标准化处理
    """
    
    def __init__(self, brand_code: str = 'royana'):
        """
        初始化增强属性提取器
        
        Args:
            brand_code: 品牌代码
        """
        self.brand_code = brand_code.lower()
    
    def extract_product_attributes(self, item: Dict[str, Any], processing_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        从产品数据和处理结果中提取属性和属性值
        
        Args:
            item: 产品数据项
            processing_result: 智能属性处理结果
            
        Returns:
            提取的属性字典
        """
        attributes = {}
        
        try:
            # 从产品编码中提取基础属性
            product_code = item.get('产品编码 (Code)', '') or item.get('产品编码', '')
            if product_code:
                code_attributes = self._extract_attributes_from_code(product_code)
                attributes.update(code_attributes)
            
            # 从产品描述中提取属性
            description = item.get('产品描述 (Description)', '') or item.get('产品描述', '')
            if description:
                desc_attributes = self._extract_attributes_from_description(description)
                attributes.update(desc_attributes)
            
            # 从尺寸数据中提取属性
            dimensions = self._extract_dimension_attributes(item)
            attributes.update(dimensions)
            
            # 从智能处理结果中提取学习到的属性
            learning_result = processing_result.get('learning_result', {})
            if learning_result and learning_result.get('new_attributes'):
                for attr_name, attr_info in learning_result['new_attributes'].items():
                    attributes[attr_name] = attr_info.get('value', '')
            
            # 从品牌分析器中提取系列和类型信息
            brand_attributes = self._extract_brand_attributes(product_code)
            attributes.update(brand_attributes)
            
            logger.debug(f"提取产品属性完成: {product_code} - {len(attributes)} 个属性")
            
        except Exception as e:
            logger.error(f"提取产品属性失败: {e}")
        
        return attributes
    
    def preserve_original_data(self, item: Dict[str, Any]) -> None:
        """
        保存产品的原始Excel数据（在AI分析之前）
        
        Args:
            item: 产品数据项
        """
        # 只保留基础的Excel字段，排除任何AI生成的字段
        basic_excel_fields = ['Description', 'code', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ', 'Remarks']
        
        original_data = {}
        for field in basic_excel_fields:
            if field in item:
                original_data[field] = item[field]
        
        # 将原始数据保存到特殊字段中
        item['_original_raw_data'] = original_data
        
        logger.debug(f"保存原始数据: {item.get('code', 'N/A')} -> {list(original_data.keys())}")
    
    def _extract_attributes_from_code(self, code: str) -> Dict[str, Any]:
        """从产品编码中提取属性"""
        attributes = {}
        
        try:
            # 提取宽度 (例: N-U30-7256-L/R 中的 30)
            width_match = re.search(r'-[A-Z]+(\d+)-', code)
            if width_match:
                attributes['宽度'] = f"{width_match.group(1)}cm"
            
            # 提取高度和深度 (例: -7256- 中的 72 和 56)
            dimension_match = re.search(r'-(\d{2})(\d{2})-', code)
            if dimension_match:
                attributes['高度'] = f"{dimension_match.group(1)}cm"
                attributes['深度'] = f"{dimension_match.group(2)}cm"
            
            # 提取开门方向 (例: L/R)
            door_match = re.search(r'-([LR])/?([LR])?$', code)
            if door_match:
                door_direction = door_match.group(1)
                if door_match.group(2):
                    door_direction += f"/{door_match.group(2)}"
                attributes['开门方向'] = '左开' if door_direction == 'L' else '右开' if door_direction == 'R' else door_direction
            
        except Exception as e:
            logger.debug(f"从编码提取属性失败: {e}")
        
        return attributes
    
    def _extract_attributes_from_description(self, description: str) -> Dict[str, Any]:
        """从产品描述中提取属性"""
        attributes = {}
        
        try:
            # 材质关键词匹配
            material_keywords = {
                '实木': '实木',
                '板材': '人造板',
                '多层板': '多层实木板',
                '颗粒板': '刨花板',
                '密度板': '中密度纤维板',
                'MDF': '中密度纤维板'
            }
            
            for keyword, standard_value in material_keywords.items():
                if keyword in description:
                    attributes['材质'] = standard_value
                    break
            
            # 功能特征提取
            function_keywords = {
                '抽屉': '带抽屉',
                '拉篮': '带拉篮',
                '转角': '转角柜',
                '吊柜': '吊装式',
                '底柜': '落地式',
                '高柜': '高柜',
                '酒柜': '酒柜功能'
            }
            
            for keyword, feature in function_keywords.items():
                if keyword in description:
                    attributes['功能特征'] = feature
                    break
            
        except Exception as e:
            logger.debug(f"从描述提取属性失败: {e}")
        
        return attributes
    
    def _extract_dimension_attributes(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """从尺寸数据中提取属性"""
        attributes = {}
        
        try:
            # 从15列数据中提取尺寸信息
            for key, value in item.items():
                if not key.startswith('_') and value:
                    if '宽度' in key or 'Width' in key:
                        attributes['宽度'] = f"{value}cm" if str(value).isdigit() else str(value)
                    elif '高度' in key or 'Height' in key:
                        attributes['高度'] = f"{value}cm" if str(value).isdigit() else str(value)
                    elif '深度' in key or 'Depth' in key:
                        attributes['深度'] = f"{value}cm" if str(value).isdigit() else str(value)
            
        except Exception as e:
            logger.debug(f"从尺寸数据提取属性失败: {e}")
        
        return attributes
    
    def _extract_brand_attributes(self, product_code: str) -> Dict[str, Any]:
        """从品牌分析器中提取系列和类型信息"""
        attributes = {}
        
        try:
            # 导入品牌分析器
            from .brand_analyzer import BrandAnalyzer
            brand_analyzer = BrandAnalyzer(self.brand_code)
            
            if product_code:
                # 分析系列信息
                series_info = brand_analyzer.analyze_series_code(product_code)
                if series_info.get('series_name'):
                    attributes['产品系列'] = series_info['series_name']
                
                # 分析柜体类型
                cabinet_info = brand_analyzer.analyze_cabinet_type(product_code)
                if cabinet_info.get('cabinet_type'):
                    attributes['柜体类型'] = cabinet_info['cabinet_type']
            
        except Exception as e:
            logger.debug(f"从品牌分析器提取属性失败: {e}")
        
        return attributes