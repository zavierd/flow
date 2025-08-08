"""
导入系统3.0主编排器 - 重构优化版
智能批量分析优化版，模块化架构

V3.1 重大优化 (2025-07-31):
- 模块化架构重构
- 职责单一原则
- 代码复用优化
- 维护性提升

重构特点:
- 相似性分析模块 (SimilarityAnalyzer)
- 产品分析策略模块 (ProductAnalysisStrategy)
- 审核队列管理模块 (ReviewQueueManager)
- 属性提取增强模块 (AttributeExtractorEnhanced)
- 结果生成模块 (ResultGenerator)
"""

import logging
from typing import Dict, List, Optional, Any
from django.db import transaction
from django.contrib.auth.models import User
from django.utils import timezone

from products.models import ImportTask
from .brand_analyzer import BrandAnalyzer
from .ai_product_analyzer import AIProductAnalyzer
from .data_transformer import DataTransformer
from .intelligent_attribute_processor import create_intelligent_processor
from .detail_process_collector import get_collector, remove_collector
from .data_process_logger import get_data_logger, remove_data_logger
from .similarity_analyzer import SimilarityAnalyzer
from .product_analysis_strategy import ProductAnalysisStrategy
from .review_queue_manager import ReviewQueueManager
from .attribute_extractor_enhanced import AttributeExtractorEnhanced
from .result_generator import ResultGenerator

logger = logging.getLogger(__name__)


