"""
数据转换器
负责将原始样本册数据转换为标准导入格式
"""

import csv
import logging
import re
from io import StringIO
from typing import Dict, List, Optional, Any
from .multiline_data_processor import multiline_processor

logger = logging.getLogger(__name__)

class DataTransformer:
    """数据转换器，处理样本册数据格式转换"""
    
    # 标准输出字段映射
    STANDARD_OUTPUT_FIELDS = [
        "产品描述 (Description)",
        "产品编码 (Code)", 
        "系列 (Series)",
        "类型代码 (Type_Code)",
        "宽度 (Width_cm)",
        "高度 (Height_cm)",
        "深度 (Depth_cm)",
        "配置代码 (Config_Code)",
        "开门方向 (Door_Swing)",
        "等级Ⅰ",
        "等级Ⅱ", 
        "等级Ⅲ",
        "等级Ⅳ",
        "等级Ⅴ",
        "备注 (Remarks)"
    ]
    
    # 输入字段映射（支持多种格式）
    INPUT_FIELD_MAPPING = {
        'description': ['Description', 'description', '产品描述', '描述', '产品描述 (Description)', '产品名称', '名称'],
        'code': ['code', 'Code', '产品编码', '编码', '产品编码 (Code)', '产品代码', '代码'],
        'price_1': ['Ⅰ', 'I', '等级Ⅰ', '等级I', '价格1', '价格I'],
        'price_2': ['Ⅱ', 'II', '等级Ⅱ', '等级II', '价格2', '价格II', '价格Ⅱ'],
        'price_3': ['Ⅲ', 'III', '等级Ⅲ', '等级III', '价格3', '价格III', '价格Ⅲ'],
        'price_4': ['Ⅳ', 'IV', '等级Ⅳ', '等级IV', '价格4', '价格IV', '价格Ⅳ'],
        'price_5': ['Ⅴ', 'V', '等级Ⅴ', '等级V', '价格5', '价格V', '价格Ⅴ'],
        'remarks': ['Remarks', 'remarks', '备注', '说明', '注释', '备注 (Remarks)']
    }
    
    def __init__(self):
        """初始化数据转换器"""
        logger.info("数据转换器初始化完成")
    
    def parse_sample_data(self, raw_data: str) -> List[Dict[str, Any]]:
        """
        解析样本册数据

        Args:
            raw_data: 原始数据字符串（支持Markdown表格格式）

        Returns:
            解析后的产品数据列表
        """
        logger.info("开始解析样本册数据")

        # 检测数据格式
        if self._is_markdown_table(raw_data):
            logger.info("检测到Markdown表格格式")

            # 检查是否包含多行内容
            if self._has_multiline_content(raw_data):
                logger.info("检测到多行内容，使用多行数据处理器")
                return multiline_processor.process_multiline_table(raw_data)
            else:
                return self._parse_markdown_table(raw_data)
        elif self._is_csv_format(raw_data):
            logger.info("检测到CSV格式")
            return self._parse_csv_data(raw_data)
        else:
            logger.warning("未识别的数据格式，尝试作为CSV处理")
            return self._parse_csv_data(raw_data)
    
    def _is_markdown_table(self, data: str) -> bool:
        """检测是否为Markdown表格格式"""
        lines = data.strip().split('\n')
        if len(lines) < 2:
            return False
        
        # 检查是否有表格分隔符
        for line in lines[:3]:  # 检查前3行
            if ('|' in line and ('---' in line or ':---' in line or
                (line.count('--') >= 3 and line.count('|') >= 2))):  # 支持多种分隔符格式
                return True
        
        return False
    
    def _is_csv_format(self, data: str) -> bool:
        """检测是否为CSV格式"""
        return ',' in data and '|' not in data

    def _has_multiline_content(self, data: str) -> bool:
        """检测是否包含多行内容"""
        # 注意：仅仅包含<br>标签不代表是多行内容
        # <br>标签通常用于Description字段内的换行，不应该拆分成多个产品记录

        # 检查是否有单元格包含多行编码格式
        lines = data.strip().split('\n')
        for line in lines:
            if '|' in line and not ('---' in line or ':---' in line):
                cells = line.split('|')
                for cell in cells:
                    # 检查是否包含多个产品编码模式
                    if cell.count('-') >= 6:  # 如 L-W30-120-L/R L-W45-120-L/R
                        logger.debug("检测到多个产品编码，判定为多行内容")
                        return True

                    # 检查是否有真正的多行产品数据（同一个单元格包含多个独立的产品信息）
                    # 例如：单元格包含多个完整的产品编码，用空格或换行分隔
                    cell_content = cell.strip()
                    if cell_content:
                        # 检查是否包含多个独立的产品编码（不是Description中的<br>）
                        product_code_pattern = r'[A-Z]-[A-Z0-9]+-[0-9]+'
                        product_codes = re.findall(product_code_pattern, cell_content)
                        if len(product_codes) > 1:
                            logger.debug(f"检测到多个产品编码在同一单元格: {product_codes}")
                            return True

        logger.debug("未检测到真正的多行内容，使用标准Markdown表格解析")
        return False
    
    def _parse_markdown_table(self, data: str) -> List[Dict[str, Any]]:
        """解析Markdown表格 - 修复版：正确处理合并单元格"""
        lines = data.strip().split('\n')
        parsed_data = []
        headers = []
        last_description = ""  # 用于处理Description字段的合并单元格

        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue

            # 跳过分隔符行（支持多种格式）
            if ('---' in line or ':---' in line or
                (line.count('--') >= 3 and line.count('|') >= 2)):  # 支持 |--|--|--| 格式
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
                    if len(cells) >= len(headers):
                        row_data = {}
                        for j, header in enumerate(headers):
                            if j < len(cells):
                                cell_value = self._clean_cell_value(cells[j])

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

        logger.info(f"Markdown表格解析完成，共{len(parsed_data)}行有效数据")
        return parsed_data
    
    def _parse_csv_data(self, data: str) -> List[Dict[str, Any]]:
        """解析CSV数据"""
        try:
            reader = csv.DictReader(StringIO(data))
            parsed_data = []
            
            for row in reader:
                # 清理数据
                cleaned_row = {}
                for key, value in row.items():
                    if key:  # 跳过空键
                        cleaned_row[key.strip()] = self._clean_cell_value(value)
                parsed_data.append(cleaned_row)
            
            logger.info(f"CSV数据解析完成，共{len(parsed_data)}行数据")
            return parsed_data
            
        except Exception as e:
            logger.error(f"CSV解析失败: {e}")
            raise
    
    def _clean_cell_value(self, value: str) -> str:
        """清理单元格值"""
        if not value:
            return ''
        
        # 移除HTML标签
        value = re.sub(r'<[^>]+>', '', value)
        
        # 移除多余的空白字符
        value = re.sub(r'\s+', ' ', value).strip()
        
        return value
    
    def normalize_field_names(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """标准化字段名称"""
        normalized_data = []

        for row in data:
            normalized_row = {}
            logger.warning(f"🔍 处理行数据: {row}")

            # 映射已知字段
            for standard_field, possible_names in self.INPUT_FIELD_MAPPING.items():
                for possible_name in possible_names:
                    if possible_name in row:
                        logger.warning(f"✅ 找到字段映射: {possible_name} -> {standard_field}")
                        if standard_field == 'description':
                            # 🔧 修复：映射为中文字段名，供相似性分析使用
                            normalized_row['产品描述'] = row[possible_name]
                            normalized_row['Description'] = row[possible_name]  # 保持兼容性
                        elif standard_field == 'code':
                            # 🔧 修复：映射为中文字段名，供相似性分析使用
                            normalized_row['产品编码'] = row[possible_name]
                            normalized_row['code'] = row[possible_name]  # 保持兼容性
                        elif standard_field.startswith('price_'):
                            # 价格等级字段
                            level = standard_field.split('_')[1]
                            normalized_row[f'Ⅰ' if level == '1' else
                                         f'Ⅱ' if level == '2' else
                                         f'Ⅲ' if level == '3' else
                                         f'Ⅳ' if level == '4' else 'Ⅴ'] = row[possible_name]
                        elif standard_field == 'remarks':
                            normalized_row['Remarks'] = row[possible_name]
                        break

            # 保留未映射的字段
            for key, value in row.items():
                if key not in [name for names in self.INPUT_FIELD_MAPPING.values() for name in names]:
                    normalized_row[key] = value

            logger.warning(f"📋 标准化后的行数据: {normalized_row}")
            normalized_data.append(normalized_row)

        logger.info(f"字段名称标准化完成，处理{len(normalized_data)}行数据")
        return normalized_data
    
    def convert_to_standard_format(self, analyzed_data: List[Dict[str, Any]]) -> str:
        """
        将分析后的数据转换为标准CSV格式
        
        Args:
            analyzed_data: AI分析后的产品数据列表
            
        Returns:
            标准CSV格式的字符串
        """
        logger.info("开始转换为标准CSV格式")
        
        output = StringIO()
        writer = csv.DictWriter(output, fieldnames=self.STANDARD_OUTPUT_FIELDS)
        
        # 写入表头
        writer.writeheader()
        
        # 写入数据行
        for row in analyzed_data:
            standard_row = {}
            for field in self.STANDARD_OUTPUT_FIELDS:
                standard_row[field] = row.get(field, '')
            writer.writerow(standard_row)
        
        csv_content = output.getvalue()
        output.close()
        
        logger.info(f"标准CSV格式转换完成，共{len(analyzed_data)}行数据")
        return csv_content
    
    def validate_required_fields(self, data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """验证必填字段"""
        validated_data = []
        errors = []
        
        for i, row in enumerate(data, 1):
            row_errors = []
            logger.warning(f"🔍 验证第{i}行数据: {row}")

            # 检查必填字段 - 支持多种字段名称
            description_fields = ['Description', 'description', '产品描述', '描述', '产品名称', '名称']
            has_description = any(row.get(field) for field in description_fields)
            if not has_description:
                row_errors.append("缺少产品描述")
                logger.warning(f"❌ 第{i}行缺少产品描述字段，检查的字段: {description_fields}")

            code_fields = ['code', 'Code', '产品编码', '编码', '产品代码', '代码']
            has_code = any(row.get(field) for field in code_fields)
            if not has_code:
                row_errors.append("缺少产品编码")
                logger.warning(f"❌ 第{i}行缺少产品编码字段，检查的字段: {code_fields}")

            if row_errors:
                errors.append(f"第{i}行: {', '.join(row_errors)}")
                logger.warning(f"第{i}行数据验证失败: {', '.join(row_errors)}")
            else:
                validated_data.append(row)
        
        if errors:
            logger.error(f"数据验证失败，共{len(errors)}个错误")
            for error in errors:
                logger.error(error)
        
        logger.info(f"数据验证完成，有效数据{len(validated_data)}行")
        return validated_data
    
    def get_sample_template(self) -> str:
        """获取样本数据模板"""
        template = """
|Description|code|Ⅱ|Ⅲ|Ⅳ|Ⅴ|Remarks|
|---|---|---|---|---|---|---|
|单门底柜|N-U30-7256-L/R|2800|3200|3600|4000|标准单门底柜|
|双门底柜|N-U90-7256|4200|4800|5400|6000|标准双门底柜|
|单门单抽底柜|N-US30-10-7256-L/R|3200|3600|4000|4400|带外部抽屉|
"""
        return template.strip()
