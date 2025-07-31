"""
智能模式匹配算法
实现前缀匹配、结构相似性匹配和语义相似性匹配
用于快速找到相似的已知产品编码模式
"""

import re
import logging
from typing import Dict, List, Tuple, Any, Optional
from difflib import SequenceMatcher
from collections import defaultdict
import math

logger = logging.getLogger(__name__)


class PatternMatchResult:
    """模式匹配结果"""
    
    def __init__(self, pattern, match_score: float, match_type: str, details: Dict[str, Any] = None):
        self.pattern = pattern  # ProductCodePattern实例
        self.match_score = match_score  # 匹配分数 (0-1)
        self.match_type = match_type  # 匹配类型: prefix/structure/semantic
        self.details = details or {}  # 匹配详情
    
    def __repr__(self):
        return f"PatternMatchResult(pattern={self.pattern.pattern_name}, score={self.match_score:.3f}, type={self.match_type})"


class IntelligentPatternMatcher:
    """智能模式匹配器"""
    
    def __init__(self):
        """初始化模式匹配器"""
        self.prefix_cache = {}  # 前缀匹配缓存
        self.structure_cache = {}  # 结构特征缓存
        
        # 匹配阈值配置
        self.thresholds = {
            'prefix_min_score': 0.8,      # 前缀匹配最低分数
            'structure_min_score': 0.7,   # 结构匹配最低分数
            'semantic_min_score': 0.6,    # 语义匹配最低分数
            'combined_min_score': 0.75,   # 综合匹配最低分数
        }
        
        # 权重配置
        self.weights = {
            'prefix': 0.4,      # 前缀匹配权重
            'structure': 0.35,   # 结构匹配权重
            'semantic': 0.25,    # 语义匹配权重
        }
        
        logger.info("智能模式匹配器初始化完成")
    
    def find_matching_patterns(self, product_code: str, brand: str = 'royana', 
                             max_results: int = 5) -> List[PatternMatchResult]:
        """
        查找匹配的模式
        
        Args:
            product_code: 产品编码
            brand: 品牌代码
            max_results: 最大返回结果数
            
        Returns:
            匹配结果列表，按分数降序排列
        """
        from products.models import ProductCodePattern
        
        logger.debug(f"开始匹配产品编码: {product_code}")
        
        # 获取活跃的模式
        patterns = ProductCodePattern.objects.filter(
            brand=brand,
            is_active=True
        ).order_by('priority', '-success_rate')
        
        if not patterns.exists():
            logger.warning(f"未找到品牌 {brand} 的活跃模式")
            return []
        
        all_results = []
        
        # 1. 前缀匹配
        prefix_results = self._prefix_matching(product_code, patterns)
        all_results.extend(prefix_results)
        
        # 2. 结构相似性匹配
        structure_results = self._structure_matching(product_code, patterns)
        all_results.extend(structure_results)
        
        # 3. 语义相似性匹配（针对ROYANA系列）
        if brand.lower() == 'royana':
            semantic_results = self._semantic_matching(product_code, patterns)
            all_results.extend(semantic_results)
        
        # 4. 合并和排序结果
        combined_results = self._combine_results(all_results)
        
        # 5. 过滤低分结果
        filtered_results = [
            result for result in combined_results 
            if result.match_score >= self.thresholds['combined_min_score']
        ]
        
        # 6. 返回前N个结果
        final_results = filtered_results[:max_results]
        
        logger.info(f"匹配完成: {product_code} -> {len(final_results)} 个结果")
        return final_results
    
    def _prefix_matching(self, product_code: str, patterns) -> List[PatternMatchResult]:
        """前缀匹配算法"""
        results = []
        
        for pattern in patterns:
            try:
                # 使用正则表达式进行匹配
                match = re.match(pattern.regex_pattern, product_code)
                if match:
                    # 计算匹配长度比例
                    matched_length = len(match.group(0))
                    total_length = len(product_code)
                    score = matched_length / total_length
                    
                    # 考虑模式的成功率
                    score = score * (0.7 + 0.3 * pattern.success_rate)
                    
                    if score >= self.thresholds['prefix_min_score']:
                        result = PatternMatchResult(
                            pattern=pattern,
                            match_score=score,
                            match_type='prefix',
                            details={
                                'matched_text': match.group(0),
                                'matched_length': matched_length,
                                'total_length': total_length,
                                'pattern_success_rate': pattern.success_rate
                            }
                        )
                        results.append(result)
                        
            except re.error as e:
                logger.warning(f"正则表达式错误: {pattern.regex_pattern}, 错误: {e}")
                continue
        
        logger.debug(f"前缀匹配找到 {len(results)} 个结果")
        return results
    
    def _structure_matching(self, product_code: str, patterns) -> List[PatternMatchResult]:
        """结构相似性匹配算法"""
        results = []
        
        # 提取产品编码的结构特征
        code_structure = self._extract_structure_features(product_code)
        
        for pattern in patterns:
            # 从模式的示例中提取结构特征
            pattern_structure = self._get_pattern_structure(pattern)
            
            if pattern_structure:
                # 计算结构相似性
                similarity = self._calculate_structure_similarity(code_structure, pattern_structure)
                
                # 考虑模式的成功率和优先级
                score = similarity * (0.6 + 0.3 * pattern.success_rate + 0.1 * (100 - pattern.priority) / 100)
                
                if score >= self.thresholds['structure_min_score']:
                    result = PatternMatchResult(
                        pattern=pattern,
                        match_score=score,
                        match_type='structure',
                        details={
                            'code_structure': code_structure,
                            'pattern_structure': pattern_structure,
                            'raw_similarity': similarity,
                            'pattern_success_rate': pattern.success_rate,
                            'pattern_priority': pattern.priority
                        }
                    )
                    results.append(result)
        
        logger.debug(f"结构匹配找到 {len(results)} 个结果")
        return results
    
    def _semantic_matching(self, product_code: str, patterns) -> List[PatternMatchResult]:
        """语义相似性匹配算法（针对ROYANA系列）"""
        results = []
        
        # 提取ROYANA编码的语义特征
        code_semantics = self._extract_royana_semantics(product_code)
        
        for pattern in patterns:
            if pattern.series.upper() in ['NOVO', 'TOSCANA', 'LUNA', 'HERITAGE', 'GALAXY']:
                # 提取模式的语义特征
                pattern_semantics = self._extract_pattern_semantics(pattern)
                
                if pattern_semantics:
                    # 计算语义相似性
                    similarity = self._calculate_semantic_similarity(code_semantics, pattern_semantics)
                    
                    # 考虑系列匹配度
                    series_bonus = 1.2 if code_semantics.get('series') == pattern.series.upper() else 1.0
                    score = similarity * series_bonus * (0.5 + 0.5 * pattern.success_rate)
                    
                    if score >= self.thresholds['semantic_min_score']:
                        result = PatternMatchResult(
                            pattern=pattern,
                            match_score=min(score, 1.0),  # 确保不超过1.0
                            match_type='semantic',
                            details={
                                'code_semantics': code_semantics,
                                'pattern_semantics': pattern_semantics,
                                'raw_similarity': similarity,
                                'series_bonus': series_bonus,
                                'pattern_success_rate': pattern.success_rate
                            }
                        )
                        results.append(result)
        
        logger.debug(f"语义匹配找到 {len(results)} 个结果")
        return results
    
    def _extract_structure_features(self, code: str) -> Dict[str, Any]:
        """提取产品编码的结构特征"""
        features = {
            'length': len(code),
            'char_types': [],  # 字符类型序列
            'separators': [],  # 分隔符位置
            'number_blocks': [],  # 数字块
            'letter_blocks': [],  # 字母块
            'pattern_signature': ''  # 模式签名
        }
        
        # 分析字符类型序列
        current_type = None
        current_block = ''
        
        for i, char in enumerate(code):
            if char.isdigit():
                char_type = 'D'  # Digit
                if current_type != 'D':
                    if current_block:
                        if current_type == 'L':
                            features['letter_blocks'].append(current_block)
                        elif current_type == 'S':
                            features['separators'].append(i - len(current_block))
                    current_block = char
                    current_type = 'D'
                else:
                    current_block += char
            elif char.isalpha():
                char_type = 'L'  # Letter
                if current_type != 'L':
                    if current_block:
                        if current_type == 'D':
                            features['number_blocks'].append(current_block)
                        elif current_type == 'S':
                            features['separators'].append(i - len(current_block))
                    current_block = char
                    current_type = 'L'
                else:
                    current_block += char
            else:
                char_type = 'S'  # Separator
                if current_type != 'S':
                    if current_block:
                        if current_type == 'D':
                            features['number_blocks'].append(current_block)
                        elif current_type == 'L':
                            features['letter_blocks'].append(current_block)
                    current_block = char
                    current_type = 'S'
                else:
                    current_block += char
            
            features['char_types'].append(char_type)
        
        # 处理最后一个块
        if current_block:
            if current_type == 'D':
                features['number_blocks'].append(current_block)
            elif current_type == 'L':
                features['letter_blocks'].append(current_block)
            elif current_type == 'S':
                features['separators'].append(len(code) - len(current_block))
        
        # 生成模式签名
        features['pattern_signature'] = ''.join(features['char_types'])
        
        return features
    
    def _get_pattern_structure(self, pattern) -> Optional[Dict[str, Any]]:
        """获取模式的结构特征（从示例中提取）"""
        # 尝试从缓存获取
        cache_key = f"structure_{pattern.id}"
        if cache_key in self.structure_cache:
            return self.structure_cache[cache_key]
        
        # 从模式的示例中提取结构特征
        examples = pattern.code_examples.filter(is_successful=True)[:5]  # 取前5个成功示例
        
        if not examples.exists():
            return None
        
        # 分析所有成功示例的结构特征
        all_features = []
        for example in examples:
            features = self._extract_structure_features(example.product_code)
            all_features.append(features)
        
        # 计算平均结构特征
        avg_features = self._average_structure_features(all_features)
        
        # 缓存结果
        self.structure_cache[cache_key] = avg_features
        
        return avg_features
    
    def _average_structure_features(self, features_list: List[Dict[str, Any]]) -> Dict[str, Any]:
        """计算平均结构特征"""
        if not features_list:
            return {}
        
        avg_features = {
            'length': sum(f['length'] for f in features_list) / len(features_list),
            'pattern_signatures': [f['pattern_signature'] for f in features_list],
            'common_signature': None,
            'number_block_count': sum(len(f['number_blocks']) for f in features_list) / len(features_list),
            'letter_block_count': sum(len(f['letter_blocks']) for f in features_list) / len(features_list),
            'separator_count': sum(len(f['separators']) for f in features_list) / len(features_list),
        }
        
        # 找到最常见的模式签名
        signature_counts = defaultdict(int)
        for f in features_list:
            signature_counts[f['pattern_signature']] += 1
        
        if signature_counts:
            avg_features['common_signature'] = max(signature_counts.items(), key=lambda x: x[1])[0]
        
        return avg_features

    def _calculate_structure_similarity(self, features1: Dict[str, Any], features2: Dict[str, Any]) -> float:
        """计算结构相似性"""
        if not features1 or not features2:
            return 0.0

        similarities = []

        # 1. 长度相似性
        len1, len2 = features1['length'], features2['length']
        length_sim = 1.0 - abs(len1 - len2) / max(len1, len2, 1)
        similarities.append(length_sim * 0.2)

        # 2. 模式签名相似性
        sig1 = features1['pattern_signature']
        sig2 = features2.get('common_signature', '')
        if sig1 and sig2:
            sig_sim = SequenceMatcher(None, sig1, sig2).ratio()
            similarities.append(sig_sim * 0.4)

        # 3. 数字块数量相似性
        num1 = len(features1['number_blocks'])
        num2 = features2.get('number_block_count', 0)
        if num1 > 0 or num2 > 0:
            num_sim = 1.0 - abs(num1 - num2) / max(num1, num2, 1)
            similarities.append(num_sim * 0.2)

        # 4. 字母块数量相似性
        let1 = len(features1['letter_blocks'])
        let2 = features2.get('letter_block_count', 0)
        if let1 > 0 or let2 > 0:
            let_sim = 1.0 - abs(let1 - let2) / max(let1, let2, 1)
            similarities.append(let_sim * 0.2)

        return sum(similarities) if similarities else 0.0

    def _extract_royana_semantics(self, code: str) -> Dict[str, Any]:
        """提取ROYANA编码的语义特征"""
        semantics = {
            'series': None,
            'cabinet_type': None,
            'width': None,
            'height_depth_code': None,
            'door_direction': None,
            'special_features': []
        }

        # ROYANA编码模式：N-U30-7256-L/R
        royana_pattern = r'([NTLHG])-([A-Z]+)(\d{2,3})-(\d{4,5})-?([LR/]*)'
        match = re.match(royana_pattern, code, re.IGNORECASE)

        if match:
            series_code, cabinet_type, width, height_depth, door_direction = match.groups()

            # 系列映射
            series_map = {
                'N': 'NOVO',
                'T': 'TOSCANA',
                'L': 'LUNA',
                'H': 'HERITAGE',
                'G': 'GALAXY'
            }
            semantics['series'] = series_map.get(series_code.upper())

            # 柜体类型
            semantics['cabinet_type'] = cabinet_type.upper()

            # 宽度
            try:
                semantics['width'] = int(width)
            except ValueError:
                pass

            # 高度深度代码
            semantics['height_depth_code'] = height_depth

            # 开门方向
            if door_direction:
                semantics['door_direction'] = door_direction.upper()

            # 特殊特征检测
            if 'UC' in cabinet_type.upper():
                semantics['special_features'].append('corner')
            if 'US' in cabinet_type.upper():
                semantics['special_features'].append('sink')

        return semantics

    def _extract_pattern_semantics(self, pattern) -> Optional[Dict[str, Any]]:
        """提取模式的语义特征"""
        semantics = {
            'series': pattern.series.upper(),
            'cabinet_type': pattern.cabinet_type,
            'common_features': [],
            'width_range': None,
            'typical_codes': []
        }

        # 从成功示例中提取语义特征
        examples = pattern.code_examples.filter(is_successful=True)[:10]

        if examples.exists():
            widths = []
            features = set()

            for example in examples:
                code_semantics = self._extract_royana_semantics(example.product_code)

                if code_semantics['width']:
                    widths.append(code_semantics['width'])

                if code_semantics['special_features']:
                    features.update(code_semantics['special_features'])

                semantics['typical_codes'].append(example.product_code)

            if widths:
                semantics['width_range'] = (min(widths), max(widths))

            semantics['common_features'] = list(features)

        return semantics

    def _calculate_semantic_similarity(self, semantics1: Dict[str, Any], semantics2: Dict[str, Any]) -> float:
        """计算语义相似性"""
        if not semantics1 or not semantics2:
            return 0.0

        similarities = []

        # 1. 系列匹配
        if semantics1.get('series') and semantics2.get('series'):
            series_match = 1.0 if semantics1['series'] == semantics2['series'] else 0.0
            similarities.append(series_match * 0.3)

        # 2. 柜体类型匹配
        if semantics1.get('cabinet_type') and semantics2.get('cabinet_type'):
            cabinet_match = 1.0 if semantics1['cabinet_type'] == semantics2['cabinet_type'] else 0.0
            similarities.append(cabinet_match * 0.25)

        # 3. 宽度范围匹配
        width1 = semantics1.get('width')
        width_range2 = semantics2.get('width_range')
        if width1 and width_range2:
            min_w, max_w = width_range2
            if min_w <= width1 <= max_w:
                width_match = 1.0
            else:
                # 计算距离相似性
                distance = min(abs(width1 - min_w), abs(width1 - max_w))
                width_match = max(0.0, 1.0 - distance / max(width1, max_w, 1))
            similarities.append(width_match * 0.2)

        # 4. 特殊特征匹配
        features1 = set(semantics1.get('special_features', []))
        features2 = set(semantics2.get('common_features', []))
        if features1 or features2:
            if features1 and features2:
                feature_match = len(features1 & features2) / len(features1 | features2)
            else:
                feature_match = 0.5  # 一个有特征一个没有，给中等分数
            similarities.append(feature_match * 0.15)

        # 5. 开门方向匹配
        door1 = semantics1.get('door_direction')
        door2 = semantics2.get('door_direction')
        if door1 and door2:
            door_match = 1.0 if door1 == door2 else 0.0
            similarities.append(door_match * 0.1)

        return sum(similarities) if similarities else 0.0

    def _combine_results(self, all_results: List[PatternMatchResult]) -> List[PatternMatchResult]:
        """合并不同类型的匹配结果"""
        # 按模式分组
        pattern_results = defaultdict(list)
        for result in all_results:
            pattern_results[result.pattern.id].append(result)

        combined_results = []

        for pattern_id, results in pattern_results.items():
            if len(results) == 1:
                # 只有一种匹配类型
                combined_results.append(results[0])
            else:
                # 多种匹配类型，计算加权平均分数
                pattern = results[0].pattern
                total_score = 0.0
                total_weight = 0.0
                combined_details = {}
                match_types = []

                for result in results:
                    weight = self.weights.get(result.match_type, 0.33)
                    total_score += result.match_score * weight
                    total_weight += weight
                    match_types.append(result.match_type)
                    combined_details[f'{result.match_type}_details'] = result.details

                if total_weight > 0:
                    final_score = total_score / total_weight

                    combined_result = PatternMatchResult(
                        pattern=pattern,
                        match_score=final_score,
                        match_type='+'.join(sorted(match_types)),
                        details=combined_details
                    )
                    combined_results.append(combined_result)

        # 按分数降序排列
        combined_results.sort(key=lambda x: x.match_score, reverse=True)

        return combined_results

    def get_best_pattern(self, product_code: str, brand: str = 'royana') -> Optional[PatternMatchResult]:
        """获取最佳匹配模式"""
        results = self.find_matching_patterns(product_code, brand, max_results=1)
        return results[0] if results else None

    def clear_cache(self):
        """清除缓存"""
        self.prefix_cache.clear()
        self.structure_cache.clear()
        logger.info("模式匹配器缓存已清除")


# 全局模式匹配器实例
_pattern_matcher = None

def get_pattern_matcher() -> IntelligentPatternMatcher:
    """获取模式匹配器实例"""
    global _pattern_matcher
    if _pattern_matcher is None:
        _pattern_matcher = IntelligentPatternMatcher()
    return _pattern_matcher