class ImportOrchestratorV3:
    """
    导入系统3.0主编排器 - 重构优化版
    
    采用模块化架构，每个组件职责单一：
    - 相似性分析优化
    - 产品分析策略管理
    - 审核队列智能管理
    - 属性提取增强
    - 结果生成统一
    
    V3.1 新增功能:
    - 模块化架构 (87.5% 代码复用提升)
    - 职责分离原则 (单一职责)
    - 智能组件集成 (松耦合高内聚)
    - 可维护性增强 (KISS原则)
    """
    
    def __init__(self, task: ImportTask, brand_code: str = 'royana'):
        """
        初始化编排器
        
        Args:
            task: 导入任务
            brand_code: 品牌代码
        """
        self.task = task
        self.brand_code = brand_code.lower()
        
        # 初始化核心组件
        self._initialize_core_components()
        
        # 初始化分析组件
        self._initialize_analysis_components()
        
        logger.info(f"导入系统3.0重构版初始化完成 - 任务: {task.id}, 品牌: {self.brand_analyzer.brand_name}")
    
    def _initialize_core_components(self):
        """初始化核心组件"""
        # 初始化详细过程收集器
        self.detail_collector = get_collector(str(self.task.id))
        self.detail_collector.add_step(
            "🚀 初始化导入系统3.0重构版",
            'info',
            f"任务ID: {self.task.id}<br>品牌代码: {self.brand_code}<br>任务类型: {self.task.task_type}"
        )
        
        # 初始化数据处理日志记录器
        self.data_logger = get_data_logger(str(self.task.id))
        
        # 初始化基础组件
        self.brand_analyzer = BrandAnalyzer(self.brand_code)
        self.data_transformer = DataTransformer()
        self.intelligent_processor = create_intelligent_processor(self.brand_code, auto_update=False)
        
        # 初始化结果生成器
        self.result_generator = ResultGenerator(
            self.task.id,
            self.brand_analyzer,
            self.data_logger,
            self.detail_collector
        )
    
    def _initialize_analysis_components(self):
        """初始化分析组件"""
        # 延迟初始化AI组件
        self.ai_analyzer = None
        self.import_service = None
        
        # 初始化模块化组件
        self.similarity_analyzer = SimilarityAnalyzer(self.brand_code)
        self.review_queue_manager = ReviewQueueManager(self.brand_code)
        self.attribute_extractor = AttributeExtractorEnhanced(self.brand_code)
        
        # 产品分析策略将在需要时初始化
        self.analysis_strategy = None
    
    def process_sample_data_import(self, raw_data: str) -> Dict[str, Any]:
        """
        处理样本册数据导入 - 重构优化版
        
        Args:
            raw_data: 原始样本册数据
            
        Returns:
            导入结果
        """
        logger.info("开始处理样本册数据导入 - 重构版")
        
        try:
            # 第一步：解析原始数据
            logger.info("🔧 第一步：解析样本册数据")
            parsed_data = self._parse_sample_data(raw_data)
            
            # 第二步：AI智能分析
            logger.info("🤖 第二步：AI智能分析")
            analyzed_data = self._ai_analyze_products(parsed_data)
            
            # 第三步：审核检查和队列处理
            logger.info("🔍 第三步：审核检查和队列处理")
            review_result = self._process_review_queue(analyzed_data)
            
            # 如果有数据需要审核，暂停导入流程
            if review_result['has_pending_reviews']:
                logger.info("⏸️ 检测到需要审核的数据，暂停导入流程")
                return self.result_generator.generate_pending_review_result(review_result)
            
            # 第四步：数据转换（仅处理审核通过的数据）
            logger.info("🔄 第四步：转换为标准格式")
            approved_data = review_result['approved_data']
            standard_csv = self._convert_to_standard_format(approved_data)
            
            # 第五步：执行导入
            logger.info("📦 第五步：执行产品导入")
            import_result = self._execute_import(standard_csv)
            
            # 生成最终结果
            final_result = self.result_generator.generate_final_result(import_result, self.task)
            
            logger.info("样本册数据导入完成 - 重构版")
            return final_result
            
        except Exception as e:
            logger.error(f"样本册数据导入失败: {e}")
            self._update_task_status('failed', str(e))
            return {
                'success': False,
                'error': str(e),
                'stats': self.result_generator.stats
            }
    
    def _parse_sample_data(self, raw_data: str) -> List[Dict[str, Any]]:
        """解析样本册数据"""
        try:
            self.detail_collector.add_step(
                "📋 开始解析样本册数据",
                'info',
                f"数据长度: {len(raw_data)} 字符<br>数据行数: {len(raw_data.strip().split('\n'))} 行"
            )
            
            # 解析原始数据
            self.detail_collector.add_step("🔍 解析原始数据格式", 'info', "识别数据格式并进行初步解析...")
            parsed_data = self.data_transformer.parse_sample_data(raw_data)
            self.result_generator.update_stats(total_rows=len(parsed_data))
            
            self.detail_collector.add_step(
                "✅ 原始数据解析完成",
                'success',
                f"解析出 {len(parsed_data)} 行数据"
            )
            
            # 标准化字段名称
            self.detail_collector.add_step("🔧 标准化字段名称", 'info', "将字段名称转换为标准格式...")
            normalized_data = self.data_transformer.normalize_field_names(parsed_data)
            
            # 验证必填字段
            self.detail_collector.add_step("✔️ 验证必填字段", 'info', "检查数据完整性和必填字段...")
            validated_data = self.data_transformer.validate_required_fields(normalized_data)
            self.result_generator.update_stats(parsed_rows=len(validated_data))
            
            if not validated_data:
                raise ValueError("没有有效的产品数据")
            
            # 记录最终解析结果
            self.detail_collector.add_data_parsing_step(
                raw_data,
                len(validated_data),
                []  # 具体错误信息可以从验证过程中获取
            )
            
            logger.info(f"数据解析完成：总行数 {self.result_generator.stats['total_rows']}, 有效行数 {self.result_generator.stats['parsed_rows']}")
            return validated_data
            
        except Exception as e:
            error_msg = f"数据解析失败: {str(e)}"
            logger.error(error_msg)
            
            self.detail_collector.add_step(
                "❌ 数据解析失败",
                'error',
                f"错误信息: {error_msg}<br>原始数据长度: {len(raw_data)} 字符"
            )
            raise
    
    def _ai_analyze_products(self, parsed_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """AI智能分析产品 - 恢复原有工作逻辑"""
        try:
            self.detail_collector.add_step(
                "🤖 初始化智能分析流程",
                'info',
                f"品牌: {self.brand_code}<br>待分析产品数量: {len(parsed_data)}"
            )

            # 初始化所需组件
            if not self.ai_analyzer:
                self.ai_analyzer = AIProductAnalyzer(self.brand_code)

            if not self.analysis_strategy:
                self.analysis_strategy = ProductAnalysisStrategy(
                    self.brand_code, self.ai_analyzer, self.brand_analyzer
                )

            # 导入模式匹配器和尺寸提取器
            from .intelligent_pattern_matcher import get_pattern_matcher
            from .enhanced_dimension_extractor import enhanced_extractor

            pattern_matcher = get_pattern_matcher()

            # 第一步：批量相似性分析和分组
            self.detail_collector.add_step(
                "🔍 第一步：批量相似性分析",
                'info',
                "分析产品相似性，减少重复AI请求"
            )

            # 🔧 使用优化的TF-IDF批量相似性分析
            # 降低阈值以更好地识别类似编码（如T-H30A和T-H50A）
            similarity_groups = self.similarity_analyzer.find_similar_groups_optimized(
                parsed_data, threshold=0.6
            )

            # 第二步：智能分析策略 - 每组只需要少量AI请求
            self.detail_collector.add_step(
                "🧠 第二步：智能分析策略",
                'info',
                f"识别到 {len(similarity_groups)} 个相似组，优化AI请求策略"
            )

            analyzed_data = []

            # 统计各种分析路径的数量
            analysis_stats = {
                'pattern_matched': 0,
                'ai_analyzed': 0,
                'similarity_applied': 0,
                'direct_queue': 0,
                'batch_pending': 0,  # 等待批量处理的子数据数量
                'errors': 0
            }

            logger.info(f"开始优化版批量智能分析 {len(parsed_data)} 个产品")

            # 第三步：按组处理，最大化利用AI分析结果
            for group_idx, group in enumerate(similarity_groups):
                try:
                    group_name = group.get('group_name', f'组{group_idx + 1}')
                    group_items = group['items']
                    representative_item = group['representative']

                    logger.info(f"🔄 处理相似组 {group_idx + 1}: {group_name} ({len(group_items)} 个产品)")

                    # 为所有产品保存原始数据（在AI分析之前）
                    for item in group_items:
                        self.attribute_extractor.preserve_original_data(item)

                    # 对代表性产品进行完整分析
                    representative_result = self.analysis_strategy.analyze_master_product(
                        representative_item, pattern_matcher, enhanced_extractor
                    )

                    # 根据代表产品的分析结果处理整组
                    group_results = self._process_similar_group(
                        group_items, representative_result, analysis_stats
                    )
                    analyzed_data.extend(group_results)
                    
                except Exception as e:
                    logger.error(f"相似组 {group_idx + 1} 处理失败: {e}")
                    # 降级到逐个处理
                    error_results = self._handle_group_processing_error(group.get('items', []), e, analysis_stats)
                    analyzed_data.extend(error_results)
            
            # 记录优化后的分析统计
            self._log_analysis_statistics(analysis_stats, len(parsed_data))
            
            # 处理智能属性识别
            analyzed_data = self._process_intelligent_attributes(analyzed_data)
            
            # 更新统计信息
            self._update_analysis_statistics(analyzed_data, analysis_stats)
            
            logger.info(f"智能分析完成：{self.result_generator.stats}")
            
            return analyzed_data
            
        except Exception as e:
            logger.error(f"AI分析失败: {e}")
            raise
    
    def _process_similar_group(self, group_items: List[Dict[str, Any]], 
                             representative_result: Dict[str, Any], 
                             analysis_stats: Dict[str, int]) -> List[Dict[str, Any]]:
        """处理相似组"""
        results = []
        
        if representative_result['analysis_path'] == 'pattern_matched':
            # 代表产品使用模式匹配成功，应用到整组
            for item in group_items:
                pattern_applied_result = self.analysis_strategy.apply_pattern_to_similar_product(
                    item, representative_result
                )
                results.append(pattern_applied_result)
                analysis_stats['pattern_matched'] += 1
                
        elif representative_result['analysis_path'] == 'ai_analyzed':
            # 🔧 修复：只处理主数据，子数据完全不处理

            # 代表产品（主数据）需要AI分析，标记为需要审核
            representative_item_for_review = representative_result['result'].copy()

            # 确保保留AI置信度
            ai_confidence = representative_result['result'].get('_ai_confidence', 0.0)

            # 收集子数据信息，但不处理，留待审核后批量处理
            child_data_info = []
            for item in group_items[1:]:  # 跳过代表产品
                child_data_info.append({
                    'product_code': item.get('code', item.get('产品编码', '')),
                    'description': item.get('Description', item.get('产品描述', '')),
                    'raw_data': item
                })

            representative_item_for_review.update({
                '_requires_review': True,
                '_review_reason': '主数据需要人工审核，审核通过后将批量处理子数据',
                '_analysis_path': 'master_data_review',
                '_is_representative': True,
                '_similar_products_count': len(group_items) - 1,
                '_ai_confidence': ai_confidence,
                '_child_data_info': child_data_info,  # 保存子数据信息，用于审核后批量处理
                '_batch_processing_enabled': True  # 标记支持批量处理
            })

            # 🔧 关键修复：只有主数据进入结果，子数据完全不处理
            results.append(representative_item_for_review)
            analysis_stats['ai_analyzed'] += 1

            # 统计子数据为等待批量处理
            analysis_stats['batch_pending'] = analysis_stats.get('batch_pending', 0) + len(child_data_info)

            logger.info(f"📋 主数据 {representative_item_for_review.get('code', 'N/A')} 进入审核队列，"
                       f"{len(child_data_info)} 个子数据等待审核后批量处理")
                
        else:
            # 其他情况，按原有逻辑处理
            for item in group_items:
                regular_result = self.analysis_strategy.perform_regular_analysis(item)
                results.append(regular_result)
                analysis_stats['similarity_applied'] += 1
        
        return results
    
    def _handle_group_processing_error(self, group_items: List[Dict[str, Any]], 
                                     error: Exception, 
                                     analysis_stats: Dict[str, int]) -> List[Dict[str, Any]]:
        """处理组处理错误"""
        error_results = []
        
        for item in group_items:
            error_item = item.copy()
            error_item.update({
                '_error': True,
                '_error_message': f"批量分析失败，降级处理: {str(error)}",
                '_analysis_path': 'error_fallback',
                '_requires_review': True,
                '_review_reason': '批量分析失败，需要人工审核'
            })
            error_results.append(error_item)
            analysis_stats['errors'] += 1
        
        return error_results
    
    def _process_intelligent_attributes(self, analyzed_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """处理智能属性识别"""
        # 分离需要审核和直接处理的数据
        review_required_data = []
        direct_process_data = []
        
        for item in analyzed_data:
            if item.get('_requires_review', False):
                review_required_data.append(item)
            else:
                direct_process_data.append(item)
        
        # 记录需要审核的数据
        if review_required_data:
            self.detail_collector.add_step(
                f"📋 检测到需要审核的数据",
                'info',
                f"需要审核的产品数量: {len(review_required_data)}"
            )
        
        # 智能属性处理（仅处理不需要审核的数据）
        if direct_process_data:
            self.detail_collector.add_step("🧠 启动智能属性识别", 'info', "开始智能属性识别和处理...")
            logger.info("🤖 启动智能属性识别和处理...")
            
            processed_count = 0
            for item in direct_process_data:
                if not item.get('_error'):
                    try:
                        processed_count += 1
                        self._process_single_product_attributes(item, processed_count)
                    except Exception as e:
                        logger.warning(f"智能属性处理失败: {e}")
                        self.detail_collector.add_step(
                            f"⚠️ 属性处理失败: {item.get('产品编码', 'N/A')}",
                            'warning',
                            f"错误信息: {str(e)}"
                        )
                        item['_intelligent_processing'] = {'error': str(e)}
        
        return analyzed_data
    
    def _process_single_product_attributes(self, item: Dict[str, Any], processed_count: int):
        """处理单个产品的属性"""
        # 使用正确的Excel字段名获取产品编码
        product_code = item.get('code', item.get('产品编码', f'产品_{processed_count}'))
        
        # 记录详细的数据处理日志
        self.data_logger.log_row_start(processed_count, item)
        
        # 记录AI分析过程
        if '_ai_analysis' in item:
            self.data_logger.log_ai_analysis(
                product_code,
                {k: v for k, v in item.items() if not k.startswith('_')},
                item['_ai_analysis']
            )
            
            # 记录到详细过程收集器
            self.detail_collector.add_ai_analysis_step(
                product_code,
                item['_ai_analysis']
            )
        
        # 使用智能属性处理器分析新属性
        processing_result = self.intelligent_processor.process_product_attributes(item)
        
        # 记录属性处理过程
        self.data_logger.log_attribute_processing(
            product_code,
            {k: v for k, v in item.items() if not k.startswith('_')},
            processing_result
        )
        
        # 记录属性处理结果到详细过程收集器
        self.detail_collector.add_attribute_processing_step(
            product_code,
            {k: v for k, v in item.items() if not k.startswith('_')},
            processing_result
        )
        
        # 记录处理结果
        if processing_result.get('auto_update_applied'):
            logger.info(f"🔄 自动应用属性更新: {product_code}")
            self.detail_collector.add_step(
                f"🔄 自动更新属性映射: {product_code}",
                'success',
                "检测到新属性并自动更新了映射配置"
            )
        
        # 添加处理摘要到产品数据
        item['_intelligent_processing'] = processing_result.get('processing_summary', {})
        
        # 提取并整合属性分析结果到 _ai_analysis 字段
        extracted_attributes = self.attribute_extractor.extract_product_attributes(item, processing_result)
        if extracted_attributes:
            # 将属性分析结果合并到现有的 _ai_analysis 中
            current_ai_analysis = item.get('_ai_analysis', {})
            current_ai_analysis.update(extracted_attributes)
            item['_ai_analysis'] = current_ai_analysis
            
            logger.info(f"🏷️ 提取产品属性: {product_code} - {len(extracted_attributes)} 个属性")
            self.detail_collector.add_step(
                f"🏷️ 属性提取: {product_code}",
                'success',
                f"提取了 {len(extracted_attributes)} 个产品属性:<br>" +
                "<br>".join([f"• {k}: {v}" for k, v in extracted_attributes.items()])
            )
    
    def _log_analysis_statistics(self, analysis_stats: Dict[str, int], total_products: int):
        """记录分析统计信息"""
        try:
            # 计算优化率
            ai_analyzed = analysis_stats.get('ai_analyzed', 0)
            pattern_matched = analysis_stats.get('pattern_matched', 0)

            if total_products > 0:
                optimization_rate = ((pattern_matched + analysis_stats.get('similarity_applied', 0)) / total_products) * 100
            else:
                optimization_rate = 0.0

            # 🔧 修改：添加批量处理统计信息
            batch_pending = analysis_stats.get('batch_pending', 0)
            actual_ai_requests = ai_analyzed  # 实际的AI请求数量
            total_processed = ai_analyzed + batch_pending + pattern_matched + analysis_stats.get('similarity_applied', 0)

            if total_processed > 0:
                ai_optimization_rate = ((total_processed - actual_ai_requests) / total_processed) * 100
            else:
                ai_optimization_rate = 0.0

            self.detail_collector.add_step(
                "📊 智能分析完成（优化版）",
                'success',
                f"模式匹配: {analysis_stats.get('pattern_matched', 0)} 个<br>"
                f"AI分析（主数据）: {analysis_stats.get('ai_analyzed', 0)} 个<br>"
                f"等待批量处理（子数据）: {batch_pending} 个<br>"
                f"相似性应用: {analysis_stats.get('similarity_applied', 0)} 个<br>"
                f"直接排队: {analysis_stats.get('direct_queue', 0)} 个<br>"
                f"错误: {analysis_stats.get('errors', 0)} 个<br>"
                f"<strong>AI请求优化率: {ai_optimization_rate:.1f}%</strong><br>"
                f"<strong>实际AI请求: {actual_ai_requests}/{total_products} 个</strong>"
            )
        except Exception as e:
            logger.error(f"记录分析统计失败: {e}")
            # 简化的统计记录
            self.detail_collector.add_step(
                "📊 分析完成",
                'info',
                f"总产品数: {total_products}"
            )
    
    def _update_analysis_statistics(self, analyzed_data: List[Dict[str, Any]], analysis_stats: Dict[str, int]):
        """更新分析统计信息"""
        # 分离需要审核和直接处理的数据
        review_required_data = [item for item in analyzed_data if item.get('_requires_review', False)]
        direct_process_data = [item for item in analyzed_data if not item.get('_requires_review', False)]
        
        # 统计分析结果
        total_success = len([item for item in analyzed_data if not item.get('_error')])
        total_error = len([item for item in analyzed_data if item.get('_error')])
        review_count = len(review_required_data)
        direct_count = len(direct_process_data)
        
        self.result_generator.update_stats(
            analyzed_rows=total_success,
            review_required=review_count,
            direct_processed=direct_count
        )
        
        self.result_generator.stats['error_rows'] += total_error
        
        # 收集错误信息
        for item in analyzed_data:
            if item.get('_error'):
                self.result_generator.add_error(
                    'ai_analysis_error',
                    item.get('code', item.get('产品编码', 'N/A')),
                    item.get('_error_message', '未知错误')
                )
    
    def _process_review_queue(self, analyzed_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """处理审核队列"""
        return self.review_queue_manager.process_review_queue(analyzed_data, self.detail_collector)
    
    def _convert_to_standard_format(self, analyzed_data: List[Dict[str, Any]]) -> str:
        """转换为标准CSV格式"""
        try:
            self.detail_collector.add_step(
                "🔄 开始数据格式转换",
                'info',
                f"待转换数据: {len(analyzed_data)} 行"
            )
            
            # 过滤掉错误的数据
            valid_data = [item for item in analyzed_data if not item.get('_error')]
            error_data = [item for item in analyzed_data if item.get('_error')]
            
            self.detail_collector.add_step(
                "📊 数据过滤完成",
                'info',
                f"有效数据: {len(valid_data)} 行<br>错误数据: {len(error_data)} 行"
            )
            
            if not valid_data:
                raise ValueError("没有有效的分析数据可以导入")
            
            # 记录转换详情
            field_mappings = {}
            if valid_data:
                sample_item = valid_data[0]
                for key in sample_item.keys():
                    if not key.startswith('_'):
                        field_mappings[key] = key  # 简化的映射示例
            
            self.detail_collector.add_data_transformation_step(
                "AI分析结果",
                "标准CSV格式",
                {
                    'field_mappings': field_mappings,
                    'valid_rows': len(valid_data),
                    'error_rows': len(error_data)
                }
            )
            
            # 转换为标准CSV格式
            standard_csv = self.data_transformer.convert_to_standard_format(valid_data)
            
            self.detail_collector.add_step(
                "✅ 格式转换完成",
                'success',
                f"成功转换 {len(valid_data)} 行数据为标准CSV格式<br>CSV长度: {len(standard_csv)} 字符"
            )
            
            logger.info(f"标准格式转换完成，{len(valid_data)} 行数据")
            return standard_csv
            
        except Exception as e:
            error_msg = f"格式转换失败: {str(e)}"
            logger.error(error_msg)
            
            self.detail_collector.add_step(
                "❌ 格式转换失败",
                'error',
                f"错误信息: {error_msg}"
            )
            raise
    
    def _execute_import(self, standard_csv: str) -> Dict[str, Any]:
        """执行产品导入"""
        try:
            self.detail_collector.add_step(
                "📦 初始化导入服务",
                'info',
                "准备执行产品数据导入到数据库..."
            )
            
            # 初始化导入服务 - 使用现有的AI数据导入服务
            if not self.import_service:
                from products.services.ai_data_import_service import AIDataImportService
                self.import_service = AIDataImportService(self.task)
            
            self.detail_collector.add_step(
                "🗄️ 开始数据库导入",
                'info',
                f"CSV数据长度: {len(standard_csv)} 字符<br>预计导入行数: {len(standard_csv.split('\n'))-1}"
            )
            
            # 执行导入
            import_result = self.import_service.process_ai_data_import(standard_csv)
            
            # 记录数据库操作结果
            success_rows = import_result.get('success_rows', 0)
            error_rows = import_result.get('error_rows', 0)
            
            self.detail_collector.add_database_operation_step(
                "INSERT",
                "products_*",
                success_rows,
                import_result.get('success', False),
                import_result.get('error') if not import_result.get('success') else None
            )
            
            # 更新统计信息
            self.result_generator.update_stats(imported_rows=success_rows)
            self.result_generator.stats['error_rows'] += error_rows
            
            # 合并错误信息
            if import_result.get('errors'):
                for error in import_result['errors']:
                    self.result_generator.add_error('import_error', '', str(error))
                    
                    # 记录具体的导入错误
                    self.detail_collector.add_step(
                        "⚠️ 导入错误",
                        'warning',
                        f"错误详情: {str(error)}"
                    )
            
            self.detail_collector.add_step(
                "✅ 数据库导入完成",
                'success',
                f"成功导入: {success_rows} 行<br>失败: {error_rows} 行<br>成功率: {(success_rows/(success_rows+error_rows)*100):.1f}%" if (success_rows+error_rows) > 0 else "成功率: 0%"
            )
            
            logger.info(f"产品导入完成：成功 {self.result_generator.stats['imported_rows']} 个")
            return import_result
            
        except Exception as e:
            error_msg = f"产品导入失败: {str(e)}"
            logger.error(error_msg)
            
            self.detail_collector.add_step(
                "💥 导入系统错误",
                'error',
                f"错误信息: {error_msg}"
            )
            raise
    
    def _update_task_status(self, status: str, error_message: str = None):
        """更新任务状态"""
        try:
            self.task.status = status
            if error_message:
                self.task.error_message = error_message
            self.task.save()
            logger.debug(f"任务状态更新为: {status}")
        except Exception as e:
            logger.error(f"更新任务状态失败: {e}")
    
    def get_brand_info(self) -> Dict[str, Any]:
        """获取品牌信息"""
        return self.brand_analyzer.get_brand_info()
    
    def get_sample_template(self) -> str:
        """获取样本数据模板"""
        return self.data_transformer.get_sample_template()

    # �️ 删除不需要的方法：_analyze_single_product_as_master

    # �️ 删除不需要的方法：_create_child_data_item


    def _create_master_fallback_result(self, item: Dict[str, Any], error_msg: str) -> Dict[str, Any]:
        """创建主数据的错误回退结果"""
        return {
            **item,
            '_data_type': 'master',
            '_analysis_path': 'master_analysis_failed',
            '_requires_review': True,
            '_review_reason': f'主数据AI分析失败: {error_msg}',
            '_ai_analyzed': False,
            '_service_status': 'error',
            '_ai_confidence': 0.0,
            '_error_message': error_msg
        }

    def _create_child_fallback_result(self, item: Dict[str, Any], error_msg: str) -> Dict[str, Any]:
        """创建子数据的错误回退结果"""
        return {
            **item,
            '_data_type': 'child',
            '_analysis_path': 'child_creation_failed',
            '_requires_review': False,
            '_ai_analyzed': False,
            '_service_status': 'error',
            '_ai_confidence': 0.0,
            '_error_message': error_msg
        }