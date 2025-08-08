"""
AI匹配系统 Admin配置
管理AsyncImportTask、ReviewQueue、ImportRowData等AI匹配相关模型
"""

import json
import logging
from django import forms
from django.contrib import admin, messages
from django.contrib.admin import helpers, SimpleListFilter
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import render, get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.http import unquote

from products.models import (
    AsyncImportTask, ImportRowData, ReviewQueue, AIAnalysisHistory,
    CodeMappingRule, LearningFeedback, ModelPerformanceMetrics,
    KnowledgeBase, KnowledgeEntry, DimensionExtractionRule, BrandMappingRule
)
from .base import BaseModelAdmin
from .mixins import BulkActionMixin

logger = logging.getLogger(__name__)


def safe_float(value, default=0.0):
    """安全地将值转换为浮点数"""
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def safe_format_percentage(value, default=0.0):
    """安全地格式化百分比"""
    try:
        return '{:.1%}'.format(float(value))
    except (ValueError, TypeError):
        return '{:.1%}'.format(default)


def safe_format_float(value, precision=1, default=0.0):
    """安全地格式化浮点数"""
    try:
        return '{:.{}f}'.format(float(value), precision)
    except (ValueError, TypeError):
        return '{:.{}f}'.format(default, precision)


class TaskFilter(SimpleListFilter):
    """任务过滤器"""
    title = '导入任务'
    parameter_name = 'task'

    def lookups(self, request, model_admin):
        """返回过滤选项"""
        from products.models import AsyncImportTask
        tasks = AsyncImportTask.objects.filter(
            rows__reviewqueue__isnull=False
        ).distinct().order_by('-created_at')[:20]

        return [(task.id, f"{task.name} ({task.get_status_display()})") for task in tasks]

    def queryset(self, request, queryset):
        """过滤查询集"""
        if self.value():
            return queryset.filter(row_data__task__id=self.value())
        return queryset


