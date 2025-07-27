"""
智能属性处理器
集成智能学习和动态更新功能的属性处理器
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from .intelligent_attribute_learner import intelligent_learner
from .dynamic_mapping_updater import dynamic_updater

logger = logging.getLogger(__name__)

class IntelligentAttributeProcessor:
    """智能属性处理器"""
    
    def __init__(self, brand_code: str, auto_update: bool = True):
        """
        初始化智能属性处理器
        
        Args:
            brand_code: 品牌代码
            auto_update: 是否自动更新映射文件
        """
        self.brand_code = brand_code
        self.auto_update = auto_update
        self.processed_attributes = {}
        self.new_discoveries = {}
        
        logger.info(f"智能属性处理器初始化完成 - 品牌: {brand_code}, 自动更新: {auto_update}")
    
    def process_product_attributes(self, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理产品属性，包含智能学习和动态更新
        
        Args:
            product_data: 产品数据
            
        Returns:
            处理结果，包含原始数据和学习结果
        """
        logger.info(f"开始智能属性处理，当前数据字段: {list(product_data.keys())}")
        
        # 分析新属性
        learning_result = intelligent_learner.analyze_new_attributes(self.brand_code, product_data)
        
        # 记录处理结果
        self.new_discoveries.update(learning_result.get('new_attributes', {}))
        
        # 如果启用自动更新且有新发现
        if self.auto_update and learning_result.get('total_discovered', 0) > 0:
            self._apply_automatic_updates(learning_result)
        
        # 返回处理结果
        return {
            'original_data': product_data,
            'learning_result': learning_result,
            'auto_update_applied': self.auto_update and learning_result.get('total_discovered', 0) > 0,
            'processing_summary': self._generate_processing_summary(learning_result)
        }
    
    def _apply_automatic_updates(self, learning_result: Dict[str, Any]):
        """应用自动更新"""
        try:
            suggestions = learning_result.get('suggestions', {})
            
            if not suggestions:
                return
            
            # 构建更新映射
            update_mappings = {
                'cabinet_types': {},
                'series_mapping': {},
                'special_rules': [],
                'template_additions': {},
                'new_attributes': list(suggestions.keys())
            }
            
            # 处理每个建议
            for attr_name, suggestion in suggestions.items():
                confidence = suggestion.get('confidence', 0)
                
                # 只自动应用高置信度的建议
                if confidence >= 0.8:
                    mapping_target = suggestion.get('mapping_target', 'cabinet_types')
                    suggested_mapping = suggestion.get('suggested_mapping', {})

                    # 确保suggested_mapping是字典类型
                    if isinstance(suggested_mapping, dict) and mapping_target in update_mappings:
                        update_mappings[mapping_target].update(suggested_mapping)
                    elif isinstance(suggested_mapping, (list, str)) and mapping_target in update_mappings:
                        # 如果是列表或字符串，转换为字典格式
                        if isinstance(suggested_mapping, list):
                            for item in suggested_mapping:
                                update_mappings[mapping_target][str(item)] = str(item)
                        else:
                            update_mappings[mapping_target][attr_name] = str(suggested_mapping)
                    
                    # 添加特殊规则
                    if suggestion.get('suggested_category') in ['smart_feature', 'function']:
                        rule = f"新增{self.brand_code.upper()}系列特性：{attr_name}"
                        update_mappings['special_rules'].append(rule)
                    
                    logger.info(f"自动应用高置信度建议: {attr_name} (置信度: {confidence})")
                else:
                    logger.info(f"跳过低置信度建议: {attr_name} (置信度: {confidence})")
            
            # 应用更新
            if any(update_mappings.values()):
                success = dynamic_updater.update_brand_mappings(
                    self.brand_code, 
                    update_mappings, 
                    auto_backup=True
                )
                
                if success:
                    logger.info(f"成功自动更新品牌 {self.brand_code} 的映射文件")
                else:
                    logger.error(f"自动更新品牌 {self.brand_code} 的映射文件失败")
        
        except Exception as e:
            logger.error(f"应用自动更新失败: {e}")
    
    def _generate_processing_summary(self, learning_result: Dict[str, Any]) -> Dict[str, Any]:
        """生成处理摘要"""
        new_attributes = learning_result.get('new_attributes', {})
        suggestions = learning_result.get('suggestions', {})
        
        summary = {
            'total_new_attributes': len(new_attributes),
            'high_confidence_suggestions': 0,
            'medium_confidence_suggestions': 0,
            'low_confidence_suggestions': 0,
            'auto_applied_count': 0,
            'pending_review_count': 0,
            'attribute_categories': {}
        }
        
        # 统计建议置信度分布
        for attr_name, suggestion in suggestions.items():
            confidence = suggestion.get('confidence', 0)
            category = suggestion.get('suggested_category', 'unknown')
            
            if confidence >= 0.8:
                summary['high_confidence_suggestions'] += 1
                if self.auto_update:
                    summary['auto_applied_count'] += 1
            elif confidence >= 0.6:
                summary['medium_confidence_suggestions'] += 1
                summary['pending_review_count'] += 1
            else:
                summary['low_confidence_suggestions'] += 1
                summary['pending_review_count'] += 1
            
            # 统计属性类别
            summary['attribute_categories'][category] = summary['attribute_categories'].get(category, 0) + 1
        
        return summary
    
    def get_processing_statistics(self) -> Dict[str, Any]:
        """获取处理统计信息"""
        return {
            'brand_code': self.brand_code,
            'auto_update_enabled': self.auto_update,
            'total_discoveries': len(self.new_discoveries),
            'discoveries': self.new_discoveries,
            'learning_stats': intelligent_learner.get_learning_statistics()
        }
    
    def get_pending_reviews(self) -> List[Dict[str, Any]]:
        """获取待审核的属性更新"""
        return intelligent_learner.get_pending_updates_for_brand(self.brand_code)
    
    def approve_pending_update(self, update_id: str) -> bool:
        """批准待审核的更新"""
        return intelligent_learner.approve_attribute_update(self.brand_code, update_id)
    
    def get_brand_backup_history(self) -> List[Dict[str, Any]]:
        """获取品牌的备份历史"""
        return dynamic_updater.get_backup_files(self.brand_code)
    
    def restore_brand_mapping(self, backup_filename: str) -> bool:
        """恢复品牌映射"""
        return dynamic_updater.restore_from_backup(self.brand_code, backup_filename)
    
    def manual_add_attribute_mapping(self, attribute_name: str, attribute_config: Dict[str, Any]) -> bool:
        """手动添加属性映射"""
        try:
            # 构建更新映射
            update_mappings = {
                'cabinet_types': {},
                'series_mapping': {},
                'special_rules': [],
                'new_attributes': [attribute_name]
            }
            
            # 根据配置类型添加到相应的映射中
            mapping_type = attribute_config.get('mapping_type', 'cabinet_types')
            if mapping_type in update_mappings:
                update_mappings[mapping_type][attribute_name] = attribute_config.get('description', attribute_name)
            
            # 添加特殊规则
            if attribute_config.get('special_rule'):
                update_mappings['special_rules'].append(attribute_config['special_rule'])
            
            # 应用更新
            success = dynamic_updater.update_brand_mappings(
                self.brand_code,
                update_mappings,
                auto_backup=True
            )
            
            if success:
                logger.info(f"手动添加属性映射成功: {attribute_name}")
            
            return success
            
        except Exception as e:
            logger.error(f"手动添加属性映射失败: {e}")
            return False
    
    def export_learning_data(self) -> Dict[str, Any]:
        """导出学习数据"""
        return {
            'brand_code': self.brand_code,
            'export_timestamp': intelligent_learner.learning_history[-1]['timestamp'] if intelligent_learner.learning_history else None,
            'total_learning_sessions': len(intelligent_learner.learning_history),
            'discoveries': self.new_discoveries,
            'learning_history': [
                entry for entry in intelligent_learner.learning_history 
                if entry['brand_code'] == self.brand_code
            ],
            'statistics': self.get_processing_statistics()
        }
    
    def import_learning_data(self, learning_data: Dict[str, Any]) -> bool:
        """导入学习数据"""
        try:
            # 验证数据格式
            if learning_data.get('brand_code') != self.brand_code:
                logger.error("学习数据品牌代码不匹配")
                return False
            
            # 导入发现的属性
            discoveries = learning_data.get('discoveries', {})
            self.new_discoveries.update(discoveries)
            
            # 导入学习历史
            history_entries = learning_data.get('learning_history', [])
            for entry in history_entries:
                if entry not in intelligent_learner.learning_history:
                    intelligent_learner.learning_history.append(entry)
            
            # 保存更新后的学习历史
            intelligent_learner._save_learning_history()
            
            logger.info(f"成功导入学习数据: {len(discoveries)} 个发现, {len(history_entries)} 条历史记录")
            return True
            
        except Exception as e:
            logger.error(f"导入学习数据失败: {e}")
            return False

def create_intelligent_processor(brand_code: str, auto_update: bool = True) -> IntelligentAttributeProcessor:
    """创建智能属性处理器实例"""
    return IntelligentAttributeProcessor(brand_code, auto_update)
