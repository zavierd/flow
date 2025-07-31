"""
优化的语义相似度索引服务
提供高性能的向量相似度搜索和索引优化
"""

import logging
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from django.core.cache import cache
from django.db import models
from django.utils import timezone

# 尝试导入FAISS，如果失败则使用基础实现
try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("FAISS不可用，将使用基础向量搜索实现")

from products.models import KnowledgeEntry, KnowledgeBase

logger = logging.getLogger(__name__)


class OptimizedSemanticIndexService:
    """
    优化的语义相似度索引服务
    
    使用FAISS库实现高性能向量相似度搜索
    """
    
    def __init__(self, knowledge_base_name: str):
        self.knowledge_base_name = knowledge_base_name
        self.cache_timeout = 3600  # 1小时缓存
        
        # 索引配置
        self.index_config = {
            'vector_dimension': 768,      # 向量维度
            'index_type': 'IVF',          # 索引类型: Flat, IVF, HNSW
            'nlist': 100,                 # IVF聚类数量
            'nprobe': 10,                 # 搜索时的聚类数量
            'metric': 'cosine',           # 距离度量: cosine, l2, ip
            'enable_gpu': False,          # 是否启用GPU加速
            'batch_size': 1000            # 批处理大小
        }
        
        # 索引存储
        if FAISS_AVAILABLE:
            self.faiss_index = None
        else:
            self.basic_vectors = []       # 基础向量存储
            self.basic_index = None       # 基础索引

        self.entry_id_mapping = {}    # 向量索引到条目ID的映射
        self.id_to_vector_mapping = {}  # 条目ID到向量索引的映射
        
        # 多方面索引
        self.aspect_indexes = {
            'code_focused': None,
            'description_focused': None,
            'specification_focused': None,
            'brand_focused': None,
            'complete': None
        }
        
        # 统计信息
        self.index_stats = {
            'total_vectors': 0,
            'indexed_entries': 0,
            'vector_dimension': 0,
            'index_type': '',
            'build_time': 0,
            'last_build_time': None,
            'search_performance': {
                'avg_search_time': 0.0,
                'total_searches': 0
            }
        }
    
    def build_semantic_index(self, 
                           force_rebuild: bool = False,
                           use_multi_aspect: bool = True) -> Dict[str, Any]:
        """
        构建语义相似度索引
        
        Args:
            force_rebuild: 是否强制重建索引
            use_multi_aspect: 是否构建多方面索引
            
        Returns:
            构建结果统计
        """
        try:
            start_time = timezone.now()
            
            # 检查缓存
            cache_key = f"semantic_index_{self.knowledge_base_name}"
            if not force_rebuild:
                cached_data = cache.get(cache_key)
                if cached_data:
                    self._load_from_cache(cached_data)
                    logger.info("从缓存加载语义索引")
                    return self.index_stats
            
            # 获取知识库条目
            knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)
            entries = knowledge_base.entries.exclude(embedding_vector__isnull=True)
            
            if entries.count() == 0:
                logger.warning("没有找到包含嵌入向量的条目")
                return {'error': '没有可用的嵌入向量'}
            
            # 构建主索引
            if FAISS_AVAILABLE:
                self._build_faiss_index(entries)
            else:
                self._build_basic_index(entries)
            
            # 构建多方面索引
            if use_multi_aspect:
                self._build_multi_aspect_indexes(entries)
            
            # 计算统计信息
            end_time = timezone.now()
            self.index_stats['build_time'] = (end_time - start_time).total_seconds()
            self.index_stats['last_build_time'] = end_time.isoformat()
            self.index_stats['indexed_entries'] = len(self.entry_id_mapping)
            
            # 缓存索引
            self._save_to_cache(cache_key)
            
            logger.info(f"语义索引构建完成: {self.index_stats}")
            
            return self.index_stats
            
        except Exception as e:
            logger.error(f"构建语义索引失败: {str(e)}")
            return {'error': str(e)}
    
    def semantic_search(self, 
                       query_vector: List[float],
                       top_k: int = 10,
                       aspect: str = 'complete',
                       min_similarity: float = 0.3) -> List[Dict[str, Any]]:
        """
        执行语义相似度搜索
        
        Args:
            query_vector: 查询向量
            top_k: 返回结果数量
            aspect: 搜索方面 ('complete', 'code_focused', 'description_focused', etc.)
            min_similarity: 最小相似度阈值
            
        Returns:
            相似度搜索结果
        """
        try:
            search_start_time = timezone.now()
            
            # 执行搜索
            if FAISS_AVAILABLE:
                results = self._faiss_search(query_vector, top_k, aspect, min_similarity)
            else:
                results = self._basic_search(query_vector, top_k, aspect, min_similarity)

            # 更新搜索性能统计
            search_time = (timezone.now() - search_start_time).total_seconds()
            self._update_search_stats(search_time)

            logger.debug(f"语义搜索返回 {len(results)} 个结果，耗时 {search_time:.3f}s")

            return results
            
        except Exception as e:
            logger.error(f"语义搜索失败: {str(e)}")
            return []
    
    def batch_semantic_search(self, 
                            query_vectors: List[List[float]],
                            top_k: int = 10,
                            aspect: str = 'complete') -> List[List[Dict[str, Any]]]:
        """
        批量语义搜索
        
        Args:
            query_vectors: 查询向量列表
            top_k: 每个查询返回的结果数量
            aspect: 搜索方面
            
        Returns:
            批量搜索结果
        """
        try:
            # 批量搜索实现
            batch_results = []
            for query_vector in query_vectors:
                results = self.semantic_search(query_vector, top_k, aspect)
                batch_results.append(results)

            return batch_results
            
        except Exception as e:
            logger.error(f"批量语义搜索失败: {str(e)}")
            return [[] for _ in query_vectors]
    
    def _build_basic_index(self, entries):
        """构建基础语义索引（不使用FAISS）"""
        try:
            # 收集向量和映射
            vectors = []
            entry_mapping = {}
            id_mapping = {}

            for i, entry in enumerate(entries):
                if entry.embedding_vector and len(entry.embedding_vector) > 0:
                    vectors.append(entry.embedding_vector)
                    entry_mapping[i] = entry.id
                    id_mapping[entry.id] = i

            if not vectors:
                raise ValueError("没有有效的嵌入向量")

            # 转换为numpy数组
            vector_array = np.array(vectors, dtype=np.float32)
            dimension = vector_array.shape[1]

            # 标准化向量（用于余弦相似度）
            if self.index_config['metric'] == 'cosine':
                norms = np.linalg.norm(vector_array, axis=1, keepdims=True)
                vector_array = vector_array / (norms + 1e-8)  # 避免除零

            # 保存基础索引
            self.basic_vectors = vector_array
            self.basic_index = True
            self.entry_id_mapping = entry_mapping
            self.id_to_vector_mapping = id_mapping

            # 更新统计信息
            self.index_stats['total_vectors'] = len(vectors)
            self.index_stats['vector_dimension'] = dimension
            self.index_stats['index_type'] = 'Basic'

            logger.info(f"构建基础语义索引: {len(vectors)} 个向量, 维度 {dimension}")

        except Exception as e:
            logger.error(f"构建基础语义索引失败: {str(e)}")
            raise

    def _build_faiss_index(self, entries):
        """构建FAISS语义索引"""
        try:
            # 收集向量和映射
            vectors = []
            entry_mapping = {}
            id_mapping = {}
            
            for i, entry in enumerate(entries):
                if entry.embedding_vector and len(entry.embedding_vector) > 0:
                    vectors.append(entry.embedding_vector)
                    entry_mapping[i] = entry.id
                    id_mapping[entry.id] = i
            
            if not vectors:
                raise ValueError("没有有效的嵌入向量")
            
            # 转换为numpy数组
            vector_array = np.array(vectors, dtype=np.float32)
            dimension = vector_array.shape[1]
            
            # 创建FAISS索引
            if self.index_config['index_type'] == 'Flat':
                if self.index_config['metric'] == 'cosine':
                    index = faiss.IndexFlatIP(dimension)  # 内积索引用于余弦相似度
                else:
                    index = faiss.IndexFlatL2(dimension)  # L2距离索引
            elif self.index_config['index_type'] == 'IVF':
                # 创建量化器
                quantizer = faiss.IndexFlatL2(dimension)
                # 创建IVF索引
                index = faiss.IndexIVFFlat(quantizer, dimension, self.index_config['nlist'])
                index.nprobe = self.index_config['nprobe']
            else:
                # 默认使用Flat索引
                index = faiss.IndexFlatL2(dimension)
            
            # 标准化向量（用于余弦相似度）
            if self.index_config['metric'] == 'cosine':
                faiss.normalize_L2(vector_array)
            
            # 训练索引（IVF需要）
            if self.index_config['index_type'] == 'IVF':
                index.train(vector_array)
            
            # 添加向量到索引
            index.add(vector_array)
            
            # 保存索引和映射
            self.faiss_index = index
            self.entry_id_mapping = entry_mapping
            self.id_to_vector_mapping = id_mapping
            
            # 更新统计信息
            self.index_stats['total_vectors'] = len(vectors)
            self.index_stats['vector_dimension'] = dimension
            self.index_stats['index_type'] = self.index_config['index_type']
            
            logger.info(f"构建主语义索引: {len(vectors)} 个向量, 维度 {dimension}")
            
        except Exception as e:
            logger.error(f"构建主语义索引失败: {str(e)}")
            raise
    
    def _build_multi_aspect_indexes(self, entries):
        """构建多方面索引"""
        try:
            # 这里可以根据不同方面的嵌入向量构建专门的索引
            # 目前使用主索引作为所有方面的索引
            for aspect in self.aspect_indexes:
                if FAISS_AVAILABLE:
                    self.aspect_indexes[aspect] = {
                        'index': self.faiss_index,
                        'mapping': self.entry_id_mapping
                    }
                else:
                    self.aspect_indexes[aspect] = {
                        'index': self.basic_index,
                        'mapping': self.entry_id_mapping
                    }

            logger.info("构建多方面索引完成")

        except Exception as e:
            logger.error(f"构建多方面索引失败: {str(e)}")

    def _basic_search(self, query_vector: List[float], top_k: int, aspect: str, min_similarity: float) -> List[Dict[str, Any]]:
        """基础向量搜索实现"""
        try:
            if self.basic_index is None or len(self.basic_vectors) == 0:
                return []

            # 准备查询向量
            query_array = np.array([query_vector], dtype=np.float32)

            # 标准化查询向量
            if self.index_config['metric'] == 'cosine':
                query_norm = np.linalg.norm(query_array)
                if query_norm > 0:
                    query_array = query_array / query_norm

            # 计算相似度
            if self.index_config['metric'] == 'cosine':
                similarities = np.dot(self.basic_vectors, query_array.T).flatten()
            else:  # L2距离
                distances = np.linalg.norm(self.basic_vectors - query_array, axis=1)
                similarities = 1.0 / (1.0 + distances)  # 转换为相似度

            # 获取top_k结果
            top_indices = np.argsort(similarities)[::-1][:top_k * 2]

            # 处理结果
            results = []
            for idx in top_indices:
                similarity_score = float(similarities[idx])

                # 过滤低相似度结果
                if similarity_score < min_similarity:
                    continue

                # 获取条目信息
                if idx in self.entry_id_mapping:
                    entry_info = self._get_entry_info(self.entry_id_mapping[idx])
                    if entry_info:
                        entry_info['similarity'] = similarity_score
                        entry_info['aspect'] = aspect
                        results.append(entry_info)

            return results[:top_k]

        except Exception as e:
            logger.error(f"基础向量搜索失败: {str(e)}")
            return []

    def _faiss_search(self, query_vector: List[float], top_k: int, aspect: str, min_similarity: float) -> List[Dict[str, Any]]:
        """FAISS向量搜索实现"""
        try:
            # 选择索引
            if aspect in self.aspect_indexes and self.aspect_indexes[aspect] is not None:
                index = self.aspect_indexes[aspect]['index']
                mapping = self.aspect_indexes[aspect]['mapping']
            else:
                index = self.faiss_index
                mapping = self.entry_id_mapping

            if index is None:
                return []

            # 准备查询向量
            query_array = np.array([query_vector], dtype=np.float32)

            # 标准化向量（用于余弦相似度）
            if self.index_config['metric'] == 'cosine':
                faiss.normalize_L2(query_array)

            # 执行搜索
            similarities, indices = index.search(query_array, top_k * 2)

            # 处理结果
            results = []
            for i, (similarity, idx) in enumerate(zip(similarities[0], indices[0])):
                if idx == -1:  # FAISS返回-1表示无效结果
                    continue

                # 转换相似度
                if self.index_config['metric'] == 'cosine':
                    similarity_score = float(similarity)
                elif self.index_config['metric'] == 'l2':
                    similarity_score = 1.0 / (1.0 + float(similarity))
                else:
                    similarity_score = float(similarity)

                # 过滤低相似度结果
                if similarity_score < min_similarity:
                    continue

                # 获取条目信息
                if idx in mapping:
                    entry_info = self._get_entry_info(mapping[idx])
                    if entry_info:
                        entry_info['similarity'] = similarity_score
                        entry_info['aspect'] = aspect
                        results.append(entry_info)

            return results[:top_k]

        except Exception as e:
            logger.error(f"FAISS向量搜索失败: {str(e)}")
            return []
            
        except Exception as e:
            logger.error(f"构建多方面索引失败: {str(e)}")
    
    def _get_entry_info(self, entry_id: int) -> Optional[Dict[str, Any]]:
        """获取条目信息"""
        try:
            knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)
            entry = knowledge_base.entries.get(id=entry_id)
            
            return {
                'id': entry.id,
                'input_pattern': entry.input_pattern,
                'output_mapping': entry.output_mapping,
                'confidence_score': entry.confidence_score or 0.0,
                'semantic_tags': entry.semantic_tags or []
            }
            
        except Exception as e:
            logger.warning(f"获取条目 {entry_id} 信息失败: {str(e)}")
            return None
    
    def _update_search_stats(self, search_time: float):
        """更新搜索性能统计"""
        try:
            stats = self.index_stats['search_performance']
            total_searches = stats['total_searches']
            avg_time = stats['avg_search_time']
            
            # 计算新的平均搜索时间
            new_total = total_searches + 1
            new_avg = (avg_time * total_searches + search_time) / new_total
            
            stats['total_searches'] = new_total
            stats['avg_search_time'] = new_avg
            
        except Exception as e:
            logger.warning(f"更新搜索统计失败: {str(e)}")
    
    def _save_to_cache(self, cache_key: str):
        """保存索引到缓存"""
        try:
            # 注意：FAISS索引不能直接序列化到缓存
            # 这里只缓存统计信息和映射
            cache_data = {
                'index_stats': self.index_stats,
                'entry_id_mapping': self.entry_id_mapping,
                'id_to_vector_mapping': self.id_to_vector_mapping,
                'index_config': self.index_config
            }
            cache.set(cache_key, cache_data, self.cache_timeout)
            
        except Exception as e:
            logger.warning(f"保存索引到缓存失败: {str(e)}")
    
    def _load_from_cache(self, cached_data: Dict[str, Any]):
        """从缓存加载索引"""
        try:
            self.index_stats = cached_data.get('index_stats', {})
            self.entry_id_mapping = cached_data.get('entry_id_mapping', {})
            self.id_to_vector_mapping = cached_data.get('id_to_vector_mapping', {})
            self.index_config.update(cached_data.get('index_config', {}))
            
            # 注意：FAISS索引需要重新构建
            # 这里只是加载了映射信息
            
        except Exception as e:
            logger.warning(f"从缓存加载索引失败: {str(e)}")
    
    def get_index_statistics(self) -> Dict[str, Any]:
        """获取索引统计信息"""
        stats = self.index_stats.copy()
        
        # 添加索引状态信息
        if FAISS_AVAILABLE:
            stats['index_ready'] = self.faiss_index is not None
        else:
            stats['index_ready'] = self.basic_index is not None
        stats['mapping_size'] = len(self.entry_id_mapping)
        stats['faiss_available'] = FAISS_AVAILABLE
        
        # 添加配置信息
        stats['configuration'] = self.index_config.copy()
        
        return stats
    
    def clear_index(self):
        """清除索引"""
        if FAISS_AVAILABLE:
            self.faiss_index = None
        else:
            self.basic_vectors = []
            self.basic_index = None

        self.entry_id_mapping = {}
        self.id_to_vector_mapping = {}

        for aspect in self.aspect_indexes:
            self.aspect_indexes[aspect] = None

        # 清除缓存
        cache_key = f"semantic_index_{self.knowledge_base_name}"
        cache.delete(cache_key)

        logger.info("语义索引已清除")
