"""
导入编排器
负责协调各个模块的执行顺序和数据流转
"""

import logging
from typing import Dict, List, Any, Optional
from django.db import transaction

from . import ProcessingContext, ImportResult, ProcessingStatus, ProcessingStage
from .processors.data_preprocessor import DataPreprocessor
from .builders.product_builder import ProductBuilder
from .builders.relation_builder import RelationBuilder
from .utils.error_handler import ErrorHandler
from .utils.progress_manager import ProgressManager

logger = logging.getLogger(__name__)


class ImportOrchestrator:
    """导入编排器 - 单一职责：协调各模块执行"""

    def __init__(self, task):
        self.task = task
        self.error_handler = ErrorHandler(task)
        self.progress_manager = ProgressManager(task)

        # 初始化各个模块
        self.data_preprocessor = DataPreprocessor()
        self.product_builder = ProductBuilder()
        self.relation_builder = RelationBuilder()

        # 统计信息
        self.total_rows = 0
        self.success_rows = 0
        self.error_rows = 0
        self.all_errors = []

    def process_import(self, csv_content: str) -> ImportResult:
        """处理导入流程"""
        try:
            # 🚀 阶段1: 系统初始化
            self.progress_manager.start_stage(ProcessingStage.INITIALIZING)

            # 1. 解析CSV数据
            rows = self._parse_csv_data(csv_content)
            if not rows:
                return ImportResult(
                    success=False,
                    total_rows=0,
                    success_rows=0,
                    error_rows=0,
                    errors=[{'message': 'CSV数据解析失败或为空'}]
                )

            self.total_rows = len(rows)
            self.progress_manager.start_import(self.total_rows)
            logger.info(f"🚀 开始处理{self.total_rows}行数据，启动智能导入引擎...")

            # 2. 逐行处理数据
            for index, row in enumerate(rows):
                context = ProcessingContext(
                    row_number=index + 2,  # CSV第一行是标题，从第2行开始
                    original_data=row
                )

                # 处理单行数据
                result_context = self._process_single_row(context)

                # 统计结果
                success = result_context.status == ProcessingStatus.SUCCESS
                if success:
                    self.success_rows += 1
                else:
                    self.error_rows += 1
                    self.all_errors.extend(result_context.errors)

                # 更新进度
                self.progress_manager.complete_row(success, context.row_number)

            # 🎉 阶段9: 完成处理
            self.progress_manager.start_stage(ProcessingStage.FINALIZING)

            # 3. 生成最终结果
            final_result = self._generate_final_result()

            # 完成导入
            self.progress_manager.complete_import(final_result.success, final_result.errors)

            return final_result

        except Exception as e:
            logger.error(f"导入流程执行失败: {str(e)}")
            error_result = ImportResult(
                success=False,
                total_rows=self.total_rows,
                success_rows=self.success_rows,
                error_rows=self.error_rows,
                errors=self.all_errors + [{'message': f'导入流程执行失败: {str(e)}'}]
            )

            # 记录失败
            self.progress_manager.complete_import(False, error_result.errors)
            return error_result

    def _process_single_row(self, context: ProcessingContext) -> ProcessingContext:
        """处理单行数据的完整流程"""
        try:
            # 🔧 临时移除事务包装，使用Django默认的自动提交模式
            # 这样可以避免某些未知的事务回滚问题
            logger.info(f"🔄 开始处理行{context.row_number}（自动提交模式）")

            # 🔧 阶段2: 数据预处理
            stage_info = self.progress_manager.start_stage(ProcessingStage.PREPROCESSING, context.row_number)
            context.stage_info = stage_info

            if self.data_preprocessor.can_process(context):
                logger.debug(f"🔧 行{context.row_number}: 开始数据预处理")
                context = self.data_preprocessor.process(context)
                if context.status == ProcessingStatus.FAILED:
                    logger.error(f"❌ 行{context.row_number}: 数据预处理失败")
                    return context
                logger.debug(f"✅ 行{context.row_number}: 数据预处理完成")

            # 🏗️ 阶段6: 产品构建
            stage_info = self.progress_manager.start_stage(ProcessingStage.PRODUCT_BUILDING, context.row_number)
            context.stage_info = stage_info

            if self.product_builder.validate_prerequisites(context):
                logger.debug(f"🏗️ 行{context.row_number}: 开始产品构建")
                context = self.product_builder.build(context)
                if context.status == ProcessingStatus.FAILED:
                    logger.error(f"❌ 行{context.row_number}: 产品构建失败")
                    return context
                logger.debug(f"✅ 行{context.row_number}: 产品构建完成")

            # 🔗 阶段7: 关系构建
            stage_info = self.progress_manager.start_stage(ProcessingStage.RELATION_BUILDING, context.row_number)
            context.stage_info = stage_info

            if self.relation_builder.validate_prerequisites(context):
                logger.debug(f"🔗 行{context.row_number}: 开始关系构建")
                context = self.relation_builder.build(context)
                if context.status == ProcessingStatus.FAILED:
                    logger.error(f"❌ 行{context.row_number}: 关系构建失败")
                    return context
                logger.debug(f"✅ 行{context.row_number}: 关系构建完成")

            # 验证创建的对象
            self._validate_created_objects(context)

            # 最终状态设置
            context.status = ProcessingStatus.SUCCESS

            # 记录处理指标
            context.processing_metrics['created_objects_count'] = len(context.created_objects)
            context.processing_metrics['processed_fields'] = len(context.processed_data)

            logger.info(f"🎉 行{context.row_number}: 处理完成（自动提交）")
            return context

        except Exception as e:
            context.status = ProcessingStatus.FAILED
            context.errors.append({
                'stage': 'orchestration',
                'message': f'行处理失败: {str(e)}',
                'details': str(e)
            })
            logger.error(f"❌ 行{context.row_number}处理失败: {str(e)}")
            import traceback
            logger.error(f"详细错误堆栈: {traceback.format_exc()}")
            return context

    def _parse_csv_data(self, csv_content: str) -> Optional[List[Dict[str, Any]]]:
        """解析CSV数据"""
        try:
            import csv
            from io import StringIO

            # 处理可能的Markdown表格格式（增强检测）
            if self._is_markdown_table_format(csv_content):
                csv_content = self._convert_markdown_to_csv(csv_content)

            # 使用csv.DictReader解析
            reader = csv.DictReader(StringIO(csv_content))
            rows = []
            for row in reader:
                # 清理空值
                cleaned_row = {k: v for k, v in row.items() if k and k.strip()}
                if cleaned_row:  # 跳过空行
                    rows.append(cleaned_row)

            return rows

        except Exception as e:
            logger.error(f"CSV解析失败: {str(e)}")
            return None

    def _convert_markdown_to_csv(self, markdown_content: str) -> str:
        """将Markdown表格转换为CSV格式"""
        lines = markdown_content.strip().split('\n')
        csv_lines = []

        for line in lines:
            line = line.strip()

            # 跳过空行
            if not line:
                continue

            # 跳过分隔行（使用增强的检测逻辑）
            if self._is_markdown_separator_line(line):
                continue

            # 处理表格行
            if line.startswith('|') and line.endswith('|'):
                cells = line[1:-1].split('|')
                cleaned_cells = []

                for cell in cells:
                    cleaned_cell = cell.strip()
                    # 处理HTML标签和换行符
                    cleaned_cell = cleaned_cell.replace('<br>', '\n').replace('<br/>', '\n')
                    # CSV转义
                    if ',' in cleaned_cell or '\n' in cleaned_cell or '"' in cleaned_cell:
                        cleaned_cell = '"' + cleaned_cell.replace('"', '""') + '"'
                    cleaned_cells.append(cleaned_cell)

                csv_lines.append(','.join(cleaned_cells))

        return '\n'.join(csv_lines)

    def _is_markdown_table_format(self, content: str) -> bool:
        """检测是否为Markdown表格格式"""
        # 必须包含管道符
        if '|' not in content:
            return False

        lines = content.strip().split('\n')
        table_lines = 0
        separator_lines = 0

        for line in lines:
            line = line.strip()
            if not line:
                continue

            if line.startswith('|') and line.endswith('|'):
                table_lines += 1
                if self._is_markdown_separator_line(line):
                    separator_lines += 1

        # 如果有表格行且有分隔行，认为是Markdown表格
        return table_lines >= 2 and separator_lines >= 1

    def _is_markdown_separator_line(self, line: str) -> bool:
        """检测是否为Markdown表格分隔行（增强版本）"""
        line = line.strip()

        # 冗余检测1: 简单字符串包含检测
        simple_separator_indicators = [
            '---', ':---', '---:', ':---:',  # 标准分隔符
            '--', ':--', '--:', ':--:',      # 短分隔符
            '-', ':-', '-:', ':-:',          # 最短分隔符
        ]

        has_separator_indicator = any(indicator in line for indicator in simple_separator_indicators)

        # 冗余检测2: 检查是否主要由 |、-、: 和空格组成
        separator_chars = set('|-: \t')
        line_chars = set(line)
        is_mostly_separator_chars = len(line_chars - separator_chars) <= 1

        # 如果既没有分隔符指示符，也不主要由分隔符字符组成，直接返回False
        if not has_separator_indicator and not is_mostly_separator_chars:
            return False

        # 必须以|开头和结尾
        if not (line.startswith('|') and line.endswith('|')):
            return False

        # 移除首尾的|
        content = line[1:-1]
        cells = content.split('|')

        # 冗余检测3: 短横线比例检测
        if len(cells) >= 2:
            dash_cells = 0
            for cell in cells:
                cell_content = cell.strip()
                if not cell_content:
                    continue
                if all(c in '-: \t' for c in cell_content) and '-' in cell_content:
                    dash_cells += 1

            non_empty_cells = len([c for c in cells if c.strip()])
            if non_empty_cells > 0 and dash_cells / non_empty_cells >= 0.5:
                return True

        return False

    def _update_task_progress(self, processed_rows: int):
        """更新任务进度"""
        if hasattr(self.task, 'update_progress'):
            self.task.update_progress(processed_rows, self.success_rows, self.error_rows)

    def _generate_final_result(self) -> ImportResult:
        """生成最终结果"""
        success = self.error_rows == 0 or self.success_rows > 0

        return ImportResult(
            success=success,
            total_rows=self.total_rows,
            success_rows=self.success_rows,
            error_rows=self.error_rows,
            errors=self.all_errors
        )

    def _validate_created_objects(self, context):
        """验证创建的对象是否有效"""
        try:
            # 检查SPU
            if 'spu' in context.created_objects:
                spu = context.created_objects['spu']
                if not spu.id:
                    raise ValueError(f"SPU {spu.code} 没有有效的ID")

                # 验证SPU的必填字段
                if not spu.name or not spu.name.strip():
                    raise ValueError(f"SPU {spu.code} 名称为空")
                if not spu.code or not spu.code.strip():
                    raise ValueError(f"SPU {spu.code} 编码为空")
                if not spu.brand:
                    raise ValueError(f"SPU {spu.code} 品牌为空")
                if not spu.category:
                    raise ValueError(f"SPU {spu.code} 分类为空")

                logger.debug(f"✅ SPU验证通过: {spu.code} (ID: {spu.id})")

            # 检查SKU
            if 'skus' in context.created_objects:
                skus = context.created_objects['skus']
                for sku in skus:
                    if not sku.id:
                        raise ValueError(f"SKU {sku.code} 没有有效的ID")

                    # 验证SKU的必填字段
                    if not sku.name or not sku.name.strip():
                        raise ValueError(f"SKU {sku.code} 名称为空")
                    if not sku.code or not sku.code.strip():
                        raise ValueError(f"SKU {sku.code} 编码为空")
                    if not sku.spu:
                        raise ValueError(f"SKU {sku.code} SPU为空")
                    if not sku.brand:
                        raise ValueError(f"SKU {sku.code} 品牌为空")
                    if sku.price is None or sku.price < 0:
                        raise ValueError(f"SKU {sku.code} 价格无效: {sku.price}")

                    logger.debug(f"✅ SKU验证通过: {sku.code} (ID: {sku.id}, 价格: {sku.price})")

            # 数据库一致性检查
            from products.models import SKU, SPU
            current_spu_count = SPU.objects.count()
            current_sku_count = SKU.objects.count()
            logger.debug(f"🔍 数据库状态检查 - SPU数量: {current_spu_count}, SKU数量: {current_sku_count}")

        except Exception as e:
            logger.error(f"❌ 对象验证失败: {str(e)}")
            context.status = ProcessingStatus.FAILED
            context.errors.append({
                'stage': 'validation',
                'message': f'对象验证失败: {str(e)}',
                'details': str(e)
            })
            raise