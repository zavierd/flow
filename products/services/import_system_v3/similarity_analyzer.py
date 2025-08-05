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
        
        # 相似度策略配置
        self.similarity_strategies = {
            'strict': {'threshold': 0.85, 'name': '严格模式'},
            'standard': {'threshold': 0.7, 'name': '标准模式'},
            'loose': {'threshold': 0.6, 'name': '宽松模式'}
        }
        
        # 产品类型基础阈值
        self.base_thresholds = {
            'U': 0.7,    # 底柜类型，相对简单，可以适当降低阈值
            'US': 0.75,  # 单门单抽，稍微复杂
            'UC': 0.8,   # 内置抽屉柜，较复杂
            'W': 0.7,    # 吊柜
            'T': 0.8,    # 高柜
        }
    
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
                
                # 计算相似度
                similarity_score = self.calculate_product_similarity(
                    product_code, product_desc, other_code, other_desc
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