@admin.register(AsyncImportTask)
class AsyncImportTaskAdmin(BaseModelAdmin, BulkActionMixin):
    """异步导入任务管理"""

    list_display = [
        'name', 'import_type', 'status_badge', 'get_progress_info',
        'created_by', 'created_at', 'get_action_buttons'
    ]
    list_filter = ['status', 'import_type', 'created_at', 'created_by']
    search_fields = ['name', 'created_by__username']
    readonly_fields = [
        'id', 'created_at', 'updated_at', 'get_metadata_display',
        'get_progress_display', 'get_error_display'
    ]
    ordering = ['-created_at']

    fieldsets = [
        ('基本信息', {
            'fields': ['id', 'name', 'import_type', 'status', 'created_by', 'created_at', 'updated_at']
        }),
        ('进度信息', {
            'fields': ['total_rows', 'processed_rows', 'success_rows', 'failed_rows', 'get_progress_display'],
            'classes': ['collapse']
        }),
        ('元数据', {
            'fields': ['get_metadata_display'],
            'classes': ['collapse']
        }),
        ('错误信息', {
            'fields': ['get_error_display'],
            'classes': ['collapse']
        }),
    ]
    
    def status_badge(self, obj):
        """状态徽章"""
        colors = {
            'pending': '#ffc107',
            'processing': '#17a2b8',
            'ai_analyzing': '#6f42c1',
            'waiting_review': '#fd7e14',
            'completed': '#28a745',
            'failed': '#dc3545',
            'cancelled': '#6c757d',
            'partial_success': '#fd7e14'
        }
        color = colors.get(obj.status, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 8px; '
            'border-radius: 12px; font-size: 12px; font-weight: bold;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = '状态'
    
    def get_progress_info(self, obj):
        """显示进度信息"""
        if obj.total_rows > 0:
            progress = (obj.processed_rows / obj.total_rows) * 100
            progress_text = '{:.1f}%'.format(progress)
            return format_html(
                '<div style="width: 100px; background: #f0f0f0; border-radius: 10px; overflow: hidden;">'
                '<div style="width: {}%; background: #28a745; height: 20px; text-align: center; color: white; font-size: 12px; line-height: 20px;">'
                '{}'
                '</div></div>',
                progress, progress_text
            )
        return '-'
    get_progress_info.short_description = '进度'
    
    def get_action_buttons(self, obj):
        """显示操作按钮"""
        actions = []

        if obj.status in ['waiting_review', 'partial_success']:
            review_url = reverse('admin:products_reviewqueue_changelist') + '?task={}'.format(obj.id)
            actions.append(format_html(
                '<a href="{}" class="btn btn-sm btn-warning">查看审核</a>',
                review_url
            ))

        if obj.status == 'completed':
            result_url = reverse('admin:products_importrowdata_changelist') + '?task__id__exact={}'.format(obj.id)
            actions.append(format_html(
                '<a href="{}" class="btn btn-sm btn-info">查看结果</a>',
                result_url
            ))

        return format_html(' '.join(actions)) if actions else '-'
    get_action_buttons.short_description = '操作'
    
    def get_metadata_display(self, obj):
        """显示元数据"""
        if obj.metadata:
            return format_html(
                '<pre style="max-height: 200px; overflow-y: auto;">{}</pre>',
                json.dumps(obj.metadata, indent=2, ensure_ascii=False)
            )
        return '-'
    get_metadata_display.short_description = '元数据'
    
    def get_progress_display(self, obj):
        """显示详细进度"""
        return format_html(
            '<div class="progress-details">'
            '<p><strong>总行数:</strong> {}</p>'
            '<p><strong>已处理:</strong> {}</p>'
            '<p><strong>成功:</strong> <span class="text-success">{}</span></p>'
            '<p><strong>错误:</strong> <span class="text-danger">{}</span></p>'
            '</div>',
            obj.total_rows, obj.processed_rows, obj.success_rows, obj.error_rows
        )
    get_progress_display.short_description = '详细进度'
    
    def get_error_display(self, obj):
        """显示错误信息"""
        if obj.error_details:
            return format_html(
                '<div class="text-danger" style="max-height: 200px; overflow-y: auto;">{}</div>',
                obj.error_details
            )
        return '-'
    get_error_display.short_description = '错误信息'


@admin.register(ImportRowData)
class ImportRowDataAdmin(BaseModelAdmin):
    """导入行数据管理"""
    
    list_display = [
        'task', 'row_number', 'status_badge', 'get_product_code',
        'ai_confidence_badge', 'get_review_status', 'created_at'
    ]
    list_filter = ['status', 'task__import_type', 'created_at']
    search_fields = ['task__name', 'raw_data']
    readonly_fields = [
        'task', 'row_number', 'created_at', 'updated_at',
        'get_raw_data_display', 'get_match_result_display', 'get_ai_analysis_display'
    ]
    
    fieldsets = [
        ('基本信息', {
            'fields': ['task', 'row_number', 'status', 'ai_confidence', 'created_at', 'updated_at']
        }),
        ('原始数据', {
            'fields': ['get_raw_data_display'],
            'classes': ['collapse']
        }),
        ('匹配结果', {
            'fields': ['get_match_result_display'],
            'classes': ['collapse']
        }),
        ('AI分析结果', {
            'fields': ['get_ai_analysis_display'],
            'classes': ['collapse']
        }),
    ]
    
    def get_product_code(self, obj):
        """获取产品编码"""
        if obj.raw_data:
            # 按优先级查找产品编码字段
            for field in ['code', 'Code', '产品编码 (Code)', '产品编码', 'product_code']:
                if field in obj.raw_data:
                    value = obj.raw_data[field]
                    if value and str(value).strip() and str(value).strip() != '-':
                        return str(value).strip()
        return '-'
    get_product_code.short_description = '产品编码'

    def status_badge(self, obj):
        """状态徽章"""
        colors = {
            'pending': '#ffc107',
            'processing': '#17a2b8',
            'matched': '#28a745',
            'ai_analyzed': '#6f42c1',
            'waiting_review': '#fd7e14',
            'approved': '#28a745',
            'rejected': '#dc3545',
            'imported': '#20c997',
            'failed': '#dc3545'
        }
        color = colors.get(obj.status, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 8px; '
            'border-radius: 12px; font-size: 12px; font-weight: bold;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = '状态'
    

    
    def ai_confidence_badge(self, obj):
        """AI置信度徽章"""
        if obj.ai_confidence is not None:
            confidence = safe_float(obj.ai_confidence)

            if confidence >= 0.8:
                color = '#28a745'  # 绿色
            elif confidence >= 0.6:
                color = '#ffc107'  # 黄色
            else:
                color = '#dc3545'  # 红色

            return format_html(
                '<span style="background-color: {}; color: white; padding: 2px 6px; '
                'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
                color, safe_format_percentage(confidence)
            )
        return '-'
    ai_confidence_badge.short_description = 'AI置信度'
    
    def get_review_status(self, obj):
        """获取审核状态"""
        try:
            review = obj.reviewqueue
            return format_html(
                '<span class="text-info">{}</span>',
                review.get_queue_status_display()
            )
        except:
            return '-'
    get_review_status.short_description = '审核状态'
    
    def get_raw_data_display(self, obj):
        """显示原始数据"""
        if obj.raw_data:
            return format_html(
                '<pre style="max-height: 200px; overflow-y: auto;">{}</pre>',
                json.dumps(obj.raw_data, indent=2, ensure_ascii=False)
            )
        return '-'
    get_raw_data_display.short_description = '原始数据'
    
    def get_match_result_display(self, obj):
        """显示匹配结果"""
        if obj.match_result:
            return format_html(
                '<pre style="max-height: 200px; overflow-y: auto;">{}</pre>',
                json.dumps(obj.match_result, indent=2, ensure_ascii=False)
            )
        return '-'
    get_match_result_display.short_description = '匹配结果'
    
    def get_ai_analysis_display(self, obj):
        """显示AI分析结果"""
        import json

        try:
            # 添加调试信息
            debug_info = f"对象ID: {obj.id}, AI分析字段存在: {hasattr(obj, 'ai_analysis')}, AI分析数据类型: {type(obj.ai_analysis)}"

            if hasattr(obj, 'ai_analysis') and obj.ai_analysis:
                # 确保数据是字典格式
                if isinstance(obj.ai_analysis, str):
                    ai_data = json.loads(obj.ai_analysis)
                else:
                    ai_data = obj.ai_analysis

                return format_html(
                    '<div style="margin-bottom: 10px; color: #666; font-size: 12px;">{}</div>'
                    '<pre style="max-height: 400px; overflow-y: auto; background: #f8f9fa; padding: 10px; border-radius: 4px;">{}</pre>',
                    debug_info,
                    json.dumps(ai_data, indent=2, ensure_ascii=False)
                )
            else:
                return format_html(
                    '<div style="color: #999;">{}<br/>暂无AI分析结果</div>',
                    debug_info
                )
        except Exception as e:
            debug_info = debug_info if 'debug_info' in locals() else f"对象ID: {obj.id}"
            return format_html('<span style="color: #dc3545;">AI分析结果解析错误: {} (调试: {})</span>', str(e), debug_info)
    get_ai_analysis_display.short_description = 'AI分析结果'


@admin.register(ReviewQueue)
class ReviewQueueAdmin(BaseModelAdmin, BulkActionMixin):
    """审核队列管理 - 符合 SimpleUI 标准"""

    # 使用自定义模板
    change_form_template = 'admin/products/reviewqueue/change_form.html'

    list_display = [
        'get_product_code', 'get_product_name', 'get_data_type_display', 'get_master_child_info',
        'get_batch_info', 'get_ai_confidence', 'status_display', 'assigned_to', 'created_at', 'review_actions'
    ]
    list_filter = ['priority', 'queue_status', 'data_type', 'assigned_to', 'created_at', TaskFilter]
    search_fields = ['row_data__raw_data', 'assigned_to__username', 'row_data__task__name']
    readonly_fields = [
        'row_data', 'created_at', 'updated_at', 'assigned_at',
        'get_ai_summary_display', 'get_row_data_display', 'get_task_info',
        'get_product_info', 'get_ai_confidence_display', 'get_original_data_display',
        'get_final_result_display'
    ]

    # SimpleUI 字段分组
    fieldsets = (
        ('基本信息', {
            'fields': ('row_data', 'priority', 'queue_status'),
            'classes': ('wide',)
        }),
        ('分配信息', {
            'fields': ('assigned_to', 'assigned_at'),
            'classes': ('collapse',)
        }),
        ('AI分析结果', {
            'fields': ('get_ai_summary_display', 'get_ai_confidence_display'),
            'classes': ('collapse',)
        }),
        ('数据详情', {
            'fields': ('get_row_data_display', 'get_original_data_display', 'get_final_result_display'),
            'classes': ('collapse',)
        }),
        ('时间信息', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )



    # SimpleUI 批量操作配置
    actions = ['batch_approve', 'batch_reject', 'batch_assign_to_me', 'export_review_data', 'view_similar_products']
    
    def get_urls(self):
        """添加自定义URL - 根据Django官方文档的标准方法"""
        from django.urls import path
        urls = super().get_urls()
        custom_urls = [
            path(
                '<int:review_id>/submit_complete/',
                self.admin_site.admin_view(self.submit_complete_view),
                name='products_reviewqueue_submit_complete'
            ),
            path(
                '<int:review_id>/similar_products/',
                self.admin_site.admin_view(self.get_similar_products_view),
                name='products_reviewqueue_similar_products'
            ),
        ]
        return custom_urls + urls
    
    def submit_complete_view(self, request, review_id):
        """处理审核提交的自定义视图"""
        from ..views.enhanced_review_submission import submit_complete_review
        return submit_complete_review(request, review_id)
    
    def get_similar_products_view(self, request, review_id):
        """获取相似产品列表的视图"""
        from ..views.enhanced_review_submission import get_similar_products_for_review
        return get_similar_products_for_review(request, review_id)
    
    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        """重写changeform_view以提供审核页面的额外上下文和处理审核提交"""
        extra_context = extra_context or {}

        # 处理POST请求（审核提交）
        if request.method == 'POST' and object_id:
            return self.handle_review_submission(request, object_id)

        if object_id:
            try:
                obj = self.get_object(request, unquote(object_id))
                if obj:
                    # 获取AI分析数据
                    ai_analysis = obj.row_data.ai_analysis if obj.row_data and hasattr(obj.row_data, 'ai_analysis') else {}

                    # 预处理AI分析结果，提取下划线开头的字段
                    ai_processed_data = {}

                    # 详细的数据结构调试
                    logger.debug(f"=== AI数据结构调试 ===")
                    logger.debug(f"obj.ai_summary: {obj.ai_summary}")
                    logger.debug(f"obj.row_data: {obj.row_data}")

                    # 正确的数据路径：AI分析结果在 row_data.ai_analysis.ai_analysis_result._ai_analysis_result 中
                    if obj.row_data and obj.row_data.ai_analysis:
                        ai_analysis = obj.row_data.ai_analysis
                        logger.debug(f"row_data.ai_analysis: {ai_analysis}")

                        # 检查 ai_analysis_result 字段
                        if 'ai_analysis_result' in ai_analysis:
                            ai_analysis_result = ai_analysis['ai_analysis_result']
                            logger.debug(f"ai_analysis_result: {ai_analysis_result}")

                            # 检查 _ai_analysis_result 字段
                            if '_ai_analysis_result' in ai_analysis_result:
                                ai_processed_data = ai_analysis_result['_ai_analysis_result']
                                logger.debug(f"成功提取 _ai_analysis_result: {ai_processed_data}")
                            else:
                                logger.debug(f"ai_analysis_result 中没有找到 _ai_analysis_result 字段")
                                logger.debug(f"ai_analysis_result 的键: {list(ai_analysis_result.keys()) if isinstance(ai_analysis_result, dict) else 'Not a dict'}")

                                # 🔧 修复：当AI分析结果为空时，从原始数据生成基础展示
                                if '_original_raw_data' in ai_analysis_result:
                                    raw_data = ai_analysis_result['_original_raw_data']
                                    ai_processed_data = {
                                        '产品编码': raw_data.get('code', ''),
                                        '产品描述': raw_data.get('Description', ''),
                                        '备注': raw_data.get('Remarks', ''),
                                        '价格等级II': raw_data.get('Ⅱ', ''),
                                        '价格等级III': raw_data.get('Ⅲ', ''),
                                        '价格等级IV': raw_data.get('Ⅳ', ''),
                                        '价格等级V': raw_data.get('Ⅴ', ''),
                                        '分析状态': '待AI分析' if not ai_analysis_result.get('_ai_analyzed', False) else 'AI已分析'
                                    }
                                    logger.debug(f"从原始数据生成基础展示: {ai_processed_data}")
                        else:
                            logger.debug(f"ai_analysis 中没有找到 ai_analysis_result 字段")
                            logger.debug(f"ai_analysis 的键: {list(ai_analysis.keys()) if isinstance(ai_analysis, dict) else 'Not a dict'}")
                    else:
                        logger.debug(f"row_data.ai_analysis 为空或不存在")
                        if obj.row_data:
                            logger.debug(f"row_data 存在但 ai_analysis 为空: {obj.row_data.ai_analysis}")
                        else:
                            logger.debug(f"row_data 不存在")

                    logger.debug(f"最终的 ai_processed_data: {ai_processed_data}")
                    logger.debug(f"=== AI数据结构调试结束 ===")

                    # 为模板提供必要的数据
                    extra_context.update({
                        'review_id': obj.id,
                        'raw_data': obj.row_data.raw_data if obj.row_data else {},
                        'ai_analysis': ai_analysis,
                        'ai_data': ai_processed_data,  # 预处理后的AI数据，模板可直接访问
                        'ai_summary': obj.ai_summary or {},
                        'ai_processed_data': ai_processed_data,  # 额外的AI处理数据
                        'user_suggestions': obj.user_suggestions or {},
                        'final_result': obj.final_result or {},
                        'review_notes': obj.review_notes or '',
                        'debug': True,  # 临时开启调试信息，查看数据结构
                    })

                    # 调试信息
                    logger.debug(f"ReviewQueue {obj.id} 数据检查:")
                    logger.debug(f"- row_data: {obj.row_data}")
                    logger.debug(f"- raw_data: {obj.row_data.raw_data if obj.row_data else 'None'}")
                    logger.debug(f"- ai_analysis: {ai_analysis}")
                    logger.debug(f"- ai_summary: {obj.ai_summary}")
                    logger.debug(f"- user_suggestions: {obj.user_suggestions}")

            except Exception as e:
                logger.error(f"获取ReviewQueue对象失败: {str(e)}")

        return super().changeform_view(request, object_id, form_url, extra_context)

    def handle_review_submission(self, request, object_id):
        """处理审核提交请求 - 修复表单数据解析"""
        from django.http import JsonResponse
        from django.utils import timezone
        import json

        try:
            # 获取审核对象
            obj = self.get_object(request, unquote(object_id))
            if not obj:
                return JsonResponse({'success': False, 'error': '审核对象不存在'})

            # 🔧 修复数据解析逻辑 - 优先处理表单数据
            if request.content_type == 'application/json':
                data = json.loads(request.body)
                corrected_data = data.get('corrected_data', {})
            else:
                # 🔧 正确处理表单数据格式
                corrected_data = self.extract_corrections_from_form(request)
                data = {
                    'action': request.POST.get('action', 'submit_review'),
                    'corrected_data': corrected_data,
                    'batch_strategy': request.POST.get('batch_strategy', 'auto'),
                    'selected_products': request.POST.getlist('selected_products[]')
                }

            logger.info(f"处理审核提交 - 对象ID: {object_id}")
            logger.info(f"纠正数据: {corrected_data}")

            # 验证数据
            if data.get('action') != 'submit_review':
                return JsonResponse({'success': False, 'error': '无效的操作类型'})

            # 🔧 修复纠正数据保存和产品创建逻辑
            corrected_data = data.get('corrected_data', {})
            if corrected_data:
                obj.user_suggestions = corrected_data  # 使用正确的字段名
                logger.info(f"保存用户纠正数据: {corrected_data}")

            # 更新审核状态
            obj.queue_status = 'completed'
            obj.assigned_to = request.user
            obj.assigned_at = timezone.now()
            obj.completed_at = timezone.now()
            obj.save()

            logger.info(f"审核状态已更新为完成 - 对象ID: {object_id}")

            # 🔧 调用产品数据存储服务创建产品
            storage_result = None
            if corrected_data:
                try:
                    from products.services.product_data_storage_service import ProductDataStorageService
                    storage_service = ProductDataStorageService()
                    storage_result = storage_service.store_reviewed_product(
                        review_id=int(object_id),
                        corrected_data=corrected_data,
                        user=request.user
                    )
                    logger.info(f"产品创建结果: {storage_result}")
                except Exception as storage_error:
                    logger.error(f"产品创建失败: {storage_error}", exc_info=True)
                    storage_result = {'success': False, 'error': str(storage_error)}

            # 🔧 修复批处理逻辑 - 自动查找相似产品并处理
            batch_strategy = data.get('batch_strategy', 'auto')
            selected_products = data.get('selected_products', [])

            # 🔧 如果是自动批处理且没有手动选择产品，自动查找相似产品
            if batch_strategy == 'auto' and not selected_products:
                try:
                    # 查找相似产品
                    similar_products = self.find_similar_products_for_batch(obj)
                    selected_products = [str(p.id) for p in similar_products]
                    logger.info(f"自动找到 {len(selected_products)} 个相似产品: {selected_products}")
                except Exception as e:
                    logger.error(f"自动查找相似产品失败: {e}")

            # 执行批处理
            if batch_strategy != 'manual' and selected_products:
                batch_result = self.process_batch_similar_products(
                    obj, corrected_data, selected_products, batch_strategy
                )
                logger.info(f"批处理结果: {batch_result}")
            else:
                logger.info(f"跳过批处理 - 策略: {batch_strategy}, 选择产品数: {len(selected_products)}")

            # 🔧 返回包含产品创建信息的响应
            response_data = {
                'success': True,
                'message': '审核提交成功！',
                'redirect_url': '/admin/products/reviewqueue/',
                'batch_processed': len(selected_products) if selected_products else 0
            }

            if storage_result:
                response_data.update({
                    'storage_result': storage_result,
                    'spu_created': storage_result.get('spu_created', False),
                    'sku_created': storage_result.get('sku_created', False),
                    'spu_id': storage_result.get('spu_id'),
                    'sku_id': storage_result.get('sku_id')
                })

            return JsonResponse(response_data)

        except Exception as e:
            logger.error(f"审核提交失败: {str(e)}", exc_info=True)
            return JsonResponse({
                'success': False,
                'error': f'审核提交失败: {str(e)}'
            })

    def extract_corrections_from_form(self, request):
        """从表单数据中提取纠正信息 - 修复字段映射和数据格式"""
        from django.utils import timezone

        corrections = {}

        # 🔧 修复字段映射 - 与JavaScript保持一致
        field_mapping = {
            'product-name': '产品名称',
            'product-code': '产品编码',
            'product-series': '产品系列',
            'type-code': '类型代码',
            'door-direction': '开门方向',
            'config-code': '配置代码',
            'remarks': '备注',
            'product-width': '宽度',
            'product-height': '高度',
            'product-depth': '深度'
        }

        # 🔧 修复数据提取逻辑 - 处理JavaScript发送的扁平化数据
        logger.info(f"🔍 表单数据详细信息:")
        logger.info(f"   Content-Type: {request.content_type}")
        logger.info(f"   POST数据: {dict(request.POST)}")
        logger.info(f"   POST数据键列表: {list(request.POST.keys())}")

        # 直接从POST数据中提取中文字段名的值
        for chinese_field in field_mapping.values():
            if chinese_field in request.POST:
                value = request.POST.get(chinese_field, '').strip()
                if value:
                    corrections[chinese_field] = value
                    logger.info(f"✅ 提取字段: {chinese_field} = {value}")
            else:
                logger.info(f"❌ 未找到字段: {chinese_field}")

        # 🔧 降级方案：如果没有中文字段，尝试HTML字段名
        if not corrections:
            logger.info("🔧 使用降级方案，尝试HTML字段名...")
            for html_field, chinese_field in field_mapping.items():
                if html_field in request.POST:
                    value = request.POST.get(html_field, '').strip()
                    if value:
                        corrections[chinese_field] = value
                        logger.info(f"✅ 降级提取: {html_field} -> {chinese_field} = {value}")
                else:
                    logger.info(f"❌ 未找到HTML字段: {html_field}")

        logger.info(f"🎯 最终提取的纠正数据: {corrections}")
        return corrections

    def find_similar_products_for_batch(self, main_obj):
        """🔧 自动查找相似产品进行批处理"""
        try:
            # 获取主产品的基本信息
            main_product_code = main_obj.ai_summary.get('product_code', '') if main_obj.ai_summary else ''
            main_task = main_obj.row_data.task if main_obj.row_data else None

            if not main_task:
                logger.warning("主产品没有关联的导入任务")
                return []

            logger.info(f"查找相似产品 - 主产品: {main_product_code}, 任务: {main_task.name}")

            # 🔧 修复查找逻辑 - 在同一导入任务中查找所有待处理的审核任务
            similar_reviews = ReviewQueue.objects.filter(
                row_data__task=main_task,  # 同一导入任务
                queue_status__in=['pending', 'assigned', 'in_review'],  # 待处理状态
                is_active=True
            ).exclude(
                id=main_obj.id  # 排除主产品自己
            ).select_related('row_data')

            logger.info(f"在同一导入任务中找到 {similar_reviews.count()} 个待处理的审核任务")

            # 🔧 进一步筛选：排除已经有完整AI分析的代表产品
            filtered_reviews = []
            for review in similar_reviews:
                # 检查是否是代表产品（有完整的AI分析结果）
                if (review.row_data and review.row_data.ai_analysis and
                    review.row_data.ai_analysis.get('analysis_path') == 'representative_product_review'):
                    logger.info(f"跳过代表产品: {review.id}")
                    continue

                filtered_reviews.append(review)

            logger.info(f"过滤后找到 {len(filtered_reviews)} 个相似产品")
            return filtered_reviews

        except Exception as e:
            logger.error(f"查找相似产品失败: {e}")
            return []

    def merge_corrections_for_similar_product(self, similar_product, main_corrections, main_obj):
        """🔧 智能合并纠正数据 - 保留原始编码，应用通用属性"""
        try:
            # 获取相似产品的原始数据
            original_data = similar_product.row_data.raw_data if similar_product.row_data else {}
            original_code = original_data.get('code', '')
            original_description = original_data.get('Description', '')
            original_remarks = original_data.get('Remarks', '')

            logger.info(f"合并纠正数据 - 相似产品 {similar_product.id}")
            logger.info(f"原始编码: {original_code}")
            logger.info(f"主产品纠正: {main_corrections}")

            # 创建合并后的纠正数据
            merged_corrections = {}

            # 🔧 保留原始产品编码和描述
            if original_code:
                merged_corrections['产品编码'] = original_code
                logger.info(f"保留原始编码: {original_code}")

            # 🔧 基于原始编码生成产品名称
            if original_code and original_description:
                # 提取编码中的关键信息
                code_parts = original_code.split('-')
                if len(code_parts) >= 2:
                    # 例如：T-H45A-20456-L/R -> H45A
                    type_info = code_parts[1] if len(code_parts) > 1 else ''

                    # 基于主产品的模板生成名称，但使用相似产品的特有信息
                    base_name = main_corrections.get('产品名称', '')
                    if base_name and type_info:
                        # 替换编码相关的部分
                        if 'H30A' in base_name:
                            merged_corrections['产品名称'] = base_name.replace('H30A', type_info).replace('T-H30A-20456-L/R', original_code)
                        else:
                            merged_corrections['产品名称'] = f"{main_corrections.get('产品系列', '塔洛斯')}系列{original_description}"
                    else:
                        merged_corrections['产品名称'] = f"{main_corrections.get('产品系列', '塔洛斯')}系列{original_description}"
                else:
                    merged_corrections['产品名称'] = f"{main_corrections.get('产品系列', '塔洛斯')}系列{original_description}"

            # 🔧 应用主产品的通用属性
            universal_attributes = ['产品系列', '类型代码', '开门方向', '宽度', '高度', '深度']
            for attr in universal_attributes:
                if attr in main_corrections:
                    merged_corrections[attr] = main_corrections[attr]

            # 🔧 处理备注 - 保留原始备注或使用主产品备注
            if original_remarks and original_remarks != '/':
                merged_corrections['备注'] = original_remarks
            elif '备注' in main_corrections:
                merged_corrections['备注'] = main_corrections['备注']

            logger.info(f"合并后的纠正数据: {merged_corrections}")
            return merged_corrections

        except Exception as e:
            logger.error(f"合并纠正数据失败: {e}")
            # 降级方案：返回主产品的纠正数据
            return main_corrections

    def process_batch_similar_products(self, main_obj, corrections, selected_product_ids, strategy):
        """🔧 处理相似产品的批量更新 - 修复版本"""
        try:
            from django.utils import timezone
            from products.services.product_data_storage_service import ProductDataStorageService

            # 获取相似产品
            similar_products = ReviewQueue.objects.filter(
                id__in=selected_product_ids,
                queue_status__in=['pending', 'assigned', 'in_review']
            ).select_related('row_data')

            processed_count = 0
            success_count = 0
            error_count = 0
            storage_results = []

            logger.info(f"开始批处理 {similar_products.count()} 个相似产品")

            # 🔧 初始化存储服务
            from products.services.product_data_storage_service import ProductDataStorageService
            storage_service = ProductDataStorageService()

            for similar_product in similar_products:
                try:
                    # 🔧 智能合并纠正数据 - 保留原始编码，应用通用属性
                    merged_corrections = self.merge_corrections_for_similar_product(
                        similar_product, corrections, main_obj
                    )

                    # 应用合并后的纠正结果
                    if merged_corrections:
                        similar_product.user_suggestions = merged_corrections

                    # 更新状态
                    similar_product.queue_status = 'completed'
                    similar_product.assigned_to = main_obj.assigned_to
                    similar_product.assigned_at = timezone.now()
                    similar_product.completed_at = timezone.now()
                    similar_product.save()

                    logger.info(f"相似产品 {similar_product.id} 状态已更新为完成")

                    # 🔧 为每个相似产品创建SPU/SKU - 使用合并后的数据
                    if merged_corrections:
                        try:
                            storage_result = storage_service.store_reviewed_product(
                                review_id=similar_product.id,
                                corrected_data=merged_corrections,
                                user=main_obj.assigned_to
                            )
                            storage_results.append(storage_result)
                            logger.info(f"相似产品 {similar_product.id} 存储结果: {storage_result}")
                        except Exception as storage_error:
                            logger.error(f"相似产品 {similar_product.id} 存储失败: {storage_error}")

                    success_count += 1

                except Exception as e:
                    error_count += 1
                    logger.error(f"处理相似产品失败 {similar_product.id}: {str(e)}")

                processed_count += 1

            # 🔧 返回详细的批处理结果
            return {
                'processed': processed_count,
                'success': success_count,
                'errors': error_count,
                'strategy': strategy,
                'storage_results': storage_results,
                'total_products_created': len([r for r in storage_results if r.get('success')])
            }

        except Exception as e:
            logger.error(f"批处理失败: {str(e)}")
            return {
                'processed': 0,
                'success': 0,
                'errors': len(selected_product_ids),
                'strategy': strategy,
                'error': str(e)
            }

    def get_queryset(self, request):
        """重写queryset以优化查询 - 只显示代表产品，不显示相似产品"""
        qs = super().get_queryset(request)
        qs = qs.select_related('row_data__task', 'assigned_to')

        # 只显示代表产品，过滤掉相似产品
        # 代表产品的特征：row_data.ai_analysis中包含'analysis_path': 'representative_product_review'
        # 或者没有analysis_path字段（旧数据兼容）
        from django.db.models import Q

        # 只显示代表产品，排除相似产品
        qs = qs.exclude(
            row_data__ai_analysis__analysis_path='similar_product_batch_review'
        )

        return qs

    def get_product_name(self, obj):
        """获取产品名称"""
        raw_data = obj.row_data.raw_data or {}
        # 按优先级查找产品名称/描述字段
        for field in ['产品名称', 'name', '产品描述 (Description)', 'Description', '产品描述']:
            if field in raw_data:
                name = raw_data[field]
                if name and str(name).strip() and str(name).strip() != '-':
                    name = str(name).strip()
                    if len(name) > 30:
                        name = name[:30] + '...'
                    return name
        return '-'
    get_product_name.short_description = '产品名称'

    def get_batch_info(self, obj):
        """显示批次信息 - 代表产品及相似产品数量"""
        ai_summary = obj.ai_summary or {}
        analysis_path = ai_summary.get('analysis_path', '')

        # 检查是否是代表产品（进行了AI分析的产品）
        if analysis_path in ['forced_ai_analysis', 'ai_analyzed']:
            # 查询有多少相似产品引用了这个代表产品
            from products.models import ReviewQueue

            product_code = ai_summary.get('product_code', obj.get_product_code())
            # 查询相似产品时需要检查row_data中的数据，因为相似产品的信息存储在那里
            similar_count = ReviewQueue.objects.filter(
                row_data__ai_analysis___analysis_path='similar_product_batch_review',
                row_data__ai_analysis___representative_product=product_code,
                is_active=True
            ).count()

            if similar_count > 0:
                return format_html(
                    '<span style="color: #409EFF; font-weight: bold;">'
                    '<i class="fas fa-layer-group"></i> 代表产品</span><br>'
                    '<small style="color: #909399;">含 {} 个相似产品</small>',
                    similar_count
                )
            else:
                return format_html(
                    '<span style="color: #67C23A; font-weight: bold;">'
                    '<i class="fas fa-check-circle"></i> 单独产品</span>'
                )
        else:
            # 其他类型的审核项
            return format_html(
                '<span style="color: #E6A23C;">'
                '<i class="fas fa-exclamation-triangle"></i> 需审核</span>'
            )

    get_batch_info.short_description = '批次信息'

    def get_data_type_display(self, obj):
        """显示数据类型 - 主数据/子数据/独立数据"""
        data_type_colors = {
            'master': '#409EFF',     # Element-UI primary color
            'child': '#E6A23C',      # Element-UI warning color
            'standalone': '#909399'  # Element-UI info color
        }

        data_type_icons = {
            'master': 'fas fa-crown',
            'child': 'fas fa-link',
            'standalone': 'fas fa-circle'
        }

        color = data_type_colors.get(obj.data_type, '#909399')
        icon = data_type_icons.get(obj.data_type, 'fas fa-circle')

        return format_html(
            '<span style="color: {}; font-weight: bold;">'
            '<i class="{}"></i> {}</span>',
            color, icon, obj.get_data_type_display()
        )
    get_data_type_display.short_description = '数据类型'

    def get_master_child_info(self, obj):
        """显示主子关系信息"""
        if obj.data_type == 'master':
            # 主数据：显示子数据数量
            child_count = obj.child_reviews.filter(is_active=True).count()
            if child_count > 0:
                return format_html(
                    '<span style="color: #409EFF; font-weight: bold;">'
                    '<i class="fas fa-users"></i> {} 个子数据</span>',
                    child_count
                )
            else:
                return format_html(
                    '<span style="color: #67C23A;">'
                    '<i class="fas fa-check"></i> 无子数据</span>'
                )
        elif obj.data_type == 'child':
            # 子数据：显示主数据信息
            if obj.master_review:
                master_code = obj.master_review.ai_summary.get('product_code', 'N/A')
                # 🔧 修复：安全处理相似度数值，避免格式化错误
                try:
                    similarity = float(obj.similarity_score or 0)
                    similarity_text = f"{similarity * 100:.1f}"
                except (ValueError, TypeError):
                    similarity_text = "0.0"

                return format_html(
                    '<span style="color: #E6A23C;">'
                    '<i class="fas fa-arrow-up"></i> 主数据: {}</span><br>'
                    '<small style="color: #909399;">相似度: {}%</small>',
                    master_code, similarity_text
                )
            else:
                return format_html(
                    '<span style="color: #F56C6C;">'
                    '<i class="fas fa-exclamation-triangle"></i> 主数据缺失</span>'
                )
        else:
            # 独立数据
            return format_html(
                '<span style="color: #909399;">'
                '<i class="fas fa-minus"></i> 独立审核</span>'
            )
    get_master_child_info.short_description = '主子关系'

    def get_ai_confidence(self, obj):
        """AI 置信度显示"""
        ai_summary = obj.ai_summary or {}
        confidence = safe_float(ai_summary.get('confidence', 0))

        # 添加调试日志
        logger.debug(f"ReviewQueue ID {obj.id}: ai_summary={ai_summary}, confidence={confidence}")

        if confidence >= 80:
            color = '#67C23A'  # Element-UI success color
        elif confidence >= 60:
            color = '#E6A23C'  # Element-UI warning color
        else:
            color = '#F56C6C'  # Element-UI danger color

        return format_html(
            '<span style="color: {}; font-weight: bold;">{}%</span>',
            color, round(confidence, 1)
        )
    get_ai_confidence.short_description = 'AI置信度'
    get_ai_confidence.admin_order_field = 'ai_summary'

    def status_display(self, obj):
        """状态显示 - 使用 Element-UI 颜色"""
        status_colors = {
            'pending': '#E6A23C',    # warning
            'assigned': '#409EFF',   # primary
            'in_review': '#409EFF',  # primary
            'completed': '#67C23A',  # success
            'cancelled': '#909399'   # info
        }
        color = status_colors.get(obj.queue_status, '#909399')
        return format_html(
            '<span style="color: {}; font-weight: bold;">●</span> {}',
            color, obj.get_queue_status_display()
        )
    status_display.short_description = '审核状态'
    status_display.admin_order_field = 'queue_status'

    def review_actions(self, obj):
        """审核操作按钮 - 使用 Django Admin 标准页面"""
        from django.urls import reverse

        # 获取 Django Admin 的详情页 URL
        admin_url = reverse('admin:products_reviewqueue_change', args=[obj.id])

        if obj.queue_status == 'pending':
            return format_html(
                '<a href="{}" '
                'class="el-button el-button--primary el-button--mini" '
                'style="background-color: #409EFF; border-color: #409EFF; color: #fff; '
                'padding: 5px 10px; border-radius: 4px; text-decoration: none; font-size: 12px;">'
                '<i class="fas fa-edit"></i> 查看详情</a>',
                admin_url
            )
        elif obj.queue_status == 'assigned':
            return format_html(
                '<a href="{}" '
                'class="el-button el-button--success el-button--mini" '
                'style="background-color: #67C23A; border-color: #67C23A; color: #fff; '
                'padding: 5px 10px; border-radius: 4px; text-decoration: none; font-size: 12px;">'
                '<i class="fas fa-edit"></i> 开始审核</a>',
                admin_url
            )
        elif obj.queue_status == 'in_review':
            return format_html(
                '<a href="{}" '
                'class="el-button el-button--warning el-button--mini" '
                'style="background-color: #E6A23C; border-color: #E6A23C; color: #fff; '
                'padding: 5px 10px; border-radius: 4px; text-decoration: none; font-size: 12px;">'
                '<i class="fas fa-edit"></i> 继续审核</a>',
                admin_url
            )
        elif obj.queue_status == 'completed':
            return format_html(
                '<a href="{}" '
                'class="el-button el-button--info el-button--mini" '
                'style="background-color: #909399; border-color: #909399; color: #fff; '
                'padding: 5px 10px; border-radius: 4px; text-decoration: none; font-size: 12px;">'
                '<i class="fas fa-eye"></i> 查看结果</a>',
                admin_url
            )
        return '-'
    review_actions.short_description = '操作'

    def get_task_info(self, obj):
        """获取任务信息"""
        task = obj.row_data.task
        return format_html(
            '<div style="line-height: 1.6;">'
            '<strong style="color: #409EFF;">任务名称:</strong> {}<br>'
            '<strong style="color: #67C23A;">行号:</strong> #{}<br>'
            '<strong style="color: #E6A23C;">文件:</strong> {}'
            '</div>',
            task.name,
            obj.row_data.row_number,
            task.file_name or '未知'
        )
    get_task_info.short_description = '任务信息'

    def get_product_info(self, obj):
        """获取产品信息"""
        raw_data = obj.row_data.raw_data or {}
        product_name = raw_data.get('产品名称') or raw_data.get('name') or raw_data.get('产品描述', '')
        product_code = raw_data.get('产品编码') or raw_data.get('code', '')

        return format_html(
            '<div style="line-height: 1.6;">'
            '<strong style="color: #409EFF;">产品名称:</strong> {}<br>'
            '<strong style="color: #67C23A;">产品编码:</strong> {}'
            '</div>',
            product_name[:50] + ('...' if len(product_name) > 50 else '') if product_name else '未知',
            product_code or '未知'
        )
    get_product_info.short_description = '产品信息'

    def get_ai_confidence_display(self, obj):
        """AI 置信度详细显示"""
        ai_summary = obj.ai_summary or {}
        confidence = safe_float(ai_summary.get('confidence', 0))

        if confidence >= 80:
            color = '#67C23A'
            level = '高'
        elif confidence >= 60:
            color = '#E6A23C'
            level = '中'
        else:
            color = '#F56C6C'
            level = '低'

        return format_html(
            '<div style="text-align: center; padding: 10px; border: 2px solid {}; border-radius: 8px; background: {};">'
            '<div style="font-size: 24px; font-weight: bold; color: {};">{:.1f}%</div>'
            '<div style="color: {}; font-weight: 500;">置信度: {}</div>'
            '</div>',
            color, color + '20', color, confidence, color, level
        )
    get_ai_confidence_display.short_description = 'AI 置信度'
    
    fieldsets = [
        ('任务信息', {
            'fields': ['get_task_info', 'priority', 'queue_status']
        }),
        ('分配信息', {
            'fields': ['assigned_to', 'assigned_at'],
            'classes': ['collapse']
        }),
        ('原始数据', {
            'fields': ['get_original_data_display'],
            'classes': ['collapse']
        }),
        ('AI分析结果', {
            'fields': ['get_ai_confidence_display', 'get_ai_summary_display'],
            'classes': ['collapse']
        }),
        ('用户建议', {
            'fields': ['user_suggestions', 'review_notes'],
            'description': '在此输入您的建议和修正意见'
        }),
        ('最终结果', {
            'fields': ['get_final_result_display', 'final_result', 'is_template'],
            'classes': ['collapse']
        }),
        ('时间信息', {
            'fields': ['created_at', 'updated_at'],
            'classes': ['collapse']
        }),
    ]
    
    # SimpleUI 批量操作方法
    def batch_approve(self, request, queryset):
        """批量批准"""
        count = 0
        for review in queryset.filter(queue_status__in=['pending', 'assigned', 'in_review']):
            # 管理员可以批准任何任务，普通用户需要先分配给自己
            if request.user.is_superuser:
                # 管理员直接批准
                if not review.assigned_to:
                    review.assign_to_user(request.user)
                if review.queue_status != 'in_review':
                    review.start_review()
                review.complete_review()
                count += 1
            else:
                # 普通用户只能批准分配给自己的任务
                if not review.assigned_to:
                    review.assign_to_user(request.user)
                if review.queue_status != 'in_review':
                    review.start_review()
                review.complete_review()
                count += 1

        return JsonResponse({
            'status': 'success',
            'msg': f'成功批准 {count} 个审核任务'
        })

    batch_approve.short_description = '批量批准'
    batch_approve.icon = 'fas fa-check'
    batch_approve.type = 'success'
    batch_approve.confirm = '确定要批准选中的审核任务吗？'

    def batch_reject(self, request, queryset):
        """批量拒绝"""
        # 管理员可以拒绝任何任务，普通用户只能拒绝分配给自己的任务
        if request.user.is_superuser:
            count = queryset.filter(queue_status__in=['pending', 'assigned', 'in_review']).update(
                queue_status='cancelled',
                assigned_to=request.user,
                assigned_at=timezone.now()
            )
        else:
            count = queryset.filter(
                queue_status__in=['pending', 'assigned', 'in_review'],
                assigned_to=request.user
            ).update(
                queue_status='cancelled',
                assigned_at=timezone.now()
            )

        return JsonResponse({
            'status': 'success',
            'msg': f'成功拒绝 {count} 个审核任务'
        })

    batch_reject.short_description = '批量拒绝'
    batch_reject.icon = 'fas fa-times'
    batch_reject.type = 'danger'
    batch_reject.confirm = '确定要拒绝选中的审核任务吗？'

    def batch_assign_to_me(self, request, queryset):
        """批量分配给我"""
        count = 0
        # 管理员可以重新分配任何状态的任务
        if request.user.is_superuser:
            for review in queryset:
                review.assign_to_user(request.user)
                count += 1
        else:
            # 普通用户只能认领待分配的任务
            for review in queryset.filter(queue_status='pending'):
                review.assign_to_user(request.user)
                count += 1

        return JsonResponse({
            'status': 'success',
            'msg': f'成功认领 {count} 个审核任务'
        })

    batch_assign_to_me.short_description = '批量认领'
    batch_assign_to_me.icon = 'fas fa-hand-paper'
    batch_assign_to_me.type = 'primary'

    def export_review_data(self, request, queryset):
        """导出审核数据"""
        # 这里可以实现导出逻辑
        return JsonResponse({
            'status': 'success',
            'msg': f'正在导出 {queryset.count()} 条审核数据...'
        })

    export_review_data.short_description = '导出数据'
    export_review_data.icon = 'fas fa-download'
    export_review_data.type = 'info'

    def view_similar_products(self, request, queryset):
        """查看相似产品"""
        if queryset.count() != 1:
            self.message_user(request, '请选择一个代表产品来查看其相似产品', level=messages.WARNING)
            return

        representative = queryset.first()
        ai_summary = representative.ai_summary or {}
        product_code = ai_summary.get('product_code', representative.get_product_code())

        # 查找相似产品
        similar_products = ReviewQueue.objects.filter(
            row_data__ai_analysis___analysis_path='similar_product_batch_review',
            row_data__ai_analysis___representative_product=product_code,
            is_active=True
        ).select_related('row_data')

        if not similar_products.exists():
            self.message_user(request, f'产品 {product_code} 没有相似产品', level=messages.INFO)
            return

        # 构建相似产品信息
        similar_info = []
        for similar in similar_products:
            raw_data = similar.row_data.raw_data or {}
            similar_info.append({
                'id': similar.id,
                'product_code': raw_data.get('产品编码', 'N/A'),
                'product_name': raw_data.get('产品描述', 'N/A'),
                'status': similar.get_queue_status_display(),
                'created_at': similar.created_at.strftime('%Y-%m-%d %H:%M')
            })

        # 显示结果页面
        context = {
            'title': f'代表产品 {product_code} 的相似产品',
            'representative': representative,
            'similar_products': similar_info,
            'total_count': len(similar_info)
        }

        return render(request, 'admin/products/reviewqueue/similar_products.html', context)

    view_similar_products.short_description = '查看相似产品'
    view_similar_products.icon = 'fas fa-layer-group'
    view_similar_products.type = 'primary'
    
    def get_product_code(self, obj):
        """获取产品编码"""
        if obj.row_data and obj.row_data.raw_data:
            # 按优先级查找产品编码字段 - 优先查找带中文标识的完整字段名
            for field in ['产品编码 (Code)', 'Code', 'code', '产品编码', 'product_code']:
                if field in obj.row_data.raw_data:
                    value = obj.row_data.raw_data[field]
                    if value and str(value).strip() and str(value).strip() != '-':  # 确保不是空值或"-"
                        return str(value).strip()
        return '-'
    get_product_code.short_description = '产品编码'
    
    def priority_badge(self, obj):
        """优先级徽章"""
        colors = {
            'low': '#6c757d',
            'normal': '#17a2b8',
            'high': '#ffc107',
            'urgent': '#dc3545'
        }
        color = colors.get(obj.priority, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 8px; '
            'border-radius: 12px; font-size: 12px; font-weight: bold;">{}</span>',
            color, obj.get_priority_display()
        )
    priority_badge.short_description = '优先级'
    
    def queue_status_badge(self, obj):
        """队列状态徽章"""
        colors = {
            'pending': '#ffc107',
            'assigned': '#17a2b8',
            'in_review': '#6f42c1',
            'completed': '#28a745',
            'cancelled': '#6c757d'
        }
        color = colors.get(obj.queue_status, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 8px; '
            'border-radius: 12px; font-size: 12px; font-weight: bold;">{}</span>',
            color, obj.get_queue_status_display()
        )
    queue_status_badge.short_description = '队列状态'
    
    def get_ai_summary(self, obj):
        """获取AI摘要"""
        if obj.ai_summary:
            reason = obj.ai_summary.get('review_reason', '需要审核')
            return format_html('<span title="{}">{}</span>', reason, reason[:30] + '...' if len(reason) > 30 else reason)
        return '-'
    get_ai_summary.short_description = 'AI摘要'
    
    def get_action_buttons(self, obj):
        """显示操作按钮"""
        actions = []

        if obj.queue_status == 'pending':
            # 认领按钮 - 跳转到审核详情页面
            try:
                detail_url = f'/products/review/queue/{obj.id}/'
                actions.append(format_html(
                    '<a href="{}" class="btn btn-sm btn-primary">认领</a>',
                    detail_url
                ))
            except Exception:
                actions.append(format_html(
                    '<span class="btn btn-sm btn-secondary disabled">认领</span>'
                ))

        if obj.queue_status in ['assigned', 'in_review']:
            # 开始审核按钮 - 跳转到审核详情页面
            try:
                detail_url = f'/products/review/queue/{obj.id}/'
                actions.append(format_html(
                    '<a href="{}" class="btn btn-sm btn-success">开始审核</a>',
                    detail_url
                ))
            except Exception:
                actions.append(format_html(
                    '<span class="btn btn-sm btn-secondary disabled">开始审核</span>'
                ))

        return format_html(' '.join(actions)) if actions else '-'
    get_action_buttons.short_description = '操作'
    
    def get_ai_summary_display(self, obj):
        """显示AI摘要详情"""
        if obj.ai_summary:
            return format_html(
                '<pre style="max-height: 200px; overflow-y: auto;">{}</pre>',
                json.dumps(obj.ai_summary, indent=2, ensure_ascii=False)
            )
        return '-'
    get_ai_summary_display.short_description = 'AI摘要详情'
    
    def get_row_data_display(self, obj):
        """显示行数据详情"""
        if obj.row_data and obj.row_data.raw_data:
            return format_html(
                '<pre style="max-height: 200px; overflow-y: auto;">{}</pre>',
                json.dumps(obj.row_data.raw_data, indent=2, ensure_ascii=False)
            )
        return '-'
    get_row_data_display.short_description = '行数据详情'
    
    # 批量操作
    def assign_to_me(self, request, queryset):
        """认领到自己"""
        updated = queryset.filter(queue_status='pending').update(
            assigned_to=request.user,
            queue_status='assigned'
        )
        self.message_user(request, f'成功认领 {updated} 个审核任务')
    assign_to_me.short_description = '认领到自己'
    
    def mark_completed(self, request, queryset):
        """标记为已完成"""
        updated = queryset.update(queue_status='completed')
        self.message_user(request, f'成功标记 {updated} 个任务为已完成')
    mark_completed.short_description = '标记为已完成'
    
    def change_priority(self, request, queryset):
        """更改优先级"""
        # 这里可以添加一个表单来选择新的优先级
        self.message_user(request, '优先级更改功能待实现')
    change_priority.short_description = '更改优先级'


@admin.register(CodeMappingRule)
class CodeMappingRuleAdmin(BaseModelAdmin):
    """产品编码映射规则管理"""

    list_display = [
        'original_code', 'standardized_code', 'brand', 'category',
        'confidence_badge', 'source', 'usage_count', 'is_active'
    ]
    list_filter = ['brand', 'category', 'source', 'is_active', 'created_at']
    search_fields = ['original_code', 'standardized_code', 'brand']
    readonly_fields = ['created_at', 'updated_at', 'usage_count']

    fieldsets = [
        ('映射规则', {
            'fields': ['original_code', 'standardized_code', 'brand', 'category']
        }),
        ('质量指标', {
            'fields': ['confidence', 'source', 'usage_count', 'is_active']
        }),
        ('时间信息', {
            'fields': ['created_at', 'updated_at']
        }),
    ]

    def confidence_badge(self, obj):
        """置信度徽章"""
        confidence = safe_float(obj.confidence)
        if confidence >= 0.8:
            color = '#28a745'  # 绿色
        elif confidence >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, safe_format_percentage(confidence)
        )
    confidence_badge.short_description = '置信度'


@admin.register(KnowledgeBase)
class KnowledgeBaseAdmin(BaseModelAdmin):
    """知识库管理"""

    list_display = [
        'name', 'version', 'get_entry_count', 'quality_score_badge',
        'is_active', 'created_at'
    ]
    list_filter = ['version', 'is_active', 'created_at']
    search_fields = ['name', 'version', 'description']
    readonly_fields = ['created_at', 'updated_at', 'get_entry_count', 'total_entries']

    fieldsets = [
        ('基本信息', {
            'fields': ['name', 'version', 'description', 'is_active']
        }),
        ('统计信息', {
            'fields': ['total_entries', 'get_entry_count', 'quality_score']
        }),
        ('时间信息', {
            'fields': ['created_at', 'updated_at']
        }),
    ]

    def get_entry_count(self, obj):
        """获取条目数量"""
        return obj.entries.count()
    get_entry_count.short_description = '实际条目数量'

    def quality_score_badge(self, obj):
        """质量分数徽章"""
        if obj.quality_score is not None:
            score = safe_float(obj.quality_score) / 100.0  # 转换为0-1范围
            if score >= 0.8:
                color = '#28a745'  # 绿色
            elif score >= 0.6:
                color = '#ffc107'  # 黄色
            else:
                color = '#dc3545'  # 红色

            return format_html(
                '<span style="background-color: {}; color: white; padding: 2px 6px; '
                'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
                color, round(safe_float(obj.quality_score), 1)
            )
        return '-'
    quality_score_badge.short_description = '质量分数'


@admin.register(KnowledgeEntry)
class KnowledgeEntryAdmin(BaseModelAdmin):
    """知识条目管理"""

    list_display = [
        'get_pattern_preview', 'knowledge_base', 'source_type',
        'confidence_score_badge', 'human_verified', 'usage_count', 'created_at'
    ]
    list_filter = ['knowledge_base', 'source_type', 'human_verified', 'created_at']
    search_fields = ['input_pattern', 'knowledge_base__name', 'source_id']
    readonly_fields = ['created_at', 'updated_at', 'embedding_vector', 'usage_count', 'success_rate']

    fieldsets = [
        ('基本信息', {
            'fields': ['knowledge_base', 'source_type', 'source_id']
        }),
        ('知识内容', {
            'fields': ['input_pattern', 'output_mapping', 'context_data']
        }),
        ('语义信息', {
            'fields': ['semantic_tags', 'category_hierarchy'],
            'classes': ['collapse']
        }),
        ('质量指标', {
            'fields': ['confidence_score', 'usage_count', 'success_rate', 'human_verified']
        }),
        ('向量信息', {
            'fields': ['embedding_vector'],
            'classes': ['collapse']
        }),
        ('时间信息', {
            'fields': ['created_at', 'updated_at']
        }),
    ]

    def get_pattern_preview(self, obj):
        """模式预览"""
        pattern = obj.input_pattern
        if len(pattern) > 50:
            return pattern[:50] + '...'
        return pattern
    get_pattern_preview.short_description = '输入模式预览'

    def confidence_score_badge(self, obj):
        """置信度徽章"""
        confidence = safe_float(obj.confidence_score)
        if confidence >= 0.8:
            color = '#28a745'  # 绿色
        elif confidence >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, safe_format_percentage(confidence)
        )
    confidence_score_badge.short_description = '置信度'


@admin.register(AIAnalysisHistory)
class AIAnalysisHistoryAdmin(BaseModelAdmin):
    """AI分析历史管理"""

    list_display = [
        'input_code', 'analysis_type', 'model_used', 'confidence_badge',
        'processing_time', 'tokens_used', 'created_at'
    ]
    list_filter = ['analysis_type', 'model_used', 'user_feedback', 'created_at']
    search_fields = ['input_code', 'input_description', 'model_used']
    readonly_fields = [
        'input_code', 'input_description', 'context_data', 'analysis_type',
        'model_used', 'prompt_template', 'ai_response', 'confidence',
        'processing_time', 'tokens_used', 'cost', 'created_at', 'updated_at',
        'get_ai_response_display', 'get_context_data_display'
    ]

    fieldsets = [
        ('输入信息', {
            'fields': ['input_code', 'input_description', 'get_context_data_display']
        }),
        ('分析配置', {
            'fields': ['analysis_type', 'model_used', 'prompt_template']
        }),
        ('分析结果', {
            'fields': ['get_ai_response_display', 'confidence', 'processing_time', 'tokens_used', 'cost']
        }),
        ('用户反馈', {
            'fields': ['user_feedback', 'feedback_comments', 'feedback_by'],
            'classes': ['collapse']
        }),
        ('时间信息', {
            'fields': ['created_at', 'updated_at']
        }),
    ]

    def confidence_badge(self, obj):
        """置信度徽章"""
        confidence = safe_float(obj.confidence)
        if confidence >= 0.8:
            color = '#28a745'  # 绿色
        elif confidence >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, safe_format_percentage(confidence)
        )
    confidence_badge.short_description = '置信度'

    def get_ai_response_display(self, obj):
        """显示AI响应"""
        if obj.ai_response:
            return format_html(
                '<pre style="max-height: 200px; overflow-y: auto;">{}</pre>',
                json.dumps(obj.ai_response, indent=2, ensure_ascii=False)
            )
        return '-'
    get_ai_response_display.short_description = 'AI响应'

    def get_context_data_display(self, obj):
        """显示上下文数据"""
        if obj.context_data:
            return format_html(
                '<pre style="max-height: 200px; overflow-y: auto;">{}</pre>',
                json.dumps(obj.context_data, indent=2, ensure_ascii=False)
            )
        return '-'
    get_context_data_display.short_description = '上下文数据'


