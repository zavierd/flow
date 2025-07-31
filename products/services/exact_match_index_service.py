"""
精确匹配索引服务
为code字段提供快速、准确的精确匹配检索
"""

import logging
import json
from typing import Dict, List, Any, Optional, Set, Tuple
from collections import defaultdict
from django.core.cache import cache
from django.db import models
from django.utils import timezone

from products.models import KnowledgeEntry, KnowledgeBase

logger = logging.getLogger(__name__)


class ExactMatchIndexService:
    """
    精确匹配索引服务
    
    为code字段建立高效的精确匹配索引，支持快速查找和模糊匹配
    """
    
    def __init__(self, knowledge_base_name: str):
        self.knowledge_base_name = knowledge_base_name
        self.cache_timeout = 3600  # 1小时缓存
        
        # 索引配置
        self.index_config = {
            'code_fields': ['code', 'product_code', '产品编码', 'Code', 'PRODUCT_CODE'],
            'enable_fuzzy_match': True,
            'enable_partial_match': True,
            'enable_pattern_match': True,
            'case_sensitive': False,
            'max_cache_size': 10000
        }
        
        # 索引类型
        self.index_types = {
            'exact': {},           # 精确匹配索引 {code: [entry_ids]}
            'prefix': {},          # 前缀匹配索引 {prefix: [entry_ids]}
            'suffix': {},          # 后缀匹配索引 {suffix: [entry_ids]}
            'pattern': {},         # 模式匹配索引 {pattern: [entry_ids]}
            'normalized': {}       # 标准化匹配索引 {normalized_code: [entry_ids]}
        }
        
        # 统计信息
        self.index_stats = {
            'total_entries': 0,
            'indexed_entries': 0,
            'unique_codes': 0,
            'last_build_time': None,
            'build_duration': 0
        }
    
    def build_index(self, force_rebuild: bool = False) -> Dict[str, Any]:
        """
        构建精确匹配索引
        
        Args:
            force_rebuild: 是否强制重建索引
            
        Returns:
            构建结果统计
        """
        try:
            start_time = timezone.now()
            
            # 检查是否需要重建
            cache_key = f"exact_match_index_{self.knowledge_base_name}"
            if not force_rebuild:
                cached_index = cache.get(cache_key)
                if cached_index:
                    self.index_types = cached_index['index_types']
                    self.index_stats = cached_index['index_stats']
                    logger.info("从缓存加载精确匹配索引")
                    return self.index_stats
            
            # 重置索引
            self._reset_index()
            
            # 获取知识库
            knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)
            entries = knowledge_base.entries.all()
            
            self.index_stats['total_entries'] = entries.count()
            
            # 构建索引
            for entry in entries:
                self._index_entry(entry)
            
            # 计算统计信息
            end_time = timezone.now()
            self.index_stats['last_build_time'] = end_time.isoformat()
            self.index_stats['build_duration'] = (end_time - start_time).total_seconds()
            self.index_stats['unique_codes'] = len(self.index_types['exact'])
            
            # 缓存索引
            cache_data = {
                'index_types': self.index_types,
                'index_stats': self.index_stats
            }
            cache.set(cache_key, cache_data, self.cache_timeout)
            
            logger.info(f"精确匹配索引构建完成: {self.index_stats}")
            
            return self.index_stats
            
        except Exception as e:
            logger.error(f"构建精确匹配索引失败: {str(e)}")
            return {'error': str(e)}
    
    def exact_search(self, 
                    query: str,
                    search_types: List[str] = None,
                    max_results: int = 100) -> List[Dict[str, Any]]:
        """
        执行精确匹配搜索
        
        Args:
            query: 查询字符串
            search_types: 搜索类型列表 ['exact', 'prefix', 'suffix', 'pattern', 'normalized']
            max_results: 最大结果数量
            
        Returns:
            匹配结果列表
        """
        try:
            if not query or not query.strip():
                return []
            
            # 默认搜索类型
            if search_types is None:
                search_types = ['exact', 'normalized', 'prefix', 'pattern']
            
            # 确保索引已构建
            if not self.index_types['exact']:
                self.build_index()
            
            # 执行不同类型的搜索
            all_results = []
            
            for search_type in search_types:
                if search_type == 'exact':
                    results = self._exact_match_search(query)
                elif search_type == 'prefix':
                    results = self._prefix_match_search(query)
                elif search_type == 'suffix':
                    results = self._suffix_match_search(query)
                elif search_type == 'pattern':
                    results = self._pattern_match_search(query)
                elif search_type == 'normalized':
                    results = self._normalized_match_search(query)
                else:
                    continue
                
                # 添加搜索类型标记
                for result in results:
                    result['match_type'] = search_type
                
                all_results.extend(results)
            
            # 去重和排序
            unique_results = self._deduplicate_and_rank_results(all_results, query)
            
            # 限制结果数量
            return unique_results[:max_results]
            
        except Exception as e:
            logger.error(f"精确匹配搜索失败: {str(e)}")
            return []
    
    def _reset_index(self):
        """重置索引"""
        for index_type in self.index_types:
            self.index_types[index_type] = {}
        
        self.index_stats = {
            'total_entries': 0,
            'indexed_entries': 0,
            'unique_codes': 0,
            'last_build_time': None,
            'build_duration': 0
        }
    
    def _index_entry(self, entry: KnowledgeEntry):
        """为单个条目建立索引"""
        try:
            # 提取code字段
            codes = self._extract_codes_from_entry(entry)
            
            if not codes:
                return
            
            entry_data = {
                'id': entry.id,
                'input_pattern': entry.input_pattern,
                'output_mapping': entry.output_mapping,
                'confidence_score': entry.confidence_score or 0.0,
                'semantic_tags': entry.semantic_tags or []
            }
            
            for code in codes:
                # 1. 精确匹配索引
                self._add_to_index('exact', code, entry_data)
                
                # 2. 前缀匹配索引
                if self.index_config['enable_partial_match']:
                    for i in range(1, len(code) + 1):
                        prefix = code[:i]
                        self._add_to_index('prefix', prefix, entry_data)
                
                # 3. 后缀匹配索引
                if self.index_config['enable_partial_match']:
                    for i in range(len(code)):
                        suffix = code[i:]
                        self._add_to_index('suffix', suffix, entry_data)
                
                # 4. 模式匹配索引
                if self.index_config['enable_pattern_match']:
                    patterns = self._extract_code_patterns(code)
                    for pattern in patterns:
                        self._add_to_index('pattern', pattern, entry_data)
                
                # 5. 标准化匹配索引
                normalized_code = self._normalize_code(code)
                self._add_to_index('normalized', normalized_code, entry_data)
            
            self.index_stats['indexed_entries'] += 1
            
        except Exception as e:
            logger.warning(f"为条目 {entry.id} 建立索引失败: {str(e)}")
    
    def _extract_codes_from_entry(self, entry: KnowledgeEntry) -> List[str]:
        """从条目中提取code字段"""
        codes = []
        
        # 从输出映射中提取
        if isinstance(entry.output_mapping, dict):
            for field in self.index_config['code_fields']:
                if field in entry.output_mapping and entry.output_mapping[field]:
                    code = str(entry.output_mapping[field]).strip()
                    if code:
                        codes.append(code)
        
        # 从输入模式中提取（如果包含明显的code模式）
        if entry.input_pattern:
            potential_codes = self._extract_codes_from_text(entry.input_pattern)
            codes.extend(potential_codes)
        
        # 去重并保持顺序
        unique_codes = []
        seen = set()
        for code in codes:
            normalized = code.upper() if not self.index_config['case_sensitive'] else code
            if normalized not in seen:
                unique_codes.append(code)
                seen.add(normalized)
        
        return unique_codes
    
    def _extract_codes_from_text(self, text: str) -> List[str]:
        """从文本中提取可能的产品编码"""
        import re
        
        # 常见的产品编码模式
        patterns = [
            r'[A-Z]-[A-Z]\d+-\d+-[LR]/?[LR]?',  # N-U30-7256-L/R
            r'[A-Z]-[A-Z]\d+',                   # N-U30
            r'[A-Z]{2,}-\d+',                    # ABC-123
            r'\b[A-Z0-9]{3,}-[A-Z0-9]{2,}\b',    # 通用格式
        ]
        
        codes = []
        for pattern in patterns:
            matches = re.findall(pattern, text)
            codes.extend(matches)
        
        return codes
    
    def _extract_code_patterns(self, code: str) -> List[str]:
        """提取编码模式"""
        patterns = []
        
        # 基本模式
        if '-' in code:
            parts = code.split('-')
            # 段数模式
            patterns.append(f"segments_{len(parts)}")
            
            # 各段类型模式
            for i, part in enumerate(parts):
                if part.isdigit():
                    patterns.append(f"seg{i}_numeric")
                elif part.isalpha():
                    patterns.append(f"seg{i}_alpha")
                else:
                    patterns.append(f"seg{i}_mixed")
        
        # 特殊标识模式
        if 'L/R' in code or '/L' in code or '/R' in code:
            patterns.append("has_lr_indicator")
        
        # 长度模式
        patterns.append(f"length_{len(code)}")
        
        return patterns
    
    def _normalize_code(self, code: str) -> str:
        """标准化编码"""
        # 转换大小写
        normalized = code.upper() if not self.index_config['case_sensitive'] else code
        
        # 移除空格
        normalized = normalized.replace(' ', '')
        
        # 标准化分隔符
        normalized = normalized.replace('/', '_').replace('\\', '_')
        
        return normalized
    
    def _add_to_index(self, index_type: str, key: str, entry_data: Dict[str, Any]):
        """添加到索引"""
        if index_type not in self.index_types:
            return
        
        if key not in self.index_types[index_type]:
            self.index_types[index_type][key] = []
        
        # 避免重复添加同一条目
        entry_ids = [item['id'] for item in self.index_types[index_type][key]]
        if entry_data['id'] not in entry_ids:
            self.index_types[index_type][key].append(entry_data)
    
    def _exact_match_search(self, query: str) -> List[Dict[str, Any]]:
        """精确匹配搜索"""
        normalized_query = self._normalize_code(query)
        
        results = []
        
        # 直接匹配
        if query in self.index_types['exact']:
            for entry_data in self.index_types['exact'][query]:
                result = entry_data.copy()
                result['match_score'] = 1.0
                result['matched_code'] = query
                results.append(result)
        
        # 标准化匹配
        if normalized_query in self.index_types['exact']:
            for entry_data in self.index_types['exact'][normalized_query]:
                result = entry_data.copy()
                result['match_score'] = 0.95
                result['matched_code'] = normalized_query
                results.append(result)
        
        return results
    
    def _prefix_match_search(self, query: str) -> List[Dict[str, Any]]:
        """前缀匹配搜索"""
        results = []
        
        if query in self.index_types['prefix']:
            for entry_data in self.index_types['prefix'][query]:
                result = entry_data.copy()
                result['match_score'] = 0.8
                result['matched_code'] = query
                results.append(result)
        
        return results
    
    def _suffix_match_search(self, query: str) -> List[Dict[str, Any]]:
        """后缀匹配搜索"""
        results = []
        
        if query in self.index_types['suffix']:
            for entry_data in self.index_types['suffix'][query]:
                result = entry_data.copy()
                result['match_score'] = 0.7
                result['matched_code'] = query
                results.append(result)
        
        return results
    
    def _pattern_match_search(self, query: str) -> List[Dict[str, Any]]:
        """模式匹配搜索"""
        results = []
        
        # 提取查询的模式
        query_patterns = self._extract_code_patterns(query)
        
        for pattern in query_patterns:
            if pattern in self.index_types['pattern']:
                for entry_data in self.index_types['pattern'][pattern]:
                    result = entry_data.copy()
                    result['match_score'] = 0.6
                    result['matched_pattern'] = pattern
                    results.append(result)
        
        return results
    
    def _normalized_match_search(self, query: str) -> List[Dict[str, Any]]:
        """标准化匹配搜索"""
        results = []
        
        normalized_query = self._normalize_code(query)
        
        if normalized_query in self.index_types['normalized']:
            for entry_data in self.index_types['normalized'][normalized_query]:
                result = entry_data.copy()
                result['match_score'] = 0.9
                result['matched_code'] = normalized_query
                results.append(result)
        
        return results
    
    def _deduplicate_and_rank_results(self, 
                                    results: List[Dict[str, Any]], 
                                    query: str) -> List[Dict[str, Any]]:
        """去重和排序结果"""
        # 按条目ID去重，保留最高分数的匹配
        unique_results = {}
        
        for result in results:
            entry_id = result['id']
            if entry_id not in unique_results or result['match_score'] > unique_results[entry_id]['match_score']:
                unique_results[entry_id] = result
        
        # 转换为列表并排序
        final_results = list(unique_results.values())
        
        # 排序：匹配分数 > 置信度分数 > 条目ID
        final_results.sort(key=lambda x: (
            -x['match_score'],
            -x['confidence_score'],
            x['id']
        ))
        
        return final_results
    
    def get_index_statistics(self) -> Dict[str, Any]:
        """获取索引统计信息"""
        stats = self.index_stats.copy()
        
        # 添加索引大小信息
        for index_type, index_data in self.index_types.items():
            stats[f'{index_type}_index_size'] = len(index_data)
            if index_data:
                total_entries = sum(len(entries) for entries in index_data.values())
                stats[f'{index_type}_total_entries'] = total_entries
        
        return stats
    
    def clear_index(self):
        """清除索引"""
        self._reset_index()
        
        # 清除缓存
        cache_key = f"exact_match_index_{self.knowledge_base_name}"
        cache.delete(cache_key)
        
        logger.info("精确匹配索引已清除")
