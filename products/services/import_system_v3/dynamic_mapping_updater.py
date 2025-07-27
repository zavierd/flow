"""
动态映射更新器
自动更新品牌提示词文件中的属性映射
"""

import json
import logging
import os
import re
from typing import Dict, List, Any, Optional
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

class DynamicMappingUpdater:
    """动态映射更新器"""
    
    def __init__(self):
        """初始化动态映射更新器"""
        self.brand_prompts_dir = Path(__file__).parent / "brand_prompts"
        self.backup_dir = self.brand_prompts_dir / "backups"
        self.backup_dir.mkdir(exist_ok=True)
        
        logger.info("动态映射更新器初始化完成")
    
    def update_brand_mappings(self, brand_code: str, new_mappings: Dict[str, Any], auto_backup: bool = True) -> bool:
        """
        更新品牌映射文件
        
        Args:
            brand_code: 品牌代码
            new_mappings: 新的映射配置
            auto_backup: 是否自动备份
            
        Returns:
            更新是否成功
        """
        try:
            brand_file = self.brand_prompts_dir / f"{brand_code}_prompts.py"
            
            if not brand_file.exists():
                logger.error(f"品牌文件不存在: {brand_file}")
                return False
            
            # 备份原文件
            if auto_backup:
                self._backup_brand_file(brand_code)
            
            # 读取原文件内容
            with open(brand_file, 'r', encoding='utf-8') as f:
                original_content = f.read()
            
            # 更新映射内容
            updated_content = self._update_file_content(original_content, new_mappings, brand_code)
            
            # 写入更新后的内容
            with open(brand_file, 'w', encoding='utf-8') as f:
                f.write(updated_content)
            
            logger.info(f"成功更新品牌 {brand_code} 的映射文件")
            
            # 重新加载提示词管理器
            self._reload_prompt_manager()
            
            return True
            
        except Exception as e:
            logger.error(f"更新品牌映射失败: {e}")
            return False
    
    def _backup_brand_file(self, brand_code: str):
        """备份品牌文件"""
        try:
            brand_file = self.brand_prompts_dir / f"{brand_code}_prompts.py"
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = self.backup_dir / f"{brand_code}_prompts_{timestamp}.py"
            
            with open(brand_file, 'r', encoding='utf-8') as src:
                with open(backup_file, 'w', encoding='utf-8') as dst:
                    dst.write(src.read())
            
            logger.info(f"已备份品牌文件: {backup_file}")
            
        except Exception as e:
            logger.error(f"备份品牌文件失败: {e}")
    
    def _update_file_content(self, content: str, new_mappings: Dict[str, Any], brand_code: str) -> str:
        """更新文件内容"""
        updated_content = content
        
        # 更新柜体类型映射
        if 'cabinet_types' in new_mappings:
            updated_content = self._update_cabinet_types(updated_content, new_mappings['cabinet_types'])
        
        # 更新系列映射
        if 'series_mapping' in new_mappings:
            updated_content = self._update_series_mapping(updated_content, new_mappings['series_mapping'])
        
        # 更新特殊规则
        if 'special_rules' in new_mappings:
            updated_content = self._update_special_rules(updated_content, new_mappings['special_rules'])
        
        # 更新提示词模板
        if 'template_additions' in new_mappings:
            updated_content = self._update_template_content(updated_content, new_mappings['template_additions'])
        
        # 添加更新记录注释
        update_comment = f"""
    # 自动更新记录 - {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    # 新增属性: {', '.join(new_mappings.get('new_attributes', []))}
"""
        
        # 在文件末尾添加更新记录
        if '# 自动更新记录' not in updated_content:
            updated_content = updated_content.rstrip() + update_comment + "\n}"
        
        return updated_content
    
    def _update_cabinet_types(self, content: str, new_cabinet_types: Dict[str, str]) -> str:
        """更新柜体类型映射"""
        # 查找柜体类型映射部分
        pattern = r'("cabinet_types":\s*{[^}]*})'
        match = re.search(pattern, content, re.DOTALL)
        
        if match:
            original_mapping = match.group(1)
            
            # 解析现有映射
            try:
                # 提取现有的映射内容
                mapping_content = re.search(r'{([^}]*)}', original_mapping, re.DOTALL).group(1)
                
                # 添加新的映射项
                new_items = []
                for code, description in new_cabinet_types.items():
                    new_items.append(f'        "{code}": "{description}"')
                
                # 如果有新项目，添加到映射中
                if new_items:
                    if mapping_content.strip():
                        # 在现有内容后添加逗号和新项目
                        updated_mapping_content = mapping_content.rstrip() + ',\n' + ',\n'.join(new_items)
                    else:
                        # 如果原来是空的，直接添加新项目
                        updated_mapping_content = '\n' + ',\n'.join(new_items) + '\n    '
                    
                    updated_mapping = f'"cabinet_types": {{{updated_mapping_content}}}'
                    content = content.replace(original_mapping, updated_mapping)
                    
                    logger.info(f"已更新柜体类型映射，新增: {list(new_cabinet_types.keys())}")
            
            except Exception as e:
                logger.error(f"更新柜体类型映射失败: {e}")
        
        return content
    
    def _update_series_mapping(self, content: str, new_series_mapping: Dict[str, str]) -> str:
        """更新系列映射"""
        pattern = r'("series_mapping":\s*{[^}]*})'
        match = re.search(pattern, content, re.DOTALL)
        
        if match:
            original_mapping = match.group(1)
            
            try:
                mapping_content = re.search(r'{([^}]*)}', original_mapping, re.DOTALL).group(1)
                
                new_items = []
                for code, series in new_series_mapping.items():
                    new_items.append(f'        "{code}": "{series}"')
                
                if new_items:
                    if mapping_content.strip():
                        updated_mapping_content = mapping_content.rstrip() + ',\n' + ',\n'.join(new_items)
                    else:
                        updated_mapping_content = '\n' + ',\n'.join(new_items) + '\n    '
                    
                    updated_mapping = f'"series_mapping": {{{updated_mapping_content}}}'
                    content = content.replace(original_mapping, updated_mapping)
                    
                    logger.info(f"已更新系列映射，新增: {list(new_series_mapping.keys())}")
            
            except Exception as e:
                logger.error(f"更新系列映射失败: {e}")
        
        return content
    
    def _update_special_rules(self, content: str, new_special_rules: List[str]) -> str:
        """更新特殊规则"""
        pattern = r'("special_rules":\s*\[[^\]]*\])'
        match = re.search(pattern, content, re.DOTALL)
        
        if match:
            original_rules = match.group(1)
            
            try:
                # 提取现有规则内容
                rules_content = re.search(r'\[([^\]]*)\]', original_rules, re.DOTALL).group(1)
                
                # 添加新规则
                new_rule_items = []
                for rule in new_special_rules:
                    new_rule_items.append(f'        "{rule}"')
                
                if new_rule_items:
                    if rules_content.strip():
                        updated_rules_content = rules_content.rstrip() + ',\n' + ',\n'.join(new_rule_items)
                    else:
                        updated_rules_content = '\n' + ',\n'.join(new_rule_items) + '\n    '
                    
                    updated_rules = f'"special_rules": [{updated_rules_content}]'
                    content = content.replace(original_rules, updated_rules)
                    
                    logger.info(f"已更新特殊规则，新增: {len(new_special_rules)} 条")
            
            except Exception as e:
                logger.error(f"更新特殊规则失败: {e}")
        
        return content
    
    def _update_template_content(self, content: str, template_additions: Dict[str, str]) -> str:
        """更新提示词模板内容"""
        # 查找主模板部分
        pattern = r'("main_template":\s*"""[^"]*""")'
        match = re.search(pattern, content, re.DOTALL)
        
        if match:
            original_template = match.group(1)
            
            try:
                # 提取模板内容
                template_content = re.search(r'"""([^"]*)"""', original_template, re.DOTALL).group(1)
                
                # 添加新的模板内容
                additions = []
                for section, addition_content in template_additions.items():
                    additions.append(f"\n{section}:\n{addition_content}")
                
                if additions:
                    updated_template_content = template_content + '\n'.join(additions)
                    updated_template = f'"main_template": """{updated_template_content}"""'
                    content = content.replace(original_template, updated_template)
                    
                    logger.info(f"已更新提示词模板，新增: {list(template_additions.keys())}")
            
            except Exception as e:
                logger.error(f"更新提示词模板失败: {e}")
        
        return content
    
    def _reload_prompt_manager(self):
        """重新加载提示词管理器"""
        try:
            from .brand_prompts.prompt_manager import prompt_manager
            prompt_manager.reload_prompts()
            logger.info("已重新加载提示词管理器")
        except Exception as e:
            logger.error(f"重新加载提示词管理器失败: {e}")
    
    def get_backup_files(self, brand_code: str) -> List[Dict[str, Any]]:
        """获取品牌的备份文件列表"""
        backups = []
        pattern = f"{brand_code}_prompts_*.py"
        
        for backup_file in self.backup_dir.glob(pattern):
            stat = backup_file.stat()
            backups.append({
                'filename': backup_file.name,
                'path': str(backup_file),
                'created_at': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                'size': stat.st_size
            })
        
        return sorted(backups, key=lambda x: x['created_at'], reverse=True)
    
    def restore_from_backup(self, brand_code: str, backup_filename: str) -> bool:
        """从备份恢复品牌文件"""
        try:
            backup_file = self.backup_dir / backup_filename
            brand_file = self.brand_prompts_dir / f"{brand_code}_prompts.py"
            
            if not backup_file.exists():
                logger.error(f"备份文件不存在: {backup_file}")
                return False
            
            # 先备份当前文件
            self._backup_brand_file(brand_code)
            
            # 恢复备份文件
            with open(backup_file, 'r', encoding='utf-8') as src:
                with open(brand_file, 'w', encoding='utf-8') as dst:
                    dst.write(src.read())
            
            logger.info(f"已从备份恢复品牌文件: {backup_filename}")
            
            # 重新加载提示词管理器
            self._reload_prompt_manager()
            
            return True
            
        except Exception as e:
            logger.error(f"从备份恢复失败: {e}")
            return False

# 懒加载全局实例
_dynamic_updater = None

def get_dynamic_updater():
    """获取动态映射更新器实例（懒加载）"""
    global _dynamic_updater
    if _dynamic_updater is None:
        _dynamic_updater = DynamicMappingUpdater()
    return _dynamic_updater

# 向后兼容
dynamic_updater = get_dynamic_updater()