@admin.register(LearningFeedback)
class LearningFeedbackAdmin(BaseModelAdmin):
    """学习反馈管理"""

    list_display = [
        'mapping_rule', 'feedback_type', 'user', 'processed', 'created_at'
    ]
    list_filter = ['feedback_type', 'processed', 'user', 'created_at']
    search_fields = ['mapping_rule__original_code', 'user__username', 'comments']
    readonly_fields = ['created_at', 'updated_at', 'processed_at', 'get_suggested_correction_display']

    fieldsets = [
        ('基本信息', {
            'fields': ['mapping_rule', 'feedback_type', 'user', 'comments']
        }),
        ('建议修正', {
            'fields': ['get_suggested_correction_display'],
            'classes': ['collapse']
        }),
        ('处理状态', {
            'fields': ['processed', 'processed_at']
        }),
        ('时间信息', {
            'fields': ['created_at', 'updated_at']
        }),
    ]

    def get_suggested_correction_display(self, obj):
        """显示建议修正"""
        if obj.suggested_correction:
            return format_html(
                '<pre style="max-height: 200px; overflow-y: auto;">{}</pre>',
                json.dumps(obj.suggested_correction, indent=2, ensure_ascii=False)
            )
        return '-'
    get_suggested_correction_display.short_description = '建议修正'


