"""
升级版产品数据清理工具 V2.0
支持模块化清理、RAG数据清理、AI匹配系统数据清理
配合最新的数据结构和导入功能测试
"""

import logging
from typing import Dict, List, Any, Optional
from django.db import transaction, connection
from django.utils import timezone
from django.core.cache import cache

# 导入所有相关模型
from products.models import (
    # 基础产品模型
    SKU, SPU, SKUAttributeValue, SPUAttribute,
    AttributeValue, Attribute, Brand, Category,
    ProductImage, ProductsDimension, ProductsPricingRule,

    # 导入系统模型
    ImportTask, ImportError, ImportTemplate,

    # 产品配置模型
    SKUConfiguration, SPUDimensionTemplate,
    ProductCodePattern, ProductCodeExample,
)

# 导入AI匹配系统模型
from products.models.ai_matching_models import (
    AsyncImportTask, ImportRowData, ReviewQueue,
    CodeMappingRule, KnowledgeBase, KnowledgeEntry,
    AIAnalysisHistory, LearningFeedback, ModelPerformanceMetrics,
    DimensionExtractionRule, BrandMappingRule
)

logger = logging.getLogger(__name__)


class DataCleanerV2:
    """升级版数据清理工具"""
    
    def __init__(self):
        self.logger = logger
        
        # 定义数据模块分组
        self.data_modules = {
            # 核心产品数据
            'products': {
                'name': '产品数据',
                'description': 'SKU、SPU产品数据',
                'models': [SKU, SPU],
                'icon': '📦',
                'priority': 1
            },
            
            # 产品属性数据
            'attributes': {
                'name': '属性数据',
                'description': '产品属性、属性值、关联关系',
                'models': [SKUAttributeValue, SPUAttribute, AttributeValue, Attribute],
                'icon': '🏷️',
                'priority': 2
            },
            
            # 基础分类数据
            'categories': {
                'name': '分类数据',
                'description': '产品分类信息',
                'models': [Category],
                'icon': '📂',
                'priority': 3
            },
            
            # 品牌数据
            'brands': {
                'name': '品牌数据',
                'description': '品牌信息',
                'models': [Brand],
                'icon': '🏢',
                'priority': 4
            },
            
            # 产品配置数据
            'configurations': {
                'name': '配置数据',
                'description': '产品配置、尺寸模板、定价规则',
                'models': [SKUConfiguration, SPUDimensionTemplate, ProductsPricingRule],
                'icon': '⚙️',
                'priority': 5
            },
            
            # 产品媒体数据
            'media': {
                'name': '媒体数据',
                'description': '产品图片、尺寸信息',
                'models': [ProductImage, ProductsDimension],
                'icon': '🖼️',
                'priority': 6
            },
            
            # 导入系统数据
            'import_system': {
                'name': '导入系统',
                'description': '传统导入任务、错误记录、模板',
                'models': [ImportTask, ImportError, ImportTemplate],
                'icon': '📥',
                'priority': 7
            },
            
            # AI异步导入数据
            'ai_import': {
                'name': 'AI导入系统',
                'description': 'AI异步导入任务、行数据',
                'models': [AsyncImportTask, ImportRowData],
                'icon': '🤖',
                'priority': 8
            },
            
            # AI审核系统
            'ai_review': {
                'name': 'AI审核系统',
                'description': '审核队列、学习反馈',
                'models': [ReviewQueue, LearningFeedback],
                'icon': '👁️',
                'priority': 9
            },
            
            # RAG知识库数据
            'rag_knowledge': {
                'name': 'RAG知识库',
                'description': '知识库、知识条目',
                'models': [KnowledgeBase, KnowledgeEntry],
                'icon': '🧠',
                'priority': 10
            },
            
            # AI分析历史
            'ai_analysis': {
                'name': 'AI分析历史',
                'description': 'AI分析记录、性能指标',
                'models': [AIAnalysisHistory, ModelPerformanceMetrics],
                'icon': '📊',
                'priority': 11
            },
            
            # AI规则数据
            'ai_rules': {
                'name': 'AI规则数据',
                'description': '代码映射规则、尺寸提取规则、品牌映射规则',
                'models': [CodeMappingRule, DimensionExtractionRule, BrandMappingRule],
                'icon': '📋',
                'priority': 12
            },
            
            # 产品代码模式
            'code_patterns': {
                'name': '代码模式',
                'description': '产品代码模式、示例',
                'models': [ProductCodePattern, ProductCodeExample],
                'icon': '🔢',
                'priority': 13
            }
        }
    
    def get_data_summary(self) -> Dict[str, Any]:
        """获取数据摘要"""
        try:
            summary = {
                'modules': {},
                'total_records': 0,
                'last_updated': timezone.now().isoformat()
            }
            
            for module_key, module_info in self.data_modules.items():
                module_stats = self._get_module_stats(module_key)
                summary['modules'][module_key] = {
                    'name': module_info['name'],
                    'description': module_info['description'],
                    'icon': module_info['icon'],
                    'priority': module_info['priority'],
                    'record_count': module_stats['total'],
                    'models': module_stats['models']
                }
                summary['total_records'] += module_stats['total']
            
            return summary
            
        except Exception as e:
            self.logger.error(f"获取数据摘要失败: {e}")
            raise
    
    def _get_module_stats(self, module_key: str) -> Dict[str, Any]:
        """获取模块统计信息"""
        module_info = self.data_modules[module_key]
        stats = {
            'total': 0,
            'models': {}
        }
        
        for model in module_info['models']:
            try:
                count = model.objects.count()
                stats['models'][model._meta.verbose_name] = count
                stats['total'] += count
            except Exception as e:
                self.logger.warning(f"获取模型 {model.__name__} 统计失败: {e}")
                stats['models'][model._meta.verbose_name] = 0
        
        return stats
    
    def clear_modules(self, module_keys: List[str], confirm: bool = False) -> Dict[str, Any]:
        """清理指定模块的数据"""
        if not confirm:
            return {
                'success': False,
                'error': '需要确认参数才能执行清理操作'
            }
        
        try:
            with transaction.atomic():
                deletion_stats = {}
                total_deleted = 0
                
                # 按优先级排序（倒序删除，避免外键约束问题）
                sorted_modules = sorted(
                    [(key, self.data_modules[key]) for key in module_keys if key in self.data_modules],
                    key=lambda x: x[1]['priority'],
                    reverse=True
                )
                
                for module_key, module_info in sorted_modules:
                    module_deleted = self._clear_module(module_key)
                    deletion_stats[module_info['name']] = module_deleted
                    total_deleted += module_deleted
                
                # 清理相关缓存
                self._clear_related_cache(module_keys)
                
                return {
                    'success': True,
                    'message': f'成功清理 {len(module_keys)} 个模块，共删除 {total_deleted:,} 条记录',
                    'deletion_stats': deletion_stats,
                    'total_deleted': total_deleted,
                    'cleared_modules': [self.data_modules[key]['name'] for key in module_keys if key in self.data_modules]
                }
                
        except Exception as e:
            self.logger.error(f"模块清理失败: {e}")
            return {
                'success': False,
                'error': f'清理失败: {str(e)}'
            }
    
    def _clear_module(self, module_key: str) -> int:
        """清理单个模块"""
        module_info = self.data_modules[module_key]
        total_deleted = 0
        
        # 按模型倒序删除（避免外键约束）
        for model in reversed(module_info['models']):
            try:
                deleted_count = model.objects.all().delete()[0]
                total_deleted += deleted_count
                self.logger.info(f"清理模型 {model.__name__}: {deleted_count} 条记录")
            except Exception as e:
                self.logger.error(f"清理模型 {model.__name__} 失败: {e}")
                raise
        
        return total_deleted

    def clear_all_data(self, confirm: bool = False) -> Dict[str, Any]:
        """清理所有数据"""
        if not confirm:
            return {
                'success': False,
                'error': '需要确认参数才能执行清理操作'
            }

        # 清理所有模块
        all_module_keys = list(self.data_modules.keys())
        return self.clear_modules(all_module_keys, confirm=True)

    def _clear_related_cache(self, module_keys: List[str]):
        """清理相关缓存"""
        try:
            # 清理通用缓存
            cache_keys_to_clear = [
                'product_stats',
                'attribute_stats',
                'brand_stats',
                'category_stats',
                'import_stats',
                'ai_analysis_stats',
                'rag_knowledge_stats'
            ]

            for key in cache_keys_to_clear:
                cache.delete(key)

            # 根据清理的模块清理特定缓存
            if 'products' in module_keys:
                cache.delete_many(['spu_list', 'sku_list', 'product_search'])

            if 'attributes' in module_keys:
                cache.delete_many(['attribute_list', 'attribute_values'])

            if 'rag_knowledge' in module_keys:
                cache.delete_many(['knowledge_base_list', 'knowledge_entries'])

            if 'ai_import' in module_keys or 'ai_analysis' in module_keys:
                cache.delete_many(['ai_import_stats', 'ai_analysis_summary'])

            self.logger.info("相关缓存清理完成")

        except Exception as e:
            self.logger.warning(f"缓存清理失败: {e}")

    def get_module_preview(self, module_keys: List[str]) -> Dict[str, Any]:
        """预览要删除的模块数据"""
        preview = {
            'modules': {},
            'total_records': 0,
            'estimated_time': 0
        }

        for module_key in module_keys:
            if module_key in self.data_modules:
                module_stats = self._get_module_stats(module_key)
                module_info = self.data_modules[module_key]

                preview['modules'][module_key] = {
                    'name': module_info['name'],
                    'description': module_info['description'],
                    'icon': module_info['icon'],
                    'record_count': module_stats['total'],
                    'models': module_stats['models']
                }
                preview['total_records'] += module_stats['total']

        # 估算删除时间（每1000条记录约1秒）
        preview['estimated_time'] = max(1, preview['total_records'] // 1000)

        return preview

    def validate_modules(self, module_keys: List[str]) -> Dict[str, Any]:
        """验证模块键的有效性"""
        valid_keys = []
        invalid_keys = []

        for key in module_keys:
            if key in self.data_modules:
                valid_keys.append(key)
            else:
                invalid_keys.append(key)

        return {
            'valid_keys': valid_keys,
            'invalid_keys': invalid_keys,
            'available_modules': list(self.data_modules.keys())
        }

    def get_dependency_info(self, module_keys: List[str]) -> Dict[str, Any]:
        """获取模块依赖信息"""
        dependency_info = {
            'safe_to_delete': [],
            'has_dependencies': [],
            'warnings': []
        }

        # 检查模块间的依赖关系
        for module_key in module_keys:
            if module_key == 'products':
                dependency_info['warnings'].append(
                    '删除产品数据将影响所有相关的属性关联、图片、尺寸等数据'
                )
            elif module_key == 'attributes':
                dependency_info['warnings'].append(
                    '删除属性数据将影响所有产品的属性关联'
                )
            elif module_key == 'rag_knowledge':
                dependency_info['warnings'].append(
                    '删除RAG知识库将影响AI分析的准确性'
                )
            elif module_key == 'ai_rules':
                dependency_info['warnings'].append(
                    '删除AI规则数据将影响自动匹配功能'
                )

        return dependency_info

    def optimize_after_cleanup(self) -> Dict[str, Any]:
        """清理后的数据库优化"""
        try:
            optimization_results = {}

            # 重置序列
            with connection.cursor() as cursor:
                # 获取所有序列
                cursor.execute("""
                    SELECT sequence_name FROM information_schema.sequences
                    WHERE sequence_schema = 'public'
                """)
                sequences = cursor.fetchall()

                reset_count = 0
                for (sequence_name,) in sequences:
                    try:
                        cursor.execute(f"ALTER SEQUENCE {sequence_name} RESTART WITH 1")
                        reset_count += 1
                    except Exception as e:
                        self.logger.warning(f"重置序列 {sequence_name} 失败: {e}")

                optimization_results['sequences_reset'] = reset_count

            # 清理全部缓存
            cache.clear()
            optimization_results['cache_cleared'] = True

            # 数据库统计信息更新
            with connection.cursor() as cursor:
                cursor.execute("ANALYZE")
                optimization_results['statistics_updated'] = True

            self.logger.info("数据库优化完成")
            return {
                'success': True,
                'optimization_results': optimization_results
            }

        except Exception as e:
            self.logger.error(f"数据库优化失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }
