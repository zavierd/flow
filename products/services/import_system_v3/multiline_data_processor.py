"""
多行数据处理器
专门处理包含多行内容的复杂表格数据
"""

import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

class MultilineDataProcessor:
    """多行数据处理器"""
    
    def __init__(self):
        """初始化多行数据处理器"""
        logger.info("多行数据处理器初始化完成")
    
    def process_multiline_table(self, data: str) -> List[Dict[str, Any]]:
        """
        处理包含多行内容的表格数据
        
        Args:
            data: 原始表格数据
            
        Returns:
            展开后的产品数据列表
        """
        logger.info("开始处理多行表格数据")
        
        # 先解析基础表格结构
        base_rows = self._parse_base_table(data)
        logger.info(f"解析到 {len(base_rows)} 行基础数据")
        
        # 展开多行内容
        expanded_rows = []
        for row in base_rows:
            expanded = self._expand_multiline_row(row)
            expanded_rows.extend(expanded)
        
        logger.info(f"展开后共 {len(expanded_rows)} 行产品数据")
        return expanded_rows
    
    def _parse_base_table(self, data: str) -> List[Dict[str, Any]]:
        """解析基础表格结构 - 修复版：正确处理合并单元格"""
        lines = data.strip().split('\n')
        parsed_data = []
        headers = []
        last_description = ""  # 用于处理Description字段的合并单元格

        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            # 跳过分隔符行
            if ('---' in line or ':---' in line or
                (line.count('--') >= 3 and line.count('|') >= 2)):
                continue

            if '|' in line:
                # 处理表格行
                cells = [cell.strip() for cell in line.split('|')]
                # 移除首尾的空单元格
                if cells and not cells[0]:
                    cells = cells[1:]
                if cells and not cells[-1]:
                    cells = cells[:-1]

                if not headers:
                    # 第一行作为表头
                    headers = cells
                    logger.debug(f"检测到表头: {headers}")
                else:
                    # 数据行 - 修复合并单元格处理逻辑
                    if len(cells) == len(headers):
                        row_data = {}
                        for j, header in enumerate(headers):
                            cell_value = cells[j].strip()

                            # 特殊处理Description字段的合并单元格
                            if header.lower() in ['description', '产品描述']:
                                if cell_value:  # 如果当前行有Description值
                                    last_description = cell_value
                                    row_data[header] = cell_value
                                else:  # 如果当前行Description为空，使用上一行的值
                                    row_data[header] = last_description
                                    logger.debug(f"行{i}: Description为空，使用上一行内容: {last_description}")
                            else:
                                # 其他字段（包括code）保持原值，不继承
                                row_data[header] = cell_value

                        # 只有当code字段不为空时才添加到结果中
                        code_fields = ['code', 'Code', '产品编码', '编码']
                        has_valid_code = any(row_data.get(field) for field in code_fields)

                        if has_valid_code:
                            parsed_data.append(row_data)
                            logger.debug(f"添加有效数据行: {row_data.get('code', row_data.get('Code', 'N/A'))}")
                        else:
                            logger.debug(f"跳过无效数据行（缺少产品编码）: {row_data}")

                    elif len(cells) == len(headers) - 1:
                        # 缺少最后一列（通常是Ⅴ列为空）
                        cells.append('')  # 添加空值
                        row_data = {}
                        for j, header in enumerate(headers):
                            cell_value = cells[j].strip()

                            # 特殊处理Description字段的合并单元格
                            if header.lower() in ['description', '产品描述']:
                                if cell_value:  # 如果当前行有Description值
                                    last_description = cell_value
                                    row_data[header] = cell_value
                                else:  # 如果当前行Description为空，使用上一行的值
                                    row_data[header] = last_description
                                    logger.debug(f"行{i}: Description为空，使用上一行内容: {last_description}")
                            else:
                                # 其他字段（包括code）保持原值，不继承
                                row_data[header] = cell_value

                        # 只有当code字段不为空时才添加到结果中
                        code_fields = ['code', 'Code', '产品编码', '编码']
                        has_valid_code = any(row_data.get(field) for field in code_fields)

                        if has_valid_code:
                            parsed_data.append(row_data)
                            logger.debug(f"添加有效数据行（补充最后一列）: {row_data.get('code', row_data.get('Code', 'N/A'))}")
                        else:
                            logger.debug(f"跳过无效数据行（缺少产品编码）: {row_data}")
                    else:
                        logger.warning(f"数据行列数不匹配: 期望{len(headers)}列，实际{len(cells)}列，跳过此行")

        return parsed_data
    
    def _expand_multiline_row(self, row: Dict[str, Any]) -> List[Dict[str, Any]]:
        """展开包含多行内容的行"""
        # 检查是否包含多行内容
        multiline_fields = {}
        max_lines = 1
        
        for field, value in row.items():
            if isinstance(value, str) and '<br>' in value:
                # 分割多行内容
                lines = [line.strip() for line in value.split('<br>') if line.strip()]
                multiline_fields[field] = lines
                max_lines = max(max_lines, len(lines))
            else:
                multiline_fields[field] = [value] if value else ['']
        
        # 如果没有多行内容，直接返回原行
        if max_lines == 1:
            return [row]
        
        # 展开多行内容
        expanded_rows = []
        for i in range(max_lines):
            new_row = {}
            for field, lines in multiline_fields.items():
                if field == 'Description':
                    # 描述字段：使用完整的描述（合并所有行）
                    new_row[field] = ' '.join([line for line in lines if line.strip()])
                elif i < len(lines):
                    new_row[field] = lines[i]
                else:
                    new_row[field] = lines[-1] if lines else ''

            # 只添加有效的行（至少有产品编码）
            if new_row.get('code', '').strip():
                expanded_rows.append(new_row)
        
        logger.debug(f"展开 1 行为 {len(expanded_rows)} 行")
        return expanded_rows
    
    def validate_expanded_data(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """验证展开后的数据"""
        valid_data = []
        
        for i, row in enumerate(data):
            # 基本验证
            if not row.get('code', '').strip():
                logger.warning(f"第{i+1}行缺少产品编码，跳过")
                continue
            
            if not row.get('Description', '').strip():
                logger.warning(f"第{i+1}行缺少产品描述，跳过")
                continue
            
            valid_data.append(row)
        
        logger.info(f"验证完成，有效数据 {len(valid_data)} 行")
        return valid_data
    
    def debug_multiline_structure(self, data: str) -> Dict[str, Any]:
        """调试多行数据结构"""
        logger.info("开始调试多行数据结构")
        
        base_rows = self._parse_base_table(data)
        debug_info = {
            'base_rows_count': len(base_rows),
            'multiline_analysis': []
        }
        
        for i, row in enumerate(base_rows):
            row_analysis = {
                'row_index': i + 1,
                'fields': {}
            }
            
            for field, value in row.items():
                if isinstance(value, str) and '<br>' in value:
                    lines = [line.strip() for line in value.split('<br>') if line.strip()]
                    row_analysis['fields'][field] = {
                        'is_multiline': True,
                        'line_count': len(lines),
                        'lines': lines[:3]  # 只显示前3行
                    }
                else:
                    row_analysis['fields'][field] = {
                        'is_multiline': False,
                        'content': str(value)[:50] + '...' if len(str(value)) > 50 else str(value)
                    }
            
            debug_info['multiline_analysis'].append(row_analysis)
        
        return debug_info

# 懒加载全局实例
_multiline_processor = None

def get_multiline_processor():
    """获取多行数据处理器实例（懒加载）"""
    global _multiline_processor
    if _multiline_processor is None:
        _multiline_processor = MultilineDataProcessor()
    return _multiline_processor

# 向后兼容
multiline_processor = get_multiline_processor()
