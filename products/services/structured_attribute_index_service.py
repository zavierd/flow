"""
结构化属性索引服务
为产品的结构化属性（品牌、系列、尺寸等）建立高效索引
"""

import logging
from typing import Dict, List, Any, Optional, Set, Tuple
from collections import defaultdict
from django.core.cache import cache
from django.db import models
from django.utils import timezone

from products.models import KnowledgeEntry, KnowledgeBase

logger = logging.getLogger(__name__)


class StructuredAttributeIndexService:
    """
    结构化属性索引服务
    
    为产品的结构化属性建立多维度索引，支持快速过滤和组合查询
    """
    
    def __init__(self, knowledge_base_name: str):
        self.knowledge_base_name = knowledge_base_name
        self.cache_timeout = 3600  # 1小时缓存
        
        # 属性索引配置
        self.attribute_config = {
            # 品牌相关属性
            'brand_fields': ['brand', '品牌', 'Brand', 'BRAND'],
            'series_fields': ['series', '系列', 'Series', 'SERIES'],
            
            # 尺寸相关属性
            'dimension_fields': {
                'width': ['width', '宽度', 'Width', 'WIDTH', 'W'],
                'height': ['height', '高度', 'Height', 'HEIGHT', 'H'],
                'depth': ['depth', '深度', 'Depth', 'DEPTH', 'D']
            },
            
            # 价格相关属性
            'price_fields': ['price', '价格', 'Price', 'PRICE', '价格等级Ⅰ', '价格等级Ⅱ', '价格等级Ⅲ'],
            
            # 产品类型属性
            'type_fields': ['type', '类型', 'Type', 'TYPE', '产品类型', 'product_type'],
            'category_fields': ['category', '分类', 'Category', 'CATEGORY'],
            
            # 配置相关属性
            'config_fields': ['config', '配置', 'Config', 'CONFIG', '配置代码', '门板方向'],
            
            # 启用范围查询的数值字段
            'numeric_range_fields': ['width', '宽度', 'height', '高度', 'depth', '深度', 'price', '价格']
        }
        
        # 索引结构
        self.attribute_indexes = {
            'brand': {},           # 品牌索引 {brand: [entry_ids]}
            'series': {},          # 系列索引 {series: [entry_ids]}
            'dimensions': {},      # 尺寸索引 {dimension_key: [entry_ids]}
            'price_ranges': {},    # 价格范围索引 {price_range: [entry_ids]}
            'product_type': {},    # 产品类型索引 {type: [entry_ids]}
            'category': {},        # 分类索引 {category: [entry_ids]}
            'config': {},          # 配置索引 {config: [entry_ids]}
            'combined': {}         # 组合属性索引 {attr_combination: [entry_ids]}
        }
        
        # 统计信息
        self.index_stats = {
            'total_entries': 0,
            'indexed_entries': 0,
            'unique_brands': 0,
            'unique_series': 0,
            'dimension_ranges': {},
            'price_ranges': {},
            'last_build_time': None,
            'build_duration': 0
        }
    
    def build_attribute_index(self, force_rebuild: bool = False) -> Dict[str, Any]:
        """
        构建结构化属性索引
        
        Args:
            force_rebuild: 是否强制重建索引
            
        Returns:
            构建结果统计
        """
        try:
            start_time = timezone.now()
            
            # 检查缓存
            cache_key = f"structured_attr_index_{self.knowledge_base_name}"
            if not force_rebuild:
                cached_index = cache.get(cache_key)
                if cached_index:
                    self.attribute_indexes = cached_index['attribute_indexes']
                    self.index_stats = cached_index['index_stats']
                    logger.info("从缓存加载结构化属性索引")
                    return self.index_stats
            
            # 重置索引
            self._reset_indexes()
            
            # 获取知识库
            knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)
            entries = knowledge_base.entries.all()
            
            self.index_stats['total_entries'] = entries.count()
            
            # 构建索引
            for entry in entries:
                self._index_entry_attributes(entry)
            
            # 构建组合索引
            self._build_combined_indexes()
            
            # 计算统计信息
            end_time = timezone.now()
            self.index_stats['last_build_time'] = end_time.isoformat()
            self.index_stats['build_duration'] = (end_time - start_time).total_seconds()
            self._calculate_index_statistics()
            
            # 缓存索引
            cache_data = {
                'attribute_indexes': self.attribute_indexes,
                'index_stats': self.index_stats
            }
            cache.set(cache_key, cache_data, self.cache_timeout)
            
            logger.info(f"结构化属性索引构建完成: {self.index_stats}")
            
            return self.index_stats
            
        except Exception as e:
            logger.error(f"构建结构化属性索引失败: {str(e)}")
            return {'error': str(e)}
    
    def search_by_attributes(self, 
                           filters: Dict[str, Any],
                           max_results: int = 100) -> List[Dict[str, Any]]:
        """
        基于属性过滤搜索
        
        Args:
            filters: 过滤条件字典
            max_results: 最大结果数量
            
        Returns:
            匹配的条目列表
        """
        try:
            # 确保索引已构建
            if not any(self.attribute_indexes.values()):
                self.build_attribute_index()
            
            # 收集所有匹配的条目ID
            matching_entry_ids = None
            
            for filter_type, filter_value in filters.items():
                current_matches = self._apply_single_filter(filter_type, filter_value)
                
                if matching_entry_ids is None:
                    matching_entry_ids = current_matches
                else:
                    # 取交集
                    matching_entry_ids = matching_entry_ids.intersection(current_matches)
            
            if matching_entry_ids is None:
                return []
            
            # 获取完整的条目信息
            results = self._get_entries_by_ids(list(matching_entry_ids)[:max_results])
            
            logger.debug(f"属性过滤搜索返回 {len(results)} 个结果")
            return results
            
        except Exception as e:
            logger.error(f"属性过滤搜索失败: {str(e)}")
            return []
    
    def get_attribute_values(self, attribute_type: str) -> List[str]:
        """
        获取指定属性的所有可能值
        
        Args:
            attribute_type: 属性类型
            
        Returns:
            属性值列表
        """
        try:
            if attribute_type in self.attribute_indexes:
                return list(self.attribute_indexes[attribute_type].keys())
            return []
        except Exception as e:
            logger.error(f"获取属性值失败: {str(e)}")
            return []
    
    def get_dimension_ranges(self) -> Dict[str, Dict[str, float]]:
        """
        获取尺寸范围信息
        
        Returns:
            尺寸范围字典
        """
        return self.index_stats.get('dimension_ranges', {})
    
    def get_price_ranges(self) -> Dict[str, float]:
        """
        获取价格范围信息
        
        Returns:
            价格范围字典
        """
        return self.index_stats.get('price_ranges', {})
    
    def _reset_indexes(self):
        """重置所有索引"""
        for index_type in self.attribute_indexes:
            self.attribute_indexes[index_type] = {}
        
        self.index_stats = {
            'total_entries': 0,
            'indexed_entries': 0,
            'unique_brands': 0,
            'unique_series': 0,
            'dimension_ranges': {},
            'price_ranges': {},
            'last_build_time': None,
            'build_duration': 0
        }
    
    def _index_entry_attributes(self, entry: KnowledgeEntry):
        """为单个条目建立属性索引"""
        try:
            if not isinstance(entry.output_mapping, dict):
                return
            
            entry_id = entry.id
            output_mapping = entry.output_mapping
            
            # 1. 品牌索引
            brand = self._extract_attribute_value(output_mapping, self.attribute_config['brand_fields'])
            if brand:
                self._add_to_index('brand', brand, entry_id)
            
            # 2. 系列索引
            series = self._extract_attribute_value(output_mapping, self.attribute_config['series_fields'])
            if series:
                self._add_to_index('series', series, entry_id)
            
            # 3. 尺寸索引
            dimensions = self._extract_dimensions(output_mapping)
            for dim_key, dim_value in dimensions.items():
                self._add_to_index('dimensions', dim_key, entry_id)
            
            # 4. 价格索引
            prices = self._extract_prices(output_mapping)
            for price_range in self._calculate_price_ranges(prices):
                self._add_to_index('price_ranges', price_range, entry_id)
            
            # 5. 产品类型索引
            product_type = self._extract_attribute_value(output_mapping, self.attribute_config['type_fields'])
            if product_type:
                self._add_to_index('product_type', product_type, entry_id)
            
            # 6. 分类索引
            category = self._extract_attribute_value(output_mapping, self.attribute_config['category_fields'])
            if category:
                self._add_to_index('category', category, entry_id)
            
            # 7. 配置索引
            config = self._extract_attribute_value(output_mapping, self.attribute_config['config_fields'])
            if config:
                self._add_to_index('config', config, entry_id)
            
            self.index_stats['indexed_entries'] += 1
            
        except Exception as e:
            logger.warning(f"为条目 {entry.id} 建立属性索引失败: {str(e)}")
    
    def _extract_attribute_value(self, output_mapping: Dict[str, Any], field_names: List[str]) -> Optional[str]:
        """从输出映射中提取属性值"""
        for field_name in field_names:
            if field_name in output_mapping and output_mapping[field_name]:
                value = str(output_mapping[field_name]).strip()
                if value:
                    return value
        return None
    
    def _extract_dimensions(self, output_mapping: Dict[str, Any]) -> Dict[str, str]:
        """提取尺寸信息"""
        dimensions = {}
        
        for dim_type, field_names in self.attribute_config['dimension_fields'].items():
            value = self._extract_attribute_value(output_mapping, field_names)
            if value:
                try:
                    # 尝试转换为数字
                    numeric_value = float(value)
                    # 创建尺寸范围键
                    range_key = self._get_dimension_range_key(dim_type, numeric_value)
                    dimensions[range_key] = str(numeric_value)
                except (ValueError, TypeError):
                    # 非数字值直接使用
                    dimensions[f"{dim_type}_{value}"] = value
        
        return dimensions
    
    def _extract_prices(self, output_mapping: Dict[str, Any]) -> List[float]:
        """提取价格信息"""
        prices = []
        
        for field_name in self.attribute_config['price_fields']:
            if field_name in output_mapping and output_mapping[field_name]:
                try:
                    price = float(output_mapping[field_name])
                    if price > 0:
                        prices.append(price)
                except (ValueError, TypeError):
                    continue
        
        return prices
    
    def _get_dimension_range_key(self, dim_type: str, value: float) -> str:
        """获取尺寸范围键"""
        # 定义尺寸范围
        if dim_type == 'width':
            if value <= 30:
                return "width_narrow"
            elif value <= 60:
                return "width_standard"
            else:
                return "width_wide"
        elif dim_type == 'height':
            if value <= 70:
                return "height_low"
            elif value <= 200:
                return "height_standard"
            else:
                return "height_tall"
        elif dim_type == 'depth':
            if value <= 35:
                return "depth_shallow"
            elif value <= 60:
                return "depth_standard"
            else:
                return "depth_deep"
        else:
            return f"{dim_type}_{int(value)}"
    
    def _calculate_price_ranges(self, prices: List[float]) -> List[str]:
        """计算价格范围"""
        if not prices:
            return []
        
        ranges = []
        for price in prices:
            if price <= 1000:
                ranges.append("price_low")
            elif price <= 5000:
                ranges.append("price_medium")
            elif price <= 10000:
                ranges.append("price_high")
            else:
                ranges.append("price_premium")
        
        return list(set(ranges))  # 去重
    
    def _add_to_index(self, index_type: str, key: str, entry_id: int):
        """添加到索引"""
        if index_type not in self.attribute_indexes:
            return
        
        if key not in self.attribute_indexes[index_type]:
            self.attribute_indexes[index_type][key] = set()
        
        self.attribute_indexes[index_type][key].add(entry_id)
    
    def _build_combined_indexes(self):
        """构建组合索引"""
        try:
            # 品牌+系列组合
            for brand, brand_entries in self.attribute_indexes['brand'].items():
                for series, series_entries in self.attribute_indexes['series'].items():
                    combined_entries = brand_entries.intersection(series_entries)
                    if combined_entries:
                        combined_key = f"brand_{brand}_series_{series}"
                        self.attribute_indexes['combined'][combined_key] = combined_entries
            
            logger.debug(f"构建了 {len(self.attribute_indexes['combined'])} 个组合索引")
            
        except Exception as e:
            logger.error(f"构建组合索引失败: {str(e)}")
    
    def _calculate_index_statistics(self):
        """计算索引统计信息"""
        try:
            # 品牌和系列统计
            self.index_stats['unique_brands'] = len(self.attribute_indexes['brand'])
            self.index_stats['unique_series'] = len(self.attribute_indexes['series'])
            
            # 尺寸范围统计
            dimension_stats = {}
            for dim_key in self.attribute_indexes['dimensions']:
                if '_' in dim_key:
                    dim_type = dim_key.split('_')[0]
                    if dim_type not in dimension_stats:
                        dimension_stats[dim_type] = {'count': 0, 'ranges': set()}
                    dimension_stats[dim_type]['count'] += 1
                    dimension_stats[dim_type]['ranges'].add(dim_key)
            
            for dim_type, stats in dimension_stats.items():
                stats['ranges'] = list(stats['ranges'])
            
            self.index_stats['dimension_ranges'] = dimension_stats
            
            # 价格范围统计
            price_stats = {
                'total_ranges': len(self.attribute_indexes['price_ranges']),
                'ranges': list(self.attribute_indexes['price_ranges'].keys())
            }
            self.index_stats['price_ranges'] = price_stats
            
        except Exception as e:
            logger.error(f"计算索引统计失败: {str(e)}")
    
    def _apply_single_filter(self, filter_type: str, filter_value: Any) -> Set[int]:
        """应用单个过滤条件"""
        try:
            if filter_type in self.attribute_indexes:
                if isinstance(filter_value, list):
                    # 多值过滤（OR关系）
                    result_set = set()
                    for value in filter_value:
                        if str(value) in self.attribute_indexes[filter_type]:
                            result_set.update(self.attribute_indexes[filter_type][str(value)])
                    return result_set
                else:
                    # 单值过滤
                    key = str(filter_value)
                    return self.attribute_indexes[filter_type].get(key, set())
            
            return set()
            
        except Exception as e:
            logger.error(f"应用过滤条件失败: {str(e)}")
            return set()
    
    def _get_entries_by_ids(self, entry_ids: List[int]) -> List[Dict[str, Any]]:
        """根据ID获取条目信息"""
        try:
            knowledge_base = KnowledgeBase.objects.get(name=self.knowledge_base_name)
            entries = knowledge_base.entries.filter(id__in=entry_ids)
            
            results = []
            for entry in entries:
                result = {
                    'id': entry.id,
                    'input_pattern': entry.input_pattern,
                    'output_mapping': entry.output_mapping,
                    'confidence_score': entry.confidence_score or 0.0,
                    'semantic_tags': entry.semantic_tags or []
                }
                results.append(result)
            
            return results
            
        except Exception as e:
            logger.error(f"获取条目信息失败: {str(e)}")
            return []
    
    def get_index_statistics(self) -> Dict[str, Any]:
        """获取索引统计信息"""
        stats = self.index_stats.copy()
        
        # 添加索引大小信息
        for index_type, index_data in self.attribute_indexes.items():
            stats[f'{index_type}_index_size'] = len(index_data)
            if index_data:
                total_entries = sum(len(entries) for entries in index_data.values())
                stats[f'{index_type}_total_entries'] = total_entries
        
        return stats
    
    def clear_indexes(self):
        """清除所有索引"""
        self._reset_indexes()
        
        # 清除缓存
        cache_key = f"structured_attr_index_{self.knowledge_base_name}"
        cache.delete(cache_key)
        
        logger.info("结构化属性索引已清除")
