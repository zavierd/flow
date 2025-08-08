"""
AI数据格式导入服务
使用模块化架构处理AI模型输出的15列标准化数据格式
"""

import logging
import re
import csv
from io import StringIO
from typing import Dict, Any, Optional, List
from decimal import Decimal
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.db import transaction

from products.models import (
    ImportTask, SKU, SPU, Category, Brand, Attribute, AttributeValue,
    SKUAttributeValue, SPUAttribute, ImportError
)
from products.config.ai_data_mapping import (
    INTELLIGENT_FIELD_RECOGNITION, AI_DATA_FIELD_MAPPING
)

logger = logging.getLogger(__name__)


def is_quality_detection_enabled():
    """检查是否启用AI质量检测服务"""
    return False  # 暂时禁用


def is_smart_attributes_enabled():
    """检查是否启用智能属性提取服务"""
    return False  # 暂时禁用


class AIDataImportService:
    """
    AI数据格式导入服务
    专门处理AI模型输出的15列标准化数据格式
    """
    
    def __init__(self, task: ImportTask):
        self.task = task
        self.errors = []
        self.success_count = 0
        self.error_count = 0
        self.batch_quality_service = None
        self.smart_attributes_service = None

        # 初始化AI增强服务（优化版本）
        if is_quality_detection_enabled():
            try:
                from products.services.ai_enhanced.batch_quality_service import BatchQualityService
                self.batch_quality_service = BatchQualityService(batch_size=50)
                logger.info("批量质量检测服务已启用")
            except ImportError as e:
                logger.warning(f"批量质量检测服务导入失败: {e}")

        if is_smart_attributes_enabled():
            try:
                from products.services.ai_enhanced.smart_attributes_service import SmartAttributesService
                self.smart_attributes_service = SmartAttributesService()
                logger.info("智能属性提取服务已启用")
            except ImportError as e:
                logger.warning(f"智能属性提取服务导入失败: {e}")

    def _intelligent_field_mapping(self, headers: List[str]) -> Dict[str, str]:
        """
        智能字段映射：将AI识别的各种字段格式映射到标准字段名

        Args:
            headers: CSV文件的表头列表

        Returns:
            Dict[原字段名, 标准字段名]
        """
        field_mapping = {}

        for header in headers:
            # 清理表头：去除多余空格和特殊字符
            clean_header = header.strip()

            # 尝试直接匹配
            standard_field = self._find_standard_field(clean_header)
            if standard_field:
                field_mapping[header] = standard_field
                logger.info(f"字段映射: '{header}' -> '{standard_field}'")
            else:
                logger.warning(f"未识别的字段: '{header}'")

        return field_mapping

    def _find_standard_field(self, field_name: str) -> Optional[str]:
        """
        查找字段名对应的标准字段

        Args:
            field_name: 原始字段名

        Returns:
            标准字段名或None
        """
        # 去除空格和特殊字符进行模糊匹配
        clean_field = re.sub(r'[^\w\u4e00-\u9fff]', '', field_name)

        for standard_field, variants in INTELLIGENT_FIELD_RECOGNITION.items():
            for variant in variants:
                clean_variant = re.sub(r'[^\w\u4e00-\u9fff]', '', variant)

                # 精确匹配
                if clean_field == clean_variant:
                    return standard_field

                # 包含匹配（用于处理额外的修饰词）
                if clean_field in clean_variant or clean_variant in clean_field:
                    # 确保不是误匹配（长度差异不能太大）
                    if abs(len(clean_field) - len(clean_variant)) <= 3:
                        return standard_field

        return None

    def _normalize_field_mapping(self, field_mapping: Dict[str, str]) -> Dict[str, str]:
        """
        标准化字段映射，确保所有必需字段都存在

        Args:
            field_mapping: 原始字段映射

        Returns:
            标准化后的字段映射
        """
        # 必需字段检查
        required_fields = ['产品描述', '产品编码']
        missing_fields = []

        for required_field in required_fields:
            if required_field not in field_mapping.values():
                missing_fields.append(required_field)

        if missing_fields:
            logger.warning(f"缺少必需字段: {missing_fields}")

        # 价格字段检查
        price_fields = [f'价格等级{level}' for level in ['I', 'II', 'III', 'IV', 'V']]
        found_price_fields = [field for field in field_mapping.values() if field in price_fields]

        if not found_price_fields:
            logger.warning("未找到任何价格等级字段")
        else:
            logger.info(f"找到价格字段: {found_price_fields}")

        return field_mapping

    def _detect_and_convert_format(self, content: str) -> str:
        """
        检测并转换数据格式为标准CSV
        支持：Markdown表格、制表符分隔、标准CSV
        """
        content = content.strip()

        # 检测Markdown表格格式
        if '|' in content and ('---' in content or ':---' in content):
            logger.info("检测到Markdown表格格式，正在转换...")
            return self._convert_markdown_to_csv(content)

        # 检测制表符分隔格式
        elif '\t' in content and content.count('\t') > content.count(','):
            logger.info("检测到制表符分隔格式，正在转换...")
            return self._convert_tab_to_csv(content)

        # 默认为CSV格式
        else:
            logger.info("使用标准CSV格式解析")
            return content

    def _convert_markdown_to_csv(self, markdown_content: str) -> str:
        """
        将Markdown表格转换为CSV格式
        增强版本，支持更多格式变体和Description继承
        """
        lines = markdown_content.strip().split('\n')
        csv_lines = []
        last_description = None  # 用于继承上一行的描述
        is_header_row = True  # 标记是否为表头行

        for i, line in enumerate(lines):
            line = line.strip()

            # 跳过空行
            if not line:
                continue

            # 跳过分隔行（检测各种Markdown表格分隔行格式）
            if self._is_markdown_separator_line(line):
                continue

            # 处理表格行
            if line.startswith('|') and line.endswith('|'):
                # 移除首尾的 |
                line = line[1:-1]

                # 分割单元格
                cells = []
                for cell_index, cell in enumerate(line.split('|')):
                    cell = cell.strip()

                    # 处理HTML标签（如<br>）
                    cell = re.sub(r'<br\s*/?>', '\n', cell, flags=re.IGNORECASE)
                    cell = re.sub(r'<[^>]*>', '', cell)  # 移除其他HTML标签

                    # 处理Description继承逻辑（仅对数据行，不对表头行）
                    if not is_header_row and cell_index == 0:  # 第一列是Description
                        if not cell or not cell.strip():  # 如果为空
                            if last_description:
                                cell = last_description
                                logger.debug(f"Markdown第{len(csv_lines)+1}行继承描述: {last_description}")
                        else:
                            # 更新最后一个有效描述
                            last_description = cell.strip()

                    # 处理CSV转义
                    if ',' in cell or '\n' in cell or '"' in cell:
                        cell = '"' + cell.replace('"', '""') + '"'

                    cells.append(cell)

                csv_lines.append(','.join(cells))

                # 第一行处理完后，后续都是数据行
                if is_header_row:
                    is_header_row = False

        result = '\n'.join(csv_lines)
        logger.info(f"Markdown转换完成，生成{len(csv_lines)}行CSV数据")
        return result

    def _convert_tab_to_csv(self, tab_content: str) -> str:
        """
        将制表符分隔的内容转换为CSV格式
        """
        lines = tab_content.strip().split('\n')
        csv_lines = []

        for line in lines:
            if not line.strip():
                continue

            # 分割制表符
            cells = []
            for cell in line.split('\t'):
                cell = cell.strip()

                # CSV转义
                if ',' in cell or '\n' in cell or '"' in cell:
                    cell = '"' + cell.replace('"', '""') + '"'

                cells.append(cell)

            csv_lines.append(','.join(cells))

        result = '\n'.join(csv_lines)
        logger.info(f"制表符转换完成，生成{len(csv_lines)}行CSV数据")
        return result

    def _is_markdown_separator_line(self, line: str) -> bool:
        """
        检测是否为Markdown表格分隔行
        支持各种分隔行格式，增加冗余性检测
        """
        line = line.strip()

        # 添加调试日志
        logger.debug(f"检测分隔行: '{line}'")

        # 冗余检测1: 简单字符串包含检测
        simple_separator_indicators = [
            '---', ':---', '---:', ':---:',  # 标准分隔符
            '--', ':--', '--:', ':--:',      # 短分隔符
            '-', ':-', '-:', ':-:',          # 最短分隔符
        ]

        # 如果包含明显的分隔符指示符，进一步检查
        has_separator_indicator = any(indicator in line for indicator in simple_separator_indicators)

        # 冗余检测2: 检查是否主要由 |、-、: 和空格组成
        separator_chars = set('|-: \t')
        line_chars = set(line)
        is_mostly_separator_chars = len(line_chars - separator_chars) <= 1  # 允许1个其他字符的容错

        # 如果既没有分隔符指示符，也不主要由分隔符字符组成，直接返回False
        if not has_separator_indicator and not is_mostly_separator_chars:
            logger.debug(f"不包含分隔符特征: '{line}'")
            return False

        # 必须以|开头和结尾
        if not (line.startswith('|') and line.endswith('|')):
            logger.debug(f"不是表格行格式: '{line}'")
            return False

        # 移除首尾的|
        content = line[1:-1]
        logger.debug(f"移除首尾|后的内容: '{content}'")

        # 分割单元格
        cells = content.split('|')
        logger.debug(f"分割后的单元格: {cells}")

        # 冗余检测3: 如果单元格数量合理且大部分单元格都是短横线，认为是分隔行
        if len(cells) >= 2:
            dash_cells = 0
            for cell in cells:
                cell_content = cell.strip()
                if not cell_content:  # 空单元格
                    continue
                # 检查是否主要由短横线和冒号组成
                if all(c in '-: \t' for c in cell_content) and '-' in cell_content:
                    dash_cells += 1

            # 如果超过一半的非空单元格都是短横线格式，认为是分隔行
            non_empty_cells = len([c for c in cells if c.strip()])
            if non_empty_cells > 0 and dash_cells / non_empty_cells >= 0.5:
                logger.debug(f"基于短横线比例判断为分隔行: {dash_cells}/{non_empty_cells}")
                return True

        # 检查每个单元格是否符合分隔行格式（精确模式）
        separator_patterns = [
            r'^-{1,}$',           # - 或 -- 或 --- 或更多短横线
            r'^:-{1,}$',          # :- 或 :-- 或 :--- 左对齐
            r'^-{1,}:$',          # -: 或 --: 或 ---: 右对齐
            r'^:-{1,}:$',         # :-: 或 :--: 或 :---: 居中对齐
            r'^\s*-{1,}\s*$',     # 带空格的短横线
            r'^\s*:-{1,}\s*$',    # 带空格的左对齐
            r'^\s*-{1,}:\s*$',    # 带空格的右对齐
            r'^\s*:-{1,}:\s*$',   # 带空格的居中对齐
        ]

        # 至少要有2个单元格
        if len(cells) < 2:
            logger.debug(f"单元格数量不足: {len(cells)}")
            return False

        # 精确模式：每个单元格都必须符合分隔行格式
        valid_separator_cells = 0
        for i, cell in enumerate(cells):
            cell = cell.strip()
            logger.debug(f"检查单元格 {i}: '{cell}'")

            if not cell:  # 空单元格也算有效
                logger.debug(f"单元格 {i} 为空，算作有效分隔符")
                valid_separator_cells += 1
                continue

            # 检查是否匹配任何分隔行模式
            is_separator_cell = False
            for pattern in separator_patterns:
                if re.match(pattern, cell):
                    logger.debug(f"单元格 {i} 匹配模式 {pattern}: '{cell}'")
                    is_separator_cell = True
                    valid_separator_cells += 1
                    break

            if not is_separator_cell:
                logger.debug(f"单元格 {i} 不符合分隔行格式: '{cell}'")

        # 如果大部分单元格都符合分隔行格式，认为是分隔行
        if len(cells) > 0 and valid_separator_cells / len(cells) >= 0.8:  # 80%的容错率
            logger.debug(f"基于精确模式判断为分隔行: {valid_separator_cells}/{len(cells)}")
            return True

        logger.debug(f"不是分隔行: '{line}'")
        return False

    def process_ai_data_import(self, csv_content: str) -> Dict[str, Any]:
        """
        处理AI数据格式的CSV导入（支持多种格式）

        Args:
            csv_content: 数据内容（支持CSV、Markdown表格、制表符分隔）

        Returns:
            Dict: 导入结果统计
        """
        try:
            # 更新任务状态
            self.task.status = 'processing'
            self.task.started_at = timezone.now()
            self.task.save()

            logger.info("开始处理AI数据格式导入")

            # 检测并转换数据格式
            standardized_csv = self._detect_and_convert_format(csv_content)

            # 解析CSV数据
            rows = self._parse_ai_csv_data(standardized_csv)
            if rows is None:
                return self._handle_task_failure("CSV数据解析失败")

            self.task.total_rows = len(rows)
            self.task.save()

            # 批量处理数据 - 性能优化版本（减小批次大小避免超时）
            batch_size = 10  # 减小批次大小，避免超时
            total_rows = len(rows)

            for batch_start in range(0, total_rows, batch_size):
                batch_end = min(batch_start + batch_size, total_rows)
                batch_rows = rows[batch_start:batch_end]

                try:
                    # 批量预处理
                    processed_batch = []
                    for i, row in enumerate(batch_rows):
                        processed_data = self._preprocess_row_data(row, batch_start + i + 2)
                        processed_batch.append((batch_start + i, processed_data, row))

                    # 批量质量检测
                    quality_results = self._run_batch_quality_check(processed_batch)

                    # 批量智能属性提取
                    attributes_results = self._run_batch_attributes_extraction(processed_batch)

                    # 批量事务处理
                    with transaction.atomic():
                        for i, (row_index, processed_data, original_row) in enumerate(processed_batch):
                            try:
                                # 获取对应的检测结果
                                quality_result = quality_results[i] if i < len(quality_results) else None
                                attributes_result = attributes_results[i] if i < len(attributes_results) else None

                                # 属性预创建
                                prepared_attributes = self._prepare_attributes(processed_data, attributes_result, row_index + 2)

                                # 创建产品
                                self._create_product_with_prepared_data(processed_data, prepared_attributes, row_index + 2)
                                self.success_count += 1

                            except Exception as e:
                                self._add_error(row_index + 2, 'system', '', str(e), original_row)
                                self.error_count += 1

                    # 批量更新进度（每50行更新一次）
                    self.task.update_progress(batch_end, self.success_count, self.error_count)

                except Exception as e:
                    # 批次处理失败，回退到逐行处理
                    logger.warning(f"批次处理失败，回退到逐行处理: {str(e)}")
                    self._process_batch_fallback(batch_rows, batch_start)
            
            # 完成任务
            self.task.status = 'completed'
            self.task.completed_at = timezone.now()
            self.task.save()
            
            return {
                'success': True,
                'total_rows': self.task.total_rows,
                'success_rows': self.success_count,
                'error_rows': self.error_count,
                'errors': self.errors
            }
            
        except Exception as e:
            logger.error(f"AI数据导入失败: {str(e)}")
            return self._handle_task_failure(f"导入过程出错: {str(e)}")
    
    def _parse_ai_csv_data(self, csv_content: str) -> Optional[List[Dict[str, Any]]]:
        """解析AI输出的CSV数据（支持智能字段识别）"""
        try:
            # 使用csv模块读取CSV内容
            csv_reader = csv.DictReader(StringIO(csv_content))

            if not csv_reader.fieldnames:
                logger.error("CSV文件没有表头")
                return None

            # 智能字段映射
            field_mapping = self._intelligent_field_mapping(csv_reader.fieldnames)
            field_mapping = self._normalize_field_mapping(field_mapping)

            logger.info(f"字段映射结果: {field_mapping}")

            # 读取所有行并预处理数据
            rows = []
            last_description = None  # 用于继承上一行的描述

            for row_num, row in enumerate(csv_reader, 1):
                try:
                    # 使用字段映射转换行数据
                    mapped_row = {}
                    for original_field, value in row.items():
                        if original_field in field_mapping:
                            standard_field = field_mapping[original_field]
                            mapped_row[standard_field] = value
                        else:
                            # 保留未映射的字段（可能是额外信息）
                            mapped_row[original_field] = value

                    # 处理Description继承逻辑
                    description_field = '产品描述'
                    if description_field in mapped_row:
                        current_description = mapped_row[description_field]
                        # 如果当前行的描述为空或只有空白字符，继承上一行的描述
                        if not current_description or not current_description.strip():
                            if last_description:
                                mapped_row[description_field] = last_description
                                logger.debug(f"第{row_num}行继承描述: {last_description}")
                        else:
                            # 更新最后一个有效描述
                            last_description = current_description.strip()

                    # 预处理数据
                    processed_row = self._preprocess_ai_data_row(mapped_row, field_mapping)
                    processed_row['_row_number'] = row_num  # 添加行号用于错误追踪
                    rows.append(processed_row)

                except Exception as e:
                    logger.error(f"处理第{row_num}行数据时出错: {str(e)}")
                    # 继续处理其他行
                    continue

            logger.info(f"成功解析 {len(rows)} 行数据")
            return rows

        except Exception as e:
            logger.error(f"CSV解析失败: {str(e)}")
            return None
    
    def _preprocess_ai_data_row(self, row: Dict[str, Any], field_mapping: Dict[str, str]) -> Dict[str, Any]:
        """预处理单行AI数据（支持智能字段映射）"""
        processed_row = row.copy()

        # 处理产品描述：提取中文部分
        description_field = row.get('产品描述', '')
        processed_row['产品描述_处理'] = self._extract_chinese_description(description_field)
        processed_row['英文名称'] = self._extract_english_name(description_field)

        # 处理价格数据：去除逗号，转换为数字
        price_fields = ['价格等级I', '价格等级II', '价格等级III', '价格等级IV', '价格等级V']
        for field in price_fields:
            if field in row:
                processed_row[field] = self._clean_price_data(row.get(field, ''))

        # 兼容旧格式的价格字段
        old_price_columns = ['等级Ⅰ', '等级Ⅱ', '等级Ⅲ', '等级Ⅳ', '等级Ⅴ']
        for col in old_price_columns:
            if col in row:
                processed_row[col] = self._clean_price_data(row.get(col, ''))

        # 处理尺寸数据
        dimension_columns = ['宽度 (Width_cm)', '高度 (Height_cm)', '深度 (Depth_cm)']
        for col in dimension_columns:
            processed_row[col] = self._clean_dimension_data(row.get(col, ''))

        # 处理门板方向
        processed_row['门板方向_处理'] = self._map_door_swing(row.get('开门方向 (Door_Swing)', ''))

        # 处理柜体类型
        processed_row['柜体类型_处理'] = self._map_cabinet_type(row.get('类型代码 (Type_Code)', ''))

        return processed_row
    
    def _extract_chinese_description(self, description: str) -> str:
        """提取产品描述中的中文部分"""
        if not description or description == '':
            return ''

        lines = str(description).replace('<br>', '\n').split('\n')
        return lines[0].strip() if lines else ''

    def _extract_english_name(self, description: str) -> str:
        """提取产品描述中的英文名称"""
        if not description or description == '':
            return ''

        lines = str(description).replace('<br>', '\n').split('\n')
        return lines[1].strip() if len(lines) > 1 else ''

    def _clean_price_data(self, price_value) -> float:
        """清理价格数据"""
        if not price_value or price_value == '-' or price_value == '':
            return 0.0

        try:
            # 去除逗号和空格
            clean_price = str(price_value).replace(',', '').replace(' ', '')
            return float(clean_price)
        except (ValueError, TypeError):
            return 0.0

    def _clean_dimension_data(self, dimension_value) -> Optional[int]:
        """清理尺寸数据"""
        if not dimension_value or dimension_value == '-' or dimension_value == '':
            return None

        try:
            return int(float(dimension_value))
        except (ValueError, TypeError):
            return None

    def _map_door_swing(self, door_swing: str) -> str:
        """映射门板方向"""
        if not door_swing or door_swing == '-':
            return '双开'

        return DOOR_SWING_MAPPING.get(str(door_swing), '双开')

    def _map_cabinet_type(self, type_code: str) -> str:
        """映射柜体类型"""
        if not type_code:
            return '底柜'

        return CABINET_TYPE_MAPPING.get(str(type_code), '底柜')

    def _preprocess_row_data(self, row: Dict[str, Any], row_number: int) -> Dict[str, Any]:
        """预处理行数据，标准化字段名和值"""
        try:
            # 直接使用已经映射过的数据，不再重新映射
            processed_data = row.copy()

            # 数据清理和转换
            processed_data = self._clean_and_convert_data(processed_data)

            # 添加行号用于错误追踪
            processed_data['_row_number'] = row_number
            processed_data['_original_data'] = row

            return processed_data

        except Exception as e:
            logger.error(f"行{row_number}数据预处理失败: {str(e)}")
            raise

    def _clean_and_convert_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """清理和转换数据"""
        # 清理价格数据
        for level in ['价格等级I', '价格等级II', '价格等级III', '价格等级IV', '价格等级V']:
            if level in data:
                price_str = str(data[level]).replace(',', '').replace('-', '0').strip()
                try:
                    data[level] = float(price_str) if price_str and price_str != '0' else 0
                except (ValueError, TypeError):
                    data[level] = 0

        # 清理尺寸数据
        for dimension in ['宽度', '高度', '深度']:
            if dimension in data:
                dim_str = str(data[dimension]).strip()
                try:
                    data[dimension] = float(dim_str) if dim_str and dim_str != '-' else 0
                except (ValueError, TypeError):
                    data[dimension] = 0

        # 清理文本数据
        for field in ['产品描述', '产品编码', '系列', '开门方向', '备注']:
            if field in data:
                data[field] = str(data[field]).strip()

        return data

    def _run_batch_quality_check(self, processed_batch: List[tuple]) -> List[Dict[str, Any]]:
        """批量运行质量检测"""
        if not self.batch_quality_service:
            return [None] * len(processed_batch)

        try:
            # 提取数据用于批量检测
            batch_data = [processed_data for _, processed_data, _ in processed_batch]

            # 批量质量检测
            quality_results = self.batch_quality_service.process_batch(batch_data)

            # 记录质量问题
            for i, (row_index, processed_data, original_row) in enumerate(processed_batch):
                if i < len(quality_results):
                    quality_result = quality_results[i]
                    if quality_result and quality_result.get('success'):
                        issues = quality_result.get('issues', [])
                        for issue in issues:
                            self._add_quality_issue(
                                row_number=row_index + 2,
                                field=issue.get('field', ''),
                                value=issue.get('value', ''),
                                message=issue.get('message', ''),
                                severity=issue.get('severity', 'low'),
                                row_data=original_row
                            )

            return quality_results

        except Exception as e:
            logger.warning(f"批量质量检测失败: {str(e)}")
            return [None] * len(processed_batch)

    def _run_batch_attributes_extraction(self, processed_batch: List[tuple]) -> List[Dict[str, Any]]:
        """批量运行智能属性提取"""
        if not self.smart_attributes_service:
            return [None] * len(processed_batch)

        try:
            results = []
            for row_index, processed_data, original_row in processed_batch:
                # 智能属性提取（已优化为规则学习模式）
                attributes_result = self.smart_attributes_service.process(processed_data)
                results.append(attributes_result)

            return results

        except Exception as e:
            logger.warning(f"批量属性提取失败: {str(e)}")
            return [None] * len(processed_batch)

    def _process_batch_fallback(self, batch_rows: List[Dict], batch_start: int):
        """批次处理失败时的回退逻辑"""
        for i, row in enumerate(batch_rows):
            row_index = batch_start + i
            try:
                with transaction.atomic():
                    # 简化的逐行处理
                    processed_data = self._preprocess_row_data(row, row_index + 2)
                    prepared_attributes = self._prepare_attributes(processed_data, None, row_index + 2)
                    self._create_product_with_prepared_data(processed_data, prepared_attributes, row_index + 2)
                    self.success_count += 1

            except Exception as e:
                self._add_error(row_index + 2, 'system', '', str(e), row)
                self.error_count += 1

            # 更新进度
            self.task.update_progress(row_index + 1, self.success_count, self.error_count)

    def _add_quality_issue(self, row_number: int, field: str, value: Any,
                          message: str, severity: str, row_data: Dict) -> None:
        """添加质量问题记录"""
        # 记录到导入错误表
        ImportError.objects.create(
            task=self.task,
            row_number=row_number,
            field_name=field,
            error_message=f"[{severity.upper()}] {message}",
            raw_data=row_data,
            error_type='quality_check'
        )

        # 如果不是critical，不计入错误统计
        if severity != 'critical':
            return

        # 添加到错误列表
        error = {
            'row_number': row_number,
            'field': field,
            'value': value,
            'message': message,
            'row_data': row_data,
            'severity': severity
        }
        self.errors.append(error)

    def _run_smart_attributes_extraction(self, row: Dict[str, Any], row_number: int) -> Optional[Dict[str, Any]]:
        """运行智能属性提取"""
        if not self.smart_attributes_service:
            return None

        try:
            # 准备属性提取数据
            extraction_data = {
                'brand': 'ROYANA',  # 从任务名称或配置获取
                'description': row.get('产品描述 (Description)', ''),
                'code': row.get('产品编码 (Code)', ''),
                'series': row.get('系列 (Series)', '')
            }

            # 调用智能属性提取服务
            attributes_result = self.smart_attributes_service.process(extraction_data)

            if attributes_result and attributes_result.get('success'):
                logger.info(f"行{row_number}: 智能属性提取成功，提取了{attributes_result.get('final_count', 0)}个属性")
                return attributes_result
            else:
                logger.warning(f"行{row_number}: 智能属性提取失败")

        except Exception as e:
            logger.warning(f"行{row_number}: 智能属性提取异常: {str(e)}")

        return None

    def _prepare_attributes(self, processed_data: Dict[str, Any],
                           smart_attributes_result: Optional[Dict[str, Any]],
                           row_number: int) -> Dict[str, Any]:
        """预创建所有需要的属性和属性值"""
        try:
            prepared_attributes = {
                'basic_attributes': [],
                'smart_attributes': [],
                'attribute_objects': {},
                'attribute_value_objects': {}
            }

            # 1. 准备基础属性
            basic_attrs = self._prepare_basic_attributes(processed_data)
            prepared_attributes['basic_attributes'] = basic_attrs

            # 2. 准备智能属性
            if smart_attributes_result and smart_attributes_result.get('success'):
                smart_attrs = self._prepare_smart_attributes(smart_attributes_result)
                prepared_attributes['smart_attributes'] = smart_attrs

            # 3. 批量创建属性和属性值
            self._batch_create_attributes(prepared_attributes)

            return prepared_attributes

        except Exception as e:
            logger.error(f"行{row_number}属性准备失败: {str(e)}")
            raise

    def _prepare_basic_attributes(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """准备基础属性"""
        attributes = []

        # 基础属性映射（不包含价格和备注，它们是SKU的基本字段）
        basic_attr_mapping = {
            '宽度': data.get('宽度', 0),
            '高度': data.get('高度', 0),
            '深度': data.get('深度', 0),
            '开门方向': data.get('开门方向', ''),
            '配置代码': data.get('配置代码', ''),
            '产品系列': data.get('系列', ''),
        }

        # 注意：价格不作为属性处理，价格是SKU的基本字段
        # 价格已经在创建SKU时通过price字段设置

        # 转换为属性对象格式
        for attr_name, attr_value in basic_attr_mapping.items():
            if attr_value and str(attr_value).strip():
                attributes.append({
                    'name': attr_name,
                    'value': str(attr_value),
                    'type': self._determine_attribute_type_for_value(attr_value),
                    'source': 'basic_mapping'
                })

        return attributes

    def _prepare_smart_attributes(self, smart_result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """准备智能属性"""
        attributes = []
        smart_attrs = smart_result.get('attributes', [])

        for attr in smart_attrs:
            attributes.append({
                'name': attr.get('attribute_name', ''),
                'value': attr.get('value', ''),
                'type': 'select' if len(str(attr.get('value', ''))) < 50 else 'text',
                'source': 'ai_extraction',
                'confidence': attr.get('confidence', 0.5),
                'existing_attr_id': attr.get('attribute_id'),
                'existing_value_id': attr.get('value_id')
            })

        return attributes

    def _determine_attribute_type_for_value(self, value) -> str:
        """智能判断属性类型"""
        if isinstance(value, (int, float)) or str(value).replace('.', '').isdigit():
            return 'number'
        elif len(str(value)) < 20:
            return 'select'
        else:
            return 'text'

    def _batch_create_attributes(self, prepared_attributes: Dict[str, Any]):
        """批量创建属性和属性值"""
        all_attributes = prepared_attributes['basic_attributes'] + prepared_attributes['smart_attributes']

        for attr_data in all_attributes:
            attr_name = attr_data['name']
            attr_value = attr_data['value']

            if not attr_name or not attr_value:
                continue

            # 创建或获取属性
            if attr_data.get('existing_attr_id'):
                # 使用现有属性
                attribute = Attribute.objects.get(id=attr_data['existing_attr_id'])
            else:
                # 创建新属性
                attr_code = self._generate_attribute_code(attr_name)
                attribute, created = Attribute.objects.get_or_create(
                    code=attr_code,
                    defaults={
                        'name': attr_name,
                        'type': attr_data.get('type', 'text'),
                        'is_required': False,
                        'is_filterable': attr_name in ['材质', '颜色', '风格', '系列']
                    }
                )

            # 创建或获取属性值
            if attr_data.get('existing_value_id'):
                # 使用现有属性值
                attribute_value = AttributeValue.objects.get(id=attr_data['existing_value_id'])
            else:
                # 创建新属性值
                attribute_value, created = AttributeValue.objects.get_or_create(
                    attribute=attribute,
                    value=attr_value,
                    defaults={'display_name': attr_value}
                )

            # 存储到准备好的对象中
            prepared_attributes['attribute_objects'][attr_name] = attribute
            prepared_attributes['attribute_value_objects'][attr_name] = attribute_value

    def _create_product_with_prepared_data(self, processed_data: Dict[str, Any],
                                          prepared_attributes: Dict[str, Any],
                                          row_number: int):
        """使用预准备的数据创建产品"""
        try:
            # 提取基础产品信息
            product_info = self._extract_product_info(processed_data)

            # 创建产品（一个SPU + 多个SKU）
            created_skus = self._create_ai_products_with_levels(**product_info)

            # 为每个SKU建立属性关联
            for sku in created_skus:
                self._create_attribute_associations(sku, prepared_attributes)

            logger.info(f"行{row_number}产品创建成功: 创建了{len(created_skus)}个SKU")

        except Exception as e:
            logger.error(f"行{row_number}产品创建失败: {str(e)}")
            raise

    def _create_attribute_associations(self, sku: SKU, prepared_attributes: Dict[str, Any]):
        """创建属性关联"""
        try:
            # 获取预准备的属性对象
            attribute_objects = prepared_attributes.get('attribute_objects', {})
            attribute_value_objects = prepared_attributes.get('attribute_value_objects', {})

            # 创建SKU属性值关联
            for attr_name in attribute_objects:
                if attr_name in attribute_value_objects:
                    attribute = attribute_objects[attr_name]
                    attribute_value = attribute_value_objects[attr_name]

                    # 创建SKU属性值关联
                    SKUAttributeValue.objects.get_or_create(
                        sku=sku,
                        attribute=attribute,
                        defaults={'attribute_value': attribute_value}
                    )

                    # 确保SPU属性关联
                    self._ensure_spu_attribute(sku.spu, attribute)

            logger.debug(f"为SKU {sku.code} 创建了 {len(attribute_objects)} 个属性关联")

        except Exception as e:
            logger.error(f"创建属性关联失败: {str(e)}")
            raise

    def _process_ai_data_row(self, row: Dict[str, Any], row_number: int,
                            quality_result: Optional[Dict[str, Any]] = None,
                            smart_attributes_result: Optional[Dict[str, Any]] = None):
        """处理单行AI数据"""
        # 获取基础数据
        code = str(row.get('产品编码 (Code)', '')).strip()
        description = row.get('产品描述_处理', '')
        english_name = row.get('英文名称', '')

        # 验证必填字段
        if not code:
            raise ValidationError("产品编码不能为空")
        if not description:
            raise ValidationError("产品描述不能为空")

        # 获取价格信息并确定销售价格
        price_values = []
        for level_key in ['等级Ⅰ', '等级Ⅱ', '等级Ⅲ', '等级Ⅳ', '等级Ⅴ']:
            price_value = row.get(level_key, 0.0)
            if price_value and price_value > 0:
                price_values.append(float(price_value))

        price = self._determine_sales_price(price_values)

        # 获取产品信息
        series = str(row.get('系列 (Series)', 'N')).strip()
        cabinet_type = row.get('柜体类型_处理', '底柜')
        width = row.get('宽度 (Width_cm)')
        height = row.get('高度 (Height_cm)', 72)
        depth = row.get('深度 (Depth_cm)', 56)
        door_direction = row.get('门板方向_处理', '双开')
        config_code = str(row.get('配置代码 (Config_Code)', '-')).strip()
        remarks = str(row.get('备注 (Remarks)', '')).strip()

        # AI检测功能：对于编码解析不到的尺寸进行补充
        width, height, depth = self._enhance_dimensions_from_code(
            code, width, height, depth, description
        )

        # 创建产品
        self._create_ai_product(
            code=code,
            description=description,
            english_name=english_name,
            series=series,
            cabinet_type=cabinet_type,
            width=width,
            height=height,
            depth=depth,
            door_direction=door_direction,
            config_code=config_code,
            remarks=remarks,
            price=price,
            smart_attributes_result=smart_attributes_result  # 传递智能属性结果
        )

        logger.info(f"成功导入AI数据产品: {code} - {description}")

    def _enhance_dimensions_from_code(self, code: str, width: Any, height: Any, depth: Any, description: str) -> tuple:
        """
        AI检测功能：从产品编码中补充解析尺寸信息

        Args:
            code: 产品编码
            width: 当前宽度值
            height: 当前高度值
            depth: 当前深度值
            description: 产品描述

        Returns:
            tuple: (增强后的宽度, 高度, 深度)
        """
        try:
            # 导入增强尺寸提取器
            from products.services.import_system_v3.enhanced_dimension_extractor import EnhancedDimensionExtractor

            extractor = EnhancedDimensionExtractor()

            # 使用增强提取器分析编码
            extraction_result = extractor.extract_dimensions_comprehensive(
                code=code,
                description=description,
                brand_code='royana'
            )

            extracted_dims = extraction_result.get('dimensions', {})
            sources = extraction_result.get('sources', {})

            # 补充缺失的尺寸信息
            enhanced_width = width
            enhanced_height = height
            enhanced_depth = depth

            # 如果当前宽度为0或None，尝试从编码提取
            if not width or width == 0:
                if extracted_dims.get('width', 0) > 0:
                    enhanced_width = extracted_dims['width']
                    logger.info(f"从编码补充宽度: {enhanced_width}cm (编码: {code})")

            # 如果当前高度为0或默认值，尝试从编码提取
            if not height or height == 0 or height == 72:
                if extracted_dims.get('height', 0) > 0:
                    enhanced_height = extracted_dims['height']
                    logger.info(f"从编码补充高度: {enhanced_height}cm (编码: {code})")

            # 如果当前深度为0或默认值，尝试从编码提取
            if not depth or depth == 0 or depth == 56:
                if extracted_dims.get('depth', 0) > 0:
                    enhanced_depth = extracted_dims['depth']
                    logger.info(f"从编码补充深度: {enhanced_depth}cm (编码: {code})")

            # 记录提取详情
            if extraction_result.get('extraction_details'):
                logger.debug(f"编码 {code} 尺寸提取详情: {extraction_result['extraction_details']}")

            return enhanced_width, enhanced_height, enhanced_depth

        except Exception as e:
            logger.warning(f"增强尺寸提取失败 (编码: {code}): {str(e)}")
            # 返回原始值
            return width, height, depth

    def _determine_sales_price(self, prices: List) -> float:
        """确定销售价格"""
        # 转换价格为数字并过滤掉0值
        valid_prices = []
        for p in prices:
            try:
                # 清理价格数据（去除逗号等）
                if isinstance(p, str):
                    clean_price = p.replace(',', '').strip()
                    if clean_price:
                        price_val = float(clean_price)
                        if price_val > 0:
                            valid_prices.append(price_val)
                elif isinstance(p, (int, float)) and p > 0:
                    valid_prices.append(float(p))
            except (ValueError, TypeError):
                continue

        if not valid_prices:
            raise ValidationError("必须提供至少一个有效的价格")

        # 使用价格等级III作为默认销售价格，如果没有则使用第一个有效价格
        if len(valid_prices) >= 3:
            return valid_prices[2]  # 等级III

        return valid_prices[0]

    def _extract_product_info(self, processed_data: Dict[str, Any]) -> Dict[str, Any]:
        """从处理后的数据中提取产品信息"""
        # 提取基础信息
        base_code = processed_data.get('产品编码', '').strip()
        description = processed_data.get('产品描述', '').strip()

        # 提取尺寸信息
        width = self._parse_dimension(processed_data.get('宽度', ''))
        height = self._parse_dimension(processed_data.get('高度', ''))
        depth = self._parse_dimension(processed_data.get('深度', ''))

        # 提取其他信息
        series = processed_data.get('系列', 'NOVO').upper()
        cabinet_type = self._determine_cabinet_type_from_description(description)
        door_direction = processed_data.get('开门方向', '').strip()

        # 提取所有价格等级
        price_levels = {}
        level_names = ['I', 'II', 'III', 'IV', 'V']
        level_chinese = ['Ⅰ', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ']

        for i, (level_name, level_chinese_name) in enumerate(zip(level_names, level_chinese)):
            price_key = f'价格等级{level_name}'
            price_value = processed_data.get(price_key, '')
            if price_value:
                try:
                    # 清理价格数据（去除逗号等）
                    clean_price = str(price_value).replace(',', '').strip()
                    if clean_price and clean_price != '0' and float(clean_price) > 0:
                        price_levels[level_chinese_name] = float(clean_price)
                except (ValueError, TypeError):
                    continue

        return {
            'base_code': base_code,
            'description': description,
            'series': series,
            'cabinet_type': cabinet_type,
            'door_direction': door_direction,
            'width': width,
            'height': height,
            'depth': depth,
            'remarks': processed_data.get('备注', ''),
            'price_levels': price_levels  # 所有价格等级
        }

    def _determine_cabinet_type_from_description(self, description: str) -> str:
        """从产品描述中确定柜体类型"""
        description_lower = description.lower()
        if '墙柜' in description or 'wall' in description_lower:
            return '墙柜'
        elif '底柜' in description or 'base' in description_lower:
            return '底柜'
        elif '高柜' in description or 'tall' in description_lower:
            return '高柜'
        else:
            return '其他'

    def _parse_dimension(self, dimension_str: str) -> int:
        """解析尺寸字符串"""
        if not dimension_str:
            return 0

        # 提取数字
        import re
        numbers = re.findall(r'\d+', str(dimension_str))
        if numbers:
            return int(numbers[0])
        return 0

    def _create_ai_product(self, **kwargs):
        """创建AI数据产品"""
        # 获取或创建品牌
        brand = self._get_or_create_brand(
            code='ROYANA',
            name='ROYANA整木定制',
            description='ROYANA整木定制品牌'
        )

        # 生成分类信息
        main_category = self._determine_main_category(kwargs['cabinet_type'])
        sub_category = self._determine_sub_category(kwargs['cabinet_type'], kwargs['door_direction'])

        # 创建或获取分类
        category_code = f"{main_category}_{sub_category}".upper()
        category = self._get_or_create_category(
            code=category_code,
            name=f"{main_category}-{sub_category}",
            description=f"{main_category}类产品，{sub_category}配置"
        )

        # 创建或获取SPU（使用统一的编码生成逻辑）
        # 基于核心特征生成SPU编码，确保相同类型产品使用同一个SPU
        spu_code = self._generate_spu_code_by_features(
            series=kwargs['series'],
            cabinet_type=kwargs['cabinet_type'],
            description=kwargs['description']
        )

        # 提取中文作为SPU名称
        spu_name = self._extract_chinese_name(kwargs['description'])

        spu = self._get_or_create_spu(
            code=spu_code,
            name=spu_name,
            category=category,
            brand=brand,
            description=kwargs['description']
        )

        # 生成SKU数据
        sku_code = kwargs['code']
        sku_name = self._generate_product_name(kwargs['description'], kwargs['width'], kwargs['cabinet_type'])

        sku_data = {
            'code': sku_code,
            'name': sku_name,
            'spu': spu,
            'brand': brand,
            'price': Decimal(str(kwargs['price'])),
            'stock_quantity': 0,
            'min_stock': 10,
            'status': 'active',
            'description': kwargs['description']
        }

        sku = self._create_sku(sku_data)

        # 创建SKU属性值
        self._create_ai_sku_attributes(sku, kwargs)

        # 创建智能属性（如果有）
        smart_attributes_result = kwargs.get('smart_attributes_result')
        if smart_attributes_result and smart_attributes_result.get('success'):
            self._create_smart_attributes(sku, smart_attributes_result)

        return sku

    def _create_smart_attributes(self, sku: SKU, smart_attributes_result: Dict[str, Any]):
        """创建智能提取的属性"""
        try:
            attributes = smart_attributes_result.get('attributes', [])
            created_count = 0

            for attr_data in attributes:
                try:
                    # 获取属性信息
                    attr_name = attr_data.get('attribute_name', '')
                    attr_value = attr_data.get('value', '')
                    confidence = attr_data.get('confidence', 0.5)

                    if not attr_name or not attr_value:
                        continue

                    # 如果已经匹配到现有属性
                    if attr_data.get('attribute_id'):
                        attribute_id = attr_data['attribute_id']
                        attribute = Attribute.objects.get(id=attribute_id)

                        # 创建或获取属性值
                        if attr_data.get('value_id'):
                            # 使用现有属性值
                            attribute_value = AttributeValue.objects.get(id=attr_data['value_id'])
                        else:
                            # 创建新属性值
                            attribute_value, created = AttributeValue.objects.get_or_create(
                                attribute=attribute,
                                value=attr_value,
                                defaults={'display_name': attr_value}
                            )
                    else:
                        # 创建新属性
                        attr_code = self._generate_attribute_code(attr_name)
                        attribute, created = Attribute.objects.get_or_create(
                            code=attr_code,
                            defaults={
                                'name': attr_name,
                                'type': self._determine_attribute_type(attr_value),
                                'is_required': False,
                                'is_filterable': attr_name in ['材质', '颜色', '风格', '功能']
                            }
                        )

                        # 创建属性值
                        attribute_value, created = AttributeValue.objects.get_or_create(
                            attribute=attribute,
                            value=attr_value,
                            defaults={'display_name': attr_value}
                        )

                    # 创建SKU属性值关联
                    sku_attr_value, created = SKUAttributeValue.objects.get_or_create(
                        sku=sku,
                        attribute=attribute,
                        defaults={'attribute_value': attribute_value}
                    )

                    if created:
                        created_count += 1

                        # 确保SPU属性关联
                        self._ensure_spu_attribute(sku.spu, attribute)

                        logger.debug(f"创建智能属性: {attr_name} = {attr_value} (置信度: {confidence:.2f})")

                except Exception as e:
                    logger.error(f"创建智能属性失败 {attr_name}: {str(e)}")
                    continue

            logger.info(f"为SKU {sku.code} 创建了 {created_count} 个智能属性")

        except Exception as e:
            logger.error(f"智能属性创建过程失败: {str(e)}")

    def _determine_attribute_type(self, value: str) -> str:
        """智能判断属性类型"""
        if isinstance(value, (int, float)) or value.isdigit():
            return 'number'
        elif len(value) < 20:
            return 'select'
        else:
            return 'text'

    def _determine_main_category(self, cabinet_type: str) -> str:
        """确定主分类"""
        if '底柜' in cabinet_type:
            return '底柜'
        elif '吊柜' in cabinet_type:
            return '吊柜'
        elif '高柜' in cabinet_type:
            return '高柜'
        else:
            return '底柜'

    def _determine_sub_category(self, cabinet_type: str, door_direction: str) -> str:
        """确定子分类"""
        if '单门' in cabinet_type:
            return '单门'
        elif '双门' in cabinet_type:
            return '双门'
        elif '抽屉' in cabinet_type:
            return '抽屉柜'
        else:
            return '单门'

    def _generate_product_name(self, description: str, width: int, cabinet_type: str) -> str:
        """生成产品名称"""
        if width:
            return f"{cabinet_type}{width}cm"
        else:
            return description[:20] if description else cabinet_type

    def _create_ai_sku_attributes(self, sku: SKU, data: Dict[str, Any]):
        """创建AI数据的SKU属性"""
        # 使用统一编码解析器从SKU编码中提取准确的尺寸信息
        from ..utils.unified_code_parser import extract_attributes_from_sku_code

        # 从编码中解析属性
        code_attributes = extract_attributes_from_sku_code(sku.code) if sku.code else {}

        # 合并数据源和编码解析的属性，编码解析的优先级更高
        attributes_data = {
            '宽度': code_attributes.get('宽度') or data.get('width'),
            '高度': code_attributes.get('高度') or data.get('height', 72),
            '深度': code_attributes.get('深度') or data.get('depth', 56),
            '柜体类型': code_attributes.get('柜体类型') or data.get('cabinet_type'),
            '门板方向': code_attributes.get('门板方向') or data.get('door_direction'),
            '产品系列': code_attributes.get('产品系列') or data.get('series'),
            '配置代码': code_attributes.get('配置代码') or data.get('config_code'),
            '英文名称': data.get('english_name'),
            # 注意：价格和备注不是属性，而是SKU的基本字段，已经在创建SKU时设置
        }

        for attr_name, attr_value in attributes_data.items():
            if attr_value is not None and attr_value != '' and attr_value != '-':
                self._create_sku_attribute_value(sku, attr_name, attr_value)

    def _create_sku_attribute_value(self, sku: SKU, attr_name: str, attr_value):
        """创建SKU属性值（优化版本）"""
        try:
            # 初始化缓存
            if not hasattr(self, '_attr_cache'):
                self._attr_cache = {}

            # 生成属性编码
            attr_code = self._generate_attribute_code(attr_name)

            # 从缓存获取或创建属性
            if attr_code not in self._attr_cache:
                attribute, created = Attribute.objects.get_or_create(
                    code=attr_code,
                    defaults={
                        'name': attr_name,
                        'type': self._determine_attribute_type(attr_value),
                        'is_required': False,
                        'is_filterable': attr_name in ['宽度', '高度', '深度', '门板方向', '柜体类型']
                    }
                )
                self._attr_cache[attr_code] = attribute
            else:
                attribute = self._attr_cache[attr_code]

            # 创建或获取属性值
            if isinstance(attr_value, (int, float)):
                attr_value_str = str(int(attr_value)) if isinstance(attr_value, float) and attr_value.is_integer() else str(attr_value)
            else:
                attr_value_str = str(attr_value)

            attribute_value, created = AttributeValue.objects.get_or_create(
                attribute=attribute,
                value=attr_value_str,
                defaults={'display_name': attr_value_str}
            )

            # 创建SKU属性值关联
            SKUAttributeValue.objects.get_or_create(
                sku=sku,
                attribute=attribute,
                defaults={'attribute_value': attribute_value}
            )

            # 确保SPU也关联了这个属性
            self._ensure_spu_attribute(sku.spu, attribute)

        except Exception as e:
            logger.warning(f"创建属性值失败 {attr_name}={attr_value}: {str(e)}")

    def _generate_attribute_code(self, attr_name: str) -> str:
        """生成属性编码"""
        code_mapping = {
            '宽度': 'WIDTH',
            '高度': 'HEIGHT',
            '深度': 'DEPTH',
            '柜体类型': 'CABINET_TYPE',
            '门板方向': 'DOOR_DIRECTION',
            '配置代码': 'CONFIG_CODE',
            '英文名称': 'ENGLISH_NAME',
            '板材等级': 'MATERIAL_LEVEL',  # 板材等级是属性
            '产品系列': 'PRODUCT_SERIES',
            # 注意：价格和备注不在这里，因为它们是SKU的基本字段，不是属性
        }
        return code_mapping.get(attr_name, attr_name.upper().replace(' ', '_'))

    def _ensure_spu_attribute(self, spu: SPU, attribute: Attribute):
        """确保SPU关联了指定属性（优化版本）"""
        # 使用缓存避免重复查询
        cache_key = f"spu_attr_{spu.id}_{attribute.id}"
        if not hasattr(self, '_spu_attr_cache'):
            self._spu_attr_cache = set()

        if cache_key not in self._spu_attr_cache:
            try:
                SPUAttribute.objects.get_or_create(
                    spu=spu,
                    attribute=attribute,
                    defaults={
                        'is_required': attribute.code in ['WIDTH', 'CABINET_TYPE'],
                        'order': self._get_attribute_order(attribute.code)
                    }
                )
                self._spu_attr_cache.add(cache_key)
            except Exception as e:
                logger.warning(f"创建SPU属性关联失败 {spu.code}-{attribute.name}: {str(e)}")
                # 继续处理，不中断导入

    def _get_attribute_order(self, attr_code: str) -> int:
        """获取属性显示顺序"""
        order_mapping = {
            'WIDTH': 1,
            'HEIGHT': 2,
            'DEPTH': 3,
            'CABINET_TYPE': 4,
            'DOOR_DIRECTION': 5,
            'MATERIAL_LEVEL': 6,  # 板材等级
            'PRODUCT_SERIES': 7,  # 产品系列
            'CONFIG_CODE': 8,
            'ENGLISH_NAME': 9,
            # 注意：价格和备注不在属性顺序中，因为它们是SKU的基本字段
        }
        return order_mapping.get(attr_code, 99)

    def _determine_attribute_type(self, value) -> str:
        """确定属性类型"""
        if isinstance(value, (int, float)):
            return 'number'
        elif isinstance(value, bool):
            return 'boolean'
        elif isinstance(value, str):
            # 根据值的内容判断类型
            if value in ['左开', '右开', '左开/右开', '双开', '-']:
                return 'select'
            elif len(value) < 50:
                return 'select'
            else:
                return 'text'
        else:
            return 'text'

    # 辅助方法（复用现有的方法）
    def _get_or_create_brand(self, code: str, name: str, description: str) -> Brand:
        """获取或创建品牌"""
        brand, created = Brand.objects.get_or_create(
            code=code,
            defaults={
                'name': name,
                'description': description
            }
        )
        return brand

    def _get_or_create_category(self, code: str, name: str, description: str) -> Category:
        """获取或创建分类"""
        category, created = Category.objects.get_or_create(
            code=code,
            defaults={
                'name': name,
                'description': description,
                'is_active': True
            }
        )
        return category

    def _get_or_create_spu(self, code: str, name: str, category: Category, brand: Brand, description: str) -> SPU:
        """获取或创建SPU"""
        spu, created = SPU.objects.get_or_create(
            code=code,
            defaults={
                'name': name,
                'category': category,
                'brand': brand,
                'description': description,
                'is_active': True
            }
        )
        return spu

    def _create_sku(self, sku_data: Dict[str, Any]) -> SKU:
        """创建SKU"""
        sku, created = SKU.objects.get_or_create(
            code=sku_data['code'],
            defaults=sku_data
        )

        if not created:
            # 更新现有SKU
            for key, value in sku_data.items():
                if key != 'code':
                    setattr(sku, key, value)
            sku.save()

        return sku

    def _add_error(self, row_number: int, field: str, value: str, message: str, row_data: Dict):
        """添加错误记录"""
        error = {
            'row_number': row_number,
            'field': field,
            'value': value,
            'message': message,
            'row_data': row_data
        }
        self.errors.append(error)

        # 保存到数据库
        ImportError.objects.create(
            task=self.task,
            row_number=row_number,
            field_name=field,
            error_message=message,
            raw_data=row_data,
            error_type='validation'
        )

    def _handle_task_failure(self, error_message: str) -> Dict[str, Any]:
        """处理任务失败"""
        self.task.status = 'failed'
        self.task.completed_at = timezone.now()
        self.task.error_details = error_message
        self.task.save()

        return {
            'success': False,
            'error': error_message,
            'total_rows': self.task.total_rows,
            'success_rows': self.success_count,
            'error_rows': self.error_count
        }

    def _create_ai_products_with_levels(self, **kwargs) -> List[SKU]:
        """
        创建AI数据产品（一个SPU对应多个SKU）

        Args:
            **kwargs: 产品信息，包含price_levels字典

        Returns:
            创建的SKU列表
        """
        # 获取或创建品牌
        brand = self._get_or_create_brand(
            code='ROYANA',
            name='ROYANA整木定制',
            description='ROYANA整木定制品牌'
        )

        # 生成分类信息
        main_category = self._determine_main_category(kwargs['cabinet_type'])
        sub_category = self._determine_sub_category(kwargs['cabinet_type'], kwargs['door_direction'])

        # 创建或获取分类
        category_code = f"{main_category}_{sub_category}".upper()
        category = self._get_or_create_category(
            code=category_code,
            name=f"{main_category}-{sub_category}",
            description=f"{main_category}类产品，{sub_category}配置"
        )

        # 创建或获取SPU（基于核心特征）
        # 生成规范的SPU编码，确保相同类型产品使用同一个SPU
        spu_code = self._generate_spu_code_by_features(
            series=kwargs['series'],
            cabinet_type=kwargs['cabinet_type'],
            description=kwargs['description']
        )

        # 提取中文作为SPU名称
        spu_name = self._extract_chinese_name(kwargs['description'])

        spu = self._get_or_create_spu(
            code=spu_code,
            name=spu_name,  # SPU名称使用中文部分
            category=category,
            brand=brand,
            description=kwargs['description']  # SPU描述使用完整信息
        )

        # 为每个价格等级创建SKU
        created_skus = []
        price_levels = kwargs.get('price_levels', {})

        if not price_levels:
            logger.warning(f"产品 {kwargs['base_code']} 没有有效的价格等级")
            return created_skus

        for level, price in price_levels.items():
            # 生成SKU编码：base_code + 等级后缀
            sku_code = f"{kwargs['base_code']}-{level}"

            # 生成SKU名称
            sku_name = f"{kwargs['description']}-{level}"

            sku_data = {
                'code': sku_code,
                'name': sku_name,
                'spu': spu,
                'brand': brand,
                'price': Decimal(str(price)),  # 使用对应等级的价格
                'stock_quantity': 0,
                'min_stock': 10,
                'status': 'active',
                'description': f"{kwargs['description']} - {level}级板材",
                'remarks': kwargs.get('remarks', '')  # 备注存储在SKU字段中
            }

            sku = self._create_sku(sku_data)

            # 创建SKU属性值（包含板材等级属性）
            self._create_ai_sku_attributes_with_level(sku, kwargs, level)

            created_skus.append(sku)
            logger.info(f"创建SKU: {sku_code} - 价格: {price}")

        return created_skus

    def _generate_spu_code(self, series: str, description: str) -> str:
        """
        生成SPU编码，使用简洁的英文标识符

        Args:
            series: 产品系列，如 'NOVO'
            description: 产品描述，如 '自弹单门墙柜（带LED）'

        Returns:
            规范化的SPU编码，如 'NOVO_WALL_CABINET_SINGLE_DOOR'
        """
        import re
        import hashlib

        # 标准化描述，确保相同内容生成相同编码
        normalized_description = re.sub(r'\s+', ' ', description.strip())
        normalized_description = normalized_description.replace('\n', ' ').replace('\r', '')

        # 提取关键特征来生成英文编码
        description_lower = normalized_description.lower()

        # 确定柜体类型
        cabinet_type = ""
        if '墙柜' in description or 'wall' in description_lower:
            cabinet_type = "WALL_CABINET"
        elif '底柜' in description or 'base' in description_lower:
            cabinet_type = "BASE_CABINET"
        elif '高柜' in description or 'tall' in description_lower:
            cabinet_type = "TALL_CABINET"
        else:
            cabinet_type = "CABINET"

        # 确定门的数量
        door_count = ""
        if '单门' in description or '1_door' in description_lower or 'single' in description_lower:
            door_count = "SINGLE_DOOR"
        elif '双门' in description or '2_door' in description_lower or 'double' in description_lower:
            door_count = "DOUBLE_DOOR"
        elif '三门' in description or '3_door' in description_lower:
            door_count = "TRIPLE_DOOR"
        elif '四门' in description or '4_door' in description_lower:
            door_count = "QUAD_DOOR"
        else:
            door_count = "DOOR"

        # 确定特殊功能（按固定顺序排列）
        features = []
        if '自弹' in description or 'soft' in description_lower:
            features.append("SOFT")
        if 'LED' in description.upper() or '灯' in description:
            features.append("LED")
        if '镜子' in description or 'mirror' in description_lower:
            features.append("MIRROR")

        # 组合编码
        code_parts = [series.upper(), cabinet_type, door_count]
        if features:
            code_parts.extend(features)

        # 生成基础编码
        base_code = "_".join(code_parts)

        # 只有当基础编码不足以区分时才添加哈希
        # 首先尝试不添加哈希，让数据库的唯一性约束来处理重复
        return base_code

    def _generate_spu_code_by_features(self, series: str, cabinet_type: str, description: str) -> str:
        """
        🔧 修复：基于系列生成SPU编码，格式：{系列}-{类型}

        Args:
            series: 产品系列，如 'T'、'塔洛斯'、'NOVO'
            cabinet_type: 柜体类型，如 '高柜'
            description: 产品描述，用于提取特殊功能

        Returns:
            规范化的SPU编码，如 'TALOS-TALL'、'NOVO-BASE'
        """
        try:
            # 🔧 修复：使用统一的编码逻辑
            # 系列名称映射（中文转英文简码）
            series_mapping = {
                '塔洛斯': 'TALOS',
                'NOVO': 'NOVO',
                'CLASSIC': 'CLASSIC',
                'MODERN': 'MODERN',
                '经典': 'CLASSIC',
                '现代': 'MODERN',
                'T': 'TALOS',  # T系列映射到塔洛斯
                'N': 'NOVO'    # N系列映射到NOVO
            }

            # 类型代码映射（扩展描述）
            type_mapping = {
                'H': 'TALL',      # 高柜
                'B': 'BASE',      # 地柜
                'W': 'WALL',      # 吊柜
                'U': 'BASE',      # 底柜（U也是底柜）
                'T': 'TABLE',     # 台面
                'D': 'DRAWER',    # 抽屉
                'HF': 'TALL-FRIDGE'  # 内置冰箱高柜
            }

            # 从描述中提取类型代码
            import re
            description_lower = description.lower()

            # 确定类型代码
            type_code = ''
            if '高柜' in description or 'tall' in description_lower:
                type_code = 'H'
            elif '底柜' in description or 'base' in description_lower:
                type_code = 'U'
            elif '墙柜' in description or '吊柜' in description or 'wall' in description_lower:
                type_code = 'W'
            elif '内置冰箱' in description or 'fridge' in description_lower:
                type_code = 'HF'
            else:
                # 从cabinet_type推断
                if '高柜' in cabinet_type:
                    type_code = 'H'
                elif '底柜' in cabinet_type:
                    type_code = 'U'
                elif '墙柜' in cabinet_type or '吊柜' in cabinet_type:
                    type_code = 'W'
                else:
                    type_code = 'H'  # 默认高柜

            # 生成系列编码
            series_code = series_mapping.get(series, series.upper() if series else 'UNKNOWN')
            type_desc = type_mapping.get(type_code, type_code if type_code else 'UNKNOWN')

            # SPU编码格式：{系列}-{类型}
            spu_code = f"{series_code}-{type_desc}"

            logger.info(f"🏷️ 生成SPU编码: {spu_code} (系列: {series}, 类型: {type_code})")
            return spu_code

        except Exception as e:
            logger.warning(f"SPU编码生成失败: {e}")
            # 降级方案：使用原有逻辑
            return f"{series.upper()}_CABINET"



    def _extract_chinese_name(self, description: str) -> str:
        """
        从产品描述中提取中文部分作为SPU名称，保留括号内容的完整性

        Args:
            description: 完整的产品描述，如 '自弹单门墙柜（带LED）'

        Returns:
            提取的中文名称，保留中文括号内容，如 '自弹单门墙柜（带LED）'

        Examples:
            '自弹单门墙柜（带LED）' -> '自弹单门墙柜（带LED）'
            '双门底柜 Double Door Cabinet' -> '双门底柜'
            '三门衣柜（带镜子、LED灯）' -> '三门衣柜（带镜子、LED灯）'
            '自弹双门墙柜 2 doors wall unit with LED H. 1200 D. 350-IV' -> '自弹双门墙柜'
            '自弹双门墙柜（带LED）2 doors wall unit w LED' -> '自弹双门墙柜（带LED）'
        """
        import re

        text = description.strip()

        # 先移除末尾的英文部分（在中文括号后面的英文）
        # 匹配模式：中文括号结束后的空格+英文内容
        text = re.sub(r'）\s+[A-Za-z0-9\s\.\-_]+$', '）', text)
        text = re.sub(r'\s+[A-Za-z0-9\s\.\-_]+$', '', text)

        # 移除开头的英文部分
        text = re.sub(r'^[A-Za-z0-9\s\.\-_]+\s+', '', text)

        # 现在处理中文内容，保持括号内容的完整性
        # 分两步：1) 提取括号外的中文 2) 提取括号及其完整内容

        result_parts = []

        # 使用正则表达式分割文本，保留括号作为分隔符
        parts = re.split(r'([（(][^）)]*[）)])', text)

        for part in parts:
            if not part:
                continue

            # 如果是括号部分（包含括号的完整内容）
            if (part.startswith('（') and part.endswith('）')) or (part.startswith('(') and part.endswith(')')):
                # 保留整个括号内容，包括其中的英文字母
                result_parts.append(part)
            else:
                # 对于非括号部分，只提取中文字符
                chinese_chars = re.findall(r'[\u4e00-\u9fff]+', part)
                if chinese_chars:
                    result_parts.extend(chinese_chars)

        if result_parts:
            # 连接所有部分
            chinese_name = ''.join(result_parts)
            return chinese_name

        # 如果上述方法失败，使用备用方法
        # 提取所有中文字符和中文括号内容
        chinese_with_brackets = re.findall(r'[\u4e00-\u9fff]+|[（(][^）)]*[）)]', text)
        if chinese_with_brackets:
            return ''.join(chinese_with_brackets)

        # 最后的备用方案
        cleaned_text = re.sub(r'\s+', ' ', text).strip()
        return cleaned_text if cleaned_text else description.strip()

    def _create_ai_sku_attributes_with_level(self, sku: SKU, data: Dict[str, Any], level: str):
        """创建AI数据的SKU属性（包含板材等级）"""
        # 使用统一编码解析器从SKU编码中提取准确的尺寸信息
        from ..utils.unified_code_parser import extract_attributes_from_sku_code

        # 从编码中解析属性
        code_attributes = extract_attributes_from_sku_code(sku.code) if sku.code else {}

        # 合并数据源和编码解析的属性，编码解析的优先级更高
        attributes_data = {
            '宽度': code_attributes.get('宽度') or data.get('width'),
            '高度': code_attributes.get('高度') or data.get('height', 72),
            '深度': code_attributes.get('深度') or data.get('depth', 56),
            '柜体类型': code_attributes.get('柜体类型') or data.get('cabinet_type'),
            '门板方向': code_attributes.get('门板方向') or data.get('door_direction'),
            '产品系列': code_attributes.get('产品系列') or data.get('series'),
            '板材等级': level,  # 添加板材等级属性
            '配置代码': code_attributes.get('配置代码') or data.get('config_code'),
            # 注意：备注存储在SKU的字段中，不是属性
        }

        for attr_name, attr_value in attributes_data.items():
            if attr_value is not None and attr_value != '' and attr_value != '-':
                self._create_sku_attribute_value(sku, attr_name, attr_value)

# 重复的方法定义已删除
