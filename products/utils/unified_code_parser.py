"""
统一的产品编码解析器
解决SKU编码解析不一致的问题
"""

import re
import logging
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ParsedProductInfo:
    """解析后的产品信息"""
    brand: str = ''
    series: str = ''
    product_type: str = ''
    width: int = 0
    height: int = 0
    depth: int = 0
    cabinet_type: str = ''
    door_direction: str = ''
    material_level: str = ''
    config_code: str = ''
    original_code: str = ''


class UnifiedCodeParser:
    """统一的产品编码解析器"""
    
    def __init__(self):
        """初始化解析器"""
        # 柜体类型映射
        self.cabinet_type_mapping = {
            'UC': '底柜',
            'WC': '墙柜', 
            'TC': '高柜',
            'BC': '底柜',
            'HF': '高柜',
            'WU': '墙柜',
            'BU': '底柜',
            'TU': '高柜'
        }
        
        # 门板方向映射
        self.door_direction_mapping = {
            'L': '左开',
            'R': '右开',
            'L/R': '左开/右开',
            'LR': '左开/右开',
            'D': '双开',
            'DOUBLE': '双开'
        }
        
        # 等级映射
        self.level_mapping = {
            'Ⅰ': 'I', 'Ⅱ': 'II', 'Ⅲ': 'III', 'Ⅳ': 'IV', 'Ⅴ': 'V',
            'I': 'I', 'II': 'II', 'III': 'III', 'IV': 'IV', 'V': 'V',
            '1': 'I', '2': 'II', '3': 'III', '4': 'IV', '5': 'V'
        }
    
    def parse_sku_code(self, sku_code: str) -> ParsedProductInfo:
        """
        解析SKU编码，提取产品信息
        
        支持的编码格式：
        - N-UC30-30-7256-Ⅱ (NOVO系列)
        - T-HF60B-21556-L/R-Ⅴ (T系列)
        - 其他格式...
        
        Args:
            sku_code: SKU编码
            
        Returns:
            ParsedProductInfo: 解析后的产品信息
        """
        if not sku_code:
            return ParsedProductInfo()
        
        info = ParsedProductInfo(original_code=sku_code)
        
        try:
            # 尝试不同的解析模式
            if self._parse_novo_format(sku_code, info):
                pass
            elif self._parse_t_series_format(sku_code, info):
                pass
            elif self._parse_generic_format(sku_code, info):
                pass
            else:
                logger.warning(f"无法解析SKU编码格式: {sku_code}")
                
        except Exception as e:
            logger.error(f"解析SKU编码失败 {sku_code}: {str(e)}")
        
        return info
    
    def _parse_novo_format(self, code: str, info: ParsedProductInfo) -> bool:
        """
        解析NOVO格式编码: N-UC30-30-7256-Ⅱ
        
        格式说明：
        - N: 品牌/系列标识 (NOVO)
        - UC: 柜体类型 (Under Cabinet = 底柜)
        - 30: 宽度 (30cm)
        - 30: 可能是配置代码或其他参数
        - 7256: 高度72cm + 深度56cm
        - Ⅱ: 材质等级
        """
        pattern = r'^N-([A-Z]+)(\d+)-(\d+)-(\d+)-([ⅠⅡⅢⅣⅤIVXLCDMivxlcdm]+)$'
        match = re.match(pattern, code)
        
        if not match:
            return False
        
        cabinet_code, width_str, config_str, dimension_str, level_str = match.groups()
        
        # 基本信息
        info.brand = 'ROYANA'
        info.series = 'NOVO'
        info.product_type = cabinet_code
        info.cabinet_type = self.cabinet_type_mapping.get(cabinet_code, '其他')
        info.material_level = self.level_mapping.get(level_str, level_str)
        info.config_code = config_str
        
        # 解析尺寸
        info.width = int(width_str) if width_str.isdigit() else 0
        
        # 解析组合尺寸 (如7256 = 72高度 + 56深度)
        if len(dimension_str) == 4 and dimension_str.isdigit():
            info.height = int(dimension_str[:2])
            info.depth = int(dimension_str[2:])
        elif len(dimension_str) == 3 and dimension_str.isdigit():
            # 处理3位数的情况
            info.height = int(dimension_str[:2])
            info.depth = int(dimension_str[2:])
        
        return True
    
    def _parse_t_series_format(self, code: str, info: ParsedProductInfo) -> bool:
        """
        解析T系列格式编码: T-HF60B-21556-L/R-Ⅴ
        
        格式说明：
        - T: 系列标识
        - HF: 产品类型 (High Fridge = 高柜)
        - 60: 宽度
        - B: 子类型
        - 2155: 高度215.5cm
        - 6: 深度60cm (可能)
        - L/R: 门板方向
        - Ⅴ: 材质等级
        """
        pattern = r'^T-([A-Z]+)(\d+)([A-Z]?)-(\d+)-([LR/]+)-([ⅠⅡⅢⅣⅤIVXLCDMivxlcdm]+)$'
        match = re.match(pattern, code)
        
        if not match:
            return False
        
        product_code, width_str, sub_type, dimension_str, door_str, level_str = match.groups()
        
        # 基本信息
        info.brand = 'ROYANA'
        info.series = 'T'
        info.product_type = product_code
        info.cabinet_type = self.cabinet_type_mapping.get(product_code[:2], '其他')
        info.door_direction = self.door_direction_mapping.get(door_str, door_str)
        info.material_level = self.level_mapping.get(level_str, level_str)
        
        # 解析尺寸
        info.width = int(width_str) if width_str.isdigit() else 0
        
        # 解析组合尺寸
        if len(dimension_str) >= 4:
            if len(dimension_str) == 5:  # 21556 = 2155高度 + 6深度
                info.height = int(dimension_str[:4]) // 10  # 2155 -> 215.5 -> 215
                info.depth = int(dimension_str[4:]) * 10    # 6 -> 60
            elif len(dimension_str) == 4:  # 7256 = 72高度 + 56深度
                info.height = int(dimension_str[:2])
                info.depth = int(dimension_str[2:])
        
        return True
    
    def _parse_generic_format(self, code: str, info: ParsedProductInfo) -> bool:
        """
        解析通用格式编码
        尝试从编码中提取基本信息
        """
        # 提取所有数字
        numbers = re.findall(r'\d+', code)
        
        # 提取字母部分
        letters = re.findall(r'[A-Z]+', code)
        
        # 提取等级
        level_match = re.search(r'[ⅠⅡⅢⅣⅤIVXLCDMivxlcdm]+', code)
        if level_match:
            info.material_level = self.level_mapping.get(level_match.group(), level_match.group())
        
        # 基本信息
        info.brand = 'ROYANA'
        if letters:
            info.series = letters[0] if letters[0] in ['N', 'T', 'NOVO'] else 'UNKNOWN'
            if len(letters) > 1:
                info.product_type = letters[1]
                info.cabinet_type = self.cabinet_type_mapping.get(letters[1], '其他')
        
        # 尝试解析尺寸（假设前几个数字是尺寸）
        if len(numbers) >= 1:
            info.width = int(numbers[0])
        if len(numbers) >= 2:
            # 如果第二个数字是4位数，可能是高度+深度组合
            if len(numbers[1]) == 4:
                info.height = int(numbers[1][:2])
                info.depth = int(numbers[1][2:])
            else:
                info.height = int(numbers[1])
        if len(numbers) >= 3 and info.depth == 0:
            info.depth = int(numbers[2])
        
        return True
    
    def extract_dimensions_from_code(self, sku_code: str) -> Dict[str, int]:
        """
        从SKU编码中提取尺寸信息
        
        Args:
            sku_code: SKU编码
            
        Returns:
            Dict[str, int]: 包含width, height, depth的字典
        """
        info = self.parse_sku_code(sku_code)
        return {
            'width': info.width,
            'height': info.height,
            'depth': info.depth
        }
    
    def extract_attributes_from_code(self, sku_code: str) -> Dict[str, Any]:
        """
        从SKU编码中提取所有属性信息
        
        Args:
            sku_code: SKU编码
            
        Returns:
            Dict[str, Any]: 包含所有属性的字典
        """
        info = self.parse_sku_code(sku_code)
        return {
            '宽度': info.width if info.width > 0 else None,
            '高度': info.height if info.height > 0 else None,
            '深度': info.depth if info.depth > 0 else None,
            '柜体类型': info.cabinet_type if info.cabinet_type != '其他' else None,
            '门板方向': info.door_direction if info.door_direction else None,
            '产品系列': info.series if info.series else None,
            '板材等级': info.material_level if info.material_level else None,
            '配置代码': info.config_code if info.config_code else None,
        }


# 全局解析器实例
unified_parser = UnifiedCodeParser()


def parse_sku_code(sku_code: str) -> ParsedProductInfo:
    """便捷函数：解析SKU编码"""
    return unified_parser.parse_sku_code(sku_code)


def extract_dimensions_from_sku_code(sku_code: str) -> Dict[str, int]:
    """便捷函数：从SKU编码提取尺寸"""
    return unified_parser.extract_dimensions_from_code(sku_code)


def extract_attributes_from_sku_code(sku_code: str) -> Dict[str, Any]:
    """便捷函数：从SKU编码提取属性"""
    return unified_parser.extract_attributes_from_code(sku_code)