@admin.register(ModelPerformanceMetrics)
class ModelPerformanceMetricsAdmin(BaseModelAdmin):
    """模型性能指标管理"""

    list_display = [
        'model_version', 'knowledge_base_version', 'accuracy_badge',
        'f1_score_badge', 'test_date'
    ]
    list_filter = ['model_version', 'knowledge_base_version', 'test_date']
    search_fields = ['model_version', 'knowledge_base_version']
    readonly_fields = ['created_at', 'updated_at', 'overall_score', 'get_test_config_display']

    fieldsets = [
        ('基本信息', {
            'fields': ['model_version', 'knowledge_base_version', 'test_date', 'test_dataset_size']
        }),
        ('性能指标', {
            'fields': ['accuracy', 'precision', 'recall', 'f1_score', 'overall_score']
        }),
        ('RAG指标', {
            'fields': ['retrieval_accuracy', 'generation_quality', 'context_relevance'],
            'classes': ['collapse']
        }),
        ('测试配置', {
            'fields': ['get_test_config_display'],
            'classes': ['collapse']
        }),
        ('时间信息', {
            'fields': ['created_at', 'updated_at']
        }),
    ]

    def accuracy_badge(self, obj):
        """准确率徽章"""
        value = safe_float(obj.accuracy)
        if value >= 0.8:
            color = '#28a745'  # 绿色
        elif value >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, safe_format_percentage(value)
        )
    accuracy_badge.short_description = '准确率'

    def f1_score_badge(self, obj):
        """F1分数徽章"""
        value = safe_float(obj.f1_score)
        if value >= 0.8:
            color = '#28a745'  # 绿色
        elif value >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, safe_format_percentage(value)
        )
    f1_score_badge.short_description = 'F1分数'

    def get_test_config_display(self, obj):
        """显示测试配置"""
        if obj.test_config:
            return format_html(
                '<pre style="max-height: 200px; overflow-y: auto;">{}</pre>',
                json.dumps(obj.test_config, indent=2, ensure_ascii=False)
            )
        return '-'
    get_test_config_display.short_description = '测试配置'


