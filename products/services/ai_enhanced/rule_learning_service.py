"""
智能规则学习服务
当规则引擎无法匹配属性时，使用AI学习新规则并缓存
实现渐进式学习，减少AI调用次数
"""

import json
import re
import hashlib
import time
from typing import Dict, List, Any, Optional, Tuple
from django.core.cache import cache
from django.conf import settings
from .deepseek_service import DeepSeekService
from products.utils.ai_feature_flags import AIFeatureFlags
import logging

logger = logging.getLogger(__name__)


class RuleLearningService:
    """智能规则学习服务"""
    
    def __init__(self):
        self.deepseek_service = DeepSeekService()
        self.cache_prefix = "rule_learning"
        self.cache_timeout = 86400 * 7  # 7天缓存
        
    def is_enabled(self) -> bool:
        """检查规则学习是否启用"""
        return AIFeatureFlags.is_enabled('ai_rule_learning')
    
    def get_cached_rules(self, pattern_key: str) -> Optional[List[Dict[str, Any]]]:
        """获取缓存的规则"""
        if not self.is_enabled():
            return None
            
        cache_key = f"{self.cache_prefix}:pattern:{pattern_key}"
        return cache.get(cache_key)
    
    def cache_learned_rules(self, pattern_key: str, rules: List[Dict[str, Any]]):
        """缓存学习到的规则"""
        if not self.is_enabled():
            return
            
        cache_key = f"{self.cache_prefix}:pattern:{pattern_key}"
        cache.set(cache_key, rules, self.cache_timeout)
        
        # 同时缓存到全局规则库
        self._add_to_global_rules(pattern_key, rules)
    
    def learn_attributes_from_ai(self, data: Dict[str, Any], failed_attributes: List[str]) -> Dict[str, Any]:
        """使用AI学习新的属性提取规则"""
        if not self.is_enabled() or not self.deepseek_service.enabled:
            return {'success': False, 'error': 'AI规则学习未启用'}
        
        try:
            # 生成模式键
            pattern_key = self._generate_pattern_key(data)
            
            # 检查是否已有缓存规则
            cached_rules = self.get_cached_rules(pattern_key)
            if cached_rules:
                logger.info(f"使用缓存规则: {pattern_key}")
                return {
                    'success': True,
                    'rules': cached_rules,
                    'source': 'cache'
                }
            
            # 构建AI学习提示
            learning_prompt = self._build_learning_prompt(data, failed_attributes)
            
            # 调用AI学习
            ai_result = self.deepseek_service.process({
                'task_type': 'rule_learning',
                'prompt': learning_prompt
            })
            
            if ai_result and ai_result.get('success'):
                # 解析AI学习结果
                learned_rules = self._parse_learning_result(ai_result, data)
                
                # 缓存学习到的规则
                self.cache_learned_rules(pattern_key, learned_rules)
                
                logger.info(f"AI学习新规则成功: {pattern_key}, 规则数: {len(learned_rules)}")
                
                return {
                    'success': True,
                    'rules': learned_rules,
                    'source': 'ai_learning'
                }
            else:
                return {'success': False, 'error': 'AI学习失败'}
                
        except Exception as e:
            logger.error(f"规则学习失败: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def _generate_pattern_key(self, data: Dict[str, Any]) -> str:
        """生成产品模式键，用于规则缓存"""
        # 提取关键特征
        code = data.get('code', '')
        description = data.get('description', '')
        series = data.get('series', '')
        
        # 提取编码模式
        code_pattern = self._extract_code_pattern(code)
        
        # 提取描述关键词
        desc_keywords = self._extract_description_keywords(description)
        
        # 组合特征
        features = [
            f"code_pattern:{code_pattern}",
            f"series:{series}",
            f"keywords:{','.join(desc_keywords)}"
        ]
        
        # 生成哈希键
        feature_string = "|".join(features)
        return hashlib.md5(feature_string.encode()).hexdigest()[:16]
    
    def _extract_code_pattern(self, code: str) -> str:
        """提取产品编码模式"""
        if not code:
            return "unknown"
        
        # 提取字母和数字模式
        pattern = re.sub(r'\d+', 'N', code)  # 数字替换为N
        pattern = re.sub(r'[A-Za-z]+', 'L', pattern)  # 字母替换为L
        
        return pattern[:10]  # 限制长度
    
    def _extract_description_keywords(self, description: str) -> List[str]:
        """提取描述关键词"""
        if not description:
            return []
        
        # 关键词列表
        keywords = [
            '地柜', '吊柜', '高柜', '转角柜',
            '抽屉', '拉篮', '门板',
            '左开', '右开', '双开',
            '实木', '板材', '多层板'
        ]
        
        found_keywords = []
        for keyword in keywords:
            if keyword in description:
                found_keywords.append(keyword)
        
        return found_keywords[:5]  # 最多5个关键词
    
    def _build_learning_prompt(self, data: Dict[str, Any], failed_attributes: List[str]) -> str:
        """构建AI学习提示"""
        prompt = f"""
请分析以下产品数据，学习属性提取规则：

产品信息：
- 编码：{data.get('code', '')}
- 描述：{data.get('description', '')}
- 系列：{data.get('series', '')}
- 宽度：{data.get('width', '')}
- 高度：{data.get('height', '')}
- 深度：{data.get('depth', '')}

需要学习的属性：{', '.join(failed_attributes)}

请生成可重用的提取规则，格式如下：
{{
    "rules": [
        {{
            "attribute_name": "属性名",
            "extraction_method": "regex|keyword|calculation",
            "pattern": "提取模式或关键词",
            "confidence": 0.8,
            "description": "规则描述"
        }}
    ]
}}

要求：
1. 规则要具有通用性，能适用于相似产品
2. 优先使用正则表达式和关键词匹配
3. 确保规则的准确性和可靠性
"""
        return prompt
    
    def _parse_learning_result(self, ai_result: Dict[str, Any], data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """解析AI学习结果"""
        try:
            response = ai_result.get('response', {})
            choices = response.get('choices', [])
            
            if not choices:
                return []
            
            content = choices[0].get('message', {}).get('content', '')
            
            # 清理JSON格式
            clean_content = content.strip()
            if clean_content.startswith('```json'):
                clean_content = clean_content[7:]
            if clean_content.endswith('```'):
                clean_content = clean_content[:-3]
            clean_content = clean_content.strip()
            
            # 解析JSON
            result = json.loads(clean_content)
            rules = result.get('rules', [])
            
            # 验证和标准化规则
            validated_rules = []
            for rule in rules:
                if self._validate_rule(rule):
                    validated_rules.append(rule)
            
            return validated_rules
            
        except Exception as e:
            logger.error(f"解析AI学习结果失败: {e}")
            return []
    
    def _validate_rule(self, rule: Dict[str, Any]) -> bool:
        """验证规则的有效性"""
        required_fields = ['attribute_name', 'extraction_method', 'pattern']
        
        for field in required_fields:
            if field not in rule:
                return False
        
        # 验证提取方法
        valid_methods = ['regex', 'keyword', 'calculation']
        if rule['extraction_method'] not in valid_methods:
            return False
        
        return True
    
    def _add_to_global_rules(self, pattern_key: str, rules: List[Dict[str, Any]]):
        """添加到全局规则库"""
        global_rules_key = f"{self.cache_prefix}:global_rules"
        global_rules = cache.get(global_rules_key, {})
        
        global_rules[pattern_key] = {
            'rules': rules,
            'created_at': int(time.time()),
            'usage_count': 0
        }
        
        cache.set(global_rules_key, global_rules, self.cache_timeout * 30)  # 更长的缓存时间
    
    def get_rule_statistics(self) -> Dict[str, Any]:
        """获取规则学习统计信息"""
        global_rules_key = f"{self.cache_prefix}:global_rules"
        global_rules = cache.get(global_rules_key, {})
        
        return {
            'total_patterns': len(global_rules),
            'total_rules': sum(len(pattern['rules']) for pattern in global_rules.values()),
            'cache_hit_rate': self._calculate_cache_hit_rate()
        }
    
    def _calculate_cache_hit_rate(self) -> float:
        """计算缓存命中率"""
        # 这里可以实现更复杂的统计逻辑
        return 0.0
