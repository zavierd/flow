"""
结构化数据存储服务
专门处理产品数据的结构化存储和语义标签管理
"""

import logging
import json
from typing import Dict, List, Any, Optional, Tuple
from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ValidationError

from products.models import KnowledgeEntry, KnowledgeBase

logger = logging.getLogger(__name__)


class StructuredDataService:
    """
    结构化数据存储服务
    
    实现产品数据的标准化存储和语义标签管理
    支持数据验证、标准化和智能分类
    """
    
    def __init__(self):
        # 数据结构模板
        self.product_schema = {
            'core_fields': {
                '产品编码': {'type': 'string', 'required': True, 'max_length': 50},
                '产品描述': {'type': 'string', 'required': True, 'max_length': 200},
                '系列': {'type': 'string', 'required': False, 'max_length': 50},
                '品牌': {'type': 'string', 'required': False, 'max_length': 50},
                '柜体类型': {'type': 'string', 'required': False, 'max_length': 50}
            },
            'dimension_fields': {
                '宽度': {'type': 'number', 'required': False, 'min': 0, 'max': 1000},
                '高度': {'type': 'number', 'required': False, 'min': 0, 'max': 1000},
                '深度': {'type': 'number', 'required': False, 'min': 0, 'max': 1000}
            },
            'price_fields': {
                '价格等级Ⅰ': {'type': 'number', 'required': False, 'min': 0},
                '价格等级Ⅱ': {'type': 'number', 'required': False, 'min': 0},
                '价格等级Ⅲ': {'type': 'number', 'required': False, 'min': 0},
                '价格等级Ⅳ': {'type': 'number', 'required': False, 'min': 0},
                '价格等级Ⅴ': {'type': 'number', 'required': False, 'min': 0}
            },
            'config_fields': {
                '门板方向': {'type': 'string', 'required': False, 'max_length': 20},
                '配置代码': {'type': 'string', 'required': False, 'max_length': 20},
                '备注': {'type': 'string', 'required': False, 'max_length': 500}
            }
        }
        
        # 语义标签分类
        self.tag_categories = {
            'product_type': ['底柜类型', '墙柜类型', '高柜类型', '单门设计', '双门设计'],
            'brand_series': ['品牌_ROYANA', '系列_NOVO', '系列_LUNA', '系列_HERITAGE'],
            'dimensions': ['窄宽度', '标准宽度', '宽幅设计', '低高度', '标准高度', '高身设计'],
            'features': ['带抽屉', '带隔板', '左右开门', '有配置代码'],
            'data_quality': ['数据完整', '数据部分完整', '数据不完整', '有价格信息'],
            'code_pattern': ['编码_N-U', '编码_L-T', '标准编码格式', '包含数字编码']
        }
    
    def validate_and_structure_data(self, raw_data: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
        """
        验证和结构化原始数据
        
        Args:
            raw_data: 原始数据字典
            
        Returns:
            (结构化数据, 验证错误列表)
        """
        structured_data = {}
        validation_errors = []
        
        try:
            # 验证和处理各个字段组
            for group_name, fields in self.product_schema.items():
                structured_data[group_name] = {}
                
                for field_name, field_config in fields.items():
                    value = raw_data.get(field_name)
                    
                    # 验证字段
                    validated_value, error = self._validate_field(
                        field_name, value, field_config
                    )
                    
                    if error:
                        validation_errors.append(error)
                    
                    if validated_value is not None:
                        structured_data[group_name][field_name] = validated_value
            
            # 计算数据完整性分数
            structured_data['metadata'] = {
                'completeness_score': self._calculate_completeness_score(structured_data),
                'validation_timestamp': timezone.now().isoformat(),
                'data_quality': self._assess_data_quality(structured_data)
            }
            
            return structured_data, validation_errors
            
        except Exception as e:
            logger.error(f"数据结构化失败: {str(e)}")
            validation_errors.append(f"结构化处理错误: {str(e)}")
            return {}, validation_errors
    
    def generate_comprehensive_semantic_tags(self, structured_data: Dict[str, Any]) -> List[str]:
        """
        生成全面的语义标签
        
        基于结构化数据生成分类明确的语义标签
        """
        tags = []
        
        try:
            # 1. 产品类型标签
            product_tags = self._generate_product_type_tags(structured_data)
            tags.extend(product_tags)
            
            # 2. 品牌系列标签
            brand_tags = self._generate_brand_series_tags(structured_data)
            tags.extend(brand_tags)
            
            # 3. 尺寸维度标签
            dimension_tags = self._generate_dimension_tags(structured_data)
            tags.extend(dimension_tags)
            
            # 4. 功能特征标签
            feature_tags = self._generate_feature_tags(structured_data)
            tags.extend(feature_tags)
            
            # 5. 数据质量标签
            quality_tags = self._generate_quality_tags(structured_data)
            tags.extend(quality_tags)
            
            # 6. 编码模式标签
            code_tags = self._generate_code_pattern_tags(structured_data)
            tags.extend(code_tags)
            
            # 去重并排序
            unique_tags = list(set(tags))
            unique_tags.sort()
            
            return unique_tags
            
        except Exception as e:
            logger.error(f"生成语义标签失败: {str(e)}")
            return []
    
    def create_structured_knowledge_entry(self, 
                                        knowledge_base: KnowledgeBase,
                                        input_pattern: str,
                                        raw_output_mapping: Dict[str, Any],
                                        context_data: Dict[str, Any] = None) -> Optional[KnowledgeEntry]:
        """
        创建结构化知识条目
        
        Args:
            knowledge_base: 知识库实例
            input_pattern: 输入模式
            raw_output_mapping: 原始输出映射
            context_data: 上下文数据
            
        Returns:
            创建的知识条目或None
        """
        try:
            with transaction.atomic():
                # 1. 验证和结构化数据
                structured_data, validation_errors = self.validate_and_structure_data(raw_output_mapping)
                
                if validation_errors:
                    logger.warning(f"数据验证警告: {validation_errors}")
                
                # 2. 生成语义标签
                semantic_tags = self.generate_comprehensive_semantic_tags(structured_data)
                
                # 3. 生成分类层次
                category_hierarchy = self._generate_category_hierarchy(structured_data)
                
                # 4. 计算置信度分数
                confidence_score = self._calculate_confidence_score(
                    structured_data, validation_errors, context_data
                )
                
                # 5. 创建知识条目
                knowledge_entry = KnowledgeEntry.objects.create(
                    knowledge_base=knowledge_base,
                    source_type='structured_import',
                    input_pattern=input_pattern,
                    output_mapping=structured_data,
                    semantic_tags=semantic_tags,
                    confidence_score=confidence_score,
                    context_data=context_data or {}
                )

                # 如果有验证错误，记录到日志
                if validation_errors:
                    logger.warning(f"知识条目 {knowledge_entry.id} 创建时有验证错误: {validation_errors}")
                
                logger.info(f"创建结构化知识条目: {knowledge_entry.id}")
                return knowledge_entry
                
        except Exception as e:
            logger.error(f"创建结构化知识条目失败: {str(e)}")
            return None
    
    def _validate_field(self, field_name: str, value: Any, config: Dict[str, Any]) -> Tuple[Any, Optional[str]]:
        """
        验证单个字段
        """
        if value is None or value == '':
            if config.get('required', False):
                return None, f"必填字段 {field_name} 不能为空"
            return None, None
        
        field_type = config.get('type', 'string')
        
        try:
            if field_type == 'string':
                str_value = str(value).strip()
                max_length = config.get('max_length')
                if max_length and len(str_value) > max_length:
                    return str_value[:max_length], f"字段 {field_name} 长度超限，已截断"
                return str_value, None
                
            elif field_type == 'number':
                if isinstance(value, str):
                    # 尝试从字符串中提取数字
                    import re
                    numbers = re.findall(r'\d+\.?\d*', value)
                    if numbers:
                        num_value = float(numbers[0])
                    else:
                        return None, f"字段 {field_name} 无法转换为数字"
                else:
                    num_value = float(value)
                
                # 检查范围
                min_val = config.get('min')
                max_val = config.get('max')
                
                if min_val is not None and num_value < min_val:
                    return min_val, f"字段 {field_name} 值过小，已调整为最小值"
                if max_val is not None and num_value > max_val:
                    return max_val, f"字段 {field_name} 值过大，已调整为最大值"
                
                return num_value, None
                
        except (ValueError, TypeError) as e:
            return None, f"字段 {field_name} 验证失败: {str(e)}"
        
        return value, None
    
    def _calculate_completeness_score(self, structured_data: Dict[str, Any]) -> float:
        """
        计算数据完整性分数
        """
        total_fields = 0
        filled_fields = 0
        
        for group_name, fields in structured_data.items():
            if group_name == 'metadata':
                continue
                
            for field_name, value in fields.items():
                total_fields += 1
                if value is not None and value != '':
                    filled_fields += 1
        
        return filled_fields / total_fields if total_fields > 0 else 0.0
    
    def _assess_data_quality(self, structured_data: Dict[str, Any]) -> str:
        """
        评估数据质量
        """
        completeness = structured_data.get('metadata', {}).get('completeness_score', 0.0)
        
        if completeness >= 0.8:
            return 'high'
        elif completeness >= 0.5:
            return 'medium'
        else:
            return 'low'
    
    def _generate_product_type_tags(self, structured_data: Dict[str, Any]) -> List[str]:
        """
        生成产品类型标签
        """
        tags = []
        core_fields = structured_data.get('core_fields', {})
        
        description = core_fields.get('产品描述', '')
        cabinet_type = core_fields.get('柜体类型', '')
        
        # 柜体类型标签
        if '底柜' in description or '地柜' in description or cabinet_type == '底柜':
            tags.append('底柜类型')
        elif '墙柜' in description or '吊柜' in description or cabinet_type == '墙柜':
            tags.append('墙柜类型')
        elif '高柜' in description or cabinet_type == '高柜':
            tags.append('高柜类型')
        
        # 门板类型标签
        if '单门' in description:
            tags.append('单门设计')
        elif '双门' in description:
            tags.append('双门设计')
        
        return tags
    
    def _generate_brand_series_tags(self, structured_data: Dict[str, Any]) -> List[str]:
        """
        生成品牌系列标签
        """
        tags = []
        core_fields = structured_data.get('core_fields', {})
        
        brand = core_fields.get('品牌', '')
        series = core_fields.get('系列', '')
        
        if brand:
            tags.append(f'品牌_{brand}')
            if brand.upper() == 'ROYANA':
                tags.append('ROYANA品牌')
        
        if series:
            tags.append(f'系列_{series}')
            series_upper = series.upper()
            if series_upper in ['NOVO', 'LUNA', 'HERITAGE', 'GALAXY', 'TOSCANA']:
                tags.append(f'{series_upper}系列')
        
        return tags
    
    def _generate_dimension_tags(self, structured_data: Dict[str, Any]) -> List[str]:
        """
        生成尺寸维度标签
        """
        tags = []
        dimension_fields = structured_data.get('dimension_fields', {})
        
        width = dimension_fields.get('宽度')
        height = dimension_fields.get('高度')
        depth = dimension_fields.get('深度')
        
        if any([width, height, depth]):
            tags.append('有尺寸规格')
            
            # 宽度范围标签
            if width:
                if width <= 30:
                    tags.append('窄宽度')
                elif width <= 60:
                    tags.append('标准宽度')
                else:
                    tags.append('宽幅设计')
            
            # 高度范围标签
            if height:
                if height <= 50:
                    tags.append('低高度')
                elif height <= 80:
                    tags.append('标准高度')
                else:
                    tags.append('高身设计')
        
        return tags
    
    def _generate_feature_tags(self, structured_data: Dict[str, Any]) -> List[str]:
        """
        生成功能特征标签
        """
        tags = []
        config_fields = structured_data.get('config_fields', {})
        core_fields = structured_data.get('core_fields', {})
        
        # 门板方向
        door_direction = config_fields.get('门板方向', '')
        if door_direction:
            tags.append(f'开门_{door_direction}')
        
        # 配置代码
        config_code = config_fields.get('配置代码', '')
        if config_code and config_code != '-':
            tags.append('有配置代码')
        
        # 备注中的功能特征
        remarks = config_fields.get('备注', '')
        if '抽屉' in remarks:
            tags.append('带抽屉')
        if '隔板' in remarks:
            tags.append('带隔板')
        
        # 从产品编码检测特征
        product_code = core_fields.get('产品编码', '')
        if 'L/R' in product_code.upper():
            tags.append('左右开门')
        
        return tags
    
    def _generate_quality_tags(self, structured_data: Dict[str, Any]) -> List[str]:
        """
        生成数据质量标签
        """
        tags = []
        metadata = structured_data.get('metadata', {})
        price_fields = structured_data.get('price_fields', {})
        
        # 数据完整性标签
        data_quality = metadata.get('data_quality', 'low')
        completeness_score = metadata.get('completeness_score', 0.0)
        
        if completeness_score >= 0.8:
            tags.append('数据完整')
        elif completeness_score >= 0.4:
            tags.append('数据部分完整')
        else:
            tags.append('数据不完整')
        
        # 价格信息标签
        has_price = any(price for price in price_fields.values() if price and price > 0)
        if has_price:
            tags.append('有价格信息')
        
        return tags
    
    def _generate_code_pattern_tags(self, structured_data: Dict[str, Any]) -> List[str]:
        """
        生成编码模式标签
        """
        tags = []
        core_fields = structured_data.get('core_fields', {})
        
        product_code = core_fields.get('产品编码', '')
        if product_code:
            # 编码前缀标签
            if '-' in product_code:
                prefix = product_code.split('-')[0]
                tags.append(f'编码_{prefix}')
                tags.append('标准编码格式')
            
            # 数字编码标签
            if any(c.isdigit() for c in product_code):
                tags.append('包含数字编码')
        
        return tags
    
    def _generate_category_hierarchy(self, structured_data: Dict[str, Any]) -> List[str]:
        """
        生成分类层次
        """
        hierarchy = []
        core_fields = structured_data.get('core_fields', {})
        
        # 品牌层级
        brand = core_fields.get('品牌', '')
        if brand:
            hierarchy.append(brand)
        
        # 系列层级
        series = core_fields.get('系列', '')
        if series:
            hierarchy.append(series)
        
        # 产品类型层级
        cabinet_type = core_fields.get('柜体类型', '')
        if cabinet_type:
            hierarchy.append(cabinet_type)
        
        return hierarchy
    
    def _calculate_confidence_score(self, 
                                  structured_data: Dict[str, Any], 
                                  validation_errors: List[str],
                                  context_data: Dict[str, Any] = None) -> float:
        """
        计算置信度分数
        """
        base_score = 0.5  # 基础分数
        
        # 数据完整性加分
        completeness = structured_data.get('metadata', {}).get('completeness_score', 0.0)
        completeness_bonus = completeness * 0.3
        
        # 验证错误扣分
        error_penalty = len(validation_errors) * 0.05
        
        # 上下文数据加分
        context_bonus = 0.0
        if context_data:
            if context_data.get('ai_confidence'):
                context_bonus += context_data['ai_confidence'] * 0.2
        
        final_score = base_score + completeness_bonus - error_penalty + context_bonus
        return max(0.0, min(1.0, final_score))  # 限制在0-1范围内
