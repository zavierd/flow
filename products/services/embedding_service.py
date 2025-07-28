"""
嵌入向量服务

提供文本向量化功能，支持多种嵌入模型
创建日期：2025-07-28
"""

import logging
import hashlib
import numpy as np
from typing import List, Dict, Any, Optional
from django.core.cache import cache
from django.conf import settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """嵌入向量服务类"""
    
    def __init__(self, model_name: str = 'text-embedding-ada-002'):
        self.model_name = model_name
        self.cache_timeout = 3600 * 24  # 24小时缓存
        
        # 根据模型选择实现
        if 'ada-002' in model_name:
            self.embedding_impl = OpenAIEmbeddingImpl()
        elif 'sentence-transformers' in model_name:
            self.embedding_impl = SentenceTransformerImpl()
        else:
            # 默认使用模拟实现
            self.embedding_impl = MockEmbeddingImpl()
    
    def generate_embedding(self, text: str) -> List[float]:
        """
        生成文本嵌入向量
        
        Args:
            text: 输入文本
            
        Returns:
            嵌入向量
        """
        if not text or not text.strip():
            return self._get_zero_vector()
        
        # 生成缓存键
        cache_key = self._generate_cache_key(text)
        
        # 暂时禁用缓存以避免Redis连接问题
        # cached_embedding = cache.get(cache_key)
        # if cached_embedding is not None:
        #     return cached_embedding
        
        try:
            # 生成嵌入向量
            embedding = self.embedding_impl.embed_text(text)
            
            # 暂时禁用缓存
            # cache.set(cache_key, embedding, timeout=self.cache_timeout)
            
            return embedding
            
        except Exception as e:
            logger.error(f"生成嵌入向量失败: {str(e)}")
            return self._get_zero_vector()
    
    def generate_batch_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        批量生成嵌入向量
        
        Args:
            texts: 文本列表
            
        Returns:
            嵌入向量列表
        """
        embeddings = []
        
        # 暂时禁用缓存
        # cache_keys = [self._generate_cache_key(text) for text in texts]
        # cached_embeddings = cache.get_many(cache_keys)
        cached_embeddings = {}
        
        texts_to_embed = []
        indices_to_embed = []
        
        for i, (text, cache_key) in enumerate(zip(texts, cache_keys)):
            if cache_key in cached_embeddings:
                embeddings.append(cached_embeddings[cache_key])
            else:
                embeddings.append(None)  # 占位符
                texts_to_embed.append(text)
                indices_to_embed.append(i)
        
        # 批量生成未缓存的向量
        if texts_to_embed:
            try:
                new_embeddings = self.embedding_impl.embed_batch(texts_to_embed)
                
                # 更新结果和缓存
                cache_data = {}
                for idx, embedding in zip(indices_to_embed, new_embeddings):
                    embeddings[idx] = embedding
                    cache_key = cache_keys[idx]
                    cache_data[cache_key] = embedding
                
                # 暂时禁用缓存
                # cache.set_many(cache_data, timeout=self.cache_timeout)
                
            except Exception as e:
                logger.error(f"批量生成嵌入向量失败: {str(e)}")
                # 用零向量填充失败的位置
                for idx in indices_to_embed:
                    if embeddings[idx] is None:
                        embeddings[idx] = self._get_zero_vector()
        
        return embeddings
    
    def _generate_cache_key(self, text: str) -> str:
        """生成缓存键"""
        text_hash = hashlib.md5(text.encode('utf-8')).hexdigest()
        return f"embedding_{self.model_name}_{text_hash}"
    
    def _get_zero_vector(self) -> List[float]:
        """获取零向量"""
        # 根据模型返回相应维度的零向量
        if 'ada-002' in self.model_name:
            return [0.0] * 1536  # OpenAI ada-002 维度
        else:
            return [0.0] * 768   # 默认维度


class EmbeddingImpl:
    """嵌入实现基类"""
    
    def embed_text(self, text: str) -> List[float]:
        """嵌入单个文本"""
        raise NotImplementedError
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """批量嵌入文本"""
        return [self.embed_text(text) for text in texts]


class OpenAIEmbeddingImpl(EmbeddingImpl):
    """OpenAI嵌入实现"""
    
    def __init__(self):
        self.api_key = getattr(settings, 'OPENAI_API_KEY', None)
        if not self.api_key:
            logger.warning("OpenAI API密钥未配置，将使用模拟实现")
            self.use_mock = True
        else:
            self.use_mock = False
    
    def embed_text(self, text: str) -> List[float]:
        """使用OpenAI API生成嵌入向量"""
        if self.use_mock:
            return MockEmbeddingImpl().embed_text(text)
        
        try:
            import openai
            
            openai.api_key = self.api_key
            
            response = openai.Embedding.create(
                model="text-embedding-ada-002",
                input=text
            )
            
            return response['data'][0]['embedding']
            
        except ImportError:
            logger.error("OpenAI库未安装，请运行: pip install openai")
            return MockEmbeddingImpl().embed_text(text)
        except Exception as e:
            logger.error(f"OpenAI嵌入失败: {str(e)}")
            return MockEmbeddingImpl().embed_text(text)
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """批量生成嵌入向量"""
        if self.use_mock:
            return MockEmbeddingImpl().embed_batch(texts)
        
        try:
            import openai
            
            openai.api_key = self.api_key
            
            response = openai.Embedding.create(
                model="text-embedding-ada-002",
                input=texts
            )
            
            return [item['embedding'] for item in response['data']]
            
        except Exception as e:
            logger.error(f"OpenAI批量嵌入失败: {str(e)}")
            return MockEmbeddingImpl().embed_batch(texts)


class SentenceTransformerImpl(EmbeddingImpl):
    """Sentence Transformers嵌入实现"""
    
    def __init__(self, model_name: str = 'all-MiniLM-L6-v2'):
        self.model_name = model_name
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """加载模型"""
        try:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(self.model_name)
            logger.info(f"加载Sentence Transformer模型: {self.model_name}")
        except ImportError:
            logger.error("sentence-transformers库未安装，请运行: pip install sentence-transformers")
            self.model = None
        except Exception as e:
            logger.error(f"加载Sentence Transformer模型失败: {str(e)}")
            self.model = None
    
    def embed_text(self, text: str) -> List[float]:
        """生成嵌入向量"""
        if self.model is None:
            return MockEmbeddingImpl().embed_text(text)
        
        try:
            embedding = self.model.encode(text)
            return embedding.tolist()
        except Exception as e:
            logger.error(f"Sentence Transformer嵌入失败: {str(e)}")
            return MockEmbeddingImpl().embed_text(text)
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """批量生成嵌入向量"""
        if self.model is None:
            return MockEmbeddingImpl().embed_batch(texts)
        
        try:
            embeddings = self.model.encode(texts)
            return embeddings.tolist()
        except Exception as e:
            logger.error(f"Sentence Transformer批量嵌入失败: {str(e)}")
            return MockEmbeddingImpl().embed_batch(texts)


class MockEmbeddingImpl(EmbeddingImpl):
    """模拟嵌入实现 - 用于开发和测试"""
    
    def __init__(self, dimension: int = 768):
        self.dimension = dimension
        np.random.seed(42)  # 固定种子，确保结果可重现
    
    def embed_text(self, text: str) -> List[float]:
        """生成模拟嵌入向量"""
        # 基于文本内容生成确定性的向量
        text_hash = hashlib.md5(text.encode('utf-8')).hexdigest()
        
        # 使用哈希值作为随机种子
        seed = int(text_hash[:8], 16)
        np.random.seed(seed)
        
        # 生成随机向量并归一化
        vector = np.random.normal(0, 1, self.dimension)
        vector = vector / np.linalg.norm(vector)
        
        return vector.tolist()
    
    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """批量生成模拟嵌入向量"""
        return [self.embed_text(text) for text in texts]


class EmbeddingUtils:
    """嵌入向量工具类"""
    
    @staticmethod
    def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
        """计算余弦相似度"""
        try:
            v1 = np.array(vec1)
            v2 = np.array(vec2)
            
            dot_product = np.dot(v1, v2)
            norm_v1 = np.linalg.norm(v1)
            norm_v2 = np.linalg.norm(v2)
            
            if norm_v1 == 0 or norm_v2 == 0:
                return 0.0
            
            similarity = dot_product / (norm_v1 * norm_v2)
            return float(similarity)
            
        except Exception as e:
            logger.error(f"计算余弦相似度失败: {str(e)}")
            return 0.0
    
    @staticmethod
    def euclidean_distance(vec1: List[float], vec2: List[float]) -> float:
        """计算欧几里得距离"""
        try:
            v1 = np.array(vec1)
            v2 = np.array(vec2)
            
            distance = np.linalg.norm(v1 - v2)
            return float(distance)
            
        except Exception as e:
            logger.error(f"计算欧几里得距离失败: {str(e)}")
            return float('inf')
    
    @staticmethod
    def normalize_vector(vector: List[float]) -> List[float]:
        """归一化向量"""
        try:
            v = np.array(vector)
            norm = np.linalg.norm(v)
            
            if norm == 0:
                return vector
            
            normalized = v / norm
            return normalized.tolist()
            
        except Exception as e:
            logger.error(f"向量归一化失败: {str(e)}")
            return vector
