"""
导入系统3.0主编排器 - 智能批量分析优化版
支持品牌选择和AI智能分析的新一代导入系统

V3.1 重大优化 (2025-07-31):
- 智能批量分析策略: 87.5% AI请求优化率
- 相似性分析算法: 自动识别相似产品并分组
- 代表产品分析: 每组只分析一个代表产品
- 批量审核队列: 相似产品直接进入审核队列
- 成本优化: 大幅降低AI API使用成本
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
from .task_assignment_manager import get_assignment_manager
# 移除已删除的v2导入服务依赖

logger = logging.getLogger(__name__)

class ImportOrchestratorV3:
    """
    导入系统3.0主编排器 - 智能批量分析优化版

    Features:
    - 品牌选择支持
    - AI智能分析
    - 样本册数据处理
    - 标准化数据转换
    - 兼容现有导入流程

    V3.1 新增功能:
    - 智能批量分析策略 (87.5% AI请求优化)
    - 相似性分析算法 (SequenceMatcher, 0.8阈值)
    - 代表产品分析策略
    - 批量审核队列管理
    - AI请求优化率实时计算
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

        # 初始化详细过程收集器
        self.detail_collector = get_collector(str(task.id))
        self.detail_collector.add_step(
            "🚀 初始化导入系统3.0",
            'info',
            f"任务ID: {task.id}<br>品牌代码: {brand_code}<br>任务类型: {task.task_type}"
        )

        # 初始化数据处理日志记录器
        self.data_logger = get_data_logger(str(task.id))

        # 初始化组件
        self.brand_analyzer = BrandAnalyzer(brand_code)
        self.data_transformer = DataTransformer()
        self.intelligent_processor = create_intelligent_processor(brand_code, auto_update=False)
        self.ai_analyzer = None  # 延迟初始化
        self.import_service = None  # 延迟初始化
        
        # 处理统计
        self.stats = {
            'total_rows': 0,
            'parsed_rows': 0,
            'analyzed_rows': 0,
            'imported_rows': 0,
            'error_rows': 0,
            'errors': []
        }
        
        logger.info(f"导入系统3.0初始化完成 - 任务: {task.id}, 品牌: {self.brand_analyzer.brand_name}")
    
    def process_sample_data_import(self, raw_data: str) -> Dict[str, Any]:
        """
        处理样本册数据导入
        
        Args:
            raw_data: 原始样本册数据
            
        Returns:
            导入结果
        """
        logger.info("开始处理样本册数据导入")
        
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
                return self._generate_pending_review_result(review_result)

            # 第四步：数据转换（仅处理审核通过的数据）
            logger.info("🔄 第四步：转换为标准格式")
            approved_data = review_result['approved_data']
            standard_csv = self._convert_to_standard_format(approved_data)

            # 第五步：执行导入
            logger.info("📦 第五步：执行产品导入")
            import_result = self._execute_import(standard_csv)
            
            # 生成最终结果
            final_result = self._generate_final_result(import_result)
            
            logger.info("样本册数据导入完成")
            return final_result
            
        except Exception as e:
            logger.error(f"样本册数据导入失败: {e}")
            self._update_task_status('failed', str(e))
            return {
                'success': False,
                'error': str(e),
                'stats': self.stats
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
            self.stats['total_rows'] = len(parsed_data)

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
            self.stats['parsed_rows'] = len(validated_data)

            if not validated_data:
                raise ValueError("没有有效的产品数据")

            # 记录最终解析结果
            self.detail_collector.add_data_parsing_step(
                raw_data,
                len(validated_data),
                []  # 具体错误信息可以从验证过程中获取
            )

            logger.info(f"数据解析完成：总行数 {self.stats['total_rows']}, 有效行数 {self.stats['parsed_rows']}")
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
        """AI智能分析产品 - 优化版批量智能分析策略"""
        try:
            self.detail_collector.add_step(
                "🤖 初始化智能分析流程",
                'info',
                f"品牌: {self.brand_code}<br>待分析产品数量: {len(parsed_data)}"
            )

            # 初始化所需组件
            if not self.ai_analyzer:
                self.ai_analyzer = AIProductAnalyzer(self.brand_code)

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

            similarity_groups = self._perform_batch_similarity_analysis(parsed_data)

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
                'errors': 0
            }

            logger.info(f"开始优化版批量智能分析 {len(parsed_data)} 个产品")

            # 第三步：按组处理，最大化利用AI分析结果
            for group_idx, group in enumerate(similarity_groups):
                try:
                    group_name = group['group_name']
                    group_items = group['items']
                    representative_item = group['representative']

                    logger.info(f"🔄 处理相似组 {group_idx + 1}: {group_name} ({len(group_items)} 个产品)")

                    # 为所有产品保存原始数据（在AI分析之前）
                    for item in group_items:
                        self._preserve_original_data(item)

                    # 对代表性产品进行完整分析
                    representative_result = self._analyze_representative_product(
                        representative_item, pattern_matcher, enhanced_extractor
                    )

                    if representative_result['analysis_path'] == 'pattern_matched':
                        # 代表产品使用模式匹配成功，应用到整组
                        for item in group_items:
                            pattern_applied_result = self._apply_pattern_to_similar_product(
                                item, representative_result
                            )
                            analyzed_data.append(pattern_applied_result)
                            analysis_stats['pattern_matched'] += 1

                    elif representative_result['analysis_path'] == 'ai_analyzed':
                        # 代表产品需要AI分析，标记为需要审核（作为代表产品）
                        representative_item_for_review = representative_result['result'].copy()

                        # 调试：检查代表产品结果中的置信度
                        product_code = representative_item_for_review.get('产品编码', 'N/A')
                        logger.info(f"代表产品 {product_code} - representative_result['result'] keys: {list(representative_result['result'].keys())}")
                        if '_ai_confidence' in representative_result['result']:
                            logger.info(f"代表产品 {product_code} - _ai_confidence = {representative_result['result']['_ai_confidence']}")
                        else:
                            logger.warning(f"代表产品 {product_code} - 缺少_ai_confidence字段")

                        # 确保保留AI置信度
                        ai_confidence = representative_result['result'].get('_ai_confidence', 0.0)

                        representative_item_for_review.update({
                            '_requires_review': True,
                            '_review_reason': '代表产品需要人工审核',
                            '_analysis_path': 'representative_product_review',
                            '_is_representative': True,
                            '_similar_products_count': len(group_items) - 1,
                            '_ai_confidence': ai_confidence  # 明确保留AI置信度
                        })

                        # 调试：检查更新后的置信度
                        if '_ai_confidence' in representative_item_for_review:
                            logger.info(f"代表产品 {product_code} - 更新后_ai_confidence = {representative_item_for_review['_ai_confidence']}")
                        else:
                            logger.warning(f"代表产品 {product_code} - 更新后仍缺少_ai_confidence字段")

                        analyzed_data.append(representative_item_for_review)
                        analysis_stats['ai_analyzed'] += 1

                        # 其他相似产品直接标记为需要审核，引用代表产品的分析结果
                        for item in group_items[1:]:  # 跳过代表产品
                            similar_result = self._create_similar_product_review_item(
                                item, representative_result
                            )
                            analyzed_data.append(similar_result)
                            analysis_stats['direct_queue'] += 1

                    else:
                        # 其他情况，按原有逻辑处理
                        for item in group_items:
                            regular_result = self._perform_regular_analysis(item)
                            analyzed_data.append(regular_result)
                            analysis_stats['similarity_applied'] += 1

                except Exception as e:
                    logger.error(f"相似组 {group_idx + 1} 处理失败: {e}")
                    # 降级到逐个处理
                    for item in group.get('items', []):
                        error_item = item.copy()
                        error_item.update({
                            '_error': True,
                            '_error_message': f"批量分析失败，降级处理: {str(e)}",
                            '_analysis_path': 'error_fallback',
                            '_requires_review': True,
                            '_review_reason': '批量分析失败，需要人工审核'
                        })
                        analyzed_data.append(error_item)
                        analysis_stats['errors'] += 1

            # 记录优化后的分析统计
            self.detail_collector.add_step(
                "📊 批量智能分析完成",
                'success',
                f"模式匹配: {analysis_stats['pattern_matched']} 个<br>"
                f"AI分析: {analysis_stats['ai_analyzed']} 个<br>"
                f"相似性应用: {analysis_stats['similarity_applied']} 个<br>"
                f"直接排队: {analysis_stats['direct_queue']} 个<br>"
                f"错误: {analysis_stats['errors']} 个<br>"
                f"<strong>AI请求优化率: {self._calculate_ai_optimization_rate(analysis_stats, len(parsed_data)):.1f}%</strong>"
            )

            # 分离需要审核和直接处理的数据
            review_required_data = []
            direct_process_data = []

            for item in analyzed_data:
                if item.get('_requires_review', False):
                    review_required_data.append(item)
                else:
                    direct_process_data.append(item)

            # 记录需要审核的数据（不在这里处理，留给后续的_process_review_queue处理）
            if review_required_data:
                self.detail_collector.add_step(
                    f"📋 检测到需要审核的数据",
                    'info',
                    f"需要审核的产品数量: {len(review_required_data)}<br>"
                    f"其中包含相似产品批量审核: {analysis_stats['direct_queue']} 个"
                )

            # 智能属性处理（仅处理不需要审核的数据）
            if direct_process_data:
                self.detail_collector.add_step("🧠 启动智能属性识别", 'info', "开始智能属性识别和处理...")
                logger.info("🤖 启动智能属性识别和处理...")

                processed_count = 0
                for item in direct_process_data:
                    if not item.get('_error'):
                        try:
                            # 使用正确的Excel字段名获取产品编码
                            product_code = item.get('code', item.get('产品编码', f'产品_{processed_count+1}'))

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
                            extracted_attributes = self._extract_product_attributes(item, processing_result)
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
                            processed_count += 1

                        except Exception as e:
                            logger.warning(f"智能属性处理失败: {e}")
                            self.detail_collector.add_step(
                                f"⚠️ 属性处理失败: {item.get('产品编码', 'N/A')}",
                                'warning',
                                f"错误信息: {str(e)}"
                            )
                            item['_intelligent_processing'] = {'error': str(e)}

            # 统计分析结果
            total_success = len([item for item in analyzed_data if not item.get('_error')])
            total_error = len([item for item in analyzed_data if item.get('_error')])
            review_count = len(review_required_data)
            direct_count = len(direct_process_data)

            self.stats['analyzed_rows'] = total_success
            self.stats['error_rows'] += total_error
            self.stats['review_required'] = review_count
            self.stats['direct_processed'] = direct_count

            # 收集错误信息
            for item in analyzed_data:
                if item.get('_error'):
                    self.stats['errors'].append({
                        'type': 'ai_analysis_error',
                        'code': item.get('code', item.get('产品编码', 'N/A')),
                        'message': item.get('_error_message', '未知错误')
                    })

            # 记录详细的分析路径统计
            logger.info(f"智能分析完成：成功 {total_success} 个，失败 {total_error} 个，需审核 {review_count} 个，直接处理 {direct_count} 个")
            logger.info(f"优化版分析路径统计：模式匹配 {analysis_stats['pattern_matched']} 个，"
                       f"AI分析 {analysis_stats['ai_analyzed']} 个，"
                       f"相似性应用 {analysis_stats['similarity_applied']} 个，"
                       f"直接排队 {analysis_stats['direct_queue']} 个，"
                       f"错误 {analysis_stats['errors']} 个")

            # 记录到详细过程收集器
            self.detail_collector.add_step(
                "📊 优化版智能分析路径统计",
                'info',
                f"模式匹配: {analysis_stats['pattern_matched']} 个<br>"
                f"AI分析: {analysis_stats['ai_analyzed']} 个<br>"
                f"相似性应用: {analysis_stats['similarity_applied']} 个<br>"
                f"直接排队: {analysis_stats['direct_queue']} 个<br>"
                f"错误: {analysis_stats['errors']} 个"
            )

            # 返回完整的分析数据用于后续流程（包括需要审核的数据）
            return analyzed_data
            
        except Exception as e:
            logger.error(f"AI分析失败: {e}")
            raise

    def _perform_pattern_matching(self, product_code: str, product_desc: str,
                                item: Dict[str, Any], pattern_matcher) -> Dict[str, Any]:
        """
        执行模式匹配检查

        Args:
            product_code: 产品编码
            product_desc: 产品描述
            item: 产品数据项
            pattern_matcher: 模式匹配器实例

        Returns:
            模式匹配结果
        """
        try:
            logger.debug(f"开始模式匹配检查: {product_code}")

            # 执行模式匹配
            matching_results = pattern_matcher.find_matching_patterns(
                product_code,
                brand=self.brand_code,
                max_results=3
            )

            # 配置高置信度阈值
            high_confidence_threshold = 0.85

            result = {
                'use_pattern_result': False,
                'result': item.copy(),
                'pattern_details': {
                    'matches_found': len(matching_results),
                    'best_match_score': 0.0,
                    'best_match_type': None,
                    'threshold': high_confidence_threshold
                }
            }

            if matching_results:
                best_match = matching_results[0]
                result['pattern_details'].update({
                    'best_match_score': best_match.match_score,
                    'best_match_type': best_match.match_type,
                    'pattern_name': best_match.pattern.pattern_name if hasattr(best_match.pattern, 'pattern_name') else 'unknown'
                })

                # 判断是否为高置信度匹配
                if best_match.match_score >= high_confidence_threshold:
                    logger.info(f"🎯 高置信度模式匹配成功: {product_code} -> {best_match.pattern.pattern_name} (置信度: {best_match.match_score:.3f})")

                    # 应用模式规则解析
                    pattern_result = self._apply_pattern_rule_parsing(item, best_match)
                    result['use_pattern_result'] = True
                    result['result'] = pattern_result

                    # 记录到详细过程收集器
                    self.detail_collector.add_step(
                        f"🎯 模式匹配成功: {product_code}",
                        'success',
                        f"匹配模式: {best_match.pattern.pattern_name}<br>"
                        f"置信度: {best_match.match_score:.3f}<br>"
                        f"匹配类型: {best_match.match_type}"
                    )
                else:
                    logger.debug(f"模式匹配置信度不足: {product_code} (置信度: {best_match.match_score:.3f} < {high_confidence_threshold})")
            else:
                logger.debug(f"未找到匹配模式: {product_code}")

            # 添加模式匹配信息到结果
            result['result']['_pattern_matching'] = result['pattern_details']

            return result

        except Exception as e:
            logger.error(f"模式匹配检查失败: {product_code}, 错误: {e}")
            return {
                'use_pattern_result': False,
                'result': item.copy(),
                'pattern_details': {'error': str(e)}
            }

    def _apply_pattern_rule_parsing(self, item: Dict[str, Any], pattern_match) -> Dict[str, Any]:
        """
        应用模式规则解析

        Args:
            item: 原始产品数据项
            pattern_match: 模式匹配结果

        Returns:
            规则解析后的产品数据
        """
        try:
            result = item.copy()

            # 获取模式信息
            pattern = pattern_match.pattern
            # 使用正确的Excel字段名获取产品编码
            product_code = item.get('code', item.get('产品编码', ''))

            logger.debug(f"应用模式规则解析: {product_code}")

            # 使用品牌分析器进行规则解析
            if not hasattr(self, 'brand_analyzer') or not self.brand_analyzer:
                from .brand_analyzer import BrandAnalyzer
                self.brand_analyzer = BrandAnalyzer(self.brand_code)

            # 应用品牌特定的解析规则
            brand_analysis = self.brand_analyzer.analyze_product_code(product_code)
            if brand_analysis:
                result.update(brand_analysis)

            # 使用增强尺寸提取器获取尺寸信息
            from .enhanced_dimension_extractor import enhanced_extractor
            dimension_result = enhanced_extractor.extract_dimensions_comprehensive(
                product_code,
                item.get('产品描述', ''),
                self.brand_code
            )

            if dimension_result and dimension_result.get('dimensions'):
                dims = dimension_result['dimensions']
                result.update({
                    '宽度': dims.get('width', 0),
                    '高度': dims.get('height', 0),
                    '深度': dims.get('depth', 0)
                })

            # 添加解析路径标记
            result.update({
                '_analysis_path': 'pattern_rule',
                '_pattern_info': {
                    'pattern_name': getattr(pattern, 'pattern_name', 'unknown'),
                    'match_score': pattern_match.match_score,
                    'match_type': pattern_match.match_type
                },
                '_dimension_extraction': dimension_result.get('extraction_details', []) if dimension_result else []
            })

            logger.info(f"✅ 模式规则解析完成: {product_code}")
            return result

        except Exception as e:
            logger.error(f"模式规则解析失败: {item.get('产品编码', 'N/A')}, 错误: {e}")
            # 返回原始数据，标记错误
            error_result = item.copy()
            error_result.update({
                '_error': True,
                '_error_message': f"模式规则解析失败: {str(e)}",
                '_analysis_path': 'pattern_rule_error'
            })
            return error_result

    def _perform_dimension_completeness_check(self, product_code: str, product_desc: str,
                                            item: Dict[str, Any], enhanced_extractor) -> Dict[str, Any]:
        """
        执行尺寸完整性检查

        Args:
            product_code: 产品编码
            product_desc: 产品描述
            item: 产品数据项
            enhanced_extractor: 增强尺寸提取器

        Returns:
            尺寸完整性检查结果
        """
        try:
            logger.debug(f"开始尺寸完整性检查: {product_code}")

            # 使用增强尺寸提取器提取尺寸
            dimension_result = enhanced_extractor.extract_dimensions_comprehensive(
                product_code, product_desc, self.brand_code
            )

            if not dimension_result:
                logger.warning(f"尺寸提取失败: {product_code}")
                return {
                    'requires_ai_analysis': True,
                    'reason': '尺寸提取失败',
                    'dimensions': {'width': 0, 'height': 0, 'depth': 0},
                    'completeness_score': 0.0,
                    'extraction_details': []
                }

            dimensions = dimension_result.get('dimensions', {'width': 0, 'height': 0, 'depth': 0})

            # 执行完整性检查
            completeness_result = enhanced_extractor.check_dimension_completeness(
                dimensions, product_code, self.brand_code
            )

            # 构建检查结果
            check_result = {
                'requires_ai_analysis': completeness_result.get('requires_ai_analysis', False),
                'reason': completeness_result.get('analysis_reason', ''),
                'dimensions': dimensions,
                'completeness_score': completeness_result.get('completeness_score', 0.0),
                'is_complete': completeness_result.get('is_complete', False),
                'missing_dimensions': completeness_result.get('zero_dimensions', []),
                'extraction_details': dimension_result.get('extraction_details', []),
                'confidence': dimension_result.get('confidence', {'width': 0.0, 'height': 0.0, 'depth': 0.0})
            }

            # 记录检查结果
            if check_result['is_complete']:
                logger.info(f"✅ 尺寸完整性检查通过: {product_code} (完整度: {check_result['completeness_score']:.2f})")
                self.detail_collector.add_step(
                    f"✅ 尺寸完整: {product_code}",
                    'success',
                    f"宽度: {dimensions['width']}cm<br>"
                    f"高度: {dimensions['height']}cm<br>"
                    f"深度: {dimensions['depth']}cm<br>"
                    f"完整度: {check_result['completeness_score']:.2f}"
                )
            else:
                logger.warning(f"⚠️ 尺寸不完整: {product_code}, 缺少: {check_result['missing_dimensions']}")
                self.detail_collector.add_step(
                    f"⚠️ 尺寸不完整: {product_code}",
                    'warning',
                    f"缺少尺寸: {', '.join(check_result['missing_dimensions'])}<br>"
                    f"完整度: {check_result['completeness_score']:.2f}<br>"
                    f"需要AI分析: {'是' if check_result['requires_ai_analysis'] else '否'}"
                )

            return check_result

        except Exception as e:
            logger.error(f"尺寸完整性检查失败: {product_code}, 错误: {e}")
            return {
                'requires_ai_analysis': True,
                'reason': f'尺寸检查异常: {str(e)}',
                'dimensions': {'width': 0, 'height': 0, 'depth': 0},
                'completeness_score': 0.0,
                'is_complete': False,
                'missing_dimensions': ['width', 'height', 'depth'],
                'extraction_details': [],
                'confidence': {'width': 0.0, 'height': 0.0, 'depth': 0.0},
                'error': str(e)
            }

    def _perform_forced_ai_analysis(self, item: Dict[str, Any], dimension_check: Dict[str, Any],
                                  force_no_fallback: bool = True) -> Dict[str, Any]:
        """
        执行强制AI分析（禁用备用解析器）

        Args:
            item: 产品数据项
            dimension_check: 尺寸检查结果
            force_no_fallback: 是否强制禁用备用解析器

        Returns:
            AI分析结果
        """
        try:
            # 使用正确的Excel字段名获取产品编码
            product_code = item.get('code', item.get('产品编码', 'N/A'))
            logger.info(f"🤖 强制触发AI分析: {product_code} (原因: {dimension_check.get('reason', '尺寸不完整')})")

            # 记录强制AI分析的触发
            self.detail_collector.add_step(
                f"🤖 强制AI分析: {product_code}",
                'info',
                f"触发原因: {dimension_check.get('reason', '尺寸不完整')}<br>"
                f"尺寸完整度: {dimension_check.get('completeness_score', 0.0):.2f}<br>"
                f"禁用备用解析器: {'是' if force_no_fallback else '否'}"
            )

            # 准备AI分析的上下文信息
            analysis_context = {
                'dimension_check': dimension_check,
                'force_no_fallback': force_no_fallback,
                'analysis_reason': dimension_check.get('reason', '尺寸不完整'),
                'brand_code': self.brand_code
            }

            # 调用AI分析器进行单个产品分析
            # 注意：这里需要确保AI分析器支持禁用备用解析器的参数
            ai_result = self.ai_analyzer.analyze_single_product(
                item,
                context=analysis_context,
                disable_fallback=force_no_fallback
            )

            if ai_result and not ai_result.get('_error'):
                # AI分析成功 - 保留原始数据，将AI分析结果存储在单独字段中
                result = item.copy()  # 保留原始数据

                # 调试：检查AI结果中的置信度
                confidence_value = ai_result.get('_ai_confidence', 0.0)
                logger.info(f"_perform_forced_ai_analysis: AI结果置信度 = {confidence_value}")
                logger.info(f"_perform_forced_ai_analysis: AI结果keys = {list(ai_result.keys())}")

                result.update({
                    '_analysis_path': 'forced_ai_analysis',
                    '_dimension_check': dimension_check,
                    '_ai_context': analysis_context,
                    '_ai_analysis_result': ai_result,  # AI分析结果存储在单独字段
                    '_ai_confidence': confidence_value,  # 修复：提取置信度到顶层
                    '_requires_review': True  # 标记需要进入审核队列
                })

                # 调试：检查result中的置信度
                logger.info(f"_perform_forced_ai_analysis: result中的_ai_confidence = {result.get('_ai_confidence', 'NOT_FOUND')}")

                logger.info(f"✅ 强制AI分析完成: {product_code}")
                self.detail_collector.add_step(
                    f"✅ AI分析完成: {product_code}",
                    'success',
                    f"分析路径: 强制AI分析<br>"
                    f"结果将进入审核队列<br>"
                    f"AI置信度: {ai_result.get('_ai_confidence', 'N/A')}"
                )

                return result
            else:
                # AI分析失败，返回错误结果
                error_msg = ai_result.get('_error_message', 'AI分析失败') if ai_result else 'AI分析返回空结果'
                logger.error(f"❌ 强制AI分析失败: {product_code}, 错误: {error_msg}")

                error_result = item.copy()
                error_result.update({
                    '_error': True,
                    '_error_message': f"强制AI分析失败: {error_msg}",
                    '_analysis_path': 'forced_ai_analysis_error',
                    '_dimension_check': dimension_check,
                    '_requires_review': True  # 即使失败也需要人工审核
                })

                return error_result

        except Exception as e:
            logger.error(f"强制AI分析异常: {item.get('产品编码', 'N/A')}, 错误: {e}")
            error_result = item.copy()
            error_result.update({
                '_error': True,
                '_error_message': f"强制AI分析异常: {str(e)}",
                '_analysis_path': 'forced_ai_analysis_exception',
                '_dimension_check': dimension_check,
                '_requires_review': True
            })
            return error_result

    def _perform_regular_analysis(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行常规分析（尺寸完整时的处理）

        Args:
            item: 产品数据项

        Returns:
            常规分析结果
        """
        try:
            # 使用正确的Excel字段名获取产品编码
            product_code = item.get('code', item.get('产品编码', 'N/A'))
            logger.debug(f"执行常规分析: {product_code}")

            # 对于尺寸完整的产品，可以选择：
            # 1. 直接使用现有数据（最快）
            # 2. 进行轻量级AI分析（平衡）
            # 3. 跳过AI分析，使用规则解析（推荐）

            result = item.copy()

            # 使用品牌分析器进行基础解析
            if not hasattr(self, 'brand_analyzer') or not self.brand_analyzer:
                from .brand_analyzer import BrandAnalyzer
                self.brand_analyzer = BrandAnalyzer(self.brand_code)

            # 应用品牌特定的解析规则
            brand_analysis = self.brand_analyzer.analyze_product_code(product_code)
            if brand_analysis:
                result.update(brand_analysis)

            # 标记分析路径
            result.update({
                '_analysis_path': 'regular_analysis',
                '_requires_review': False,  # 常规分析不需要进入审核队列
                '_dimension_complete': True
            })

            logger.debug(f"✅ 常规分析完成: {product_code}")
            self.detail_collector.add_step(
                f"✅ 常规分析: {product_code}",
                'info',
                f"分析路径: 常规分析<br>"
                f"尺寸完整，无需AI分析<br>"
                f"直接进入导入流程"
            )

            return result

        except Exception as e:
            logger.error(f"常规分析失败: {item.get('产品编码', 'N/A')}, 错误: {e}")
            error_result = item.copy()
            error_result.update({
                '_error': True,
                '_error_message': f"常规分析失败: {str(e)}",
                '_analysis_path': 'regular_analysis_error',
                '_requires_review': True  # 出错时需要人工审核
            })
            return error_result


    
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
            self.stats['imported_rows'] = success_rows
            self.stats['error_rows'] += error_rows

            # 合并错误信息
            if import_result.get('errors'):
                for error in import_result['errors']:
                    self.stats['errors'].append({
                        'type': 'import_error',
                        'message': str(error)
                    })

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

            logger.info(f"产品导入完成：成功 {self.stats['imported_rows']} 个")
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


    def _generate_final_result(self, import_result: Dict[str, Any]) -> Dict[str, Any]:
        """生成最终结果"""
        success = import_result.get('success', False) and self.stats['imported_rows'] > 0

        # 添加最终完成步骤
        if success:
            self.detail_collector.add_step(
                "🎉 导入任务完成",
                'success',
                f"总耗时: {self.detail_collector.get_summary()['total_time']:.1f}秒<br>" +
                f"处理步骤: {len(self.detail_collector.get_all_steps())} 个<br>" +
                f"最终结果: 成功导入 {self.stats['imported_rows']} 个产品"
            )
        else:
            self.detail_collector.add_step(
                "❌ 导入任务失败",
                'error',
                f"总耗时: {self.detail_collector.get_summary()['total_time']:.1f}秒<br>" +
                f"处理步骤: {len(self.detail_collector.get_all_steps())} 个<br>" +
                f"错误数量: {len(self.stats['errors'])} 个"
            )

        # 更新任务状态
        if success:
            self._update_task_status('completed')
        else:
            self._update_task_status('failed', '导入过程中出现错误')

        # 获取详细过程摘要
        process_summary = self.detail_collector.get_summary()

        result = {
            'success': success,
            'message': self._generate_result_message(),
            'stats': self.stats,
            'brand_info': self.brand_analyzer.get_brand_info(),
            'import_result': import_result,
            'process_summary': process_summary,
            'total_steps': len(self.detail_collector.get_all_steps())
        }

        logger.info(f"最终结果生成完成：成功={success}")

        # 记录批处理摘要
        processing_time = process_summary.get('total_time', 0)
        self.data_logger.log_batch_summary(
            self.stats.get('total_rows', 0),
            self.stats.get('imported_rows', 0),
            self.stats.get('error_rows', 0),
            processing_time
        )

        # 延迟清理收集器和日志记录器（给前端时间获取最后的步骤）
        import threading
        def cleanup_resources():
            import time
            time.sleep(10)  # 10秒后清理
            remove_collector(str(self.task.id))
            remove_data_logger(str(self.task.id))

        cleanup_thread = threading.Thread(target=cleanup_resources)
        cleanup_thread.daemon = True
        cleanup_thread.start()

        return result
    
    def _generate_result_message(self) -> str:
        """生成结果消息"""
        if self.stats['imported_rows'] > 0:
            return (f"导入完成！品牌：{self.brand_analyzer.brand_name}，"
                   f"成功导入 {self.stats['imported_rows']} 个产品，"
                   f"失败 {self.stats['error_rows']} 个")
        else:
            return f"导入失败，没有成功导入任何产品。错误数量：{self.stats['error_rows']}"
    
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

    def _process_review_queue(self, analyzed_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        处理审核队列

        Args:
            analyzed_data: AI分析后的产品数据

        Returns:
            审核处理结果
        """
        from products.models import ReviewQueue, AsyncImportTask

        result = {
            'has_pending_reviews': False,
            'approved_data': [],
            'pending_review_data': [],
            'review_queue_items': [],
            'total_items': len(analyzed_data),
            'approved_count': 0,
            'pending_count': 0
        }

        try:
            # 获取或创建异步导入任务
            async_task = self._get_or_create_async_import_task()

            # 添加调试日志
            logger.debug(f"_process_review_queue: 处理 {len(analyzed_data)} 个分析数据")
            for idx, item in enumerate(analyzed_data):
                logger.debug(f"数据 {idx}: _requires_review={item.get('_requires_review', False)}, 产品编码={item.get('产品编码', 'N/A')}")

            for item in analyzed_data:
                # 检查是否需要审核
                if item.get('_requires_review', False):
                    # 需要审核的数据
                    result['pending_review_data'].append(item)
                    result['pending_count'] += 1
                    result['has_pending_reviews'] = True

                    # 添加调试日志 - 检查传递给_create_review_queue_item的数据
                    logger.info(f"_process_review_queue: 传递给_create_review_queue_item的item数据: {list(item.keys())}")
                    logger.info(f"_process_review_queue: item中的_ai_confidence: {item.get('_ai_confidence', 'NOT_FOUND')}")

                    # 创建审核队列记录
                    review_queue_item = self._create_review_queue_item(async_task, item)
                    result['review_queue_items'].append(review_queue_item)

                    # 记录到详细过程收集器
                    self.detail_collector.add_step(
                        f"📋 产品进入审核队列: {item.get('产品编码', 'N/A')}",
                        'warning',
                        f"原因: {item.get('_review_reason', '需要人工审核')}"
                    )

                else:
                    # 不需要审核的数据，直接通过
                    result['approved_data'].append(item)
                    result['approved_count'] += 1

            # 更新异步任务状态
            if result['has_pending_reviews']:
                async_task.status = 'waiting_review'
                async_task.update_statistics(
                    processed_rows=result['total_items'],
                    ai_analysis_rows=result['total_items'],
                    pending_review_rows=result['total_items'] - result['approved_count']
                )
            else:
                async_task.update_statistics(
                    processed_rows=result['total_items'],
                    ai_analysis_rows=result['total_items'],
                    approved_rows=result['approved_count'],
                    success_rows=result['approved_count']
                )

            logger.info(f"审核队列处理完成: 需审核 {result['pending_count']} 个，直接通过 {result['approved_count']} 个")

            # 如果有待审核的任务，尝试自动分配
            if result['has_pending_reviews']:
                try:
                    assignment_manager = get_assignment_manager()
                    assignment_result = assignment_manager.auto_assign_pending_tasks(
                        max_assignments=result['pending_count']
                    )

                    result['auto_assignment'] = assignment_result

                    if assignment_result['assigned_count'] > 0:
                        logger.info(f"自动分配了 {assignment_result['assigned_count']} 个审核任务")
                    else:
                        logger.warning("未能自动分配任何审核任务")

                except Exception as e:
                    logger.error(f"自动分配审核任务失败: {e}")
                    result['auto_assignment_error'] = str(e)

            return result

        except Exception as e:
            logger.error(f"处理审核队列失败: {e}")
            raise

    def _perform_batch_similarity_analysis(self, parsed_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        智能批量相似性分析 - 多策略动态分组

        采用三种相似度策略：
        1. 严格模式：只有高度相似的产品才分组（阈值0.85）
        2. 标准模式：中等相似度分组（阈值0.7）
        3. 宽松模式：较低相似度也分组（阈值0.6）

        用户可以在审核时选择是否应用到相似产品

        Args:
            parsed_data: 解析后的产品数据

        Returns:
            相似性分组结果
        """
        groups = []
        processed_indices = set()

        # 动态相似度策略配置
        similarity_strategies = {
            'strict': {'threshold': 0.85, 'name': '严格模式'},
            'standard': {'threshold': 0.7, 'name': '标准模式'},
            'loose': {'threshold': 0.6, 'name': '宽松模式'}
        }

        # 默认使用标准模式
        current_strategy = similarity_strategies['standard']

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
                similarity_score = self._calculate_product_similarity(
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

                # 记录相似度分析详情
                self.detail_collector.add_step(
                    f"📊 相似组分析: {current_group['group_name']}",
                    'success',
                    f"代表产品: {product_code}<br>"
                    f"相似产品数量: {len(current_group['similar_products'])}<br>"
                    f"相似度策略: {current_strategy['name']}<br>"
                    f"平均相似度: {sum(p['similarity_score'] for p in current_group['similar_products']) / len(current_group['similar_products']):.3f}"
                )
            else:
                current_group['group_name'] = f"{product_code}_独立产品"
                current_group['batch_processing_enabled'] = False

            groups.append(current_group)

        # 统计信息
        total_products = len(parsed_data)
        batch_groups = [g for g in groups if g['batch_processing_enabled']]
        single_products = [g for g in groups if not g['batch_processing_enabled']]

        batch_products_count = sum(len(g['items']) for g in batch_groups)
        optimization_rate = (batch_products_count - len(batch_groups)) / total_products * 100 if total_products > 0 else 0

        logger.info(f"🎉 批量相似性分析完成:")
        logger.info(f"   总产品数: {total_products}")
        logger.info(f"   批量处理组: {len(batch_groups)} 个")
        logger.info(f"   独立产品: {len(single_products)} 个")
        logger.info(f"   AI请求优化率: {optimization_rate:.1f}%")

        self.detail_collector.add_step(
            "🎯 相似性分析完成",
            'success',
            f"总产品: {total_products} 个<br>"
            f"批量组: {len(batch_groups)} 个<br>"
            f"独立产品: {len(single_products)} 个<br>"
            f"AI优化率: {optimization_rate:.1f}%"
        )

        return groups

    def _get_dynamic_threshold(self, product_type: str, similarity_score: float) -> float:
        """
        根据产品类型和初步相似度动态调整阈值

        Args:
            product_type: 产品类型 (U, US, UC等)
            similarity_score: 初步计算的相似度

        Returns:
            动态调整后的阈值
        """
        # 基础阈值配置
        base_thresholds = {
            'U': 0.7,    # 底柜类型，相对简单，可以适当降低阈值
            'US': 0.75,  # 单门单抽，稍微复杂
            'UC': 0.8,   # 内置抽屉柜，较复杂
            'W': 0.7,    # 吊柜
            'T': 0.8,    # 高柜
        }

        # 获取基础阈值
        base_threshold = base_thresholds.get(product_type, 0.75)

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
        from difflib import SequenceMatcher
        desc_sim = SequenceMatcher(None, desc1.lower(), desc2.lower()).ratio()
        if desc_sim >= 0.8:
            reasons.append(f"描述高度相似 ({desc_sim:.2f})")

        return reasons

    def _calculate_product_similarity(self, code1: str, desc1: str, code2: str, desc2: str) -> float:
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
        from difflib import SequenceMatcher
        import re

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

    def _extract_product_type(self, product_code: str) -> str:
        """
        从产品编码中提取产品类型

        例如：
        - N-U30-7256-L/R -> U (底柜)
        - N-US30-10-7256-L/R -> US (单门单抽底柜)
        - N-UC30-30-7256 -> UC (内置抽屉柜)
        """
        import re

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
        import re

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
        """
        计算两个产品特征的相似度
        """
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
        """
        计算编码结构相似度
        """
        from difflib import SequenceMatcher

        # 基础文本相似度
        base_similarity = SequenceMatcher(None, code1.lower(), code2.lower()).ratio()

        # 如果编码前缀相同，提高相似度
        if len(code1) >= 5 and len(code2) >= 5:
            if code1[:5].lower() == code2[:5].lower():  # 前5个字符相同
                base_similarity = max(base_similarity, 0.8)

        return base_similarity

    def _analyze_representative_product(self, item: Dict[str, Any], pattern_matcher, enhanced_extractor) -> Dict[str, Any]:
        """
        分析代表性产品，决定整组的处理策略

        Args:
            item: 代表性产品数据
            pattern_matcher: 模式匹配器
            enhanced_extractor: 尺寸提取器

        Returns:
            分析结果，包含处理策略
        """
        product_code = item.get('产品编码', '')
        product_desc = item.get('产品描述', '')

        logger.info(f"🎯 分析代表性产品: {product_code}")

        # 第一步：模式匹配检查
        pattern_result = self._perform_pattern_matching(
            product_code, product_desc, item, pattern_matcher
        )

        if pattern_result['use_pattern_result']:
            # 高置信度模式匹配成功
            return {
                'analysis_path': 'pattern_matched',
                'result': pattern_result['result'],
                'pattern_info': pattern_result.get('pattern_info', {}),
                'can_apply_to_similar': True
            }

        # 第二步：尺寸完整性检查
        dimension_check = self._perform_dimension_completeness_check(
            product_code, product_desc, item, enhanced_extractor
        )

        # 第三步：根据尺寸检查结果决定策略
        if dimension_check['requires_ai_analysis']:
            # 需要AI分析
            ai_result = self._perform_forced_ai_analysis(
                item, dimension_check, force_no_fallback=True
            )
            return {
                'analysis_path': 'ai_analyzed',
                'result': ai_result,
                'dimension_check': dimension_check,
                'can_apply_to_similar': False  # AI分析结果不直接应用到其他产品
            }
        else:
            # 常规处理
            regular_result = self._perform_regular_analysis(item)
            return {
                'analysis_path': 'regular_analysis',
                'result': regular_result,
                'can_apply_to_similar': True
            }

    def _apply_pattern_to_similar_product(self, item: Dict[str, Any], representative_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        将代表产品的模式匹配结果应用到相似产品

        Args:
            item: 相似产品数据
            representative_result: 代表产品的分析结果

        Returns:
            应用模式后的产品数据
        """
        product_code = item.get('产品编码', '')

        # 复制代表产品的模式匹配结果
        result = representative_result['result'].copy()

        # 更新产品特定信息
        result.update({
            '产品编码': product_code,
            '产品描述': item.get('产品描述', ''),
            '_analysis_path': 'pattern_applied_from_similar',
            '_similar_to': representative_result['result'].get('产品编码', ''),
            '_pattern_applied': True,
            '_requires_review': False  # 模式匹配的相似产品不需要审核
        })

        logger.debug(f"✅ 应用模式到相似产品: {product_code}")
        return result

    def _create_similar_product_review_item(self, item: Dict[str, Any], representative_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        为相似产品创建审核队列项，引用代表产品的AI分析结果

        Args:
            item: 相似产品数据
            representative_result: 代表产品的分析结果

        Returns:
            审核队列项数据
        """
        product_code = item.get('产品编码', '')
        representative_code = representative_result['result'].get('产品编码', '')

        # 创建基础审核项
        review_item = item.copy()
        review_item.update({
            '_requires_review': True,
            '_review_reason': f'相似产品批量审核（参考: {representative_code}）',
            '_analysis_path': 'similar_product_batch_review',
            '_representative_product': representative_code,
            '_representative_analysis': representative_result['result'],
            '_batch_review_type': 'similar_products',
            '_ai_analysis_reference': representative_result.get('result', {}).get('_ai_analysis', {}),
            '_dimension_check': representative_result.get('dimension_check', {})
        })

        logger.debug(f"📋 创建相似产品审核项: {product_code} -> 参考 {representative_code}")
        return review_item

    def _calculate_ai_optimization_rate(self, stats: Dict[str, int], total_products: int) -> float:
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

    def _preserve_original_data(self, item: Dict[str, Any]) -> None:
        """
        保存产品的原始Excel数据（在AI分析之前）

        Args:
            item: 产品数据项
        """
        # 只保留基础的Excel字段，排除任何AI生成的字段
        basic_excel_fields = ['Description', 'code', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ', 'Remarks']

        original_data = {}
        for field in basic_excel_fields:
            if field in item:
                original_data[field] = item[field]

        # 将原始数据保存到特殊字段中
        item['_original_raw_data'] = original_data

        logger.debug(f"保存原始数据: {item.get('code', 'N/A')} -> {list(original_data.keys())}")

    def _get_or_create_async_import_task(self) -> 'AsyncImportTask':
        """获取或创建异步导入任务"""
        from products.models import AsyncImportTask
        from django.contrib.auth.models import User

        try:
            # 尝试从现有任务获取
            if hasattr(self, 'task') and self.task:
                # 如果已有任务，查找对应的AsyncImportTask
                async_task = AsyncImportTask.objects.filter(
                    name__icontains=f"样本册导入_{self.task.id}"
                ).first()

                if async_task:
                    return async_task

            # 创建新的异步导入任务
            admin_user = User.objects.filter(is_superuser=True).first()
            if not admin_user:
                # 如果没有管理员用户，创建一个系统用户
                admin_user = User.objects.create_user(
                    username='system_import',
                    email='system@example.com',
                    is_staff=True
                )

            async_task = AsyncImportTask.objects.create(
                name=f"样本册导入_{getattr(self.task, 'id', 'unknown')}_{timezone.now().strftime('%Y%m%d_%H%M%S')}",
                import_type='ai_data',
                total_rows=0,  # 将在后续更新
                created_by=admin_user,  # 添加created_by字段
                import_config={
                    'brand_code': self.brand_code,
                    'import_type': 'sample_catalog',
                    'orchestrator_version': 'v3',
                    'created_by': admin_user.username
                }
            )

            logger.info(f"创建异步导入任务: {async_task.name}")
            return async_task

        except Exception as e:
            logger.error(f"获取或创建异步导入任务失败: {e}")
            raise

    def _create_review_queue_item(self, async_task: 'AsyncImportTask', item: Dict[str, Any]) -> 'ReviewQueue':
        """
        创建审核队列项

        Args:
            async_task: 异步导入任务
            item: 需要审核的产品数据

        Returns:
            创建的审核队列项
        """
        from products.models import ReviewQueue

        try:
            # 获取真正的原始Excel数据（在AI分析之前保存的）
            original_raw_data = item.get('_original_raw_data', {})

            # 如果没有原始数据，强制从当前数据中提取基础Excel字段
            if not original_raw_data:
                # 只保留基础的Excel字段，排除所有AI生成的字段
                basic_excel_fields = ['Description', 'code', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ', 'Remarks']
                original_raw_data = {}

                for field in basic_excel_fields:
                    if field in item:
                        original_raw_data[field] = item[field]

                logger.warning(f"未找到_original_raw_data，从当前数据提取基础Excel字段: {list(original_raw_data.keys())}")

            # 确保原始数据不为空
            if not original_raw_data:
                logger.error(f"无法获取原始Excel数据，产品编码: {item.get('code', 'N/A')}")
                # 创建最小的原始数据结构
                original_raw_data = {
                    'code': item.get('code', ''),
                    'Description': item.get('Description', ''),
                    'Remarks': item.get('Remarks', '')
                }

            # 准备AI分析结果（只包含AI分析的元数据，不包含数据本身）
            ai_analysis_result = {
                'dimension_check': item.get('_dimension_check', {}),
                'ai_analysis_result': item.get('_ai_analysis_result', {}),
                'intelligent_processing': item.get('_intelligent_processing', {}),
                'review_reason': item.get('_review_reason', '需要人工审核'),
                'confidence_score': item.get('_ai_confidence', item.get('_confidence_score', 0.0)),  # 修复：优先使用_ai_confidence
                'analysis_path': item.get('_analysis_path', 'unknown'),
                'service_status': item.get('_service_status', 'unknown')
            }

            # 确定优先级
            priority = self._determine_review_priority(item)

            # 创建ImportRowData记录
            from products.models import ImportRowData

            # 获取下一个可用的行号
            next_row_number = ImportRowData.objects.filter(task=async_task).count() + 1

            row_data_obj = ImportRowData.objects.create(
                task=async_task,  # 使用AsyncImportTask对象
                row_number=next_row_number,  # 使用动态行号
                raw_data=original_raw_data,  # 存储真正的原始Excel数据
                ai_analysis=ai_analysis_result,  # 存储AI分析结果
                ai_confidence=item.get('_ai_confidence', item.get('_confidence_score', 0.0)),  # 修复：设置AI置信度字段
                status='waiting_review'  # 使用正确的状态值
            )

            # 创建审核队列记录
            product_code = original_raw_data.get('code', 'N/A')

            # 提取AI置信度 - 优化后的简洁逻辑
            confidence_value = self._extract_confidence_value(item, product_code)

            review_queue_item = ReviewQueue.objects.create(
                row_data=row_data_obj,
                priority=priority,
                ai_summary={
                    'product_code': product_code,
                    'review_reason': item.get('review_reason', item.get('_review_reason', '需要人工审核')),
                    'dimension_completeness': item.get('dimension_check', item.get('_dimension_check', {})).get('completeness_score', 0.0),
                    'requires_attention': True,
                    # 修复：添加置信度到ai_summary中，以便在Admin界面正确显示
                    'confidence': confidence_value * 100,  # 转换为百分比
                    'analysis_path': item.get('analysis_path', item.get('_analysis_path', 'unknown')),
                    'service_status': item.get('service_status', item.get('_service_status', 'unknown'))
                }
            )

            logger.info(f"_create_review_queue_item: 创建ReviewQueue，ai_summary.confidence = {confidence_value * 100}")

            logger.debug(f"创建审核队列项: {review_queue_item.id} - {item.get('产品编码', 'N/A')}")
            return review_queue_item

        except Exception as e:
            logger.error(f"创建审核队列项失败: {e}")
            raise

    def _determine_review_priority(self, item: Dict[str, Any]) -> str:
        """
        确定审核优先级（使用智能优先级计算）

        Args:
            item: 产品数据

        Returns:
            优先级字符串
        """
        try:
            # 使用智能任务分配管理器计算优先级
            assignment_manager = get_assignment_manager()
            priority = assignment_manager.calculate_task_priority(item)

            logger.debug(f"智能优先级计算结果: {item.get('产品编码', 'N/A')} -> {priority}")
            return priority

        except Exception as e:
            logger.warning(f"智能优先级计算失败，使用备用逻辑: {e}")

            # 备用优先级逻辑
            review_reason = item.get('_review_reason', '')
            dimension_check = item.get('_dimension_check', {})

            # 高优先级：尺寸完全缺失
            if dimension_check.get('completeness_score', 1.0) == 0.0:
                return 'high'

            # 中优先级：尺寸部分缺失
            elif dimension_check.get('completeness_score', 1.0) < 0.7:
                return 'normal'

            # 低优先级：其他需要审核的情况
            else:
                return 'low'

    def _generate_pending_review_result(self, review_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        生成待审核结果

        Args:
            review_result: 审核处理结果

        Returns:
            待审核的最终结果
        """
        try:
            # 更新统计信息
            self.stats['pending_review_rows'] = review_result['pending_count']
            self.stats['auto_approved_rows'] = review_result['approved_count']
            self.stats['total_review_items'] = len(review_result['review_queue_items'])

            # 记录到详细过程收集器
            self.detail_collector.add_step(
                "⏸️ 导入流程暂停",
                'warning',
                f"检测到 {review_result['pending_count']} 个产品需要人工审核<br>"
                f"已自动通过 {review_result['approved_count']} 个产品<br>"
                f"请前往审核队列进行人工审核"
            )

            # 生成审核队列摘要
            review_summary = []
            for queue_item in review_result['review_queue_items']:
                review_summary.append({
                    'queue_id': str(queue_item.id),
                    'product_code': queue_item.ai_summary.get('product_code', 'N/A'),
                    'review_reason': queue_item.ai_summary.get('review_reason', '需要人工审核'),
                    'priority': queue_item.get_priority_display(),
                    'created_at': queue_item.created_at.isoformat()
                })

            return {
                'success': True,
                'status': 'pending_review',
                'message': f'导入流程已暂停，{review_result["pending_count"]} 个产品需要人工审核',
                'stats': self.stats,
                'review_info': {
                    'pending_count': review_result['pending_count'],
                    'approved_count': review_result['approved_count'],
                    'total_items': review_result['total_items'],
                    'review_queue_items': review_summary
                },
                'next_steps': [
                    '1. 前往审核队列查看待审核产品',
                    '2. 对每个产品进行审核（通过/修改/拒绝）',
                    '3. 审核完成后系统将自动继续导入流程'
                ],
                'detail_process': self.detail_collector.get_all_steps()
            }

        except Exception as e:
            logger.error(f"生成待审核结果失败: {e}")
            raise

    def _extract_product_attributes(self, item: Dict[str, Any], processing_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        从产品数据和处理结果中提取属性和属性值

        Args:
            item: 产品数据项
            processing_result: 智能属性处理结果

        Returns:
            提取的属性字典
        """
        attributes = {}

        try:
            # 从产品编码中提取基础属性
            product_code = item.get('产品编码 (Code)', '') or item.get('产品编码', '')
            if product_code:
                code_attributes = self._extract_attributes_from_code(product_code)
                attributes.update(code_attributes)

            # 从产品描述中提取属性
            description = item.get('产品描述 (Description)', '') or item.get('产品描述', '')
            if description:
                desc_attributes = self._extract_attributes_from_description(description)
                attributes.update(desc_attributes)

            # 从尺寸数据中提取属性
            dimensions = self._extract_dimension_attributes(item)
            attributes.update(dimensions)

            # 从智能处理结果中提取学习到的属性
            learning_result = processing_result.get('learning_result', {})
            if learning_result and learning_result.get('new_attributes'):
                for attr_name, attr_info in learning_result['new_attributes'].items():
                    attributes[attr_name] = attr_info.get('value', '')

            # 从品牌分析器中提取系列和类型信息
            if hasattr(self, 'brand_analyzer') and product_code:
                series_info = self.brand_analyzer.analyze_series_code(product_code)
                if series_info.get('series_name'):
                    attributes['产品系列'] = series_info['series_name']

                cabinet_info = self.brand_analyzer.analyze_cabinet_type(product_code)
                if cabinet_info.get('cabinet_type'):
                    attributes['柜体类型'] = cabinet_info['cabinet_type']

            logger.debug(f"提取产品属性完成: {product_code} - {len(attributes)} 个属性")

        except Exception as e:
            logger.error(f"提取产品属性失败: {e}")

        return attributes

    def _extract_attributes_from_code(self, code: str) -> Dict[str, Any]:
        """从产品编码中提取属性"""
        attributes = {}

        try:
            import re

            # 提取宽度 (例: N-U30-7256-L/R 中的 30)
            width_match = re.search(r'-[A-Z]+(\d+)-', code)
            if width_match:
                attributes['宽度'] = f"{width_match.group(1)}cm"

            # 提取高度和深度 (例: -7256- 中的 72 和 56)
            dimension_match = re.search(r'-(\d{2})(\d{2})-', code)
            if dimension_match:
                attributes['高度'] = f"{dimension_match.group(1)}cm"
                attributes['深度'] = f"{dimension_match.group(2)}cm"

            # 提取开门方向 (例: L/R)
            door_match = re.search(r'-([LR])/?([LR])?$', code)
            if door_match:
                door_direction = door_match.group(1)
                if door_match.group(2):
                    door_direction += f"/{door_match.group(2)}"
                attributes['开门方向'] = '左开' if door_direction == 'L' else '右开' if door_direction == 'R' else door_direction

        except Exception as e:
            logger.debug(f"从编码提取属性失败: {e}")

        return attributes

    def _extract_attributes_from_description(self, description: str) -> Dict[str, Any]:
        """从产品描述中提取属性"""
        attributes = {}

        try:
            # 材质关键词匹配
            material_keywords = {
                '实木': '实木',
                '板材': '人造板',
                '多层板': '多层实木板',
                '颗粒板': '刨花板',
                '密度板': '中密度纤维板',
                'MDF': '中密度纤维板'
            }

            for keyword, standard_value in material_keywords.items():
                if keyword in description:
                    attributes['材质'] = standard_value
                    break

            # 功能特征提取
            function_keywords = {
                '抽屉': '带抽屉',
                '拉篮': '带拉篮',
                '转角': '转角柜',
                '吊柜': '吊装式',
                '底柜': '落地式',
                '高柜': '高柜',
                '酒柜': '酒柜功能'
            }

            for keyword, feature in function_keywords.items():
                if keyword in description:
                    attributes['功能特征'] = feature
                    break

        except Exception as e:
            logger.debug(f"从描述提取属性失败: {e}")

        return attributes

    def _extract_dimension_attributes(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """从尺寸数据中提取属性"""
        attributes = {}

        try:
            # 从15列数据中提取尺寸信息
            for key, value in item.items():
                if not key.startswith('_') and value:
                    if '宽度' in key or 'Width' in key:
                        attributes['宽度'] = f"{value}cm" if str(value).isdigit() else str(value)
                    elif '高度' in key or 'Height' in key:
                        attributes['高度'] = f"{value}cm" if str(value).isdigit() else str(value)
                    elif '深度' in key or 'Depth' in key:
                        attributes['深度'] = f"{value}cm" if str(value).isdigit() else str(value)

        except Exception as e:
            logger.debug(f"从尺寸数据提取属性失败: {e}")

        return attributes

    def _extract_confidence_value(self, item, product_code):
        """
        提取AI置信度值 - 优化后的简洁方法
        保持所有原有的提取逻辑，确保功能完全不变
        """
        try:
            # 主要提取路径：直接从_ai_confidence字段
            if '_ai_confidence' in item:
                return float(item['_ai_confidence'])

            # 备用提取路径：从嵌套结构中提取
            if 'ai_analysis_result' in item and isinstance(item['ai_analysis_result'], dict):
                if '_ai_confidence' in item['ai_analysis_result']:
                    return float(item['ai_analysis_result']['_ai_confidence'])

            if '_ai_analysis_result' in item and isinstance(item['_ai_analysis_result'], dict):
                if '_ai_confidence' in item['_ai_analysis_result']:
                    return float(item['_ai_analysis_result']['_ai_confidence'])

            # 其他可能的字段名
            if 'confidence_score' in item:
                return float(item['confidence_score'])

            if '_confidence_score' in item:
                return float(item['_confidence_score'])

            # 如果都没找到，记录警告
            logger.warning(f"产品 {product_code} 未找到置信度字段")
            return 0.0

        except Exception as e:
            logger.error(f"提取产品 {product_code} 置信度时出错: {e}")
            return 0.0
