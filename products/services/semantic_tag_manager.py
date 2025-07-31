"""
语义标签管理服务
管理和优化语义标签的生成、分类和检索
"""

import logging
from typing import Dict, List, Set, Any, Optional, Tuple
from collections import defaultdict, Counter
from django.db import models
from django.core.cache import cache

from products.models import KnowledgeEntry, KnowledgeBase

logger = logging.getLogger(__name__)


class SemanticTagManager:
    """
    语义标签管理器
    
    提供语义标签的智能管理、分析和优化功能
    """
    
    def __init__(self, knowledge_base_name: str):
        self.knowledge_base_name = knowledge_base_name
        self.cache_timeout = 3600  # 1小时缓存
        
        # 标签权重配置
        self.tag_weights = {
            'product_type': 1.0,      # 产品类型权重最高
            'brand_series': 0.9,      # 品牌系列权重较高
            'code_pattern': 0.8,      # 编码模式权重较高
            'dimensions': 0.7,        # 尺寸维度权重中等
            'features': 0.6,          # 功能特征权重中等
            'data_quality': 0.3       # 数据质量权重较低
        }
        
        # 标签分类映射
        self.tag_category_mapping = {
            '底柜类型': 'product_type',
            '墙柜类型': 'product_type', 
            '高柜类型': 'product_type',
            '单门设计': 'product_type',
            '双门设计': 'product_type',
            '品牌_': 'brand_series',
            '系列_': 'brand_series',
            'ROYANA品牌': 'brand_series',
            'NOVO系列': 'brand_series',
            'LUNA系列': 'brand_series',
            '编码_': 'code_pattern',
            '标准编码格式': 'code_pattern',
            '包含数字编码': 'code_pattern',
            '窄宽度': 'dimensions',
            '标准宽度': 'dimensions',
            '宽幅设计': 'dimensions',
            '低高度': 'dimensions',
            '标准高度': 'dimensions',
            '高身设计': 'dimensions',
            '带抽屉': 'features',
            '带隔板': 'features',
            '左右开门': 'features',
            '有配置代码': 'features',
            '数据完整': 'data_quality',
            '数据部分完整': 'data_quality',
            '数据不完整': 'data_quality',
            '有价格信息': 'data_quality'
        }
    
    def analyze_tag_distribution(self) -> Dict[str, Any]:
        """
        分析标签分布情况
        
        Returns:
            标签分析报告
        """
        try:
            cache_key = f"tag_distribution_{self.knowledge_base_name}"
            cached_result = cache.get(cache_key)
            if cached_result:
                return cached_result
            
            # 获取知识库
            knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)
            
            # 收集所有标签
            all_tags = []
            entries = knowledge_base.entries.all().values('semantic_tags')
            
            for entry in entries:
                tags = entry.get('semantic_tags', [])
                if isinstance(tags, list):
                    all_tags.extend(tags)
            
            # 统计标签频率
            tag_counter = Counter(all_tags)
            
            # 按分类统计
            category_stats = defaultdict(list)
            for tag, count in tag_counter.items():
                category = self._get_tag_category(tag)
                category_stats[category].append({
                    'tag': tag,
                    'count': count,
                    'weight': self.tag_weights.get(category, 0.5)
                })
            
            # 计算统计信息
            total_tags = len(all_tags)
            unique_tags = len(tag_counter)
            
            analysis_result = {
                'total_tags': total_tags,
                'unique_tags': unique_tags,
                'tag_frequency': dict(tag_counter.most_common(20)),
                'category_distribution': dict(category_stats),
                'coverage_analysis': self._analyze_tag_coverage(category_stats),
                'quality_metrics': self._calculate_tag_quality_metrics(tag_counter, category_stats)
            }
            
            # 缓存结果
            cache.set(cache_key, analysis_result, self.cache_timeout)
            
            return analysis_result
            
        except Exception as e:
            logger.error(f"分析标签分布失败: {str(e)}")
            return {}
    
    def optimize_tags_for_entry(self, entry_id: int) -> List[str]:
        """
        为特定条目优化标签
        
        Args:
            entry_id: 知识条目ID
            
        Returns:
            优化后的标签列表
        """
        try:
            entry = KnowledgeEntry.objects.get(id=entry_id)
            current_tags = entry.semantic_tags or []
            
            # 分析当前标签
            tag_analysis = self._analyze_entry_tags(entry)
            
            # 生成优化建议
            optimization_suggestions = self._generate_optimization_suggestions(
                current_tags, tag_analysis, entry.output_mapping
            )
            
            # 应用优化
            optimized_tags = self._apply_tag_optimizations(
                current_tags, optimization_suggestions
            )
            
            logger.info(f"条目 {entry_id} 标签优化: {len(current_tags)} -> {len(optimized_tags)}")
            
            return optimized_tags
            
        except Exception as e:
            logger.error(f"优化条目标签失败: {str(e)}")
            return []
    
    def find_similar_entries_by_tags(self, 
                                   target_tags: List[str], 
                                   top_k: int = 10,
                                   min_similarity: float = 0.3) -> List[Dict[str, Any]]:
        """
        基于标签相似度查找相似条目
        
        Args:
            target_tags: 目标标签列表
            top_k: 返回结果数量
            min_similarity: 最小相似度阈值
            
        Returns:
            相似条目列表
        """
        try:
            knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)
            entries = knowledge_base.entries.all().values(
                'id', 'input_pattern', 'output_mapping', 'semantic_tags', 'confidence_score'
            )
            
            similar_entries = []
            target_tag_set = set(target_tags)
            
            for entry in entries:
                entry_tags = entry.get('semantic_tags', [])
                if not entry_tags:
                    continue
                
                entry_tag_set = set(entry_tags)
                
                # 计算标签相似度
                similarity = self._calculate_tag_similarity(target_tag_set, entry_tag_set)
                
                if similarity >= min_similarity:
                    similar_entries.append({
                        'id': entry['id'],
                        'input_pattern': entry['input_pattern'],
                        'output_mapping': entry['output_mapping'],
                        'semantic_tags': entry_tags,
                        'confidence_score': entry['confidence_score'],
                        'tag_similarity': similarity,
                        'common_tags': list(target_tag_set & entry_tag_set),
                        'unique_tags': list(entry_tag_set - target_tag_set)
                    })
            
            # 按相似度排序
            similar_entries.sort(key=lambda x: x['tag_similarity'], reverse=True)
            
            return similar_entries[:top_k]
            
        except Exception as e:
            logger.error(f"查找相似条目失败: {str(e)}")
            return []
    
    def suggest_missing_tags(self, entry_id: int) -> List[str]:
        """
        建议缺失的标签
        
        基于相似条目和数据内容分析建议可能缺失的标签
        """
        try:
            entry = KnowledgeEntry.objects.get(id=entry_id)
            current_tags = set(entry.semantic_tags or [])
            
            # 查找相似条目
            similar_entries = self.find_similar_entries_by_tags(
                list(current_tags), top_k=5, min_similarity=0.4
            )
            
            # 收集相似条目的标签
            suggested_tags = set()
            for similar_entry in similar_entries:
                similar_tags = set(similar_entry['semantic_tags'])
                # 添加相似条目有但当前条目没有的标签
                suggested_tags.update(similar_tags - current_tags)
            
            # 基于数据内容分析可能缺失的标签
            content_based_tags = self._analyze_content_for_missing_tags(entry.output_mapping)
            suggested_tags.update(set(content_based_tags) - current_tags)
            
            # 过滤和排序建议标签
            filtered_suggestions = self._filter_and_rank_suggestions(
                list(suggested_tags), entry.output_mapping
            )
            
            return filtered_suggestions[:10]  # 返回前10个建议
            
        except Exception as e:
            logger.error(f"建议缺失标签失败: {str(e)}")
            return []
    
    def batch_update_tags(self, optimization_rules: Dict[str, Any]) -> Dict[str, int]:
        """
        批量更新标签
        
        Args:
            optimization_rules: 优化规则配置
            
        Returns:
            更新统计信息
        """
        try:
            knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)
            entries = knowledge_base.entries.all()
            
            stats = {
                'total_processed': 0,
                'updated_entries': 0,
                'tags_added': 0,
                'tags_removed': 0,
                'errors': 0
            }
            
            for entry in entries:
                try:
                    original_tags = entry.semantic_tags or []
                    optimized_tags = self.optimize_tags_for_entry(entry.id)
                    
                    if optimized_tags != original_tags:
                        entry.semantic_tags = optimized_tags
                        entry.save(update_fields=['semantic_tags'])
                        
                        stats['updated_entries'] += 1
                        stats['tags_added'] += len(set(optimized_tags) - set(original_tags))
                        stats['tags_removed'] += len(set(original_tags) - set(optimized_tags))
                    
                    stats['total_processed'] += 1
                    
                except Exception as e:
                    logger.error(f"更新条目 {entry.id} 标签失败: {str(e)}")
                    stats['errors'] += 1
            
            # 清除缓存
            cache_key = f"tag_distribution_{self.knowledge_base_name}"
            cache.delete(cache_key)
            
            logger.info(f"批量标签更新完成: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"批量更新标签失败: {str(e)}")
            return {'errors': 1}
    
    def _get_tag_category(self, tag: str) -> str:
        """
        获取标签分类
        """
        for pattern, category in self.tag_category_mapping.items():
            if pattern in tag:
                return category
        return 'other'
    
    def _analyze_tag_coverage(self, category_stats: Dict[str, List]) -> Dict[str, float]:
        """
        分析标签覆盖率
        """
        coverage = {}
        
        for category, tags in category_stats.items():
            if tags:
                total_count = sum(tag['count'] for tag in tags)
                unique_count = len(tags)
                coverage[category] = {
                    'total_occurrences': total_count,
                    'unique_tags': unique_count,
                    'average_frequency': total_count / unique_count if unique_count > 0 else 0
                }
        
        return coverage
    
    def _calculate_tag_quality_metrics(self, 
                                     tag_counter: Counter, 
                                     category_stats: Dict[str, List]) -> Dict[str, float]:
        """
        计算标签质量指标
        """
        total_tags = sum(tag_counter.values())
        unique_tags = len(tag_counter)
        
        # 标签多样性 (Shannon熵)
        diversity = 0.0
        for count in tag_counter.values():
            p = count / total_tags
            if p > 0:
                diversity -= p * (p ** 0.5)  # 简化的熵计算
        
        # 标签分布均匀性
        max_frequency = max(tag_counter.values()) if tag_counter else 0
        min_frequency = min(tag_counter.values()) if tag_counter else 0
        uniformity = 1 - (max_frequency - min_frequency) / max_frequency if max_frequency > 0 else 0
        
        # 分类覆盖率
        expected_categories = len(self.tag_weights)
        actual_categories = len(category_stats)
        category_coverage = actual_categories / expected_categories
        
        return {
            'diversity_score': diversity,
            'uniformity_score': uniformity,
            'category_coverage': category_coverage,
            'tag_density': total_tags / unique_tags if unique_tags > 0 else 0
        }
    
    def _analyze_entry_tags(self, entry: KnowledgeEntry) -> Dict[str, Any]:
        """
        分析条目标签
        """
        tags = entry.semantic_tags or []
        
        # 按分类统计
        category_counts = defaultdict(int)
        for tag in tags:
            category = self._get_tag_category(tag)
            category_counts[category] += 1
        
        # 计算标签权重分数
        weighted_score = 0.0
        for tag in tags:
            category = self._get_tag_category(tag)
            weight = self.tag_weights.get(category, 0.5)
            weighted_score += weight
        
        return {
            'tag_count': len(tags),
            'category_distribution': dict(category_counts),
            'weighted_score': weighted_score,
            'missing_categories': [
                cat for cat in self.tag_weights.keys() 
                if cat not in category_counts
            ]
        }
    
    def _generate_optimization_suggestions(self, 
                                         current_tags: List[str],
                                         tag_analysis: Dict[str, Any],
                                         output_mapping: Dict[str, Any]) -> Dict[str, List[str]]:
        """
        生成优化建议
        """
        suggestions = {
            'add': [],
            'remove': [],
            'replace': []
        }
        
        # 检查缺失的重要分类
        missing_categories = tag_analysis.get('missing_categories', [])
        for category in missing_categories:
            if category in ['product_type', 'brand_series']:  # 重要分类
                # 基于数据内容建议标签
                content_tags = self._suggest_tags_for_category(category, output_mapping)
                suggestions['add'].extend(content_tags)
        
        # 检查重复或冗余标签
        tag_counts = Counter(current_tags)
        for tag, count in tag_counts.items():
            if count > 1:
                suggestions['remove'].extend([tag] * (count - 1))
        
        return suggestions
    
    def _apply_tag_optimizations(self, 
                               current_tags: List[str],
                               suggestions: Dict[str, List[str]]) -> List[str]:
        """
        应用标签优化
        """
        optimized_tags = current_tags.copy()
        
        # 移除建议删除的标签
        for tag in suggestions.get('remove', []):
            if tag in optimized_tags:
                optimized_tags.remove(tag)
        
        # 添加建议添加的标签
        for tag in suggestions.get('add', []):
            if tag not in optimized_tags:
                optimized_tags.append(tag)
        
        # 应用替换建议
        for old_tag, new_tag in suggestions.get('replace', []):
            if old_tag in optimized_tags:
                index = optimized_tags.index(old_tag)
                optimized_tags[index] = new_tag
        
        return list(set(optimized_tags))  # 去重
    
    def _calculate_tag_similarity(self, tags1: Set[str], tags2: Set[str]) -> float:
        """
        计算标签相似度 (Jaccard相似度)
        """
        if not tags1 and not tags2:
            return 1.0
        
        intersection = len(tags1 & tags2)
        union = len(tags1 | tags2)
        
        return intersection / union if union > 0 else 0.0
    
    def _analyze_content_for_missing_tags(self, output_mapping: Dict[str, Any]) -> List[str]:
        """
        基于内容分析可能缺失的标签
        """
        missing_tags = []
        
        # 这里可以添加更复杂的内容分析逻辑
        # 目前使用简单的关键词匹配
        
        if isinstance(output_mapping, dict):
            content_text = ' '.join(str(v) for v in output_mapping.values() if v)
            
            # 检查常见的缺失标签
            if '抽屉' in content_text and '带抽屉' not in missing_tags:
                missing_tags.append('带抽屉')
            
            if '隔板' in content_text and '带隔板' not in missing_tags:
                missing_tags.append('带隔板')
        
        return missing_tags
    
    def _filter_and_rank_suggestions(self, 
                                   suggestions: List[str], 
                                   output_mapping: Dict[str, Any]) -> List[str]:
        """
        过滤和排序建议标签
        """
        # 简单的相关性评分
        scored_suggestions = []
        
        for tag in suggestions:
            score = 0.0
            
            # 基于分类权重评分
            category = self._get_tag_category(tag)
            score += self.tag_weights.get(category, 0.5)
            
            # 基于内容相关性评分
            if isinstance(output_mapping, dict):
                content_text = ' '.join(str(v) for v in output_mapping.values() if v).lower()
                if any(keyword in content_text for keyword in tag.lower().split('_')):
                    score += 0.3
            
            scored_suggestions.append((tag, score))
        
        # 按分数排序
        scored_suggestions.sort(key=lambda x: x[1], reverse=True)
        
        return [tag for tag, score in scored_suggestions]
    
    def _suggest_tags_for_category(self, category: str, output_mapping: Dict[str, Any]) -> List[str]:
        """
        为特定分类建议标签
        """
        suggestions = []
        
        if category == 'product_type' and isinstance(output_mapping, dict):
            description = output_mapping.get('产品描述', '')
            if '底柜' in description:
                suggestions.append('底柜类型')
            elif '墙柜' in description or '吊柜' in description:
                suggestions.append('墙柜类型')
            elif '高柜' in description:
                suggestions.append('高柜类型')
        
        elif category == 'brand_series' and isinstance(output_mapping, dict):
            brand = output_mapping.get('品牌', '')
            series = output_mapping.get('系列', '')
            
            if brand:
                suggestions.append(f'品牌_{brand}')
            if series:
                suggestions.append(f'系列_{series}')
        
        return suggestions
