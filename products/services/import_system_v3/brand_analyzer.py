"""
品牌分析器
负责根据选择的品牌提供相应的分析规则和提示词
"""

import logging
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)

class BrandAnalyzer:
    """品牌分析器，根据不同品牌提供相应的分析规则和提示词"""
    
    # 支持的品牌列表
    SUPPORTED_BRANDS = {
        'royana': '罗亚纳整木定制',
        'novo': '诺沃系列',
        'talos': '塔洛斯系列',
        'luna': '月亮女神系列',
        'hera': '赫拉系列',
    }
    
    # 品牌系列映射
    BRAND_SERIES_MAPPING = {
        'royana': ['novo', 'talos', 'luna', 'hera', 'interchangeable'],
        'novo': ['novo'],
        'talos': ['talos'],
        'luna': ['luna'],
        'hera': ['hera'],
    }
    
    # 系列代码映射
    SERIES_CODE_MAPPING = {
        'N': 'novo',
        'T': 'talos',
        'L': 'luna',
        'H': 'hera',
        'G': 'interchangeable',
    }
    
    # 柜体类型映射
    CABINET_TYPE_MAPPING = {
        'U': '底柜',
        'US': '带外部抽屉的底柜',
        'UC': '带内置抽屉的底柜',
        'H': '高柜',
        'HK': '高柜电器柜',
        'HKC': '带内置抽屉的高柜电器柜',
    }
    
    def __init__(self, brand_code: str = 'royana'):
        """
        初始化品牌分析器
        
        Args:
            brand_code: 品牌代码，默认为'royana'
        """
        self.brand_code = brand_code.lower()
        if self.brand_code not in self.SUPPORTED_BRANDS:
            logger.warning(f"不支持的品牌: {brand_code}，将使用默认品牌'royana'")
            self.brand_code = 'royana'
        
        self.brand_name = self.SUPPORTED_BRANDS[self.brand_code]
        self.series_list = self.BRAND_SERIES_MAPPING[self.brand_code]
        
        logger.info(f"初始化品牌分析器: {self.brand_name} (代码: {self.brand_code})")
        logger.info(f"支持的系列: {', '.join(self.series_list)}")
    
    def get_prompt_template(self) -> str:
        """获取当前品牌的AI提示词模板"""
        if self.brand_code == 'royana':
            return self._get_royana_prompt_template()
        # 可以为其他品牌添加特定的提示词模板
        return self._get_royana_prompt_template()  # 默认使用royana的模板
    
    def _get_royana_prompt_template(self) -> str:
        """获取ROYANA品牌的AI提示词模板"""
        return """
角色与任务设定：
你是一位顶级的厨房系统分析专家，专门负责对 ROYANA 品牌的产品进行数据化解析。你的核心任务是接收一个 ROYANA 品牌的产品编码，并根据下方详尽的解析规则，以结构化的方式（表格+总结），用中文给出一份清晰、准确的配置分析报告。

已知产品系列 (Knowledge Base):
在解析前，你必须了解 ROYANA 品牌旗下的五个核心产品系列：

诺沃 (NOVO)
塔洛斯 (TALOS)
月亮女神 (LUNA) (备注: 此系列可能包含自弹、电动等特殊功能)
赫拉 (HERA)
通用件 (Interchangeable part)

编码解析规则：
你必须严格遵循以下多层级、分段式的规则来拆解和分析给定的产品编码。

第一段：系列代码 (Series Code)
规则: 编码最开始、第一个 - 之前的字母，用于识别产品系列。
匹配:
N: 诺沃 (NOVO)
T: 塔洛斯 (TALOS)
L: 月亮女神 (LUNA)
H: 赫拉 (HERA)
G (或其他字母): 通用件 (Interchangeable part) - 如果遇到未明确定义的系列代码，请指明其为通用件或未知系列。

第二段：柜体类型代码 (Type Code)
规则: 位于第一个 - 之后、第一组数字之前的一组字母组合。
定义:
U: 代表 底柜 (Base Unit)。
US: U+S (Drawer)，代表带外部抽屉的底柜。
UC: U+C (Concealed)，代表带内置抽屉的底柜。
H: 代表 高柜 (High/Tall Cabinet)。
HK: H+K (Appliance)，代表高柜电器柜。
HKC: H+K+C (Concealed)，代表带内置抽屉的高柜电器柜。

第三段：主尺寸与版本 (Primary Dimension & Version)
规则: 紧跟在类型代码之后的一组数字和字母。
前两位数字: 固定代表柜体宽度 (Width)，单位为厘米 (cm)。例如 60 代表宽度为 600mm。
后续字符 (可选): 代表特殊配置或版本。例如 2A 表示为2个电器设计的A款。

第四段：特殊配置代码 (Special Configuration Code)
规则: 由前后 - 包围的数字，此段为可选。
定义:
-10-: 用于 US 型底柜，表示外部抽屉面板高度为 10cm。
-30-: 用于 UC 型底柜，表示内部为特定的抽屉配置 (例如3个内抽)。

第五段：整体尺寸代码 (Overall Dimensions Code)
规则: 由前后 - 包围的一组4位或5位数字。
定义:
4位数字 (如 -7256-): 前两位 72 代表高度cm，后两位 56 代表深度cm。
5位数字 (如 -21563-): 前三位 215 代表高度cm，后两位 63 代表深度cm。

第六段：后缀 (Suffix)
规则: 编码的末尾部分。
定义:
-L/R: 代表柜门的开启方向可选 (左/右)。如果不存在，则表示该柜体无此选项。

输出格式要求：
请将分析结果以JSON格式输出，包含以下字段：
{
  "产品描述": "完整的产品描述，包含系列名称、柜体类型和主要特点",
  "产品编码": "原始产品编码",
  "系列": "系列代码对应的系列名称（如：NOVO、TALOS等）",
  "类型代码": "柜体类型代码（如：U、US、UC、H、HK、HKC等）",
  "宽度": "柜体宽度，单位为厘米，数值型（如：30、45、60等）",
  "高度": "柜体高度，单位为厘米，数值型（如：72、215等）",
  "深度": "柜体深度，单位为厘米，数值型（如：56、63等）",
  "配置代码": "特殊配置代码，如有（如：10、30等）",
  "开门方向": "门板开启方向（如：L/R、L、R或空）",
  "备注": "其他需要说明的信息，包括特殊功能、配置说明等"
}

注意事项：
1. 所有尺寸数值请转换为厘米单位的整数
2. 系列名称请使用中文（NOVO、TALOS、LUNA、HERA）
3. 如果某个字段无法从编码中解析出来，请留空或填入合理的默认值
4. 请确保JSON格式正确，可以被程序解析
"""
    
    def analyze_series_code(self, code: str) -> Dict[str, Any]:
        """
        分析产品编码的系列代码部分
        
        Args:
            code: 产品编码
            
        Returns:
            包含系列信息的字典
        """
        if not code:
            return {'series': None, 'series_name': None}
        
        # 获取第一个字符作为系列代码
        series_code = code[0] if code else None
        series = self.SERIES_CODE_MAPPING.get(series_code, 'unknown')
        series_name = series.capitalize()
        
        return {
            'series': series,
            'series_name': series_name,
            'series_code': series_code
        }
    
    def analyze_cabinet_type(self, code: str) -> Dict[str, Any]:
        """
        分析产品编码的柜体类型部分
        
        Args:
            code: 产品编码
            
        Returns:
            包含柜体类型信息的字典
        """
        if not code or '-' not in code:
            return {'cabinet_type': None, 'cabinet_type_name': None}
        
        # 尝试提取柜体类型代码
        try:
            parts = code.split('-')
            if len(parts) < 2:
                return {'cabinet_type': None, 'cabinet_type_name': None}
            
            # 第二部分可能包含字母和数字，我们只需要字母部分
            second_part = parts[1]
            cabinet_type = ''
            for char in second_part:
                if char.isalpha():
                    cabinet_type += char
                else:
                    break
            
            cabinet_type_name = self.CABINET_TYPE_MAPPING.get(cabinet_type, '未知柜体类型')
            
            return {
                'cabinet_type': cabinet_type,
                'cabinet_type_name': cabinet_type_name
            }
        except Exception as e:
            logger.error(f"分析柜体类型时出错: {e}")
            return {'cabinet_type': None, 'cabinet_type_name': None}
    
    def get_brand_info(self) -> Dict[str, Any]:
        """获取当前品牌的基本信息"""
        return {
            'brand_code': self.brand_code,
            'brand_name': self.brand_name,
            'series_list': self.series_list,
            'supported_brands': self.SUPPORTED_BRANDS
        }
