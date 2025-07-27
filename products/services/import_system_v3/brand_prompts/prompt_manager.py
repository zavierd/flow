"""
品牌提示词管理器
负责加载和管理不同品牌的AI分析提示词
"""

import logging
from typing import Dict, Optional, Any
from pathlib import Path

logger = logging.getLogger(__name__)

class BrandPromptManager:
    """品牌提示词管理器"""
    
    def __init__(self):
        """初始化提示词管理器"""
        self._prompts_cache = {}
        self._load_all_prompts()
        logger.info("品牌提示词管理器初始化完成")
    
    def _load_all_prompts(self):
        """加载所有品牌的提示词"""
        try:
            # 动态导入所有品牌提示词
            from .royana_prompts import ROYANA_PROMPTS
            from .novo_prompts import NOVO_PROMPTS
            from .talos_prompts import TALOS_PROMPTS
            from .luna_prompts import LUNA_PROMPTS
            from .hera_prompts import HERA_PROMPTS
            
            self._prompts_cache = {
                'royana': ROYANA_PROMPTS,
                'novo': NOVO_PROMPTS,
                'talos': TALOS_PROMPTS,
                'luna': LUNA_PROMPTS,
                'hera': HERA_PROMPTS,
            }
            
            logger.info(f"成功加载 {len(self._prompts_cache)} 个品牌的提示词")
            
        except ImportError as e:
            logger.error(f"加载品牌提示词失败: {e}")
            self._prompts_cache = {}
    
    def get_prompt_template(self, brand_code: str) -> str:
        """
        获取指定品牌的提示词模板
        
        Args:
            brand_code: 品牌代码
            
        Returns:
            提示词模板字符串
        """
        brand_code = brand_code.lower()
        
        if brand_code not in self._prompts_cache:
            logger.warning(f"未找到品牌 {brand_code} 的提示词，使用默认ROYANA提示词")
            brand_code = 'royana'
        
        prompts = self._prompts_cache.get(brand_code, {})
        return prompts.get('main_template', self._get_default_template())
    
    def get_brand_info(self, brand_code: str) -> Dict[str, Any]:
        """
        获取品牌信息
        
        Args:
            brand_code: 品牌代码
            
        Returns:
            品牌信息字典
        """
        brand_code = brand_code.lower()
        prompts = self._prompts_cache.get(brand_code, {})
        
        return {
            'brand_code': brand_code,
            'brand_name': prompts.get('brand_name', '未知品牌'),
            'description': prompts.get('description', ''),
            'series_list': prompts.get('series_list', []),
            'cabinet_types': prompts.get('cabinet_types', {}),
            'special_rules': prompts.get('special_rules', [])
        }
    
    def get_series_mapping(self, brand_code: str) -> Dict[str, str]:
        """获取品牌的系列映射"""
        brand_code = brand_code.lower()
        prompts = self._prompts_cache.get(brand_code, {})
        return prompts.get('series_mapping', {})
    
    def get_cabinet_types(self, brand_code: str) -> Dict[str, str]:
        """获取品牌的柜体类型映射"""
        brand_code = brand_code.lower()
        prompts = self._prompts_cache.get(brand_code, {})
        return prompts.get('cabinet_types', {})
    
    def get_parsing_rules(self, brand_code: str) -> Dict[str, Any]:
        """获取品牌的解析规则"""
        brand_code = brand_code.lower()
        prompts = self._prompts_cache.get(brand_code, {})
        return prompts.get('parsing_rules', {})
    
    def get_available_brands(self) -> Dict[str, str]:
        """获取所有可用的品牌列表"""
        return {
            brand_code: prompts.get('brand_name', brand_code.upper())
            for brand_code, prompts in self._prompts_cache.items()
        }
    
    def validate_prompt_template(self, brand_code: str) -> bool:
        """验证提示词模板的完整性"""
        try:
            template = self.get_prompt_template(brand_code)
            
            # 检查必要的组件
            required_sections = [
                '角色与任务设定',
                '编码解析规则',
                '输出格式要求'
            ]
            
            for section in required_sections:
                if section not in template:
                    logger.warning(f"品牌 {brand_code} 的提示词缺少必要部分: {section}")
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"验证品牌 {brand_code} 提示词时出错: {e}")
            return False
    
    def _get_default_template(self) -> str:
        """获取默认提示词模板"""
        return """
角色与任务设定：
你是一位专业的产品编码分析专家，请分析给定的产品编码并返回结构化信息。

编码解析规则：
请根据产品编码的特征进行分析。

输出格式要求：
请将分析结果以JSON格式输出，包含以下字段：
{
  "产品描述": "产品描述",
  "产品编码": "原始产品编码",
  "系列": "产品系列",
  "类型代码": "柜体类型代码",
  "宽度": "宽度（厘米）",
  "高度": "高度（厘米）",
  "深度": "深度（厘米）",
  "配置代码": "特殊配置代码",
  "开门方向": "门板开启方向",
  "备注": "其他说明信息"
}
"""
    
    def reload_prompts(self):
        """重新加载所有提示词（用于开发和调试）"""
        logger.info("重新加载品牌提示词...")
        self._prompts_cache.clear()
        self._load_all_prompts()
        logger.info("品牌提示词重新加载完成")

# 懒加载全局实例
_prompt_manager = None

def get_prompt_manager():
    """获取提示词管理器实例（懒加载）"""
    global _prompt_manager
    if _prompt_manager is None:
        _prompt_manager = BrandPromptManager()
    return _prompt_manager

# 向后兼容
prompt_manager = get_prompt_manager()
