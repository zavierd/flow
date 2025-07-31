"""
加权嵌入服务
实现code字段高权重嵌入策略和多维度向量生成
"""

import logging
import re
from typing import Dict, List, Any, Optional, Tuple
import numpy as np
from django.conf import settings

logger = logging.getLogger(__name__)


class WeightedEmbeddingService:
    """
    加权嵌入服务
    
    专门处理产品数据的加权向量嵌入，特别强化code字段的权重
    """
    
    def __init__(self):
        # 字段权重配置
        self.field_weights = {
            'code': 3.0,           # code字段最高权重
            'product_code': 3.0,   # 产品编码同等权重
            '产品编码': 3.0,        # 中文产品编码
            'description': 1.5,    # 产品描述中等权重
            'product_desc': 1.5,   # 产品描述
            '产品描述': 1.5,        # 中文产品描述
            'series': 1.2,         # 系列信息
            '系列': 1.2,           # 中文系列
            'brand': 1.2,          # 品牌信息
            '品牌': 1.2,           # 中文品牌
            'category': 1.0,       # 分类信息
            '分类': 1.0,           # 中文分类
            'dimensions': 0.8,     # 尺寸信息权重较低
            'price': 0.6,          # 价格信息权重最低
            'default': 1.0         # 默认权重
        }
        
        # code字段增强策略配置
        self.code_enhancement_config = {
            'repetition_factor': 2,     # code字段重复次数
            'special_tokens': {
                'prefix': '[CODE]',     # code字段前缀标记
                'suffix': '[/CODE]',    # code字段后缀标记
                'separator': ' | '      # 分隔符
            },
            'position_boost': True,     # 是否使用位置增强
            'pattern_analysis': True    # 是否进行编码模式分析
        }
        
        # 编码模式识别
        self.code_patterns = {
            'standard': r'^[A-Z]-[A-Z]\d+-\d+-[LR]/?[LR]?$',  # 标准格式：N-U30-7256-L/R
            'simple': r'^[A-Z]-[A-Z]\d+$',                    # 简单格式：N-U30
            'numeric': r'^\d+$',                              # 纯数字
            'alphanumeric': r'^[A-Z0-9-]+$',                  # 字母数字组合
            'complex': r'^[A-Z]+-[A-Z0-9]+-[A-Z0-9-]+$'      # 复杂格式
        }
    
    def generate_weighted_embedding_text(self, 
                                       data: Dict[str, Any],
                                       focus_fields: List[str] = None) -> str:
        """
        生成加权嵌入文本
        
        Args:
            data: 产品数据字典
            focus_fields: 重点关注的字段列表
            
        Returns:
            加权处理后的嵌入文本
        """
        try:
            # 1. 提取和分析code字段
            code_text = self._extract_and_enhance_code(data)
            
            # 2. 处理其他字段
            weighted_parts = []
            
            # 添加增强的code文本
            if code_text:
                weighted_parts.append(code_text)
            
            # 3. 按权重处理其他字段
            for field, value in data.items():
                if not value or field in ['code', 'product_code', '产品编码']:
                    continue  # 跳过空值和已处理的code字段
                
                # 获取字段权重
                weight = self._get_field_weight(field, focus_fields)
                
                # 根据权重重复字段内容
                field_text = self._apply_field_weight(field, str(value), weight)
                
                if field_text:
                    weighted_parts.append(field_text)
            
            # 4. 组合所有部分
            final_text = ' '.join(weighted_parts)
            
            logger.debug(f"生成加权嵌入文本: {len(final_text)} 字符")
            
            return final_text
            
        except Exception as e:
            logger.error(f"生成加权嵌入文本失败: {str(e)}")
            # 降级到简单拼接
            return ' '.join(str(v) for v in data.values() if v)
    
    def _extract_and_enhance_code(self, data: Dict[str, Any]) -> str:
        """
        提取并增强code字段
        
        Args:
            data: 产品数据
            
        Returns:
            增强后的code文本
        """
        # 查找code字段
        code_value = None
        for field in ['code', 'product_code', '产品编码', 'Code', 'PRODUCT_CODE']:
            if field in data and data[field]:
                code_value = str(data[field]).strip()
                break
        
        if not code_value:
            return ""
        
        enhanced_parts = []
        config = self.code_enhancement_config
        
        # 1. 添加特殊标记
        if config['special_tokens']['prefix']:
            enhanced_parts.append(config['special_tokens']['prefix'])
        
        # 2. 重复code字段
        for i in range(config['repetition_factor']):
            enhanced_parts.append(code_value)
        
        # 3. 添加编码模式分析
        if config['pattern_analysis']:
            pattern_info = self._analyze_code_pattern(code_value)
            if pattern_info:
                enhanced_parts.append(pattern_info)
        
        # 4. 添加结束标记
        if config['special_tokens']['suffix']:
            enhanced_parts.append(config['special_tokens']['suffix'])
        
        # 5. 组合增强文本
        separator = config['special_tokens']['separator']
        enhanced_text = separator.join(enhanced_parts)
        
        logger.debug(f"Code字段增强: {code_value} -> {enhanced_text}")
        
        return enhanced_text
    
    def _analyze_code_pattern(self, code: str) -> str:
        """
        分析编码模式并生成描述性文本
        
        Args:
            code: 产品编码
            
        Returns:
            编码模式描述
        """
        try:
            pattern_descriptions = []
            
            # 检查各种模式
            for pattern_name, pattern_regex in self.code_patterns.items():
                if re.match(pattern_regex, code):
                    pattern_descriptions.append(f"编码模式_{pattern_name}")
            
            # 分析编码结构
            if '-' in code:
                parts = code.split('-')
                pattern_descriptions.append(f"编码段数_{len(parts)}")
                
                # 分析各段特征
                for i, part in enumerate(parts):
                    if part.isdigit():
                        pattern_descriptions.append(f"段{i+1}_数字")
                    elif part.isalpha():
                        pattern_descriptions.append(f"段{i+1}_字母")
                    else:
                        pattern_descriptions.append(f"段{i+1}_混合")
            
            # 检查特殊标识
            if 'L/R' in code or 'L' in code or 'R' in code:
                pattern_descriptions.append("左右开门标识")
            
            if any(char.isdigit() for char in code):
                pattern_descriptions.append("包含数字")
            
            if any(char.isalpha() for char in code):
                pattern_descriptions.append("包含字母")
            
            return ' '.join(pattern_descriptions) if pattern_descriptions else ""
            
        except Exception as e:
            logger.warning(f"编码模式分析失败: {str(e)}")
            return ""
    
    def _get_field_weight(self, field: str, focus_fields: List[str] = None) -> float:
        """
        获取字段权重
        
        Args:
            field: 字段名
            focus_fields: 重点关注的字段列表
            
        Returns:
            字段权重
        """
        # 如果在重点关注列表中，额外增加权重
        base_weight = self.field_weights.get(field.lower(), self.field_weights['default'])
        
        if focus_fields and field in focus_fields:
            base_weight *= 1.5  # 重点字段额外增加50%权重
        
        return base_weight
    
    def _apply_field_weight(self, field: str, value: str, weight: float) -> str:
        """
        根据权重处理字段内容
        
        Args:
            field: 字段名
            value: 字段值
            weight: 权重
            
        Returns:
            加权处理后的文本
        """
        if weight <= 0:
            return ""
        
        # 计算重复次数（权重越高，重复越多）
        repetitions = max(1, int(weight))
        
        # 为字段添加标识
        field_marker = f"[{field.upper()}]" if weight > 1.5 else ""
        
        # 生成重复文本
        repeated_parts = []
        for i in range(repetitions):
            if field_marker and i == 0:
                repeated_parts.append(f"{field_marker} {value}")
            else:
                repeated_parts.append(value)
        
        return ' '.join(repeated_parts)
    
    def calculate_embedding_weights(self, 
                                  data: Dict[str, Any],
                                  embedding_vector: List[float]) -> List[float]:
        """
        计算嵌入向量的权重调整
        
        Args:
            data: 原始数据
            embedding_vector: 原始嵌入向量
            
        Returns:
            权重调整后的嵌入向量
        """
        try:
            if not embedding_vector:
                return embedding_vector
            
            # 转换为numpy数组便于计算
            vector = np.array(embedding_vector)
            
            # 计算整体权重因子
            total_weight = 0
            field_count = 0
            
            for field, value in data.items():
                if value:
                    weight = self._get_field_weight(field)
                    total_weight += weight
                    field_count += 1
            
            # 计算平均权重
            avg_weight = total_weight / field_count if field_count > 0 else 1.0
            
            # 如果包含高权重字段（如code），增强整个向量
            has_code = any(field in ['code', 'product_code', '产品编码'] 
                          for field in data.keys() if data[field])
            
            if has_code:
                # code字段存在时，整体向量增强20%
                vector = vector * 1.2
            
            # 应用平均权重调整
            if avg_weight > 1.0:
                vector = vector * min(avg_weight, 2.0)  # 限制最大增强倍数
            
            return vector.tolist()
            
        except Exception as e:
            logger.error(f"计算嵌入权重失败: {str(e)}")
            return embedding_vector
    
    def generate_multi_aspect_embeddings(self, 
                                       data: Dict[str, Any]) -> Dict[str, str]:
        """
        生成多方面的嵌入文本
        
        Args:
            data: 产品数据
            
        Returns:
            不同方面的嵌入文本字典
        """
        try:
            aspects = {}
            
            # 1. Code专用嵌入
            code_text = self._extract_and_enhance_code(data)
            if code_text:
                aspects['code_focused'] = code_text
            
            # 2. 描述专用嵌入
            desc_fields = ['description', 'product_desc', '产品描述', '描述']
            desc_parts = []
            for field in desc_fields:
                if field in data and data[field]:
                    desc_parts.append(str(data[field]))
            if desc_parts:
                aspects['description_focused'] = ' '.join(desc_parts)
            
            # 3. 规格专用嵌入
            spec_fields = ['dimensions', 'size', 'width', 'height', 'depth', 
                          '宽度', '高度', '深度', '尺寸']
            spec_parts = []
            for field in spec_fields:
                if field in data and data[field]:
                    spec_parts.append(f"{field}: {data[field]}")
            if spec_parts:
                aspects['specification_focused'] = ' '.join(spec_parts)
            
            # 4. 品牌系列专用嵌入
            brand_fields = ['brand', 'series', '品牌', '系列']
            brand_parts = []
            for field in brand_fields:
                if field in data and data[field]:
                    brand_parts.append(str(data[field]))
            if brand_parts:
                aspects['brand_focused'] = ' '.join(brand_parts)
            
            # 5. 完整加权嵌入
            aspects['weighted_complete'] = self.generate_weighted_embedding_text(data)
            
            logger.debug(f"生成多方面嵌入: {list(aspects.keys())}")
            
            return aspects
            
        except Exception as e:
            logger.error(f"生成多方面嵌入失败: {str(e)}")
            return {'default': ' '.join(str(v) for v in data.values() if v)}
    
    def get_embedding_strategy_info(self) -> Dict[str, Any]:
        """
        获取嵌入策略信息
        
        Returns:
            策略配置信息
        """
        return {
            'field_weights': self.field_weights,
            'code_enhancement_config': self.code_enhancement_config,
            'supported_patterns': list(self.code_patterns.keys()),
            'version': '1.0.0'
        }
