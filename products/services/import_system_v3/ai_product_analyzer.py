"""
AI产品分析器
使用DeepSeek API进行智能产品编码分析和数据转换
"""

import json
import logging
import re
from typing import Dict, List, Optional, Any

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    OpenAI = None

from .brand_analyzer import BrandAnalyzer
from .brand_prompts.prompt_manager import prompt_manager
from .enhanced_dimension_extractor import enhanced_extractor
from .ai_service_health_checker import get_health_checker, is_ai_service_available
from .intelligent_pattern_matcher import get_pattern_matcher

logger = logging.getLogger(__name__)

class AIProductAnalyzer:
    """AI产品分析器，使用DeepSeek API进行智能分析"""
    
    def __init__(self, brand_code: str = 'royana', api_key: str = None):
        """
        初始化AI产品分析器

        Args:
            brand_code: 品牌代码
            api_key: DeepSeek API密钥
        """
        self.brand_code = brand_code  # 添加品牌代码属性
        self.brand_analyzer = BrandAnalyzer(brand_code)
        self.client = None

        # 检查OpenAI库是否可用
        if not OPENAI_AVAILABLE:
            logger.warning("OpenAI库未安装，AI分析功能将使用备用解析器")
            return

        # 初始化DeepSeek客户端
        if not api_key:
            from django.conf import settings
            api_key = getattr(settings, 'DEEPSEEK_API_KEY', None)

        if not api_key:
            logger.warning("DeepSeek API密钥未配置，AI分析功能将使用备用解析器")
            return

        try:
            self.client = OpenAI(
                api_key=api_key,
                base_url="https://api.deepseek.com",
                timeout=300.0  # 设置5分钟超时，适应DeepSeek服务器繁忙时的等待
            )
            logger.info(f"AI产品分析器初始化完成，品牌: {self.brand_analyzer.brand_name}")
        except Exception as e:
            logger.error(f"初始化DeepSeek客户端失败: {e}")
            self.client = None
    
    def analyze_product_batch(self, products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        批量分析产品数据
        
        Args:
            products: 产品数据列表，每个元素包含Description和code字段
            
        Returns:
            分析后的产品数据列表
        """
        results = []
        
        for i, product in enumerate(products, 1):
            logger.info(f"正在分析第{i}/{len(products)}个产品: {product.get('code', 'N/A')}")
            
            try:
                analyzed_product = self.analyze_single_product(product)
                results.append(analyzed_product)
                logger.debug(f"产品分析完成: {analyzed_product.get('产品编码', 'N/A')}")
            except Exception as e:
                logger.error(f"产品分析失败: {product.get('code', 'N/A')}, 错误: {e}")
                # 添加错误产品，保持数据完整性
                error_product = self._create_error_product(product, str(e))
                results.append(error_product)
        
        logger.info(f"批量分析完成，成功分析 {len([r for r in results if not r.get('_error')])} 个产品")
        return results
    
    def analyze_single_product(self, product: Dict[str, Any], force_ai_analysis: bool = False,
                             context: Dict[str, Any] = None, disable_fallback: bool = False) -> Dict[str, Any]:
        """
        分析单个产品

        Args:
            product: 包含Description和code字段的产品数据
            force_ai_analysis: 是否强制使用AI分析（用于尺寸不完整的情况）
            context: 分析上下文信息（包含dimension_check等）
            disable_fallback: 是否禁用备用解析器

        Returns:
            分析后的产品数据
        """
        # 支持新的产品数据格式
        description = product.get('Description', product.get('产品描述', ''))
        code = product.get('code', product.get('产品编码', ''))

        if not code:
            raise ValueError("产品编码不能为空")

        # 如果提供了上下文，优先使用上下文中的尺寸检查结果
        if context and 'dimension_check' in context:
            dimension_check_result = context['dimension_check']
            logger.debug(f"使用上下文中的尺寸检查结果: {code}")
        else:
            # 2. 进行尺寸完整性检查
            dimension_check_result = self._check_dimension_completeness_before_analysis(description, code)

        # 1. 首先尝试智能模式匹配（除非强制AI分析）
        if not force_ai_analysis:
            pattern_match_result = self._try_pattern_matching(code, description)
        else:
            pattern_match_result = None
            logger.debug(f"跳过模式匹配（强制AI分析）: {code}")

        # 3. 根据模式匹配和完整性检查结果决定分析策略
        if pattern_match_result and pattern_match_result.match_score >= 0.85 and not force_ai_analysis:
            # 高置信度模式匹配，直接使用模式解析
            logger.info(f"使用高置信度模式匹配: {code} -> {pattern_match_result.pattern.pattern_name}")
            analyzed_data = self._apply_pattern_matching_result(description, code, pattern_match_result)
            analyzed_data['_dimension_check'] = dimension_check_result
            analyzed_data['_pattern_match'] = {
                'pattern_name': pattern_match_result.pattern.pattern_name,
                'match_score': pattern_match_result.match_score,
                'match_type': pattern_match_result.match_type
            }
            return analyzed_data

        elif force_ai_analysis or dimension_check_result['requires_ai_analysis']:
            # 需要AI分析的情况 - 强制使用AI，不降级到备用解析器
            logger.info(f"尺寸不完整，强制使用AI分析: {code}")

            # 检查AI服务健康状态，如果不可用则尝试强制恢复
            if not is_ai_service_available('deepseek'):
                logger.warning(f"AI服务不可用，尝试强制恢复: {code}")
                # 强制执行健康检查，尝试恢复服务
                health_checker = get_health_checker()
                health_check_result = health_checker.force_health_check('deepseek')

                if not health_check_result.get('available', False):
                    logger.error(f"AI服务强制恢复失败，无法进行AI分析: {code}")
                    # 不使用备用解析器，直接标记为需要人工审核
                    analyzed_data = self._create_ai_unavailable_result(description, code, dimension_check_result)
                    return analyzed_data

            if not self.client:
                logger.warning(f"尺寸不完整但AI客户端不可用，尝试重新初始化: {code}")
                # 尝试重新初始化AI客户端
                self._try_reinitialize_ai_client()

                if not self.client:
                    logger.error(f"AI客户端初始化失败，无法进行AI分析: {code}")
                    # 不使用备用解析器，直接标记为需要人工审核
                    analyzed_data = self._create_ai_unavailable_result(description, code, dimension_check_result)
                    return analyzed_data

            logger.info(f"使用AI分析产品（尺寸不完整）: {code}")
            # 构建AI分析提示
            prompt = self._build_analysis_prompt(description, code)

            # 调用DeepSeek API
            ai_response = self._call_deepseek_api(prompt)

            # 解析AI响应
            analyzed_data = self._parse_ai_response(ai_response)

            # 标记为需要审核
            analyzed_data['_requires_review'] = True
            analyzed_data['_review_reason'] = dimension_check_result.get('reason', '尺寸不完整')
            analyzed_data['_dimension_check'] = dimension_check_result
            analyzed_data['_service_status'] = 'ai_analyzed'

        else:
            # 尺寸完整，可以使用备用解析器或AI分析
            if not is_ai_service_available('deepseek') or not self.client:
                if disable_fallback:
                    # 禁用备用解析器，标记为需要人工审核
                    logger.warning(f"AI服务不可用且禁用备用解析器，标记为需要审核: {code}")
                    analyzed_data = self._create_ai_unavailable_result(description, code, dimension_check_result)
                    analyzed_data['_fallback_disabled'] = True
                else:
                    logger.info(f"使用备用解析器分析产品（尺寸完整）: {code}")
                    analyzed_data = self._fallback_analyze_product(description, code)
                    analyzed_data['_service_status'] = 'fallback_used'
            else:
                # AI服务可用，使用AI分析以保证质量
                logger.info(f"使用AI分析产品（尺寸完整）: {code}")
                try:
                    prompt = self._build_analysis_prompt(description, code)
                    ai_response = self._call_deepseek_api(prompt)
                    analyzed_data = self._parse_ai_response(ai_response)
                    analyzed_data['_service_status'] = 'ai_analyzed'
                except Exception as e:
                    if disable_fallback:
                        # 禁用备用解析器，AI失败时标记为需要人工审核
                        logger.error(f"AI分析失败且禁用备用解析器，标记为需要审核: {code}, 错误: {e}")
                        analyzed_data = self._create_ai_unavailable_result(description, code, dimension_check_result)
                        analyzed_data['_ai_error'] = str(e)
                        analyzed_data['_fallback_disabled'] = True
                    else:
                        logger.warning(f"AI分析失败，降级到备用解析器: {code}, 错误: {e}")
                        analyzed_data = self._fallback_analyze_product(description, code)
                        analyzed_data['_service_status'] = 'ai_failed_fallback'

            # 添加完整性检查结果
            analyzed_data['_dimension_check'] = dimension_check_result

        # 合并原始数据和AI分析结果
        result = self._merge_product_data(product, analyzed_data)

        return result
    
    def _build_analysis_prompt(self, description: str, code: str) -> str:
        """构建AI分析提示"""
        # 使用新的品牌提示词管理器
        prompt_template = prompt_manager.get_prompt_template(self.brand_code)

        user_prompt = f"""
请分析以下产品信息：

产品描述: {description}
产品编码: {code}

请严格按照上述规则进行分析，并以JSON格式返回结果。
"""

        return prompt_template + "\n\n" + user_prompt
    
    def _fallback_analyze_product(self, description: str, code: str) -> Dict[str, Any]:
        """备用产品分析器（不依赖AI API）"""
        logger.debug(f"使用备用分析器处理: {code}")

        # 使用品牌分析器进行基础分析
        series_info = self.brand_analyzer.analyze_series_code(code)
        cabinet_info = self.brand_analyzer.analyze_cabinet_type(code)

        # 使用增强尺寸提取器
        dimension_result = enhanced_extractor.extract_dimensions_comprehensive(
            code, description, self.brand_code
        )

        # 提取尺寸信息
        dimensions = dimension_result['dimensions']
        width = dimensions['width']
        height = dimensions['height']
        depth = dimensions['depth']

        # 记录尺寸提取详情
        logger.debug(f"增强尺寸提取结果: {dimensions}")
        if dimension_result.get('fusion_details'):
            for detail in dimension_result['fusion_details']:
                logger.debug(f"  {detail}")

        # 提取开门方向
        door_swing = self._extract_door_swing(code)

        # 从描述中提取额外属性
        additional_attrs = enhanced_extractor.extract_additional_attributes(description)

        # 生成产品描述
        if not description:
            description = self._generate_description(series_info, cabinet_info, width, height, depth)

        # 构建基础结果
        result = {
            "产品描述": description,
            "产品编码": code,
            "系列": series_info.get('series_name', ''),
            "类型代码": cabinet_info.get('cabinet_type', ''),
            "宽度": width,
            "高度": height,
            "深度": depth,
            "配置代码": self._extract_config_code(code),
            "开门方向": door_swing,
            "备注": "使用增强备用解析器分析"
        }

        # 添加从描述中提取的额外属性
        result.update(additional_attrs)

        # 添加尺寸提取的详细信息（用于调试）
        if dimension_result.get('total_confidence', 0) > 0:
            result["_dimension_confidence"] = dimension_result['total_confidence']
            result["_dimension_sources"] = dimension_result.get('fusion_details', [])

        return result

    def _call_deepseek_api(self, prompt: str, max_retries: int = 2) -> str:
        """
        调用DeepSeek API，包含重试机制和健康检查

        Args:
            prompt: 提示词
            max_retries: 最大重试次数

        Returns:
            API响应内容
        """
        if not self.client:
            raise ValueError("DeepSeek客户端未初始化")

        # 检查服务健康状态
        if not is_ai_service_available('deepseek'):
            raise ValueError("DeepSeek服务当前不可用（熔断器开启）")

        last_exception = None

        for attempt in range(max_retries + 1):
            try:
                logger.debug(f"调用DeepSeek API，尝试 {attempt + 1}/{max_retries + 1}")

                response = self.client.chat.completions.create(
                    model="deepseek-chat",
                    messages=[
                        {"role": "system", "content": "你是一位专业的产品编码分析专家，请严格按照要求分析产品编码并返回JSON格式的结果。"},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.1,  # 降低随机性，提高一致性
                    max_tokens=1000,
                    timeout=300  # 设置5分钟超时，适应DeepSeek服务器繁忙时的等待
                )

                if response and response.choices:
                    # 成功调用，更新健康检查器
                    health_checker = get_health_checker()
                    health_checker._update_service_status('deepseek', {
                        'available': True,
                        'response_time': None,
                        'error': None
                    })

                    return response.choices[0].message.content
                else:
                    raise ValueError("API响应为空")

            except Exception as e:
                last_exception = e
                error_msg = str(e)
                logger.warning(f"DeepSeek API调用失败（尝试 {attempt + 1}/{max_retries + 1}）: {error_msg}")

                # 更新健康检查器
                health_checker = get_health_checker()
                health_checker._update_service_status('deepseek', {
                    'available': False,
                    'response_time': None,
                    'error': error_msg
                })

                # 如果不是最后一次尝试，等待后重试
                if attempt < max_retries:
                    import time

                    # 检查错误类型
                    is_network_error = any(keyword in error_msg.lower() for keyword in [
                        'ssl', 'timeout', 'connection', 'network', 'recv', 'read', 'socket'
                    ])
                    is_server_busy = any(keyword in error_msg.lower() for keyword in [
                        '503', 'server busy', 'service unavailable', 'busy'
                    ])

                    # 根据错误类型设置等待时间
                    if is_server_busy:
                        # DeepSeek服务器繁忙，使用更长的等待时间
                        wait_time = min(30 + (attempt * 15), 120)  # 30-120秒等待
                        logger.info(f"检测到DeepSeek服务器繁忙，等待 {wait_time} 秒后重试...")
                    elif is_network_error:
                        wait_time = min(10 + (attempt * 5), 30)  # 10-30秒等待
                        logger.info(f"检测到网络错误，等待 {wait_time} 秒后重试...")

                        # 尝试重新初始化客户端
                        if attempt == 1:  # 第二次尝试时重新初始化
                            logger.info("尝试重新初始化DeepSeek客户端...")
                            try:
                                api_key = getattr(settings, 'DEEPSEEK_API_KEY', '')
                                if api_key:
                                    self.client = OpenAI(
                                        api_key=api_key,
                                        base_url="https://api.deepseek.com",
                                        timeout=300.0  # 设置5分钟超时
                                    )
                                    logger.info("DeepSeek客户端重新初始化成功")
                            except Exception as reinit_e:
                                logger.error(f"重新初始化DeepSeek客户端失败: {reinit_e}")
                    else:
                        wait_time = 2 ** attempt  # 指数退避

                    time.sleep(wait_time)

        # 所有重试都失败
        logger.error(f"DeepSeek API调用最终失败: {last_exception}")
        raise last_exception
    
    def _parse_ai_response(self, response: str) -> Dict[str, Any]:
        """解析AI响应"""
        try:
            # 尝试提取JSON部分
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                json_str = json_match.group()
                return json.loads(json_str)
            else:
                # 如果没有找到JSON，尝试直接解析整个响应
                return json.loads(response)
                
        except json.JSONDecodeError as e:
            logger.error(f"解析AI响应失败: {e}")
            logger.error(f"原始响应: {response}")
            
            # 返回基本的解析结果
            return self._fallback_parse(response)
    
    def _fallback_parse(self, response: str) -> Dict[str, Any]:
        """备用解析方法，当JSON解析失败时使用"""
        logger.warning("使用备用解析方法")
        
        # 基本的文本解析逻辑
        result = {
            "产品描述": "",
            "产品编码": "",
            "系列": "",
            "类型代码": "",
            "宽度": 0,
            "高度": 0,
            "深度": 0,
            "配置代码": "",
            "开门方向": "",
            "备注": f"AI解析失败，原始响应: {response[:200]}..."
        }
        
        return result
    
    def _merge_product_data(self, original: Dict[str, Any], analyzed: Dict[str, Any]) -> Dict[str, Any]:
        """合并原始数据和AI分析结果"""
        # 创建标准化的产品数据结构
        result = {
            # 标准字段（与现有导入系统兼容）
            "产品描述 (Description)": analyzed.get("产品描述", original.get('Description', '')),
            "产品编码 (Code)": analyzed.get("产品编码", original.get('code', '')),
            "系列 (Series)": analyzed.get("系列", ''),
            "类型代码 (Type_Code)": analyzed.get("类型代码", ''),
            "宽度 (Width_cm)": self._safe_int(analyzed.get("宽度", 0)),
            "高度 (Height_cm)": self._safe_int(analyzed.get("高度", 0)),
            "深度 (Depth_cm)": self._safe_int(analyzed.get("深度", 0)),
            "配置代码 (Config_Code)": analyzed.get("配置代码", ''),
            "开门方向 (Door_Swing)": analyzed.get("开门方向", ''),
            "备注 (Remarks)": analyzed.get("备注", ''),
            
            # 价格等级（从原始数据复制）
            "等级Ⅰ": original.get('Ⅰ', ''),
            "等级Ⅱ": original.get('Ⅱ', ''),
            "等级Ⅲ": original.get('Ⅲ', ''),
            "等级Ⅳ": original.get('Ⅳ', ''),
            "等级Ⅴ": original.get('Ⅴ', ''),
        }
        
        # 添加元数据
        result['_ai_analyzed'] = True
        result['_brand'] = self.brand_analyzer.brand_code
        result['_original_data'] = original
        
        return result
    
    def _create_error_product(self, original: Dict[str, Any], error_msg: str) -> Dict[str, Any]:
        """创建错误产品数据"""
        return {
            "产品描述 (Description)": original.get('Description', ''),
            "产品编码 (Code)": original.get('code', ''),
            "系列 (Series)": '',
            "类型代码 (Type_Code)": '',
            "宽度 (Width_cm)": 0,
            "高度 (Height_cm)": 0,
            "深度 (Depth_cm)": 0,
            "配置代码 (Config_Code)": '',
            "开门方向 (Door_Swing)": '',
            "备注 (Remarks)": f"AI分析失败: {error_msg}",
            "等级Ⅰ": original.get('Ⅰ', ''),
            "等级Ⅱ": original.get('Ⅱ', ''),
            "等级Ⅲ": original.get('Ⅲ', ''),
            "等级Ⅳ": original.get('Ⅳ', ''),
            "等级Ⅴ": original.get('Ⅴ', ''),
            '_error': True,
            '_error_message': error_msg,
            '_original_data': original
        }
    
    def _extract_dimensions_from_code(self, code: str) -> tuple:
        """从产品编码中提取尺寸信息"""
        width, height, depth = 0, 0, 0

        try:
            # 查找尺寸代码模式 (如 -7256- 或 -21563-)
            dimension_match = re.search(r'-(\d{4,5})-', code)
            if dimension_match:
                dimension_str = dimension_match.group(1)
                if len(dimension_str) == 4:
                    # 4位数字：前2位高度，后2位深度
                    height = int(dimension_str[:2])
                    depth = int(dimension_str[2:])
                elif len(dimension_str) == 5:
                    # 5位数字：前3位高度，后2位深度
                    height = int(dimension_str[:3])
                    depth = int(dimension_str[3:])

            # 查找宽度（通常在类型代码后）
            width_match = re.search(r'[A-Z]+(\d{2,3})', code)
            if width_match:
                width = int(width_match.group(1))

        except (ValueError, AttributeError) as e:
            logger.debug(f"提取尺寸失败: {e}")

        return width, height, depth

    def _extract_door_swing(self, code: str) -> str:
        """提取开门方向"""
        if 'L/R' in code:
            return 'L/R'
        elif '-L' in code:
            return 'L'
        elif '-R' in code:
            return 'R'
        return ''

    def _extract_config_code(self, code: str) -> str:
        """提取配置代码"""
        # 查找特殊配置代码 (如 -10- 或 -30-)
        config_match = re.search(r'-(\d{1,2})-', code)
        if config_match:
            return config_match.group(1)
        return ''

    def _generate_description(self, series_info: Dict, cabinet_info: Dict, width: int, height: int, depth: int) -> str:
        """生成产品描述"""
        series_name = series_info.get('series_name', '未知系列')
        cabinet_type = cabinet_info.get('cabinet_type_name', '未知类型')

        description = f"{series_name} {cabinet_type}"

        if width > 0 or height > 0 or depth > 0:
            dimensions = []
            if width > 0:
                dimensions.append(f"宽{width}cm")
            if height > 0:
                dimensions.append(f"高{height}cm")
            if depth > 0:
                dimensions.append(f"深{depth}cm")

            if dimensions:
                description += f" ({' '.join(dimensions)})"

        return description

    def _safe_int(self, value: Any) -> int:
        """安全的整数转换"""
        try:
            if isinstance(value, (int, float)):
                return int(value)
            elif isinstance(value, str):
                # 提取数字部分
                numbers = re.findall(r'\d+', value)
                if numbers:
                    return int(numbers[0])
            return 0
        except (ValueError, TypeError):
            return 0

    def _check_dimension_completeness_before_analysis(self, description: str, code: str) -> Dict[str, Any]:
        """
        在分析前检查尺寸完整性

        Args:
            description: 产品描述
            code: 产品编码

        Returns:
            完整性检查结果
        """
        # 使用增强尺寸提取器进行初步尺寸提取
        dimension_result = enhanced_extractor.extract_dimensions_comprehensive(
            code, description, self.brand_code
        )

        # 检查尺寸完整性
        completeness_result = enhanced_extractor.check_dimension_completeness(
            dimension_result['dimensions'], code, self.brand_code
        )

        # 添加提取详情
        completeness_result['extraction_details'] = dimension_result

        logger.debug(f"尺寸完整性检查 - 编码: {code}, 完整: {completeness_result['is_complete']}, 需要AI: {completeness_result['requires_ai_analysis']}")

        return completeness_result

    def _try_reinitialize_ai_client(self):
        """尝试重新初始化AI客户端"""
        try:
            logger.info("尝试重新初始化AI客户端...")

            # 重新检查API密钥
            api_key = getattr(settings, 'DEEPSEEK_API_KEY', None) or os.getenv('DEEPSEEK_API_KEY')
            if not api_key:
                logger.error("DEEPSEEK_API_KEY未配置")
                return False

            # 重新初始化客户端
            self.client = OpenAI(
                api_key=api_key,
                base_url="https://api.deepseek.com",
                timeout=300.0  # 设置5分钟超时，适应DeepSeek服务器繁忙时的等待
            )

            # 测试连接
            test_response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[{"role": "user", "content": "test"}],
                max_tokens=10
            )

            if test_response:
                logger.info("AI客户端重新初始化成功")
                return True
            else:
                logger.error("AI客户端测试失败")
                self.client = None
                return False

        except Exception as e:
            logger.error(f"重新初始化AI客户端失败: {e}")
            self.client = None
            return False

    def _create_ai_unavailable_result(self, description: str, code: str, dimension_check_result: Dict[str, Any]) -> Dict[str, Any]:
        """
        创建AI不可用时的结果（不使用备用解析器）

        Args:
            description: 产品描述
            code: 产品编码
            dimension_check_result: 尺寸检查结果

        Returns:
            AI不可用的产品分析结果
        """
        # 创建基础结果，包含最少的必要信息
        result = {
            "产品描述": description,
            "产品编码": code,
            "系列": "未知",
            "类型代码": "未知",
            "宽度": 0,
            "高度": 0,
            "深度": 0,
            "配置代码": "",
            "开门方向": "未知",
            "备注": "AI服务不可用，需要人工审核",

            # 标记为需要审核
            "_requires_review": True,
            "_review_reason": "尺寸不完整且AI服务不可用，无法进行AI分析",
            "_dimension_check": dimension_check_result,
            "_service_status": "ai_force_required_but_unavailable",
            "_analysis_method": "none",  # 表示没有使用任何分析方法
            "_error": "AI服务不可用，无法完成强制AI分析"
        }

        # 尝试从编码中提取基础信息（不依赖AI）
        try:
            # 使用品牌分析器提取基础信息
            series_info = self.brand_analyzer.analyze_series_code(code)
            cabinet_info = self.brand_analyzer.analyze_cabinet_type(code)

            if series_info.get('series_name'):
                result["系列"] = series_info['series_name']

            if cabinet_info.get('cabinet_type'):
                result["类型代码"] = cabinet_info['cabinet_type']

            # 提取开门方向
            door_swing = self._extract_door_swing(code)
            if door_swing:
                result["开门方向"] = door_swing

            # 提取配置代码
            config_code = self._extract_config_code(code)
            if config_code:
                result["配置代码"] = config_code

        except Exception as e:
            logger.warning(f"提取基础编码信息失败: {e}")

        logger.info(f"创建AI不可用结果: {code} - 强制要求人工审核")
        return result

    def _try_pattern_matching(self, code: str, description: str) -> Optional:
        """
        尝试智能模式匹配

        Args:
            code: 产品编码
            description: 产品描述

        Returns:
            最佳匹配结果或None
        """
        try:
            pattern_matcher = get_pattern_matcher()
            best_match = pattern_matcher.get_best_pattern(code, self.brand_code)

            if best_match:
                logger.debug(f"找到模式匹配: {code} -> {best_match.pattern.pattern_name} (分数: {best_match.match_score:.3f})")
                return best_match
            else:
                logger.debug(f"未找到匹配模式: {code}")
                return None

        except Exception as e:
            logger.warning(f"模式匹配失败: {code}, 错误: {e}")
            return None

    def _apply_pattern_matching_result(self, description: str, code: str, match_result) -> Dict[str, Any]:
        """
        应用模式匹配结果

        Args:
            description: 产品描述
            code: 产品编码
            match_result: 模式匹配结果

        Returns:
            解析后的产品数据
        """
        pattern = match_result.pattern

        try:
            # 使用模式的正则表达式提取数据
            test_result = pattern.test_pattern(code)

            if test_result['matched']:
                extracted_data = test_result['extracted_data']

                # 构建标准化的产品数据
                result = {
                    "产品描述": description,
                    "产品编码": code,
                    "系列": pattern.series,
                    "类型代码": pattern.get_cabinet_type_display(),
                    "宽度": self._safe_int(extracted_data.get('width', 0)),
                    "高度": 0,  # 需要进一步解析
                    "深度": 0,  # 需要进一步解析
                    "配置代码": extracted_data.get('cabinet_type', ''),
                    "开门方向": extracted_data.get('door_direction', '未知'),
                    "备注": f"通过模式匹配解析: {pattern.pattern_name}",

                    # 内部标记
                    "_analysis_method": "pattern_matching",
                    "_pattern_id": pattern.id,
                    "_pattern_name": pattern.pattern_name,
                    "_match_score": match_result.match_score,
                    "_match_type": match_result.match_type,
                    "_extracted_raw": extracted_data
                }

                # 尝试解析高度深度代码
                height_depth_code = extracted_data.get('height_depth_code')
                if height_depth_code and len(height_depth_code) == 4:
                    try:
                        height_part = int(height_depth_code[:2])
                        depth_part = int(height_depth_code[2:])

                        # 根据柜体类型调整
                        cabinet_type = extracted_data.get('cabinet_type', '').upper()
                        if cabinet_type.startswith('U'):  # 地柜
                            result["高度"] = height_part if height_part > 30 else height_part + 70
                            result["深度"] = depth_part if depth_part > 20 else depth_part + 50
                        elif cabinet_type.startswith('W'):  # 吊柜
                            result["高度"] = height_part if height_part > 30 else height_part + 60
                            result["深度"] = depth_part if depth_part > 20 else depth_part + 30
                        else:
                            result["高度"] = height_part
                            result["深度"] = depth_part

                    except ValueError:
                        logger.warning(f"解析高度深度代码失败: {height_depth_code}")

                logger.info(f"模式匹配解析成功: {code} -> 宽{result['宽度']}×高{result['高度']}×深{result['深度']}")
                return result

            else:
                logger.warning(f"模式匹配失败: {code} - {test_result.get('error', '未知错误')}")
                # 降级到备用解析器
                return self._fallback_analyze_product(description, code)

        except Exception as e:
            logger.error(f"应用模式匹配结果失败: {code}, 错误: {e}")
            # 降级到备用解析器
            return self._fallback_analyze_product(description, code)
