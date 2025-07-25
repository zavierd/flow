"""
品牌提示词管理模块
用于存储和管理不同品牌的AI分析提示词
"""

from .prompt_manager import BrandPromptManager
from .royana_prompts import ROYANA_PROMPTS
from .novo_prompts import NOVO_PROMPTS
from .talos_prompts import TALOS_PROMPTS
from .luna_prompts import LUNA_PROMPTS
from .hera_prompts import HERA_PROMPTS

__all__ = [
    'BrandPromptManager',
    'ROYANA_PROMPTS',
    'NOVO_PROMPTS', 
    'TALOS_PROMPTS',
    'LUNA_PROMPTS',
    'HERA_PROMPTS'
]
