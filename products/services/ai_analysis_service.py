"""
AI分析服务

提供统一的AI分析接口，整合多种AI模型和分析策略
创建日期：2025-07-28
"""

import logging
import time
import json
from typing import Dict, List, Any, Optional, Tuple
from django.utils import timezone
from django.db import transaction

from products.models import (
    AIAnalysisHistory, ImportRowData, KnowledgeEntry,
    CodeMappingRule, ModelPerformanceMetrics
)
from products.services.rag_knowledge_service import RAGKnowledgeService
# from products.services.ai_enhanced.deepseek_service import DeepSeekService  # 临时注释
from products.services.import_system_v3.ai_product_analyzer import AIProductAnalyzer

logger = logging.getLogger(__name__)


class AIAnalysisService:
    """AI分析服务主类"""
    
    def __init__(self, model_name: str = 'deepseek-chat', use_rag: bool = True):
        self.model_name = model_name
        self.use_rag = use_rag
        
        # 初始化AI服务
        self.deepseek_service = DeepSeekService()
        
        # 初始化RAG知识库服务
        if use_rag:
            self.rag_service = RAGKnowledgeService()
        else:
            self.rag_service = None
        
        # 分析配置
        self.config = {
            'confidence_threshold': 0.6,
            'max_retries': 3,
            'timeout_seconds': 30,
            'use_knowledge_base': True,
            'enable_learning': True,
            'batch_size': 10
        }
        
        logger.info(f"AI分析服务初始化完成: 模型={model_name}, RAG={use_rag}")
    
    def analyze_product_code(self, 
                           input_code: str,
                           description: str = '',
                           context: Dict[str, Any] = None,
                           analysis_type: str = 'code_matching') -> Dict[str, Any]:
        """
        分析产品代码
        
        Args:
            input_code: 输入的产品代码
            description: 产品描述
            context: 上下文信息
            analysis_type: 分析类型
            
        Returns:
            分析结果
        """
        start_time = time.time()
        
        try:
            logger.info(f"开始AI分析: {input_code}")
            
            # 1. 预处理输入数据
            processed_input = self._preprocess_input(input_code, description, context)
            
            # 2. 检索相关知识
            knowledge_context = self._retrieve_knowledge(processed_input) if self.use_rag else {}
            
            # 3. 构建分析提示
            prompt = self._build_analysis_prompt(processed_input, knowledge_context, analysis_type)
            
            # 4. 调用AI模型
            ai_response = self._call_ai_model(prompt)
            
            # 5. 解析和验证结果
            parsed_result = self._parse_ai_response(ai_response, input_code)
            
            # 6. 计算置信度
            confidence = self._calculate_confidence(parsed_result, knowledge_context)
            
            # 7. 记录分析历史
            processing_time = time.time() - start_time
            history_record = self._record_analysis_history(
                input_code, description, context, analysis_type,
                prompt, ai_response, parsed_result, confidence, processing_time
            )
            
            result = {
                'success': True,
                'input_code': input_code,
                'analysis_type': analysis_type,
                'suggested_mapping': parsed_result.get('mapping', {}),
                'confidence': confidence,
                'reasoning': parsed_result.get('reasoning', ''),
                'knowledge_used': len(knowledge_context.get('entries', [])),
                'processing_time': processing_time,
                'history_id': history_record.id if history_record else None,
                'model_used': self.model_name
            }
            
            logger.info(f"AI分析完成: {input_code}, 置信度: {confidence:.3f}")
            
            return result
            
        except Exception as e:
            logger.error(f"AI分析失败: {input_code}, 错误: {str(e)}")
            
            return {
                'success': False,
                'input_code': input_code,
                'error': str(e),
                'confidence': 0.0,
                'processing_time': time.time() - start_time
            }
    
    def batch_analyze(self, 
                     items: List[Dict[str, Any]],
                     analysis_type: str = 'code_matching') -> List[Dict[str, Any]]:
        """
        批量分析
        
        Args:
            items: 待分析的项目列表
            analysis_type: 分析类型
            
        Returns:
            分析结果列表
        """
        results = []
        
        logger.info(f"开始批量AI分析: {len(items)} 个项目")
        
        # 分批处理
        batch_size = self.config['batch_size']
        for i in range(0, len(items), batch_size):
            batch = items[i:i + batch_size]
            
            for item in batch:
                result = self.analyze_product_code(
                    input_code=item.get('code', ''),
                    description=item.get('description', ''),
                    context=item.get('context', {}),
                    analysis_type=analysis_type
                )
                results.append(result)
        
        logger.info(f"批量AI分析完成: {len(results)} 个结果")
        
        return results
    
    def analyze_with_feedback(self,
                            input_code: str,
                            description: str = '',
                            expected_result: Dict[str, Any] = None,
                            feedback_type: str = 'training') -> Dict[str, Any]:
        """
        带反馈的分析（用于训练和改进）
        
        Args:
            input_code: 输入代码
            description: 描述
            expected_result: 期望结果
            feedback_type: 反馈类型
            
        Returns:
            分析结果和反馈信息
        """
        # 执行正常分析
        result = self.analyze_product_code(input_code, description)
        
        if expected_result and result['success']:
            # 比较结果和期望
            feedback = self._compare_with_expected(result, expected_result)
            
            # 更新知识库（如果启用学习）
            if self.config['enable_learning'] and feedback['accuracy'] < 0.8:
                self._update_knowledge_from_feedback(input_code, expected_result, feedback)
            
            result['feedback'] = feedback
            result['learning_applied'] = self.config['enable_learning']
        
        return result
    
    def get_analysis_statistics(self, 
                              time_range_hours: int = 24) -> Dict[str, Any]:
        """
        获取分析统计信息
        
        Args:
            time_range_hours: 时间范围（小时）
            
        Returns:
            统计信息
        """
        from datetime import timedelta
        
        since_time = timezone.now() - timedelta(hours=time_range_hours)
        
        analyses = AIAnalysisHistory.objects.filter(
            created_at__gte=since_time,
            model_used=self.model_name
        )
        
        if not analyses.exists():
            return {
                'total_analyses': 0,
                'time_range_hours': time_range_hours
            }
        
        # 基础统计
        total_analyses = analyses.count()
        avg_confidence = analyses.aggregate(
            avg_confidence=models.Avg('confidence')
        )['avg_confidence'] or 0.0
        
        avg_processing_time = analyses.aggregate(
            avg_time=models.Avg('processing_time')
        )['avg_time'] or 0.0
        
        total_cost = analyses.aggregate(
            total_cost=models.Sum('cost')
        )['total_cost'] or 0.0
        
        # 置信度分布
        high_confidence = analyses.filter(confidence__gte=0.8).count()
        medium_confidence = analyses.filter(confidence__gte=0.6, confidence__lt=0.8).count()
        low_confidence = analyses.filter(confidence__lt=0.6).count()
        
        # 分析类型分布
        type_distribution = {}
        for analysis_type, _ in AIAnalysisHistory.ANALYSIS_TYPE_CHOICES:
            count = analyses.filter(analysis_type=analysis_type).count()
            if count > 0:
                type_distribution[analysis_type] = count
        
        return {
            'total_analyses': total_analyses,
            'time_range_hours': time_range_hours,
            'average_confidence': round(avg_confidence, 3),
            'average_processing_time': round(avg_processing_time, 3),
            'total_cost': float(total_cost),
            'confidence_distribution': {
                'high': high_confidence,
                'medium': medium_confidence,
                'low': low_confidence
            },
            'type_distribution': type_distribution,
            'model_used': self.model_name
        }
    
    def _preprocess_input(self, 
                         input_code: str, 
                         description: str, 
                         context: Dict[str, Any] = None) -> Dict[str, Any]:
        """预处理输入数据"""
        processed = {
            'code': input_code.strip().upper(),
            'description': description.strip() if description else '',
            'context': context or {}
        }
        
        # 提取品牌信息
        if 'ROYANA' in processed['code'].upper():
            processed['brand'] = 'ROYANA'
        elif 'NOVO' in processed['code'].upper():
            processed['brand'] = 'NOVO'
        else:
            processed['brand'] = processed['context'].get('brand', 'UNKNOWN')
        
        # 提取尺寸信息
        import re
        size_pattern = r'W(\d+).*H(\d+).*D?(\d+)?'
        size_match = re.search(size_pattern, processed['code'])
        if size_match:
            processed['dimensions'] = {
                'width': int(size_match.group(1)),
                'height': int(size_match.group(2)),
                'depth': int(size_match.group(3)) if size_match.group(3) else None
            }
        
        return processed
    
    def _retrieve_knowledge(self, processed_input: Dict[str, Any]) -> Dict[str, Any]:
        """检索相关知识"""
        if not self.rag_service:
            return {}
        
        # 构建查询文本
        query_parts = [processed_input['code']]
        if processed_input['description']:
            query_parts.append(processed_input['description'])
        if processed_input.get('brand'):
            query_parts.append(processed_input['brand'])
        
        query = ' '.join(query_parts)
        
        # 搜索知识库
        knowledge_entries = self.rag_service.search_knowledge(
            query=query,
            top_k=5,
            min_confidence=0.5,
            use_semantic_search=True
        )
        
        return {
            'query': query,
            'entries': knowledge_entries,
            'count': len(knowledge_entries)
        }
    
    def _build_analysis_prompt(self,
                              processed_input: Dict[str, Any],
                              knowledge_context: Dict[str, Any],
                              analysis_type: str) -> str:
        """构建分析提示"""

        # 根据分析类型选择不同的提示模板
        if analysis_type == 'royana_excel_analysis':
            return self._build_royana_excel_prompt(processed_input, knowledge_context)
        else:
            return self._build_default_prompt(processed_input, knowledge_context, analysis_type)

    def _build_royana_excel_prompt(self,
                                  processed_input: Dict[str, Any],
                                  knowledge_context: Dict[str, Any]) -> str:
        """构建Royana Excel数据分析提示"""
        context = processed_input.get('context', {})
        raw_data = context.get('raw_data', {})
        price_levels = context.get('price_levels', {})

        prompt_parts = [
            "你是一个专业的Royana整木定制产品分析专家。请分析以下Excel原始数据并提供完整的产品信息解析。",
            "",
            "=== 原始Excel数据 ===",
            f"产品编码(code): {processed_input['code']}",
            f"产品描述(Description): {processed_input['description']}",
        ]

        # 添加价格等级信息
        if any(price_levels.values()):
            prompt_parts.append("\n价格等级:")
            for level, price in price_levels.items():
                if price:
                    prompt_parts.append(f"  {level}: {price}")

        # 添加备注信息
        if context.get('remarks'):
            prompt_parts.append(f"\n备注(Remarks): {context['remarks']}")

        # 添加分析要求
        prompt_parts.extend([
            "",
            "=== 分析要求 ===",
            "1. 解析产品编码含义（系列、类型、尺寸等）",
            "2. 理解多行产品描述（中英文混合）",
            "3. 从描述中提取尺寸信息（如H.720 D.560）",
            "4. 分析价格等级体系",
            "5. 整合所有信息生成标准化产品数据",
            "",
            "=== 编码规则参考 ===",
            "Royana编码格式: N-U30-7256-L/R",
            "- N: 系列标识（NOVO系列）",
            "- U: 柜体类型（U=底柜）",
            "- 30: 宽度（30cm）",
            "- 7256: 高度+深度组合（72=高度72cm, 56=深度56cm）",
            "- L/R: 开门方向（左/右）",
            "",
        ])

        # 添加知识库上下文
        if knowledge_context.get('entries'):
            prompt_parts.extend([
                "=== 参考案例 ===",
            ])

            for i, entry in enumerate(knowledge_context['entries'][:2], 1):
                prompt_parts.append(
                    f"{i}. {entry['input_pattern']} -> {entry['output_mapping']}"
                )
            prompt_parts.append("")

        # 要求的输出格式
        prompt_parts.extend([
            "请提供以下格式的JSON响应:",
            "{",
            '  "analyzed_data": {',
            '    "产品名称": "标准化产品名称",',
            '    "产品编码": "原始编码",',
            '    "系列": "产品系列",',
            '    "类型代码": "柜体类型",',
            '    "宽度": 宽度数值(cm),',
            '    "高度": 高度数值(cm),',
            '    "深度": 深度数值(cm),',
            '    "开门方向": "开门方向",',
            '    "价格等级II": "价格值",',
            '    "价格等级III": "价格值",',
            '    "价格等级IV": "价格值",',
            '    "价格等级V": "价格值",',
            '    "备注": "备注信息",',
            '    "英文名称": "英文产品名称"',
            '  },',
            '  "reasoning": "详细的分析推理过程",',
            '  "confidence_factors": ["影响置信度的因素列表"],',
            '  "extracted_dimensions": {',
            '    "width_source": "宽度来源（编码/描述）",',
            '    "height_source": "高度来源",',
            '    "depth_source": "深度来源"',
            '  }',
            "}"
        ])

        return '\n'.join(prompt_parts)

    def _build_default_prompt(self,
                             processed_input: Dict[str, Any],
                             knowledge_context: Dict[str, Any],
                             analysis_type: str) -> str:
        """构建默认分析提示"""
        prompt_parts = [
            "你是一个专业的产品代码分析专家。请分析以下产品代码并提供标准化映射。",
            "",
            f"输入代码: {processed_input['code']}",
        ]

        if processed_input['description']:
            prompt_parts.append(f"产品描述: {processed_input['description']}")

        if processed_input.get('brand'):
            prompt_parts.append(f"品牌: {processed_input['brand']}")

        if processed_input.get('dimensions'):
            dims = processed_input['dimensions']
            prompt_parts.append(f"尺寸: 宽{dims['width']}mm, 高{dims['height']}mm" +
                               (f", 深{dims['depth']}mm" if dims['depth'] else ""))

        # 添加知识库上下文
        if knowledge_context.get('entries'):
            prompt_parts.extend([
                "",
                "参考知识库中的相似案例:",
            ])

            for i, entry in enumerate(knowledge_context['entries'][:3], 1):
                prompt_parts.append(
                    f"{i}. {entry['input_pattern']} -> {entry['output_mapping']} "
                    f"(置信度: {entry['confidence_score']:.2f})"
                )

        prompt_parts.extend([
            "",
            "请提供以下格式的JSON响应:",
            "{",
            '  "mapping": {',
            '    "standardized_code": "标准化代码",',
            '    "category": "产品分类",',
            '    "brand": "品牌",',
            '    "width": 宽度数值,',
            '    "height": 高度数值,',
            '    "depth": 深度数值',
            '  },',
            '  "reasoning": "分析推理过程",',
            '  "confidence_factors": ["影响置信度的因素列表"]',
            "}"
        ])

        return '\n'.join(prompt_parts)
    
    def _call_ai_model(self, prompt: str) -> str:
        """调用AI模型"""
        if self.deepseek_service.is_available():
            return self.deepseek_service.generate_response(
                prompt=prompt,
                max_tokens=1000,
                temperature=0.1
            )
        else:
            # 降级到模拟响应
            return self._generate_fallback_response(prompt)
    
    def _parse_ai_response(self, ai_response: str, input_code: str) -> Dict[str, Any]:
        """解析AI响应"""
        try:
            # 尝试解析JSON响应
            if '{' in ai_response and '}' in ai_response:
                json_start = ai_response.find('{')
                json_end = ai_response.rfind('}') + 1
                json_str = ai_response[json_start:json_end]

                parsed = json.loads(json_str)

                # 检查是否是Royana Excel分析格式
                if 'analyzed_data' in parsed:
                    # 转换为标准格式
                    analyzed_data = parsed['analyzed_data']
                    return {
                        'mapping': {
                            'standardized_code': analyzed_data.get('产品编码', input_code),
                            'product_name': analyzed_data.get('产品名称', ''),
                            'category': analyzed_data.get('类型代码', ''),
                            'brand': 'ROYANA',
                            'series': analyzed_data.get('系列', ''),
                            'width': analyzed_data.get('宽度', 0),
                            'height': analyzed_data.get('高度', 0),
                            'depth': analyzed_data.get('深度', 0),
                            'door_direction': analyzed_data.get('开门方向', ''),
                            'price_level_ii': analyzed_data.get('价格等级II', ''),
                            'price_level_iii': analyzed_data.get('价格等级III', ''),
                            'price_level_iv': analyzed_data.get('价格等级IV', ''),
                            'price_level_v': analyzed_data.get('价格等级V', ''),
                            'remarks': analyzed_data.get('备注', ''),
                            'english_name': analyzed_data.get('英文名称', '')
                        },
                        'reasoning': parsed.get('reasoning', ''),
                        'confidence_factors': parsed.get('confidence_factors', []),
                        'extracted_dimensions': parsed.get('extracted_dimensions', {}),
                        'analysis_type': 'royana_excel'
                    }

                # 验证标准格式
                elif 'mapping' in parsed:
                    return parsed

            # 如果JSON解析失败，使用规则解析
            return self._rule_based_parse(ai_response, input_code)

        except Exception as e:
            logger.warning(f"AI响应解析失败: {str(e)}, 使用规则解析")
            return self._rule_based_parse(ai_response, input_code)
    
    def _calculate_confidence(self,
                            parsed_result: Dict[str, Any],
                            knowledge_context: Dict[str, Any]) -> float:
        """计算置信度"""
        base_confidence = 0.5

        # 基于映射完整性
        mapping = parsed_result.get('mapping', {})

        # 检查是否是Royana Excel分析
        if parsed_result.get('analysis_type') == 'royana_excel':
            # Royana Excel分析的置信度计算
            if mapping.get('standardized_code'):
                base_confidence += 0.15
            if mapping.get('width', 0) > 0:
                base_confidence += 0.1
            if mapping.get('height', 0) > 0:
                base_confidence += 0.1
            if mapping.get('depth', 0) > 0:
                base_confidence += 0.1
            if mapping.get('series'):
                base_confidence += 0.1
            if mapping.get('door_direction'):
                base_confidence += 0.05

            # 价格等级完整性
            price_levels = [mapping.get(f'price_level_{level}') for level in ['ii', 'iii', 'iv', 'v']]
            filled_prices = len([p for p in price_levels if p])
            if filled_prices >= 3:
                base_confidence += 0.1
            elif filled_prices >= 2:
                base_confidence += 0.05

        else:
            # 标准分析的置信度计算
            if mapping.get('standardized_code'):
                base_confidence += 0.2
            if mapping.get('category'):
                base_confidence += 0.1
            if mapping.get('brand'):
                base_confidence += 0.1

        # 基于知识库匹配
        if knowledge_context.get('entries'):
            best_match = knowledge_context['entries'][0]
            similarity = best_match.get('similarity_score', 0.0)
            base_confidence += similarity * 0.2

        # 基于置信度因素
        confidence_factors = parsed_result.get('confidence_factors', [])
        if len(confidence_factors) >= 3:
            base_confidence += 0.1

        # 基于尺寸提取来源
        extracted_dims = parsed_result.get('extracted_dimensions', {})
        if extracted_dims:
            sources = [extracted_dims.get(f'{dim}_source') for dim in ['width', 'height', 'depth']]
            if any('编码' in str(source) for source in sources if source):
                base_confidence += 0.05  # 从编码提取的尺寸更可靠

        return min(base_confidence, 0.95)  # 最高95%

    def _record_analysis_history(self,
                               input_code: str,
                               description: str,
                               context: Dict[str, Any],
                               analysis_type: str,
                               prompt: str,
                               ai_response: str,
                               parsed_result: Dict[str, Any],
                               confidence: float,
                               processing_time: float) -> Optional[AIAnalysisHistory]:
        """记录分析历史"""
        try:
            # 估算token使用量和成本
            tokens_used = len(prompt.split()) + len(ai_response.split())
            cost = tokens_used * 0.000002  # 估算成本

            history = AIAnalysisHistory.objects.create(
                input_code=input_code,
                input_description=description,
                context_data=context or {},
                analysis_type=analysis_type,
                model_used=self.model_name,
                prompt_template=prompt,
                ai_response={'raw_response': ai_response, 'parsed_result': parsed_result},
                confidence=confidence,
                processing_time=processing_time,
                tokens_used=tokens_used,
                cost=cost
            )

            return history

        except Exception as e:
            logger.error(f"记录分析历史失败: {str(e)}")
            return None

    def _compare_with_expected(self,
                             result: Dict[str, Any],
                             expected: Dict[str, Any]) -> Dict[str, Any]:
        """比较结果与期望"""
        mapping = result.get('suggested_mapping', {})
        expected_mapping = expected.get('mapping', expected)

        # 计算各字段的匹配度
        matches = {}
        total_fields = 0
        correct_fields = 0

        for field in ['standardized_code', 'category', 'brand']:
            if field in expected_mapping:
                total_fields += 1
                actual_value = mapping.get(field, '')
                expected_value = expected_mapping.get(field, '')

                if actual_value.lower() == expected_value.lower():
                    matches[field] = 1.0
                    correct_fields += 1
                else:
                    # 计算字符串相似度
                    similarity = self._calculate_string_similarity(actual_value, expected_value)
                    matches[field] = similarity
                    if similarity > 0.8:
                        correct_fields += 0.5

        accuracy = correct_fields / total_fields if total_fields > 0 else 0.0

        return {
            'accuracy': accuracy,
            'field_matches': matches,
            'total_fields': total_fields,
            'correct_fields': correct_fields
        }

    def _update_knowledge_from_feedback(self,
                                      input_code: str,
                                      expected_result: Dict[str, Any],
                                      feedback: Dict[str, Any]):
        """从反馈更新知识库"""
        if not self.rag_service or feedback['accuracy'] > 0.8:
            return

        try:
            # 添加正确的映射到知识库
            self.rag_service.add_knowledge_entry(
                input_pattern=input_code,
                output_mapping=expected_result.get('mapping', expected_result),
                source_type='feedback_correction',
                context_data={
                    'original_accuracy': feedback['accuracy'],
                    'correction_source': 'human_feedback'
                },
                confidence_score=0.9  # 人工反馈的高置信度
            )

            logger.info(f"已从反馈更新知识库: {input_code}")

        except Exception as e:
            logger.error(f"从反馈更新知识库失败: {str(e)}")

    def _generate_fallback_response(self, prompt: str) -> str:
        """生成降级响应"""
        # 简单的规则基础响应
        if 'ROYANA' in prompt:
            return '''
            {
                "mapping": {
                    "standardized_code": "STD_ROYANA_FALLBACK",
                    "category": "地柜",
                    "brand": "ROYANA"
                },
                "reasoning": "使用降级规则分析，基于品牌ROYANA的基础映射",
                "confidence_factors": ["品牌识别", "降级模式"]
            }
            '''
        else:
            return '''
            {
                "mapping": {
                    "standardized_code": "STD_UNKNOWN_FALLBACK",
                    "category": "未知",
                    "brand": "UNKNOWN"
                },
                "reasoning": "AI服务不可用，使用降级规则分析",
                "confidence_factors": ["降级模式"]
            }
            '''

    def _rule_based_parse(self, response: str, input_code: str) -> Dict[str, Any]:
        """基于规则的响应解析"""
        # 提取关键信息
        mapping = {}

        # 尝试提取标准化代码
        if 'STD_' in response:
            import re
            std_match = re.search(r'STD_[A-Z0-9_]+', response)
            if std_match:
                mapping['standardized_code'] = std_match.group()
        else:
            mapping['standardized_code'] = f'STD_{input_code}'

        # 提取分类
        if '地柜' in response:
            mapping['category'] = '地柜'
        elif '吊柜' in response:
            mapping['category'] = '吊柜'
        elif '高柜' in response:
            mapping['category'] = '高柜'
        else:
            mapping['category'] = '未知'

        # 提取品牌
        if 'ROYANA' in response.upper():
            mapping['brand'] = 'ROYANA'
        elif 'NOVO' in response.upper():
            mapping['brand'] = 'NOVO'
        else:
            mapping['brand'] = 'UNKNOWN'

        return {
            'mapping': mapping,
            'reasoning': '基于规则解析AI响应',
            'confidence_factors': ['规则解析']
        }

    def _calculate_string_similarity(self, str1: str, str2: str) -> float:
        """计算字符串相似度"""
        if not str1 or not str2:
            return 0.0

        # 简单的编辑距离相似度
        def levenshtein_distance(s1, s2):
            if len(s1) < len(s2):
                return levenshtein_distance(s2, s1)

            if len(s2) == 0:
                return len(s1)

            previous_row = list(range(len(s2) + 1))
            for i, c1 in enumerate(s1):
                current_row = [i + 1]
                for j, c2 in enumerate(s2):
                    insertions = previous_row[j + 1] + 1
                    deletions = current_row[j] + 1
                    substitutions = previous_row[j] + (c1 != c2)
                    current_row.append(min(insertions, deletions, substitutions))
                previous_row = current_row

            return previous_row[-1]

        distance = levenshtein_distance(str1.lower(), str2.lower())
        max_len = max(len(str1), len(str2))

        return 1.0 - (distance / max_len) if max_len > 0 else 0.0


# 导入必要的模块
from django.db import models
