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
                base_url="https://api.deepseek.com"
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
    
    def analyze_single_product(self, product: Dict[str, Any]) -> Dict[str, Any]:
        """
        分析单个产品

        Args:
            product: 包含Description和code字段的产品数据

        Returns:
            分析后的产品数据
        """
        description = product.get('Description', '')
        code = product.get('code', '')

        if not code:
            raise ValueError("产品编码不能为空")

        # 如果AI客户端不可用，使用备用解析器
        if not self.client:
            logger.info(f"使用备用解析器分析产品: {code}")
            analyzed_data = self._fallback_analyze_product(description, code)
        else:
            # 构建AI分析提示
            prompt = self._build_analysis_prompt(description, code)

            # 调用DeepSeek API
            ai_response = self._call_deepseek_api(prompt)

            # 解析AI响应
            analyzed_data = self._parse_ai_response(ai_response)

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

    def _call_deepseek_api(self, prompt: str) -> str:
        """调用DeepSeek API"""
        if not self.client:
            raise ValueError("DeepSeek客户端未初始化")

        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "你是一位专业的产品编码分析专家，请严格按照要求分析产品编码并返回JSON格式的结果。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,  # 降低随机性，提高一致性
                max_tokens=1000
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"调用DeepSeek API失败: {e}")
            raise
    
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
