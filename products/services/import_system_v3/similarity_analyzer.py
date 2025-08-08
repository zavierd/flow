"""
相似性分析器 - V3智能批量分析优化核心模块
负责产品相似性分析、分组和批量处理策略

V3.1 核心功能:
- 多维度产品相似度计算
- 智能批量分组策略
- AI请求优化算法
"""

import logging
from typing import Dict, List, Any, Tuple
from difflib import SequenceMatcher
import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)


class SimilarityAnalyzer:
    """
    产品相似性分析器
    
    Features:
    - 多策略相似度计算
    - 动态阈值调整
    - 批量分组优化
    - AI请求优化率计算
    """
    
    def __init__(self, brand_code: str = 'royana'):
        """
        初始化相似性分析器

        Args:
            brand_code: 品牌代码
        """
        self.brand_code = brand_code.lower()

        # 🔧 新增：字符级TF-IDF配置
        self.tfidf_vectorizer = TfidfVectorizer(
            analyzer='char',           # 字符级分析
            ngram_range=(1, 3),       # 1-3字符的n-gram
            lowercase=True,           # 转换为小写
            max_features=1000,        # 最大特征数
            min_df=1,                 # 最小文档频率
            max_df=0.95              # 最大文档频率
        )

        # 相似度阈值配置（基于TF-IDF优化后的阈值）
        self.similarity_thresholds = {
            'high': 0.85,      # 高相似度阈值
            'medium': 0.70,    # 中等相似度阈值
            'low': 0.55        # 低相似度阈值
        }

        # 产品编码权重配置
        self.code_weights = {
            'prefix': 0.4,     # 前缀权重（品牌+类型）
            'middle': 0.4,     # 中间部分权重（尺寸+配置）
            'suffix': 0.2      # 后缀权重（变体标识）
        }

        # 缓存TF-IDF向量以提高性能
        self._tfidf_cache = {}
        self._fitted = False
    
    def perform_batch_similarity_analysis(self, parsed_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        智能批量相似性分析 - 多策略动态分组
        
        采用三种相似度策略：
        1. 严格模式：只有高度相似的产品才分组（阈值0.85）
        2. 标准模式：中等相似度分组（阈值0.7）
        3. 宽松模式：较低相似度也分组（阈值0.6）
        
        Args:
            parsed_data: 解析后的产品数据
            
        Returns:
            相似性分组结果
        """
        groups = []
        processed_indices = set()
        
        # 默认使用标准模式
        current_strategy = self.similarity_strategies['standard']
        
        for i, item in enumerate(parsed_data):
            if i in processed_indices:
                continue
                
            product_code = item.get('产品编码', '')
            product_desc = item.get('产品描述', '')
            product_type = self._extract_product_type(product_code)
            
            # 创建新组
            current_group = {
                'group_name': f"组_{len(groups) + 1}",
                'representative': item,
                'items': [item],
                'product_type': product_type,
                'similarity_strategy': current_strategy['name'],
                'similarity_threshold': current_strategy['threshold'],
                'similar_products': []  # 存储相似产品的详细信息
            }
            
            processed_indices.add(i)
            
            # 查找相似产品
            for j, other_item in enumerate(parsed_data):
                if j <= i or j in processed_indices:
                    continue
                    
                other_code = other_item.get('产品编码', '')
                other_desc = other_item.get('产品描述', '')
                
                # 🔧 使用新的TF-IDF编码相似度计算
                similarity_score = self.calculate_code_similarity_tfidf(
                    product_code, other_code
                )
                
                # 动态阈值：根据产品类型调整
                dynamic_threshold = self._get_dynamic_threshold(product_type, similarity_score)
                
                if similarity_score >= dynamic_threshold:
                    current_group['items'].append(other_item)
                    current_group['similar_products'].append({
                        'product': other_item,
                        'similarity_score': similarity_score,
                        'similarity_reasons': self._get_similarity_reasons(
                            product_code, product_desc, other_code, other_desc
                        )
                    })
                    processed_indices.add(j)
                    logger.info(f"✅ 相似产品匹配: {other_code} ↔ {product_code} (相似度: {similarity_score:.3f})")
            
            # 更新组名和统计信息
            if len(current_group['items']) > 1:
                current_group['group_name'] = f"{product_code}_批量组({len(current_group['items'])}个产品)"
                current_group['batch_processing_enabled'] = True
                logger.info(f"🎯 识别批量处理组: {current_group['group_name']}")
            else:
                current_group['group_name'] = f"{product_code}_独立产品"
                current_group['batch_processing_enabled'] = False
                
            groups.append(current_group)
        
        # 记录统计信息
        self._log_similarity_statistics(groups, len(parsed_data))
        
        return groups
    
    def calculate_code_similarity_tfidf(self, code1: str, code2: str) -> float:
        """
        🔧 新方法：基于字符级TF-IDF的产品编码相似度计算

        优势：
        1. 专注于编码本身，不受描述干扰
        2. 字符级分析，对编码结构敏感
        3. TF-IDF权重，重要字符获得更高权重
        4. 高性能，可批量计算

        Args:
            code1: 第一个产品编码
            code2: 第二个产品编码

        Returns:
            相似度分数 (0.0-1.0)
        """
        try:
            # 预处理编码
            processed_code1 = self._preprocess_code(code1)
            processed_code2 = self._preprocess_code(code2)

            if not processed_code1 or not processed_code2:
                return 0.0

            # 如果编码完全相同，直接返回1.0
            if processed_code1 == processed_code2:
                return 1.0

            # 使用TF-IDF计算相似度
            similarity = self._calculate_tfidf_similarity(processed_code1, processed_code2)

            # 🔧 编码结构加权：对编码的不同部分应用不同权重
            structure_bonus = self._calculate_structure_bonus(code1, code2)

            # 最终相似度 = TF-IDF相似度 + 结构加权
            final_similarity = min(1.0, similarity + structure_bonus)

            logger.debug(f"TF-IDF相似度计算: {code1} ↔ {code2} = {final_similarity:.3f}")

            return final_similarity

        except Exception as e:
            logger.warning(f"TF-IDF相似度计算失败: {e}")
            # 降级到简单字符串相似度
            return SequenceMatcher(None, code1.lower(), code2.lower()).ratio()

    def calculate_product_similarity(self, code1: str, desc1: str, code2: str, desc2: str) -> float:
        """
        智能多维度产品相似度计算
        
        采用分层匹配策略：
        1. 产品类型匹配（必须相同）
        2. 核心特征相似度
        3. 描述文本相似度
        
        Args:
            code1, desc1: 第一个产品的编码和描述
            code2, desc2: 第二个产品的编码和描述
            
        Returns:
            相似度分数 (0.0-1.0)
        """
        # 第一层：产品类型匹配（必须相同才能继续）
        type1 = self._extract_product_type(code1)
        type2 = self._extract_product_type(code2)
        
        if type1 != type2:
            return 0.0  # 不同类型产品相似度为0
        
        # 第二层：核心特征相似度
        features1 = self._extract_product_features(code1, desc1)
        features2 = self._extract_product_features(code2, desc2)
        
        feature_similarity = self._calculate_feature_similarity(features1, features2)
        
        # 第三层：描述文本相似度
        desc_similarity = SequenceMatcher(None, desc1.lower(), desc2.lower()).ratio()
        
        # 第四层：编码结构相似度
        code_structure_similarity = self._calculate_code_structure_similarity(code1, code2)
        
        # 加权计算总相似度
        # 特征相似度权重最高，因为它反映了产品的实际功能相似性
        total_similarity = (
            feature_similarity * 0.5 +      # 特征相似度权重50%
            desc_similarity * 0.3 +         # 描述相似度权重30%
            code_structure_similarity * 0.2  # 编码结构权重20%
        )
        
        return total_similarity
    
    def calculate_ai_optimization_rate(self, stats: Dict[str, int], total_products: int) -> float:
        """
        计算AI请求优化率
        
        Args:
            stats: 分析统计数据
            total_products: 总产品数量
            
        Returns:
            优化率百分比
        """
        if total_products == 0:
            return 0.0
        
        # 实际AI请求数量
        actual_ai_requests = stats.get('ai_analyzed', 0)
        
        # 如果没有优化，每个产品都需要AI请求
        potential_ai_requests = total_products
        
        # 计算优化率
        if potential_ai_requests == 0:
            return 0.0
        
        optimization_rate = ((potential_ai_requests - actual_ai_requests) / potential_ai_requests) * 100
        return max(0.0, optimization_rate)
    
    def _extract_product_type(self, product_code: str) -> str:
        """
        从产品编码中提取产品类型
        
        例如：
        - N-U30-7256-L/R -> U (底柜)
        - N-US30-10-7256-L/R -> US (单门单抽底柜)
        - N-UC30-30-7256 -> UC (内置抽屉柜)
        """
        # 匹配模式：N-{TYPE}{数字}-{其他}
        match = re.match(r'N-([A-Z]+)\d+', product_code.upper())
        if match:
            return match.group(1)
        
        # 如果没有匹配到，返回前3个字符作为类型
        return product_code[:3].upper() if len(product_code) >= 3 else product_code.upper()
    
    def _extract_product_features(self, product_code: str, product_desc: str) -> Dict[str, Any]:
        """
        从产品编码和描述中提取关键特征
        
        Returns:
            包含产品特征的字典
        """
        features = {
            'type': self._extract_product_type(product_code),
            'width': None,
            'height': None,
            'depth': None,
            'door_count': None,
            'drawer_count': None,
            'series': None,
            'direction': None
        }
        
        # 从编码中提取尺寸信息
        # 模式：N-U30-7256-L/R (30=宽度, 72=高度, 56=深度)
        size_match = re.search(r'N-[A-Z]+(\d+)-(\d{2})(\d{2})', product_code)
        if size_match:
            features['width'] = int(size_match.group(1))
            height_depth = size_match.group(2) + size_match.group(3)
            if len(height_depth) == 4:
                features['height'] = int(height_depth[:2])
                features['depth'] = int(height_depth[2:])
        
        # 从描述中提取门数和抽屉数
        door_match = re.search(r'(\d+)\s*door', product_desc.lower())
        if door_match:
            features['door_count'] = int(door_match.group(1))
        
        drawer_match = re.search(r'(\d+)\s*drawer', product_desc.lower())
        if drawer_match:
            features['drawer_count'] = int(drawer_match.group(1))
        
        # 提取开门方向
        if 'L/R' in product_code:
            features['direction'] = 'L/R'
        elif '-L' in product_code:
            features['direction'] = 'L'
        elif '-R' in product_code:
            features['direction'] = 'R'
        
        return features
    
    def _calculate_feature_similarity(self, features1: Dict[str, Any], features2: Dict[str, Any]) -> float:
        """计算两个产品特征的相似度"""
        similarity_scores = []
        
        # 类型必须完全相同
        if features1['type'] != features2['type']:
            return 0.0
        
        # 尺寸相似度（允许一定差异）
        for dimension in ['width', 'height', 'depth']:
            val1, val2 = features1.get(dimension), features2.get(dimension)
            if val1 is not None and val2 is not None:
                # 计算相对差异
                diff_ratio = abs(val1 - val2) / max(val1, val2)
                dim_similarity = max(0, 1 - diff_ratio * 2)  # 差异超过50%时相似度为0
                similarity_scores.append(dim_similarity)
        
        # 功能特征相似度
        for feature in ['door_count', 'drawer_count']:
            val1, val2 = features1.get(feature), features2.get(feature)
            if val1 is not None and val2 is not None:
                if val1 == val2:
                    similarity_scores.append(1.0)
                else:
                    similarity_scores.append(0.0)
        
        # 开门方向相似度
        dir1, dir2 = features1.get('direction'), features2.get('direction')
        if dir1 and dir2:
            if dir1 == dir2:
                similarity_scores.append(1.0)
            elif 'L/R' in [dir1, dir2]:  # L/R与L或R有一定相似性
                similarity_scores.append(0.7)
            else:
                similarity_scores.append(0.0)
        
        return sum(similarity_scores) / len(similarity_scores) if similarity_scores else 0.5
    
    def _calculate_code_structure_similarity(self, code1: str, code2: str) -> float:
        """计算编码结构相似度"""
        # 基础文本相似度
        base_similarity = SequenceMatcher(None, code1.lower(), code2.lower()).ratio()
        
        # 如果编码前缀相同，提高相似度
        if len(code1) >= 5 and len(code2) >= 5:
            if code1[:5].lower() == code2[:5].lower():  # 前5个字符相同
                base_similarity = max(base_similarity, 0.8)
        
        return base_similarity
    
    def _get_dynamic_threshold(self, product_type: str, similarity_score: float) -> float:
        """
        根据产品类型和初步相似度动态调整阈值
        """
        # 获取基础阈值
        base_threshold = self.base_thresholds.get(product_type, 0.75)
        
        # 如果相似度很高，可以适当降低阈值要求
        if similarity_score >= 0.9:
            return base_threshold - 0.1
        elif similarity_score >= 0.8:
            return base_threshold - 0.05
        else:
            return base_threshold
    
    def _get_similarity_reasons(self, code1: str, desc1: str, code2: str, desc2: str) -> List[str]:
        """
        分析两个产品相似的具体原因
        
        Returns:
            相似性原因列表
        """
        reasons = []
        
        # 提取特征
        features1 = self._extract_product_features(code1, desc1)
        features2 = self._extract_product_features(code2, desc2)
        
        # 类型相同
        if features1['type'] == features2['type']:
            reasons.append(f"相同产品类型: {features1['type']}")
        
        # 尺寸相似
        for dim in ['width', 'height', 'depth']:
            val1, val2 = features1.get(dim), features2.get(dim)
            if val1 and val2:
                diff_ratio = abs(val1 - val2) / max(val1, val2)
                if diff_ratio <= 0.1:  # 差异小于10%
                    reasons.append(f"相似{dim}: {val1} ≈ {val2}")
        
        # 功能相似
        if features1.get('door_count') == features2.get('door_count') and features1.get('door_count'):
            reasons.append(f"相同门数: {features1['door_count']}")
        
        if features1.get('drawer_count') == features2.get('drawer_count') and features1.get('drawer_count'):
            reasons.append(f"相同抽屉数: {features1['drawer_count']}")
        
        # 描述相似
        desc_sim = SequenceMatcher(None, desc1.lower(), desc2.lower()).ratio()
        if desc_sim >= 0.8:
            reasons.append(f"描述高度相似 ({desc_sim:.2f})")
        
        return reasons

    def _preprocess_code(self, code: str) -> str:
        """
        🔧 预处理产品编码

        处理步骤：
        1. 转换为小写
        2. 保留字母、数字、连字符、斜杠
        3. 标准化分隔符
        """
        if not code:
            return ""

        # 转换为小写并保留关键字符
        processed = re.sub(r'[^a-zA-Z0-9\-/]', '', code.lower())

        # 标准化分隔符
        processed = re.sub(r'[-/]+', '-', processed)

        return processed.strip('-')

    def _calculate_tfidf_similarity(self, code1: str, code2: str) -> float:
        """
        🔧 计算两个编码的TF-IDF相似度

        为了让TF-IDF有效工作，需要足够的文档集合作为背景
        """
        try:
            # 🔧 动态生成背景文档，基于当前编码模式
            background_docs = self._generate_dynamic_background_docs([code1, code2])
            documents = [code1, code2] + background_docs

            # 计算TF-IDF向量
            tfidf_matrix = self.tfidf_vectorizer.fit_transform(documents)

            # 计算余弦相似度（只取前两个文档的相似度）
            similarity_matrix = cosine_similarity(tfidf_matrix[:2])

            # 返回两个文档之间的相似度
            return float(similarity_matrix[0, 1])

        except Exception as e:
            logger.warning(f"TF-IDF计算失败: {e}")
            return 0.0

    def _calculate_structure_bonus(self, code1: str, code2: str) -> float:
        """
        🔧 计算编码结构加权分数

        对编码的不同部分应用不同权重：
        - 前缀（品牌+类型）：权重最高
        - 中间（尺寸+配置）：权重中等
        - 后缀（变体）：权重最低
        """
        try:
            # 分解编码结构
            parts1 = self._split_code_parts(code1)
            parts2 = self._split_code_parts(code2)

            bonus = 0.0

            # 前缀匹配加权
            if parts1['prefix'] == parts2['prefix']:
                bonus += 0.15  # 品牌+类型相同，大幅加分

            # 中间部分匹配加权
            if parts1['middle'] and parts2['middle']:
                middle_sim = SequenceMatcher(None, parts1['middle'], parts2['middle']).ratio()
                if middle_sim >= 0.8:
                    bonus += 0.1 * middle_sim

            # 后缀匹配加权
            if parts1['suffix'] == parts2['suffix']:
                bonus += 0.05  # 变体相同，小幅加分

            return bonus

        except Exception as e:
            logger.warning(f"结构加权计算失败: {e}")
            return 0.0

    def _split_code_parts(self, code: str) -> Dict[str, str]:
        """
        🔧 分解产品编码为不同部分

        示例：T-H30A-20456-L/R
        - prefix: T-H (品牌+类型)
        - middle: 30A-20456 (尺寸+配置)
        - suffix: L/R (变体)
        """
        parts = {'prefix': '', 'middle': '', 'suffix': ''}

        try:
            # 使用正则表达式分解编码
            # 匹配模式：品牌-类型-尺寸配置-高度深度-变体
            pattern = r'^([A-Z]-[A-Z]+)([^-]*-[^-]*)-?(.*)$'
            match = re.match(pattern, code.upper())

            if match:
                parts['prefix'] = match.group(1)      # T-H
                parts['middle'] = match.group(2)      # 30A-20456
                parts['suffix'] = match.group(3)      # L/R
            else:
                # 简单分割
                code_parts = code.split('-')
                if len(code_parts) >= 2:
                    parts['prefix'] = '-'.join(code_parts[:2])
                if len(code_parts) >= 4:
                    parts['middle'] = '-'.join(code_parts[2:4])
                if len(code_parts) > 4:
                    parts['suffix'] = '-'.join(code_parts[4:])

        except Exception as e:
            logger.warning(f"编码分解失败: {e}")
            parts['prefix'] = code[:5] if len(code) >= 5 else code

        return parts

    def _generate_dynamic_background_docs(self, codes: List[str]) -> List[str]:
        """
        🔧 动态生成背景文档，基于实际编码模式

        Args:
            codes: 实际的产品编码列表

        Returns:
            动态生成的背景文档列表
        """
        try:
            background_docs = []

            # 分析编码模式
            patterns = self._analyze_code_patterns(codes)

            # 基于模式生成背景文档
            for pattern in patterns:
                # 生成该模式的变体
                variants = self._generate_pattern_variants(pattern)
                background_docs.extend(variants)

            # 限制背景文档数量，避免过多
            max_background_docs = min(10, len(codes) * 2)
            return background_docs[:max_background_docs]

        except Exception as e:
            logger.warning(f"动态背景文档生成失败: {e}")
            # 降级到基础背景文档
            return ["generic-product", "cabinet-item", "furniture-code"]

    def _analyze_code_patterns(self, codes: List[str]) -> List[Dict[str, str]]:
        """分析编码模式"""
        patterns = []

        try:
            for code in codes[:5]:  # 只分析前5个编码以提取模式
                if not code:
                    continue

                # 解析编码结构
                parts = self._split_code_parts(code)
                if parts['prefix']:
                    patterns.append({
                        'prefix': parts['prefix'],
                        'structure': self._extract_code_structure(code),
                        'length': len(code)
                    })

            # 去重
            unique_patterns = []
            seen_prefixes = set()
            for pattern in patterns:
                if pattern['prefix'] not in seen_prefixes:
                    unique_patterns.append(pattern)
                    seen_prefixes.add(pattern['prefix'])

            return unique_patterns

        except Exception as e:
            logger.warning(f"编码模式分析失败: {e}")
            return []

    def _generate_pattern_variants(self, pattern: Dict[str, str]) -> List[str]:
        """基于模式生成变体"""
        variants = []

        try:
            prefix = pattern['prefix']
            structure = pattern['structure']

            # 生成不同的数字变体
            if 'digit' in structure:
                for num in ['30', '45', '60', '90']:
                    variant = f"{prefix}{num}a-20456-l"
                    variants.append(variant)

            # 生成不同的字母变体
            if 'alpha' in structure:
                for letter in ['a', 'b', 'c']:
                    variant = f"{prefix}30{letter}-20456-l"
                    variants.append(variant)

            # 生成不同的方向变体
            for direction in ['l', 'r', 'l/r']:
                variant = f"{prefix}30a-20456-{direction}"
                variants.append(variant)

        except Exception as e:
            logger.warning(f"模式变体生成失败: {e}")

        return variants[:3]  # 限制每个模式最多3个变体

    def _extract_code_structure(self, code: str) -> str:
        """提取编码结构特征"""
        import re

        structure = ""
        if re.search(r'\d', code):
            structure += "digit"
        if re.search(r'[a-zA-Z]', code):
            structure += "alpha"
        if re.search(r'[-/]', code):
            structure += "separator"

        return structure

    def batch_calculate_similarities(self, codes: List[str]) -> np.ndarray:
        """
        🔧 批量计算所有编码之间的相似度矩阵

        优势：
        1. 一次性拟合TF-IDF向量化器
        2. 批量计算相似度矩阵
        3. 显著提高大批量数据的处理性能

        Args:
            codes: 产品编码列表

        Returns:
            相似度矩阵 (n×n)
        """
        try:
            if not codes:
                return np.array([])

            # 预处理所有编码
            processed_codes = [self._preprocess_code(code) for code in codes]

            # 过滤空编码
            valid_codes = [code for code in processed_codes if code]

            if len(valid_codes) < 2:
                return np.eye(len(codes))  # 返回单位矩阵

            # 🔧 动态生成背景文档，基于实际编码模式
            background_docs = self._generate_dynamic_background_docs(valid_codes)

            # 合并实际编码和背景文档
            all_documents = valid_codes + background_docs

            # 批量计算TF-IDF向量
            tfidf_matrix = self.tfidf_vectorizer.fit_transform(all_documents)
            self._fitted = True

            # 只计算实际编码之间的相似度（排除背景文档）
            actual_matrix = tfidf_matrix[:len(valid_codes)]
            similarity_matrix = cosine_similarity(actual_matrix)

            # 应用结构加权
            for i in range(len(valid_codes)):
                for j in range(i + 1, len(valid_codes)):
                    structure_bonus = self._calculate_structure_bonus(codes[i], codes[j])
                    similarity_matrix[i, j] += structure_bonus
                    similarity_matrix[j, i] = similarity_matrix[i, j]  # 保持对称

            # 确保对角线为1.0
            np.fill_diagonal(similarity_matrix, 1.0)

            # 限制相似度在[0, 1]范围内
            similarity_matrix = np.clip(similarity_matrix, 0.0, 1.0)

            logger.info(f"🔧 TF-IDF批量计算完成: {len(codes)} 个编码的相似度矩阵")

            return similarity_matrix

        except Exception as e:
            logger.error(f"批量相似度计算失败: {e}")
            # 降级到单位矩阵
            return np.eye(len(codes))

    def find_similar_groups_optimized(self, parsed_data: List[Dict[str, Any]],
                                    threshold: float = 0.7) -> List[Dict[str, Any]]:
        """
        🔧 优化版相似性分组 - 智能分组策略

        优化策略：
        1. 优先处理完全相同的编码（无需计算）
        2. 对不同编码使用TF-IDF计算相似度
        3. 动态背景文档生成

        Args:
            parsed_data: 解析后的产品数据
            threshold: 相似度阈值

        Returns:
            相似性分组结果
        """
        try:
            if not parsed_data:
                return []

            # 🔧 第一步：按编码分组，优先处理完全相同的编码
            code_groups = self._group_by_exact_code(parsed_data)

            groups = []
            processed_items = set()

            # 🔧 第二步：处理完全相同编码的组
            for code, items in code_groups.items():
                if len(items) > 1:
                    # 相同编码的产品直接分组
                    group = {
                        'representative': items[0],
                        'items': items,
                        'similar_products': [],
                        'group_size': len(items)
                    }

                    # 添加相似产品信息（相同编码相似度为1.0）
                    for item in items[1:]:
                        group['similar_products'].append({
                            'product': item,
                            'similarity_score': 1.0,
                            'similarity_reasons': ["完全相同的产品编码"]
                        })

                    groups.append(group)
                    processed_items.update(id(item) for item in items)

                    logger.info(f"✅ 相同编码分组: {code} ({len(items)} 个产品)")

            # 🔧 第三步：处理剩余的不同编码产品
            remaining_items = [item for item in parsed_data if id(item) not in processed_items]

            if remaining_items:
                # 提取编码
                codes = [item.get('产品编码', '') for item in remaining_items]

                # 批量计算相似度矩阵
                similarity_matrix = self.batch_calculate_similarities(codes)

                # 基于相似度矩阵进行分组
                processed_indices = set()

                for i, item in enumerate(remaining_items):
                    if i in processed_indices:
                        continue

                    # 创建新分组
                    current_group = {
                        'representative': item,
                        'items': [item],
                        'similar_products': [],
                        'group_size': 1
                    }

                    # 查找相似产品
                    for j in range(i + 1, len(remaining_items)):
                        if j in processed_indices:
                            continue

                        similarity_score = similarity_matrix[i, j]

                        if similarity_score >= threshold:
                            current_group['items'].append(remaining_items[j])
                            current_group['similar_products'].append({
                                'product': remaining_items[j],
                                'similarity_score': similarity_score,
                                'similarity_reasons': [f"编码相似度: {similarity_score:.3f}"]
                            })
                            processed_indices.add(j)

                            logger.info(f"✅ 相似编码匹配: {codes[j]} ↔ {codes[i]} (相似度: {similarity_score:.3f})")

                    current_group['group_size'] = len(current_group['items'])
                    groups.append(current_group)
                    processed_indices.add(i)

            logger.info(f"🔧 智能分组完成: {len(parsed_data)} 个产品 → {len(groups)} 个分组")
            return groups

        except Exception as e:
            logger.error(f"优化版相似性分组失败: {e}")
            # 降级到原有方法
            return self.perform_batch_similarity_analysis(parsed_data)

    def _group_by_exact_code(self, parsed_data: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """按完全相同的编码分组"""
        code_groups = {}

        for item in parsed_data:
            code = item.get('产品编码', '')
            if code:
                if code not in code_groups:
                    code_groups[code] = []
                code_groups[code].append(item)

        return code_groups
    
    def _log_similarity_statistics(self, groups: List[Dict[str, Any]], total_products: int):
        """记录相似性分析统计信息"""
        batch_groups = [g for g in groups if g['batch_processing_enabled']]
        single_products = [g for g in groups if not g['batch_processing_enabled']]
        
        batch_products_count = sum(len(g['items']) for g in batch_groups)
        optimization_rate = (batch_products_count - len(batch_groups)) / total_products * 100 if total_products > 0 else 0
        
        logger.info(f"🎉 批量相似性分析完成:")
        logger.info(f"   总产品数: {total_products}")
        logger.info(f"   批量处理组: {len(batch_groups)} 个")
        logger.info(f"   独立产品: {len(single_products)} 个")
        logger.info(f"   AI请求优化率: {optimization_rate:.1f}%")