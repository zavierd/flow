"""
增强版嵌入向量服务
专门针对产品数据优化的向量嵌入策略
"""

import logging
import hashlib
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from django.core.cache import cache
from django.conf import settings
from django.utils import timezone

from .embedding_service import EmbeddingService
from .weighted_embedding_service import WeightedEmbeddingService

logger = logging.getLogger(__name__)


class EnhancedEmbeddingService(EmbeddingService):
    """
    增强版嵌入向量服务
    
    专门针对"整行数据作为整体"策略优化的嵌入服务
    支持多维度向量生成和加权融合
    """
    
    def __init__(self, model_name: str = 'text-embedding-ada-002'):
        super().__init__(model_name)
        self.dimension = 1536 if 'ada-002' in model_name else 768

        # 初始化加权嵌入服务
        self.weighted_service = WeightedEmbeddingService()
        
    def generate_product_embedding(self, 
                                 full_text: str,
                                 product_code: str = None,
                                 metadata: Dict[str, Any] = None) -> List[float]:
        """
        生成产品专用的增强嵌入向量
        
        Args:
            full_text: 完整的产品语义单元文本
            product_code: 产品编码（用于权重强化）
            metadata: 元数据信息
            
        Returns:
            增强的嵌入向量
        """
        try:
            # 1. 生成主要的语义嵌入
            main_embedding = self.generate_embedding(full_text)
            
            # 2. 如果有产品编码，生成编码专用嵌入
            code_embedding = None
            if product_code:
                code_text = self._prepare_code_text(product_code)
                code_embedding = self.generate_embedding(code_text)
            
            # 3. 如果有元数据，生成元数据嵌入
            metadata_embedding = None
            if metadata:
                metadata_text = self._prepare_metadata_text(metadata)
                metadata_embedding = self.generate_embedding(metadata_text)
            
            # 4. 融合多个嵌入向量
            enhanced_embedding = self._fuse_embeddings(
                main_embedding, 
                code_embedding, 
                metadata_embedding
            )
            
            return enhanced_embedding
            
        except Exception as e:
            logger.error(f"生成产品嵌入向量失败: {str(e)}")
            return self.generate_embedding(full_text)  # 降级到基础嵌入
    
    def generate_multi_aspect_embeddings(self, 
                                       product_data: Dict[str, Any]) -> Dict[str, List[float]]:
        """
        生成多方面的嵌入向量
        
        为不同的搜索场景生成专门的嵌入向量
        
        Args:
            product_data: 完整的产品数据
            
        Returns:
            多方面嵌入向量字典
        """
        embeddings = {}
        
        try:
            # 1. 完整语义嵌入（用于语义搜索）
            full_text = product_data.get('full_text', '')
            if full_text:
                embeddings['semantic'] = self.generate_embedding(full_text)
            
            # 2. 编码专用嵌入（用于精确匹配）
            product_code = product_data.get('product_code', '')
            if product_code:
                code_text = self._prepare_code_text(product_code)
                embeddings['code'] = self.generate_embedding(code_text)
            
            # 3. 描述嵌入（用于功能搜索）
            description = product_data.get('description', '')
            if description:
                embeddings['description'] = self.generate_embedding(description)
            
            # 4. 规格嵌入（用于规格匹配）
            specs = self._extract_specifications(product_data)
            if specs:
                embeddings['specifications'] = self.generate_embedding(specs)
            
            # 5. 品牌系列嵌入（用于分类搜索）
            brand_series = self._extract_brand_series(product_data)
            if brand_series:
                embeddings['brand_series'] = self.generate_embedding(brand_series)
            
            return embeddings
            
        except Exception as e:
            logger.error(f"生成多方面嵌入向量失败: {str(e)}")
            # 降级处理：至少返回基础嵌入
            if full_text:
                return {'semantic': self.generate_embedding(full_text)}
            return {}
    
    def _prepare_code_text(self, product_code: str) -> str:
        """
        准备产品编码的专用文本
        
        强化编码的特征以提升匹配精度
        """
        if not product_code:
            return ""
        
        # 重复编码以增加权重
        code_parts = [
            f"产品编码 {product_code}",
            f"CODE {product_code}",
            f"编码 {product_code}",
            product_code,  # 原始编码
        ]
        
        # 分析编码结构
        code_analysis = self._analyze_code_structure(product_code)
        if code_analysis:
            code_parts.extend(code_analysis)
        
        return " | ".join(code_parts)
    
    def _prepare_metadata_text(self, metadata: Dict[str, Any]) -> str:
        """
        准备元数据的专用文本
        """
        metadata_parts = []
        
        # 重要元数据字段
        important_fields = ['brand', 'series', 'category', 'cabinet_type']
        
        for field in important_fields:
            value = metadata.get(field)
            if value:
                metadata_parts.append(f"{field}: {value}")
        
        # 尺寸信息
        dimensions = []
        for dim in ['width', 'height', 'depth']:
            value = metadata.get(dim)
            if value:
                dimensions.append(f"{dim}:{value}")
        
        if dimensions:
            metadata_parts.append(f"dimensions: {' '.join(dimensions)}")
        
        return " | ".join(metadata_parts)
    
    def _analyze_code_structure(self, code: str) -> List[str]:
        """
        分析产品编码结构
        """
        analysis = []
        
        # 检测编码模式
        if '-' in code:
            parts = code.split('-')
            analysis.append(f"编码结构: {len(parts)}段式")
            
            # 分析各段
            for i, part in enumerate(parts):
                if part.isalpha():
                    analysis.append(f"段{i+1}: 字母段 {part}")
                elif part.isdigit():
                    analysis.append(f"段{i+1}: 数字段 {part}")
                elif any(c.isalpha() for c in part) and any(c.isdigit() for c in part):
                    analysis.append(f"段{i+1}: 混合段 {part}")
        
        # 检测特殊标识
        if 'L/R' in code.upper():
            analysis.append("开门方向: 左右开")
        
        return analysis
    
    def _extract_specifications(self, product_data: Dict[str, Any]) -> str:
        """
        提取产品规格信息
        """
        specs = []
        
        # 尺寸规格
        dimensions = []
        for dim_key in ['width', 'height', 'depth', '宽度', '高度', '深度']:
            value = product_data.get(dim_key)
            if value:
                dimensions.append(f"{dim_key}:{value}")
        
        if dimensions:
            specs.append(f"尺寸规格: {' '.join(dimensions)}")
        
        # 其他规格
        spec_fields = ['door_direction', 'config_code', '门板方向', '配置代码']
        for field in spec_fields:
            value = product_data.get(field)
            if value and value != '-':
                specs.append(f"{field}: {value}")
        
        return " | ".join(specs)
    
    def _extract_brand_series(self, product_data: Dict[str, Any]) -> str:
        """
        提取品牌系列信息
        """
        parts = []
        
        brand = product_data.get('brand', product_data.get('品牌'))
        if brand:
            parts.append(f"品牌: {brand}")
        
        series = product_data.get('series', product_data.get('系列'))
        if series:
            parts.append(f"系列: {series}")
        
        category = product_data.get('category', product_data.get('柜体类型'))
        if category:
            parts.append(f"类型: {category}")
        
        return " | ".join(parts)
    
    def _fuse_embeddings(self, 
                        main_embedding: List[float],
                        code_embedding: Optional[List[float]] = None,
                        metadata_embedding: Optional[List[float]] = None) -> List[float]:
        """
        融合多个嵌入向量
        
        使用加权平均的方式融合不同类型的嵌入向量
        """
        try:
            # 转换为numpy数组
            main_vec = np.array(main_embedding)
            
            # 权重配置
            weights = [0.6]  # 主嵌入权重
            vectors = [main_vec]
            
            # 添加编码嵌入（高权重）
            if code_embedding:
                code_vec = np.array(code_embedding)
                vectors.append(code_vec)
                weights.append(0.3)  # 编码嵌入权重
            
            # 添加元数据嵌入（低权重）
            if metadata_embedding:
                meta_vec = np.array(metadata_embedding)
                vectors.append(meta_vec)
                weights.append(0.1)  # 元数据嵌入权重
            
            # 归一化权重
            weights = np.array(weights)
            weights = weights / weights.sum()
            
            # 加权融合
            fused_vector = np.zeros_like(main_vec)
            for vec, weight in zip(vectors, weights):
                fused_vector += vec * weight
            
            # 归一化结果向量
            norm = np.linalg.norm(fused_vector)
            if norm > 0:
                fused_vector = fused_vector / norm
            
            return fused_vector.tolist()
            
        except Exception as e:
            logger.error(f"融合嵌入向量失败: {str(e)}")
            return main_embedding

    def generate_weighted_product_embedding(self,
                                           product_data: Dict[str, Any],
                                           focus_fields: List[str] = None) -> List[float]:
        """
        生成加权的产品嵌入向量

        使用WeightedEmbeddingService来强化code字段权重

        Args:
            product_data: 完整的产品数据字典
            focus_fields: 重点关注的字段列表

        Returns:
            加权处理后的嵌入向量
        """
        try:
            # 1. 使用加权服务生成加权文本
            weighted_text = self.weighted_service.generate_weighted_embedding_text(
                product_data, focus_fields
            )

            # 2. 生成基础嵌入向量
            base_embedding = self.generate_embedding(weighted_text)

            # 3. 应用向量级别的权重调整
            weighted_embedding = self.weighted_service.calculate_embedding_weights(
                product_data, base_embedding
            )

            logger.debug(f"生成加权产品嵌入: {len(weighted_embedding)} 维")

            return weighted_embedding

        except Exception as e:
            logger.error(f"生成加权产品嵌入失败: {str(e)}")
            # 降级到基础方法
            fallback_text = ' '.join(str(v) for v in product_data.values() if v)
            return self.generate_embedding(fallback_text)

    def generate_multi_aspect_embeddings(self,
                                       product_data: Dict[str, Any]) -> Dict[str, List[float]]:
        """
        生成多方面的嵌入向量

        Args:
            product_data: 产品数据

        Returns:
            不同方面的嵌入向量字典
        """
        try:
            # 1. 获取多方面的文本
            aspect_texts = self.weighted_service.generate_multi_aspect_embeddings(product_data)

            # 2. 为每个方面生成嵌入向量
            aspect_embeddings = {}

            for aspect, text in aspect_texts.items():
                try:
                    embedding = self.generate_embedding(text)
                    aspect_embeddings[aspect] = embedding
                    logger.debug(f"生成 {aspect} 嵌入: {len(embedding)} 维")
                except Exception as e:
                    logger.warning(f"生成 {aspect} 嵌入失败: {str(e)}")
                    continue

            return aspect_embeddings

        except Exception as e:
            logger.error(f"生成多方面嵌入失败: {str(e)}")
            return {}

    def compare_embedding_strategies(self,
                                   product_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        比较不同嵌入策略的效果

        Args:
            product_data: 产品数据

        Returns:
            策略比较结果
        """
        try:
            results = {
                'timestamp': timezone.now().isoformat(),
                'strategies': {},
                'analysis': {}
            }

            # 1. 基础嵌入（简单拼接）
            basic_text = ' '.join(str(v) for v in product_data.values() if v)
            basic_embedding = self.generate_embedding(basic_text)
            results['strategies']['basic'] = {
                'text': basic_text,
                'embedding_norm': float(np.linalg.norm(basic_embedding)),
                'text_length': len(basic_text)
            }

            # 2. 加权嵌入
            weighted_embedding = self.generate_weighted_product_embedding(product_data)
            weighted_text = self.weighted_service.generate_weighted_embedding_text(product_data)
            results['strategies']['weighted'] = {
                'text': weighted_text,
                'embedding_norm': float(np.linalg.norm(weighted_embedding)),
                'text_length': len(weighted_text)
            }

            # 3. 多方面嵌入
            aspect_embeddings = self.generate_multi_aspect_embeddings(product_data)
            results['strategies']['multi_aspect'] = {
                'aspects': list(aspect_embeddings.keys()),
                'aspect_count': len(aspect_embeddings)
            }

            # 4. 分析比较
            if basic_embedding and weighted_embedding:
                # 计算相似度
                similarity = float(np.dot(basic_embedding, weighted_embedding) /
                                 (np.linalg.norm(basic_embedding) * np.linalg.norm(weighted_embedding)))

                results['analysis']['basic_vs_weighted_similarity'] = similarity
                results['analysis']['norm_ratio'] = (
                    results['strategies']['weighted']['embedding_norm'] /
                    results['strategies']['basic']['embedding_norm']
                )
                results['analysis']['text_length_ratio'] = (
                    results['strategies']['weighted']['text_length'] /
                    results['strategies']['basic']['text_length']
                )

            return results

        except Exception as e:
            logger.error(f"比较嵌入策略失败: {str(e)}")
            return {'error': str(e)}  # 降级到主嵌入
    
    def calculate_similarity_matrix(self, 
                                  embeddings1: List[List[float]], 
                                  embeddings2: List[List[float]]) -> np.ndarray:
        """
        计算嵌入向量相似度矩阵
        
        用于批量相似度计算和排序
        """
        try:
            matrix1 = np.array(embeddings1)
            matrix2 = np.array(embeddings2)
            
            # 计算余弦相似度矩阵
            # 归一化向量
            norm1 = np.linalg.norm(matrix1, axis=1, keepdims=True)
            norm2 = np.linalg.norm(matrix2, axis=1, keepdims=True)
            
            matrix1_normalized = matrix1 / (norm1 + 1e-8)
            matrix2_normalized = matrix2 / (norm2 + 1e-8)
            
            # 计算相似度矩阵
            similarity_matrix = np.dot(matrix1_normalized, matrix2_normalized.T)
            
            return similarity_matrix
            
        except Exception as e:
            logger.error(f"计算相似度矩阵失败: {str(e)}")
            return np.zeros((len(embeddings1), len(embeddings2)))