@admin.register(DimensionExtractionRule)
class DimensionExtractionRuleAdmin(BaseModelAdmin):
    """尺寸提取规则管理"""

    list_display = [
        'rule_name', 'rule_type', 'dimension_type', 'brand',
        'confidence_badge', 'success_rate_badge', 'usage_count', 'is_active'
    ]
    list_filter = ['rule_type', 'dimension_type', 'brand', 'is_active', 'created_at']
    search_fields = ['rule_name', 'brand', 'pattern', 'product_code_example']
    readonly_fields = ['created_at', 'updated_at', 'usage_count', 'success_count', 'success_rate']

    fieldsets = [
        ('基本信息', {
            'fields': ['rule_name', 'rule_type', 'dimension_type', 'brand', 'is_active']
        }),
        ('规则定义', {
            'fields': ['pattern', 'product_code_example', 'extracted_dimensions']
        }),
        ('性能指标', {
            'fields': ['confidence', 'usage_count', 'success_count', 'success_rate'],
            'classes': ['collapse']
        }),
        ('元数据', {
            'fields': ['metadata'],
            'classes': ['collapse']
        }),
        ('时间信息', {
            'fields': ['created_at', 'updated_at']
        }),
    ]

    def confidence_badge(self, obj):
        """置信度徽章"""
        confidence = safe_float(obj.confidence)
        if confidence >= 0.8:
            color = '#28a745'  # 绿色
        elif confidence >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, safe_format_percentage(confidence)
        )
    confidence_badge.short_description = '置信度'

    def success_rate_badge(self, obj):
        """成功率徽章"""
        success_rate = safe_float(obj.success_rate)
        if success_rate >= 0.8:
            color = '#28a745'  # 绿色
        elif success_rate >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, safe_format_percentage(success_rate)
        )
    success_rate_badge.short_description = '成功率'


