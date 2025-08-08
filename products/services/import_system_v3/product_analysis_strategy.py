"""
产品分析策略管理器 - V3智能分析核心模块
负责产品分析策略选择、模式匹配、AI分析和常规分析

核心功能:
- 代表产品分析策略
- 模式匹配检查
- 尺寸完整性检查
- AI分析和常规分析
"""

import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


class ProductAnalysisStrategy:
    """
    产品分析策略管理器
    
    Features:
    - 智能分析路径选择
    - 模式匹配优化
    - AI分析集成
    - 相似产品处理
    """
    
    def __init__(self, brand_code: str, ai_analyzer=None, brand_analyzer=None):
        """
        初始化分析策略管理器
        
        Args:
            brand_code: 品牌代码
            ai_analyzer: AI分析器实例
            brand_analyzer: 品牌分析器实例
        """
        self.brand_code = brand_code.lower()
        self.ai_analyzer = ai_analyzer
        self.brand_analyzer = brand_analyzer
    
    def analyze_master_product(self, item: Dict[str, Any], pattern_matcher, enhanced_extractor) -> Dict[str, Any]:
        """
        🔧 分析主数据产品 - 修复：正确的分析顺序

        正确顺序：
        1. 先使用AI分析一行数据 - 获取完整的产品信息
        2. 然后再解析code - 基于AI分析的结果进行编码解析
        3. 尺寸是否完整不作为是否进行AI分析的判断条件

        Args:
            item: 主数据产品数据
            pattern_matcher: 模式匹配器
            enhanced_extractor: 尺寸提取器

        Returns:
            分析结果，包含处理策略
        """
        product_code = item.get('code', item.get('产品编码', ''))
        product_desc = item.get('Description', item.get('产品描述', ''))

        logger.info(f"🎯 分析代表性产品: {product_code}")

        # 第一步：模式匹配检查（快速路径）
        pattern_result = self.perform_pattern_matching(
            product_code, product_desc, item, pattern_matcher
        )

        if pattern_result['use_pattern_result']:
            # 高置信度模式匹配成功
            logger.info(f"✅ 模式匹配成功: {product_code}")
            return {
                'analysis_path': 'pattern_matched',
                'result': pattern_result['result'],
                'pattern_info': pattern_result.get('pattern_info', {}),
                'can_apply_to_similar': True
            }

        # 🔧 修复：第二步直接进行AI分析（主数据必须AI分析）
        logger.info(f"🤖 主数据强制AI分析: {product_code} (原因: 主数据需要最高质量分析)")

        # 进行尺寸检查，但不作为是否AI分析的判断条件，仅作为上下文信息
        dimension_check = self.perform_dimension_completeness_check(
            product_code, product_desc, item, enhanced_extractor
        )

        # 强制AI分析，获取完整的产品信息
        ai_result = self.perform_forced_ai_analysis(
            item, dimension_check, force_no_fallback=True, is_master_data=True
        )

        return {
            'analysis_path': 'ai_analyzed',
            'result': ai_result,
            'dimension_check': dimension_check,
            'can_apply_to_similar': True,
            'master_data_analysis': True
        }
    
    def perform_pattern_matching(self, product_code: str, product_desc: str,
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
                    pattern_result = self.apply_pattern_rule_parsing(item, best_match)
                    result['use_pattern_result'] = True
                    result['result'] = pattern_result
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
    
    def apply_pattern_rule_parsing(self, item: Dict[str, Any], pattern_match) -> Dict[str, Any]:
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
            product_code = item.get('code', item.get('产品编码', ''))
            
            logger.debug(f"应用模式规则解析: {product_code}")
            
            # 应用品牌特定的解析规则
            if self.brand_analyzer:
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
    
    def perform_dimension_completeness_check(self, product_code: str, product_desc: str,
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
            else:
                logger.warning(f"⚠️ 尺寸不完整: {product_code}, 缺少: {check_result['missing_dimensions']}")
            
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
    
    def perform_forced_ai_analysis(self, item: Dict[str, Any], dimension_check: Dict[str, Any],
                                 force_no_fallback: bool = True, is_master_data: bool = False) -> Dict[str, Any]:
        """
        执行强制AI分析（禁用备用解析器）

        Args:
            item: 产品数据项
            dimension_check: 尺寸检查结果
            force_no_fallback: 是否强制禁用备用解析器
            is_master_data: 是否为主数据分析

        Returns:
            AI分析结果
        """
        try:
            product_code = item.get('code', item.get('产品编码', 'N/A'))

            # 根据是否为主数据调整分析原因
            if is_master_data:
                analysis_reason = "主数据需要最高质量AI分析"
                logger.info(f"🤖 主数据强制AI分析: {product_code} (原因: {analysis_reason})")
            else:
                analysis_reason = dimension_check.get('reason', '尺寸不完整')
                logger.info(f"🤖 强制触发AI分析: {product_code} (原因: {analysis_reason})")
            
            # 准备AI分析的上下文信息
            analysis_context = {
                'dimension_check': dimension_check,
                'force_no_fallback': force_no_fallback,
                'analysis_reason': analysis_reason,
                'brand_code': self.brand_code,
                'is_master_data': is_master_data
            }
            
            # 调用AI分析器进行单个产品分析
            if not self.ai_analyzer:
                raise ValueError("AI分析器未初始化")

            # 🔧 修复：对于主数据，强制使用AI分析，不使用备用解析器
            ai_result = self.ai_analyzer.analyze_single_product(
                item,
                force_ai_analysis=is_master_data,  # 主数据强制AI分析
                context=analysis_context,
                disable_fallback=force_no_fallback
            )
            
            if ai_result and not ai_result.get('_error'):
                # AI分析成功 - 保留原始数据，将AI分析结果存储在单独字段中
                result = item.copy()  # 保留原始数据
                
                # 提取置信度
                confidence_value = ai_result.get('_ai_confidence', 0.0)
                logger.info(f"perform_forced_ai_analysis: AI结果置信度 = {confidence_value}")
                
                result.update({
                    '_analysis_path': 'forced_ai_analysis',
                    '_dimension_check': dimension_check,
                    '_ai_context': analysis_context,
                    '_ai_analysis_result': ai_result,  # AI分析结果存储在单独字段
                    '_ai_confidence': confidence_value,  # 提取置信度到顶层
                    '_requires_review': True  # 标记需要进入审核队列
                })
                
                logger.info(f"✅ 强制AI分析完成: {product_code}")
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
    
    def perform_regular_analysis(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行常规分析（尺寸完整时的处理）

        Args:
            item: 产品数据项

        Returns:
            常规分析结果
        """
        try:
            product_code = item.get('code', item.get('产品编码', 'N/A'))
            logger.debug(f"执行常规分析: {product_code}")

            result = item.copy()

            # 🔧 修复：确保常规分析也进入审核队列，因为需要人工确认
            # 使用品牌分析器进行基础解析
            if self.brand_analyzer:
                try:
                    brand_analysis = self.brand_analyzer.analyze_product_code(product_code)
                    if brand_analysis:
                        result.update(brand_analysis)
                except Exception as e:
                    logger.warning(f"品牌分析器调用失败: {product_code}, 错误: {e}")

            # 标记分析路径
            result.update({
                '_analysis_path': 'regular_analysis',
                '_requires_review': True,  # 🔧 修复：常规分析也需要进入审核队列
                '_review_reason': '常规分析结果需要人工确认',
                '_dimension_complete': True,
                '_ai_confidence': 0.5  # 常规分析的默认置信度
            })

            logger.debug(f"✅ 常规分析完成: {product_code}")
            return result
            
        except Exception as e:
            logger.error(f"常规分析失败: {item.get('产品编码', 'N/A')}, 错误: {e}")
            error_result = item.copy()
            error_result.update({
                '_error': True,
                '_error_message': f"常规分析失败: {str(e)}",
                '_analysis_path': 'regular_analysis_error',
                '_requires_review': True,  # 出错时需要人工审核
                '_review_reason': f'常规分析失败，需要人工处理: {str(e)}',
                '_ai_confidence': 0.0  # 错误时置信度为0
            })
            return error_result
    
    def apply_pattern_to_similar_product(self, item: Dict[str, Any], representative_result: Dict[str, Any]) -> Dict[str, Any]:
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
    
    def create_similar_product_review_item(self, item: Dict[str, Any], representative_result: Dict[str, Any]) -> Dict[str, Any]:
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