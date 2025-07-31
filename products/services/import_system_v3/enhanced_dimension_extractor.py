"""
增强的尺寸提取器
从产品编码和描述中智能提取尺寸信息
"""

import re
import logging
from typing import Dict, List, Tuple, Optional, Any

logger = logging.getLogger(__name__)

class EnhancedDimensionExtractor:
    """增强的尺寸提取器"""
    
    def __init__(self):
        """初始化尺寸提取器"""
        # 尺寸关键词模式
        self.dimension_patterns = {
            'width': {
                'keywords': ['宽', '宽度', 'width', 'w', 'W'],
                'units': ['mm', 'cm', 'CM', 'MM'],
                'patterns': [
                    r'[宽W][\s\.]*(\d+)',
                    r'width[\s\.]*(\d+)',
                    r'(\d+)[\s]*[宽W]',
                    r'W(\d+)',
                    r'宽度[\s\.]*(\d+)'
                ]
            },
            'height': {
                'keywords': ['高', '高度', 'height', 'h', 'H'],
                'units': ['mm', 'cm', 'CM', 'MM'],
                'patterns': [
                    r'[高H][\s\.]*(\d+)',
                    r'height[\s\.]*(\d+)',
                    r'(\d+)[\s]*[高H]',
                    r'H(\d+)',
                    r'高度[\s\.]*(\d+)'
                ]
            },
            'depth': {
                'keywords': ['深', '深度', 'depth', 'd', 'D'],
                'units': ['mm', 'cm', 'CM', 'MM'],
                'patterns': [
                    r'[深D][\s\.]*(\d+)',
                    r'depth[\s\.]*(\d+)',
                    r'(\d+)[\s]*[深D]',
                    r'D(\d+)',
                    r'深度[\s\.]*(\d+)'
                ]
            }
        }
        
        # 编码中的尺寸模式
        self.code_patterns = {
            'royana_standard': r'([A-Z]+)-([A-Z]+)(\d+)([A-Z]*)-(\d{4,5})-?([LR/]*)',
            'luna_wall': r'L-W(\d+)([A-Z]*)-(\d+)-?([LR/]*)',
            'dimension_code': r'-(\d{4,5})-',
            'width_in_type': r'[A-Z]+(\d{2,3})[A-Z]*',
            # 新增：更精确的ROYANA编码模式
            'royana_precise': r'([NTLHG])-([A-Z]+)(\d{2,3})-(\d{4,5})-?([LR/]*)',
            # 新增：宽度提取模式
            'width_extraction': r'-[A-Z]+(\d{2,3})-'
        }
        
        logger.info("增强尺寸提取器初始化完成")
    
    def extract_dimensions_comprehensive(self, code: str, description: str, brand_code: str = 'royana') -> Dict[str, Any]:
        """
        综合提取尺寸信息
        
        Args:
            code: 产品编码
            description: 产品描述
            brand_code: 品牌代码
            
        Returns:
            提取的尺寸信息和来源
        """
        logger.debug(f"开始综合尺寸提取 - 编码: {code}, 描述: {description[:50]}...")
        
        result = {
            'dimensions': {'width': 0, 'height': 0, 'depth': 0},
            'sources': {'width': [], 'height': [], 'depth': []},
            'confidence': {'width': 0.0, 'height': 0.0, 'depth': 0.0},
            'extraction_details': []
        }
        
        # 1. 从产品编码提取
        code_dimensions = self._extract_from_code(code, brand_code)
        self._merge_dimensions(result, code_dimensions, 'code')
        
        # 2. 从产品描述提取
        desc_dimensions = self._extract_from_description(description)
        self._merge_dimensions(result, desc_dimensions, 'description')
        
        # 3. 智能融合和验证
        final_dimensions = self._intelligent_fusion(result)
        
        logger.debug(f"尺寸提取完成: {final_dimensions['dimensions']}")
        return final_dimensions
    
    def _extract_from_code(self, code: str, brand_code: str) -> Dict[str, Any]:
        """从产品编码提取尺寸"""
        dimensions = {'width': 0, 'height': 0, 'depth': 0}
        sources = []
        
        if not code:
            return {'dimensions': dimensions, 'sources': sources, 'confidence': 0.0}
        
        logger.debug(f"从编码提取尺寸: {code}")
        
        # 根据品牌使用不同的解析策略
        if brand_code.lower() == 'luna' and code.startswith('L-W'):
            # LUNA墙柜特殊格式: L-W30-120-L/R
            match = re.match(self.code_patterns['luna_wall'], code)
            if match:
                width = int(match.group(1))
                height = int(match.group(3))
                dimensions.update({'width': width, 'height': height, 'depth': 35})  # 墙柜默认深度
                sources.append(f"LUNA墙柜格式解析: W{width} H{height}")
                logger.debug(f"LUNA墙柜格式解析成功: {dimensions}")
        
        else:
            # 标准ROYANA格式解析 - 优化版
            logger.debug(f"使用ROYANA标准格式解析: {code}")

            # 1. 尝试精确的ROYANA编码模式匹配 (如: N-U30-7256-L/R)
            precise_match = re.match(self.code_patterns['royana_precise'], code)
            if precise_match:
                series = precise_match.group(1)
                cabinet_type = precise_match.group(2)
                width = int(precise_match.group(3))
                dim_code = precise_match.group(4)
                door_swing = precise_match.group(5) or ''

                dimensions['width'] = width
                sources.append(f"精确解析宽度: {width}cm (来源: {cabinet_type}{width})")

                # 解析尺寸代码
                if len(dim_code) == 4:
                    # 4位格式: 前2位高度，后2位深度
                    height = int(dim_code[:2])
                    depth = int(dim_code[2:])
                    dimensions.update({'height': height, 'depth': depth})
                    sources.append(f"4位尺寸代码解析: H{height}cm D{depth}cm (来源: {dim_code})")
                elif len(dim_code) == 5:
                    # 5位格式: 前3位高度，后2位深度
                    height = int(dim_code[:3])
                    depth = int(dim_code[3:])
                    dimensions.update({'height': height, 'depth': depth})
                    sources.append(f"5位尺寸代码解析: H{height}cm D{depth}cm (来源: {dim_code})")

                logger.debug(f"精确解析成功: {dimensions}")

            else:
                # 2. 回退到分段解析
                logger.debug("精确解析失败，使用分段解析")

                # 提取宽度 (类型代码后的数字)
                width_match = re.search(self.code_patterns['width_extraction'], code)
                if not width_match:
                    # 尝试原有的模式
                    width_match = re.search(self.code_patterns['width_in_type'], code)

                if width_match:
                    width = int(width_match.group(1))
                    dimensions['width'] = width
                    sources.append(f"分段解析宽度: {width}cm")

                # 提取尺寸代码 (如 -7256-, -21563-)
                dimension_match = re.search(self.code_patterns['dimension_code'], code)
                if dimension_match:
                    dim_code = dimension_match.group(1)
                    if len(dim_code) == 4:
                        # 4位格式: 前2位高度，后2位深度
                        height = int(dim_code[:2])
                        depth = int(dim_code[2:])
                        dimensions.update({'height': height, 'depth': depth})
                        sources.append(f"4位尺寸代码: H{height}cm D{depth}cm")
                    elif len(dim_code) == 5:
                        # 5位格式: 前3位高度，后2位深度
                        height = int(dim_code[:3])
                        depth = int(dim_code[3:])
                        dimensions.update({'height': height, 'depth': depth})
                        sources.append(f"5位尺寸代码: H{height}cm D{depth}cm")
        
        return {
            'dimensions': dimensions,
            'sources': sources,
            'confidence': 0.9 if sources else 0.0
        }
    
    def _extract_from_description(self, description: str) -> Dict[str, Any]:
        """从产品描述提取尺寸"""
        dimensions = {'width': 0, 'height': 0, 'depth': 0}
        sources = []
        
        if not description:
            return {'dimensions': dimensions, 'sources': sources, 'confidence': 0.0}
        
        logger.debug(f"从描述提取尺寸: {description}")
        
        # 清理描述文本
        clean_desc = self._clean_description(description)
        
        # 提取各个维度
        for dim_name, config in self.dimension_patterns.items():
            extracted_value = self._extract_single_dimension(clean_desc, config, dim_name)
            if extracted_value:
                dimensions[dim_name] = extracted_value['value']
                sources.append(f"{dim_name}: {extracted_value['source']}")
        
        return {
            'dimensions': dimensions,
            'sources': sources,
            'confidence': 0.8 if sources else 0.0
        }
    
    def _clean_description(self, description: str) -> str:
        """清理描述文本"""
        # 移除HTML标签
        clean_text = re.sub(r'<[^>]+>', ' ', description)
        
        # 移除多余空格
        clean_text = re.sub(r'\s+', ' ', clean_text)
        
        # 标准化单位
        clean_text = clean_text.replace('毫米', 'mm').replace('厘米', 'cm')
        
        return clean_text.strip()
    
    def _extract_single_dimension(self, text: str, config: Dict, dim_name: str) -> Optional[Dict[str, Any]]:
        """提取单个维度的尺寸"""
        for pattern in config['patterns']:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                try:
                    value = int(match.group(1))
                    
                    # 智能单位转换
                    context = text[max(0, match.start()-10):match.end()+10]
                    converted_value = self._convert_units(value, context)
                    
                    # 合理性检查
                    if self._is_reasonable_dimension(converted_value, dim_name):
                        return {
                            'value': converted_value,
                            'source': f"描述中匹配 '{match.group(0)}' -> {converted_value}cm",
                            'pattern': pattern,
                            'context': context
                        }
                except (ValueError, IndexError):
                    continue
        
        return None
    
    def _convert_units(self, value: int, context: str) -> int:
        """智能单位转换"""
        # 检查上下文中的单位
        if 'mm' in context.lower() or '毫米' in context:
            # 毫米转厘米
            return value // 10
        elif 'cm' in context.lower() or '厘米' in context:
            # 已经是厘米
            return value
        else:
            # 根据数值大小智能判断
            if value > 1000:
                # 大于1000，可能是毫米
                return value // 10
            elif value > 10:
                # 10-1000之间，可能是厘米
                return value
            else:
                # 小于10，可能需要特殊处理
                return value
    
    def _is_reasonable_dimension(self, value: int, dim_name: str) -> bool:
        """检查尺寸是否合理"""
        reasonable_ranges = {
            'width': (10, 300),    # 宽度: 10cm - 300cm
            'height': (30, 300),   # 高度: 30cm - 300cm  
            'depth': (20, 100)     # 深度: 20cm - 100cm
        }
        
        if dim_name in reasonable_ranges:
            min_val, max_val = reasonable_ranges[dim_name]
            return min_val <= value <= max_val
        
        return True
    
    def _merge_dimensions(self, result: Dict, extraction: Dict, source_type: str):
        """合并尺寸提取结果"""
        for dim in ['width', 'height', 'depth']:
            if extraction['dimensions'][dim] > 0:
                result['sources'][dim].append({
                    'value': extraction['dimensions'][dim],
                    'source': source_type,
                    'details': extraction.get('sources', []),
                    'confidence': extraction.get('confidence', 0.0)
                })
    
    def _intelligent_fusion(self, result: Dict) -> Dict[str, Any]:
        """智能融合多个来源的尺寸信息"""
        final_dimensions = {'width': 0, 'height': 0, 'depth': 0}
        final_confidence = {'width': 0.0, 'height': 0.0, 'depth': 0.0}
        fusion_details = []
        
        for dim in ['width', 'height', 'depth']:
            sources = result['sources'][dim]
            
            if not sources:
                continue
            
            if len(sources) == 1:
                # 只有一个来源，直接使用
                source = sources[0]
                final_dimensions[dim] = source['value']
                final_confidence[dim] = source['confidence']
                fusion_details.append(f"{dim}: {source['value']}cm (来源: {source['source']})")
            
            else:
                # 多个来源，需要智能选择
                best_source = self._select_best_source(sources, dim)
                final_dimensions[dim] = best_source['value']
                final_confidence[dim] = best_source['confidence']
                
                # 记录融合决策
                all_values = [s['value'] for s in sources]
                fusion_details.append(
                    f"{dim}: {best_source['value']}cm (候选: {all_values}, 选择: {best_source['source']})"
                )
        
        return {
            'dimensions': final_dimensions,
            'confidence': final_confidence,
            'fusion_details': fusion_details,
            'total_confidence': sum(final_confidence.values()) / 3
        }
    
    def _select_best_source(self, sources: List[Dict], dim_name: str) -> Dict:
        """选择最佳的尺寸来源"""
        # 优先级规则
        source_priority = {
            'code': 0.9,        # 编码来源优先级最高
            'description': 0.8   # 描述来源次之
        }
        
        # 计算每个来源的综合得分
        scored_sources = []
        for source in sources:
            base_confidence = source.get('confidence', 0.5)
            source_type = source.get('source', 'unknown')
            priority = source_priority.get(source_type, 0.5)
            
            # 合理性加分
            reasonableness = 1.0 if self._is_reasonable_dimension(source['value'], dim_name) else 0.5
            
            total_score = base_confidence * priority * reasonableness
            scored_sources.append((total_score, source))
        
        # 返回得分最高的来源
        best_score, best_source = max(scored_sources, key=lambda x: x[0])
        best_source['final_score'] = best_score
        
        return best_source
    
    def extract_additional_attributes(self, description: str) -> Dict[str, Any]:
        """从描述中提取其他属性信息"""
        attributes = {}
        
        if not description:
            return attributes
        
        # 材质信息
        material_patterns = [
            r'(E[01]级[^，。]*)',
            r'([实木|板材|颗粒板|密度板][^，。]*)',
            r'(环保[^，。]*)',
        ]
        
        for pattern in material_patterns:
            matches = re.findall(pattern, description)
            if matches:
                attributes['材质等级'] = matches[0]
                break
        
        # 功能特性
        function_patterns = {
            '自弹功能': r'自弹',
            'LED照明': r'LED|led',
            '智能感应': r'感应|红外',
            '触控功能': r'触控|触摸',
            '防潮功能': r'防潮|IPX\d+',
            '静音功能': r'静音|噪音|<\d+dB'
        }
        
        for attr_name, pattern in function_patterns.items():
            if re.search(pattern, description, re.IGNORECASE):
                attributes[attr_name] = '支持'
        
        # 承重信息
        weight_match = re.search(r'承重[≤<]?(\d+)kg', description)
        if weight_match:
            attributes['承重能力'] = f"{weight_match.group(1)}kg"
        
        # 安装方式
        install_patterns = {
            '壁挂式': r'壁挂|墙挂',
            '落地式': r'落地|立式',
            '嵌入式': r'嵌入|内嵌'
        }
        
        for install_type, pattern in install_patterns.items():
            if re.search(pattern, description, re.IGNORECASE):
                attributes['安装方式'] = install_type
                break
        
        return attributes

    def extract_additional_attributes(self, description: str) -> Dict[str, Any]:
        """从描述中提取其他属性信息"""
        attributes = {}

        if not description:
            return attributes

        # 材质信息
        material_patterns = [
            r'(E[01]级[^，。]*)',
            r'([实木|板材|颗粒板|密度板][^，。]*)',
            r'(环保[^，。]*)',
        ]

        for pattern in material_patterns:
            matches = re.findall(pattern, description)
            if matches:
                attributes['材质等级'] = matches[0]
                break

        # 功能特性
        function_patterns = {
            '自弹功能': r'自弹',
            'LED照明': r'LED|led',
            '智能感应': r'感应|红外',
            '触控功能': r'触控|触摸',
            '防潮功能': r'防潮|IPX\d+',
            '静音功能': r'静音|噪音|<\d+dB'
        }

        for attr_name, pattern in function_patterns.items():
            if re.search(pattern, description, re.IGNORECASE):
                attributes[attr_name] = '支持'

        # 承重信息
        weight_match = re.search(r'承重[≤<]?(\d+)kg', description)
        if weight_match:
            attributes['承重能力'] = f"{weight_match.group(1)}kg"

        # 安装方式
        install_patterns = {
            '壁挂式': r'壁挂|墙挂',
            '落地式': r'落地|立式',
            '嵌入式': r'嵌入|内嵌'
        }

        for install_type, pattern in install_patterns.items():
            if re.search(pattern, description, re.IGNORECASE):
                attributes['安装方式'] = install_type
                break

        return attributes

    def check_dimension_completeness(self, dimensions: Dict[str, int], code: str = "", brand_code: str = 'royana') -> Dict[str, Any]:
        """
        检查尺寸完整性

        Args:
            dimensions: 提取的尺寸信息 {'width': int, 'height': int, 'depth': int}
            code: 产品编码
            brand_code: 品牌代码

        Returns:
            完整性检查结果
        """
        logger.debug(f"检查尺寸完整性 - 尺寸: {dimensions}, 编码: {code}")

        result = {
            'is_complete': False,
            'missing_dimensions': [],
            'zero_dimensions': [],
            'expected_dimensions': {},
            'completeness_score': 0.0,
            'requires_ai_analysis': False,
            'analysis_reason': '',
            'context_info': {}
        }

        # 1. 基础完整性检查
        for dim_name, value in dimensions.items():
            if value is None or value == 0:
                result['zero_dimensions'].append(dim_name)
                result['missing_dimensions'].append(dim_name)

        # 2. 对于ROYANA NOVO系列，从编码中提取预期尺寸
        if code and brand_code.lower() == 'royana':
            expected_dims = self._extract_expected_dimensions_from_code(code)
            result['expected_dimensions'] = expected_dims
            result['context_info']['brand'] = 'ROYANA'
            result['context_info']['series'] = self._detect_series_from_code(code)

        # 3. 计算完整性评分
        total_dims = len(dimensions)
        complete_dims = total_dims - len(result['zero_dimensions'])
        result['completeness_score'] = complete_dims / total_dims if total_dims > 0 else 0.0

        # 4. 判断是否完整
        result['is_complete'] = len(result['zero_dimensions']) == 0

        # 5. 判断是否需要AI分析
        if not result['is_complete']:
            result['requires_ai_analysis'] = True
            result['analysis_reason'] = f"尺寸不完整：缺少 {', '.join(result['zero_dimensions'])}"
        elif result['expected_dimensions'] and self._dimensions_mismatch(dimensions, result['expected_dimensions']):
            result['requires_ai_analysis'] = True
            result['analysis_reason'] = "提取的尺寸与编码预期不符"

        logger.debug(f"完整性检查结果: 完整={result['is_complete']}, 需要AI分析={result['requires_ai_analysis']}")
        return result

    def _extract_expected_dimensions_from_code(self, code: str) -> Dict[str, int]:
        """
        从ROYANA产品编码中提取预期尺寸

        Args:
            code: 产品编码，如 N-U30-7256-L/R

        Returns:
            预期的尺寸信息
        """
        expected = {'width': 0, 'height': 0, 'depth': 0}

        if not code:
            return expected

        # ROYANA NOVO系列编码模式：N-U30-7256-L/R
        # N = 系列标识, U = 柜体类型, 30 = 宽度, 7256 = 高度+深度组合
        royana_pattern = r'([NTLHG])-([A-Z]+)(\d{2,3})-(\d{4,5})-?([LR/]*)'
        match = re.match(royana_pattern, code, re.IGNORECASE)

        if match:
            series_code, cabinet_type, width_str, height_depth_code, door_direction = match.groups()

            # 提取宽度
            try:
                expected['width'] = int(width_str)
            except ValueError:
                pass

            # 从高度深度代码中提取信息
            # 7256 可能表示 高度72cm + 深度56cm
            if len(height_depth_code) == 4:
                try:
                    height_part = int(height_depth_code[:2])
                    depth_part = int(height_depth_code[2:])

                    # 根据柜体类型调整高度
                    if cabinet_type.upper().startswith('U'):  # 地柜
                        expected['height'] = height_part if height_part > 30 else height_part + 70
                        expected['depth'] = depth_part if depth_part > 20 else depth_part + 50
                    elif cabinet_type.upper().startswith('W'):  # 吊柜
                        expected['height'] = height_part if height_part > 30 else height_part + 60
                        expected['depth'] = depth_part if depth_part > 20 else depth_part + 30
                    else:
                        expected['height'] = height_part
                        expected['depth'] = depth_part

                except ValueError:
                    pass

        return expected

    def _detect_series_from_code(self, code: str) -> str:
        """从编码中检测产品系列"""
        if not code:
            return "未知"

        # ROYANA系列检测
        if code.upper().startswith('N-'):
            return "NOVO"
        elif code.upper().startswith('T-'):
            return "TOSCANA"
        elif code.upper().startswith('L-'):
            return "LUNA"
        elif code.upper().startswith('H-'):
            return "HERITAGE"
        elif code.upper().startswith('G-'):
            return "GALAXY"
        else:
            return "标准系列"

    def _dimensions_mismatch(self, actual: Dict[str, int], expected: Dict[str, int], tolerance: int = 5) -> bool:
        """
        检查实际尺寸与预期尺寸是否不匹配

        Args:
            actual: 实际提取的尺寸
            expected: 从编码预期的尺寸
            tolerance: 容差范围（厘米）

        Returns:
            是否不匹配
        """
        for dim_name in ['width', 'height', 'depth']:
            actual_val = actual.get(dim_name, 0)
            expected_val = expected.get(dim_name, 0)

            # 如果预期值为0，跳过检查
            if expected_val == 0:
                continue

            # 如果实际值为0，认为不匹配
            if actual_val == 0:
                return True

            # 检查是否在容差范围内
            if abs(actual_val - expected_val) > tolerance:
                return True

        return False

# 全局实例
enhanced_extractor = EnhancedDimensionExtractor()
