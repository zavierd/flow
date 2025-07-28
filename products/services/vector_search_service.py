"""
向量搜索服务

提供高效的向量相似度搜索功能
创建日期：2025-07-28
"""

import logging
import numpy as np
from typing import List, Dict, Any, Tuple, Optional
from django.core.cache import cache
from django.db.models import Q

logger = logging.getLogger(__name__)


class VectorSearchService:
    """向量搜索服务类"""
    
    def __init__(self):
        self.cache_timeout = 1800  # 30分钟缓存
    
    def search_similar_vectors(self, 
                             query_vector: List[float],
                             vector_data: List[Dict[str, Any]],
                             top_k: int = 10,
                             similarity_threshold: float = 0.5) -> List[Dict[str, Any]]:
        """
        搜索相似向量
        
        Args:
            query_vector: 查询向量
            vector_data: 向量数据列表，每个元素包含id和vector
            top_k: 返回结果数量
            similarity_threshold: 相似度阈值
            
        Returns:
            相似度搜索结果
        """
        try:
            results = []
            
            for item in vector_data:
                try:
                    vector = item.get('vector', [])
                    if not vector:
                        continue
                    
                    # 计算相似度
                    similarity = self.cosine_similarity(query_vector, vector)
                    
                    if similarity >= similarity_threshold:
                        result = {
                            'id': item.get('id'),
                            'similarity': similarity,
                            'data': item
                        }
                        results.append(result)
                        
                except Exception as e:
                    logger.error(f"处理向量数据失败: {item.get('id', 'unknown')}, 错误: {str(e)}")
            
            # 按相似度排序
            results.sort(key=lambda x: x['similarity'], reverse=True)
            
            return results[:top_k]
            
        except Exception as e:
            logger.error(f"向量搜索失败: {str(e)}")
            return []
    
    def cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        计算余弦相似度
        
        Args:
            vec1: 向量1
            vec2: 向量2
            
        Returns:
            余弦相似度值 (-1 到 1)
        """
        try:
            if not vec1 or not vec2:
                return 0.0
            
            # 转换为numpy数组
            v1 = np.array(vec1, dtype=np.float32)
            v2 = np.array(vec2, dtype=np.float32)
            
            # 检查维度
            if len(v1) != len(v2):
                logger.warning(f"向量维度不匹配: {len(v1)} vs {len(v2)}")
                return 0.0
            
            # 计算点积
            dot_product = np.dot(v1, v2)
            
            # 计算向量的模长
            norm_v1 = np.linalg.norm(v1)
            norm_v2 = np.linalg.norm(v2)
            
            # 避免除零
            if np.allclose(norm_v1, 0) or np.allclose(norm_v2, 0):
                return 0.0
            
            # 计算余弦相似度
            similarity = dot_product / (norm_v1 * norm_v2)
            
            # 确保结果在有效范围内
            similarity = np.clip(similarity, -1.0, 1.0)
            
            return float(similarity)
            
        except Exception as e:
            logger.error(f"计算余弦相似度失败: {str(e)}")
            return 0.0
    
    def euclidean_distance(self, vec1: List[float], vec2: List[float]) -> float:
        """
        计算欧几里得距离
        
        Args:
            vec1: 向量1
            vec2: 向量2
            
        Returns:
            欧几里得距离
        """
        try:
            if not vec1 or not vec2:
                return float('inf')
            
            v1 = np.array(vec1, dtype=np.float32)
            v2 = np.array(vec2, dtype=np.float32)
            
            if len(v1) != len(v2):
                return float('inf')
            
            distance = np.linalg.norm(v1 - v2)
            return float(distance)
            
        except Exception as e:
            logger.error(f"计算欧几里得距离失败: {str(e)}")
            return float('inf')
    
    def manhattan_distance(self, vec1: List[float], vec2: List[float]) -> float:
        """
        计算曼哈顿距离
        
        Args:
            vec1: 向量1
            vec2: 向量2
            
        Returns:
            曼哈顿距离
        """
        try:
            if not vec1 or not vec2:
                return float('inf')
            
            v1 = np.array(vec1, dtype=np.float32)
            v2 = np.array(vec2, dtype=np.float32)
            
            if len(v1) != len(v2):
                return float('inf')
            
            distance = np.sum(np.abs(v1 - v2))
            return float(distance)
            
        except Exception as e:
            logger.error(f"计算曼哈顿距离失败: {str(e)}")
            return float('inf')
    
    def find_nearest_neighbors(self, 
                             query_vector: List[float],
                             candidate_vectors: List[Tuple[Any, List[float]]],
                             k: int = 5,
                             metric: str = 'cosine') -> List[Tuple[Any, float]]:
        """
        查找最近邻
        
        Args:
            query_vector: 查询向量
            candidate_vectors: 候选向量列表，格式为 (id, vector)
            k: 返回的邻居数量
            metric: 距离度量方式 ('cosine', 'euclidean', 'manhattan')
            
        Returns:
            最近邻列表，格式为 (id, distance/similarity)
        """
        try:
            results = []
            
            for item_id, vector in candidate_vectors:
                if metric == 'cosine':
                    score = self.cosine_similarity(query_vector, vector)
                    results.append((item_id, score))
                elif metric == 'euclidean':
                    score = self.euclidean_distance(query_vector, vector)
                    results.append((item_id, score))
                elif metric == 'manhattan':
                    score = self.manhattan_distance(query_vector, vector)
                    results.append((item_id, score))
                else:
                    logger.error(f"不支持的距离度量: {metric}")
                    continue
            
            # 排序
            if metric == 'cosine':
                # 余弦相似度：越大越好
                results.sort(key=lambda x: x[1], reverse=True)
            else:
                # 距离：越小越好
                results.sort(key=lambda x: x[1])
            
            return results[:k]
            
        except Exception as e:
            logger.error(f"查找最近邻失败: {str(e)}")
            return []
    
    def batch_similarity_search(self, 
                               query_vectors: List[List[float]],
                               target_vectors: List[List[float]],
                               top_k: int = 5) -> List[List[Tuple[int, float]]]:
        """
        批量相似度搜索
        
        Args:
            query_vectors: 查询向量列表
            target_vectors: 目标向量列表
            top_k: 每个查询返回的结果数量
            
        Returns:
            批量搜索结果
        """
        try:
            batch_results = []
            
            for query_vector in query_vectors:
                # 计算与所有目标向量的相似度
                similarities = []
                for i, target_vector in enumerate(target_vectors):
                    similarity = self.cosine_similarity(query_vector, target_vector)
                    similarities.append((i, similarity))
                
                # 排序并取前k个
                similarities.sort(key=lambda x: x[1], reverse=True)
                batch_results.append(similarities[:top_k])
            
            return batch_results
            
        except Exception as e:
            logger.error(f"批量相似度搜索失败: {str(e)}")
            return []
    
    def cluster_vectors(self, 
                       vectors: List[List[float]],
                       n_clusters: int = 5,
                       max_iterations: int = 100) -> Dict[str, Any]:
        """
        向量聚类 (简单的K-means实现)
        
        Args:
            vectors: 向量列表
            n_clusters: 聚类数量
            max_iterations: 最大迭代次数
            
        Returns:
            聚类结果
        """
        try:
            if len(vectors) < n_clusters:
                logger.warning(f"向量数量({len(vectors)})少于聚类数量({n_clusters})")
                return {'clusters': [], 'centroids': []}
            
            # 转换为numpy数组
            data = np.array(vectors, dtype=np.float32)
            n_samples, n_features = data.shape
            
            # 随机初始化聚类中心
            np.random.seed(42)
            centroids = data[np.random.choice(n_samples, n_clusters, replace=False)]
            
            for iteration in range(max_iterations):
                # 分配每个点到最近的聚类中心
                distances = np.sqrt(((data - centroids[:, np.newaxis])**2).sum(axis=2))
                labels = np.argmin(distances, axis=0)
                
                # 更新聚类中心
                new_centroids = np.array([data[labels == i].mean(axis=0) for i in range(n_clusters)])
                
                # 检查收敛
                if np.allclose(centroids, new_centroids):
                    break
                
                centroids = new_centroids
            
            # 组织结果
            clusters = [[] for _ in range(n_clusters)]
            for i, label in enumerate(labels):
                clusters[label].append(i)
            
            return {
                'clusters': clusters,
                'centroids': centroids.tolist(),
                'labels': labels.tolist(),
                'iterations': iteration + 1
            }
            
        except Exception as e:
            logger.error(f"向量聚类失败: {str(e)}")
            return {'clusters': [], 'centroids': []}
    
    def vector_statistics(self, vectors: List[List[float]]) -> Dict[str, Any]:
        """
        计算向量统计信息
        
        Args:
            vectors: 向量列表
            
        Returns:
            统计信息
        """
        try:
            if not vectors:
                return {}
            
            data = np.array(vectors, dtype=np.float32)
            
            stats = {
                'count': len(vectors),
                'dimension': data.shape[1] if len(data.shape) > 1 else 0,
                'mean_norm': float(np.mean(np.linalg.norm(data, axis=1))),
                'std_norm': float(np.std(np.linalg.norm(data, axis=1))),
                'min_norm': float(np.min(np.linalg.norm(data, axis=1))),
                'max_norm': float(np.max(np.linalg.norm(data, axis=1))),
            }
            
            # 计算向量间的平均相似度
            if len(vectors) > 1:
                similarities = []
                for i in range(min(100, len(vectors))):  # 最多采样100个向量
                    for j in range(i + 1, min(100, len(vectors))):
                        sim = self.cosine_similarity(vectors[i], vectors[j])
                        similarities.append(sim)
                
                if similarities:
                    stats['mean_similarity'] = float(np.mean(similarities))
                    stats['std_similarity'] = float(np.std(similarities))
            
            return stats
            
        except Exception as e:
            logger.error(f"计算向量统计信息失败: {str(e)}")
            return {}


class VectorIndex:
    """向量索引类 - 用于快速向量检索"""
    
    def __init__(self, dimension: int):
        self.dimension = dimension
        self.vectors = []
        self.metadata = []
        self.built = False
    
    def add_vector(self, vector: List[float], metadata: Any = None):
        """添加向量到索引"""
        if len(vector) != self.dimension:
            raise ValueError(f"向量维度不匹配: 期望{self.dimension}, 实际{len(vector)}")
        
        self.vectors.append(vector)
        self.metadata.append(metadata)
        self.built = False
    
    def build_index(self):
        """构建索引"""
        # 简单实现：将向量转换为numpy数组
        self.vector_array = np.array(self.vectors, dtype=np.float32)
        self.built = True
        logger.info(f"构建向量索引完成: {len(self.vectors)} 个向量")
    
    def search(self, query_vector: List[float], top_k: int = 10) -> List[Tuple[int, float, Any]]:
        """搜索最相似的向量"""
        if not self.built:
            self.build_index()
        
        if len(query_vector) != self.dimension:
            raise ValueError(f"查询向量维度不匹配: 期望{self.dimension}, 实际{len(query_vector)}")
        
        query_array = np.array(query_vector, dtype=np.float32)
        
        # 计算所有向量的相似度
        similarities = np.dot(self.vector_array, query_array) / (
            np.linalg.norm(self.vector_array, axis=1) * np.linalg.norm(query_array)
        )
        
        # 获取top_k个最相似的
        top_indices = np.argsort(similarities)[::-1][:top_k]
        
        results = []
        for idx in top_indices:
            results.append((int(idx), float(similarities[idx]), self.metadata[idx]))
        
        return results
    
    def size(self) -> int:
        """返回索引中向量的数量"""
        return len(self.vectors)
