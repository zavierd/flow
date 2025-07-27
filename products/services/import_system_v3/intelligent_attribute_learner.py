"""
智能属性学习器
基于AI的动态属性发现和类型映射更新系统
"""

import json
import logging
import os
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

class IntelligentAttributeLearner:
    """智能属性学习器"""
    
    def __init__(self):
        """初始化智能属性学习器"""
        self.config_dir = Path(__file__).parent / "brand_prompts"
        self.learning_log_file = self.config_dir / "attribute_learning_log.json"
        self.pending_updates_file = self.config_dir / "pending_attribute_updates.json"
        
        # 加载学习历史
        self.learning_history = self._load_learning_history()
        self.pending_updates = self._load_pending_updates()
        
        logger.info("智能属性学习器初始化完成")
    
    def analyze_new_attributes(self, brand_code: str, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        分析产品数据中的新属性
        
        Args:
            brand_code: 品牌代码
            product_data: 产品数据
            
        Returns:
            分析结果，包含新发现的属性和建议的类型映射
        """
        logger.info(f"开始分析 {brand_code} 品牌的新属性")
        
        # 获取当前品牌的属性映射
        current_mappings = self._get_current_brand_mappings(brand_code)
        
        # 分析新属性
        new_attributes = {}
        attribute_suggestions = {}
        
        for field_name, field_value in product_data.items():
            if self._is_potential_new_attribute(field_name, field_value, current_mappings):
                # 使用AI分析属性类型和特征
                analysis = self._ai_analyze_attribute(field_name, field_value, brand_code)
                
                if analysis:
                    new_attributes[field_name] = {
                        'value': field_value,
                        'analysis': analysis,
                        'discovered_at': datetime.now().isoformat(),
                        'brand_code': brand_code
                    }
                    
                    # 生成映射建议
                    suggestion = self._generate_mapping_suggestion(field_name, analysis)
                    if suggestion:
                        attribute_suggestions[field_name] = suggestion
        
        # 记录学习结果
        if new_attributes:
            self._record_learning_result(brand_code, new_attributes, attribute_suggestions)
            logger.info(f"发现 {len(new_attributes)} 个新属性: {list(new_attributes.keys())}")
        
        return {
            'new_attributes': new_attributes,
            'suggestions': attribute_suggestions,
            'total_discovered': len(new_attributes)
        }
    
    def _is_potential_new_attribute(self, field_name: str, field_value: Any, current_mappings: Dict) -> bool:
        """判断是否为潜在的新属性"""
        # 跳过标准字段
        standard_fields = {
            '产品描述', '产品编码', '系列', '类型代码', '宽度', '高度', '深度', 
            '配置代码', '开门方向', '价格等级I', '价格等级II', '价格等级III', 
            '价格等级IV', '价格等级V', '备注'
        }
        
        if field_name in standard_fields:
            return False
        
        # 检查是否已在当前映射中
        if field_name in current_mappings.get('cabinet_types', {}):
            return False
        if field_name in current_mappings.get('series_mapping', {}):
            return False
        
        # 检查值是否有意义（非空、非默认值）
        if not field_value or str(field_value).strip() in ['', '-', 'N/A', '无', '空']:
            return False
        
        return True
    
    def _ai_analyze_attribute(self, field_name: str, field_value: Any, brand_code: str) -> Optional[Dict[str, Any]]:
        """使用AI分析属性特征"""
        try:
            # 构建AI分析提示
            analysis_prompt = self._build_attribute_analysis_prompt(field_name, field_value, brand_code)
            
            # 这里可以集成真实的AI API，目前使用规则基础的分析
            analysis = self._rule_based_attribute_analysis(field_name, field_value, brand_code)
            
            return analysis
            
        except Exception as e:
            logger.error(f"AI属性分析失败: {e}")
            return None
    
    def _rule_based_attribute_analysis(self, field_name: str, field_value: Any, brand_code: str) -> Dict[str, Any]:
        """基于规则的属性分析（AI的备用方案）"""
        analysis = {
            'attribute_type': 'unknown',
            'data_type': type(field_value).__name__,
            'confidence': 0.5,
            'characteristics': [],
            'suggested_category': 'custom'
        }
        
        value_str = str(field_value).strip()
        
        # 分析数据类型和特征
        if isinstance(field_value, (int, float)):
            analysis['attribute_type'] = 'number'
            analysis['confidence'] = 0.8
            analysis['characteristics'].append('numeric_value')
            
            # 判断是否为尺寸
            if any(keyword in field_name.lower() for keyword in ['宽', '高', '深', '长', '厚', 'width', 'height', 'depth']):
                analysis['suggested_category'] = 'dimension'
                analysis['confidence'] = 0.9
        
        elif isinstance(field_value, str):
            # 分析字符串特征
            if len(value_str) < 20:
                analysis['attribute_type'] = 'select'
                analysis['characteristics'].append('short_text')
            else:
                analysis['attribute_type'] = 'text'
                analysis['characteristics'].append('long_text')
            
            # 检查是否为颜色
            color_keywords = ['色', '颜色', 'color', '白', '黑', '红', '蓝', '绿', '黄']
            if any(keyword in field_name.lower() or keyword in value_str.lower() for keyword in color_keywords):
                analysis['suggested_category'] = 'appearance'
                analysis['attribute_type'] = 'color'
                analysis['confidence'] = 0.8
            
            # 检查是否为材质
            material_keywords = ['材质', '材料', 'material', '木', '金属', '塑料', '玻璃']
            if any(keyword in field_name.lower() or keyword in value_str.lower() for keyword in material_keywords):
                analysis['suggested_category'] = 'material'
                analysis['confidence'] = 0.8
            
            # 检查是否为功能特性
            function_keywords = ['功能', '特性', '自弹', '电动', 'LED', '智能']
            if any(keyword in field_name.lower() or keyword in value_str.lower() for keyword in function_keywords):
                analysis['suggested_category'] = 'function'
                analysis['confidence'] = 0.8
        
        # 品牌特定分析
        if brand_code == 'luna':
            luna_keywords = ['自弹', '电动', 'LED', '智能', '感应']
            if any(keyword in value_str for keyword in luna_keywords):
                analysis['suggested_category'] = 'smart_feature'
                analysis['confidence'] = 0.9
        
        return analysis
    
    def _build_attribute_analysis_prompt(self, field_name: str, field_value: Any, brand_code: str) -> str:
        """构建AI属性分析提示"""
        return f"""
请分析以下产品属性的特征和类型：

品牌: {brand_code.upper()}
属性名称: {field_name}
属性值: {field_value}

请从以下角度分析：
1. 属性类型 (text/number/select/boolean/color等)
2. 数据特征 (长度、格式、模式等)
3. 业务含义 (尺寸/外观/功能/材质等)
4. 品牌特色 (是否体现品牌特色)
5. 建议的分类和处理方式

请以JSON格式返回分析结果。
"""
    
    def _generate_mapping_suggestion(self, field_name: str, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """生成属性映射建议"""
        suggestion = {
            'field_name': field_name,
            'suggested_code': self._generate_attribute_code(field_name),
            'suggested_type': analysis.get('attribute_type', 'text'),
            'suggested_category': analysis.get('suggested_category', 'custom'),
            'confidence': analysis.get('confidence', 0.5),
            'reasoning': f"基于分析，建议将'{field_name}'映射为{analysis.get('attribute_type', 'text')}类型"
        }
        
        # 生成具体的映射建议
        if analysis.get('suggested_category') == 'dimension':
            suggestion['mapping_target'] = 'cabinet_types'
            suggestion['suggested_mapping'] = {
                field_name: f"尺寸属性 - {field_name}"
            }
        elif analysis.get('suggested_category') in ['smart_feature', 'function']:
            suggestion['mapping_target'] = 'special_rules'
            suggestion['suggested_mapping'] = {
                field_name: f"功能特性 - {field_name}"
            }
        else:
            suggestion['mapping_target'] = 'cabinet_types'
            suggestion['suggested_mapping'] = {
                field_name: f"产品属性 - {field_name}"
            }
        
        return suggestion
    
    def _generate_attribute_code(self, field_name: str) -> str:
        """生成属性编码"""
        # 简单的编码生成逻辑
        code_mapping = {
            '颜色': 'COLOR',
            '材质': 'MATERIAL', 
            '功能': 'FUNCTION',
            '特性': 'FEATURE',
            '尺寸': 'SIZE',
            '厚度': 'THICKNESS',
            '重量': 'WEIGHT'
        }
        
        for keyword, code in code_mapping.items():
            if keyword in field_name:
                return code
        
        # 默认生成方式：拼音首字母或英文缩写
        import re
        # 提取中文字符的首字母（简化处理）
        chinese_chars = re.findall(r'[\u4e00-\u9fff]', field_name)
        if chinese_chars:
            return f"ATTR_{len(chinese_chars)}_{hash(field_name) % 1000:03d}"
        else:
            # 英文处理
            words = re.findall(r'[A-Za-z]+', field_name)
            if words:
                return '_'.join(word.upper()[:3] for word in words[:3])
        
        return f"CUSTOM_{hash(field_name) % 10000:04d}"
    
    def _get_current_brand_mappings(self, brand_code: str) -> Dict[str, Any]:
        """获取当前品牌的属性映射"""
        try:
            from .brand_prompts.prompt_manager import prompt_manager
            return prompt_manager.get_brand_info(brand_code)
        except Exception as e:
            logger.error(f"获取品牌映射失败: {e}")
            return {}
    
    def _record_learning_result(self, brand_code: str, new_attributes: Dict, suggestions: Dict):
        """记录学习结果"""
        learning_entry = {
            'timestamp': datetime.now().isoformat(),
            'brand_code': brand_code,
            'new_attributes': new_attributes,
            'suggestions': suggestions,
            'status': 'pending_review'
        }
        
        self.learning_history.append(learning_entry)
        self.pending_updates[brand_code] = self.pending_updates.get(brand_code, [])
        self.pending_updates[brand_code].append(learning_entry)
        
        # 保存到文件
        self._save_learning_history()
        self._save_pending_updates()
    
    def _load_learning_history(self) -> List[Dict]:
        """加载学习历史"""
        if self.learning_log_file.exists():
            try:
                with open(self.learning_log_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"加载学习历史失败: {e}")
        return []
    
    def _save_learning_history(self):
        """保存学习历史"""
        try:
            with open(self.learning_log_file, 'w', encoding='utf-8') as f:
                json.dump(self.learning_history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存学习历史失败: {e}")
    
    def _load_pending_updates(self) -> Dict[str, List]:
        """加载待处理更新"""
        if self.pending_updates_file.exists():
            try:
                with open(self.pending_updates_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"加载待处理更新失败: {e}")
        return {}
    
    def _save_pending_updates(self):
        """保存待处理更新"""
        try:
            with open(self.pending_updates_file, 'w', encoding='utf-8') as f:
                json.dump(self.pending_updates, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存待处理更新失败: {e}")

    def get_learning_statistics(self) -> Dict[str, Any]:
        """获取学习统计信息"""
        stats = {
            'total_learning_sessions': len(self.learning_history),
            'pending_updates_count': sum(len(updates) for updates in self.pending_updates.values()),
            'brands_with_updates': list(self.pending_updates.keys()),
            'recent_discoveries': []
        }

        # 获取最近的发现
        recent_entries = sorted(self.learning_history, key=lambda x: x['timestamp'], reverse=True)[:5]
        for entry in recent_entries:
            stats['recent_discoveries'].append({
                'timestamp': entry['timestamp'],
                'brand': entry['brand_code'],
                'attributes_count': len(entry['new_attributes']),
                'attributes': list(entry['new_attributes'].keys())
            })

        return stats

    def get_pending_updates_for_brand(self, brand_code: str) -> List[Dict]:
        """获取指定品牌的待处理更新"""
        return self.pending_updates.get(brand_code, [])

    def approve_attribute_update(self, brand_code: str, update_id: str) -> bool:
        """批准属性更新"""
        try:
            # 这里可以实现自动更新品牌提示词文件的逻辑
            logger.info(f"批准品牌 {brand_code} 的属性更新: {update_id}")
            return True
        except Exception as e:
            logger.error(f"批准属性更新失败: {e}")
            return False

# 懒加载全局实例
_intelligent_learner = None

def get_intelligent_learner():
    """获取智能属性学习器实例（懒加载）"""
    global _intelligent_learner
    if _intelligent_learner is None:
        _intelligent_learner = IntelligentAttributeLearner()
    return _intelligent_learner

# 向后兼容
intelligent_learner = get_intelligent_learner()