@admin.register(BrandMappingRule)
class BrandMappingRuleAdmin(BaseModelAdmin):
    """品牌映射规则管理"""

    list_display = [
        'rule_name', 'mapping_type', 'brand', 'source_code', 'target_value',
        'confidence_badge', 'success_rate_badge', 'usage_count', 'is_active'
    ]
    list_filter = ['mapping_type', 'brand', 'is_active', 'created_at']
    search_fields = ['rule_name', 'brand', 'source_code', 'target_value']
    readonly_fields = ['created_at', 'updated_at', 'usage_count', 'success_count', 'success_rate']

    fieldsets = [
        ('基本信息', {
            'fields': ['rule_name', 'mapping_type', 'brand', 'is_active']
        }),
        ('映射规则', {
            'fields': ['source_code', 'target_value', 'mapping_context']
        }),
        ('性能指标', {
            'fields': ['confidence', 'usage_count', 'success_count', 'success_rate'],
            'classes': ['collapse']
        }),
        ('元数据', {
            'fields': ['metadata'],
            'classes': ['collapse']
        }),
        ('时间信息', {
            'fields': ['created_at', 'updated_at']
        }),
    ]

    def confidence_badge(self, obj):
        """置信度徽章"""
        confidence = safe_float(obj.confidence)
        if confidence >= 0.8:
            color = '#28a745'  # 绿色
        elif confidence >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, safe_format_percentage(confidence)
        )
    confidence_badge.short_description = '置信度'

    def success_rate_badge(self, obj):
        """成功率徽章"""
        success_rate = safe_float(obj.success_rate)
        if success_rate >= 0.8:
            color = '#28a745'  # 绿色
        elif success_rate >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, safe_format_percentage(success_rate)
        )
    success_rate_badge.short_description = '成功率'

    def get_user_suggestions_display(self, obj):
        """用户建议展示"""
        if obj.user_suggestions:
            suggestions = []
            for key, value in obj.user_suggestions.items():
                if value:
                    suggestions.append(f"<strong>{key}:</strong> {value}")
            return format_html('<br>'.join(suggestions))
        return '暂无建议'
    get_user_suggestions_display.short_description = '用户建议'
