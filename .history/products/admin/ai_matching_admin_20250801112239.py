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

from products.models import (
    AsyncImportTask, ImportRowData, ReviewQueue, AIAnalysisHistory,
    CodeMappingRule, LearningFeedback, ModelPerformanceMetrics,
    KnowledgeBase, KnowledgeEntry, DimensionExtractionRule, BrandMappingRule
)
from .base import BaseModelAdmin
from .mixins import BulkActionMixin

logger = logging.getLogger(__name__)


class TaskFilter(SimpleListFilter):
    """任务过滤器"""
    title = '导入任务'
    parameter_name = 'task'

    def lookups(self, request, model_admin):
        """返回过滤选项"""
        from products.models import AsyncImportTask
        tasks = AsyncImportTask.objects.filter(
            importrowdata__reviewqueue__isnull=False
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
            review_url = reverse('admin:products_reviewqueue_changelist') + '?row_data__task__id__exact={}'.format(obj.id)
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
    
    def get_product_code(self, obj):
        """获取产品编码"""
        if obj.raw_data:
            # 尝试多种可能的字段名
            for field in ['产品编码', 'code', 'product_code', 'Code']:
                if field in obj.raw_data:
                    return obj.raw_data[field]
        return '-'
    get_product_code.short_description = '产品编码'
    
    def ai_confidence_badge(self, obj):
        """AI置信度徽章"""
        if obj.ai_confidence is not None:
            confidence = obj.ai_confidence
            if confidence >= 0.8:
                color = '#28a745'  # 绿色
            elif confidence >= 0.6:
                color = '#ffc107'  # 黄色
            else:
                color = '#dc3545'  # 红色
            
            return format_html(
                '<span style="background-color: {}; color: white; padding: 2px 6px; '
                'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
                color, '{:.1%}'.format(confidence)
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
        if obj.ai_analysis_result:
            return format_html(
                '<pre style="max-height: 200px; overflow-y: auto;">{}</pre>',
                json.dumps(obj.ai_analysis_result, indent=2, ensure_ascii=False)
            )
        return '-'
    get_ai_analysis_display.short_description = 'AI分析结果'


@admin.register(ReviewQueue)
class ReviewQueueAdmin(BaseModelAdmin, BulkActionMixin):
    """审核队列管理"""

    list_display = [
        'get_product_code', 'priority_badge', 'queue_status_badge',
        'assigned_to', 'get_ai_summary', 'created_at', 'get_action_buttons'
    ]
    list_filter = ['priority', 'queue_status', 'assigned_to', 'created_at', TaskFilter]
    search_fields = ['row_data__raw_data', 'assigned_to__username', 'row_data__task__name']
    readonly_fields = [
        'row_data', 'created_at', 'updated_at', 'assigned_at',
        'get_ai_summary_display', 'get_row_data_display'
    ]

    def get_search_results(self, request, queryset, search_term):
        """重写搜索结果以支持任务ID过滤"""
        # 先处理任务ID过滤
        task_id = request.GET.get('row_data__task__id__exact')
        if task_id:
            queryset = queryset.filter(row_data__task__id=task_id)

        # 然后处理正常搜索
        queryset, may_have_duplicates = super().get_search_results(
            request, queryset, search_term
        )

        return queryset, may_have_duplicates

    def get_queryset(self, request):
        """重写queryset以优化查询"""
        qs = super().get_queryset(request)
        return qs.select_related('row_data__task', 'assigned_to')

    def changelist_view(self, request, extra_context=None):
        """重写changelist_view以处理特殊过滤参数"""
        # 检查是否有任务ID过滤参数
        task_id = request.GET.get('row_data__task__id__exact')
        if task_id:
            # 创建一个新的GET参数字典，移除不被允许的参数
            new_get = request.GET.copy()
            del new_get['row_data__task__id__exact']

            # 设置自定义过滤器参数
            new_get['task'] = task_id

            # 创建新的请求对象
            from django.http import QueryDict
            request.GET = new_get

        return super().changelist_view(request, extra_context)

    def get_task_info(self, obj):
        """获取任务信息"""
        task = obj.row_data.task
        return format_html(
            '<div><strong>{}</strong><br><small>行号: {}</small></div>',
            task.name,
            obj.row_data.row_number
        )
    get_task_info.short_description = '任务信息'
    
    fieldsets = [
        ('基本信息', {
            'fields': ['row_data', 'priority', 'queue_status', 'assigned_to', 'assigned_at']
        }),
        ('AI分析摘要', {
            'fields': ['get_ai_summary_display', 'suggested_action', 'estimated_time'],
            'classes': ['collapse']
        }),
        ('行数据详情', {
            'fields': ['get_row_data_display'],
            'classes': ['collapse']
        }),
        ('时间信息', {
            'fields': ['created_at', 'updated_at']
        }),
    ]
    
    actions = ['assign_to_me', 'mark_completed', 'change_priority']
    
    def get_product_code(self, obj):
        """获取产品编码"""
        if obj.row_data and obj.row_data.raw_data:
            for field in ['产品编码', 'code', 'product_code', 'Code']:
                if field in obj.row_data.raw_data:
                    return obj.row_data.raw_data[field]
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
            actions.append(format_html(
                '<a href="#" onclick="assignToMe({})" class="btn btn-sm btn-primary">认领</a>',
                obj.id
            ))
        
        if obj.queue_status in ['assigned', 'in_review']:
            actions.append(format_html(
                '<a href="#" onclick="startReview({})" class="btn btn-sm btn-success">开始审核</a>',
                obj.id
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
        confidence = obj.confidence
        if confidence >= 0.8:
            color = '#28a745'  # 绿色
        elif confidence >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, '{:.1%}'.format(confidence)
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
            score = obj.quality_score / 100.0  # 转换为0-1范围
            if score >= 0.8:
                color = '#28a745'  # 绿色
            elif score >= 0.6:
                color = '#ffc107'  # 黄色
            else:
                color = '#dc3545'  # 红色

            return format_html(
                '<span style="background-color: {}; color: white; padding: 2px 6px; '
                'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
                color, '{:.1f}'.format(obj.quality_score)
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
        confidence = obj.confidence_score
        if confidence >= 0.8:
            color = '#28a745'  # 绿色
        elif confidence >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, '{:.1%}'.format(confidence)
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
        confidence = obj.confidence
        if confidence >= 0.8:
            color = '#28a745'  # 绿色
        elif confidence >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, '{:.1%}'.format(confidence)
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
        value = obj.accuracy
        if value >= 0.8:
            color = '#28a745'  # 绿色
        elif value >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, '{:.1%}'.format(value)
        )
    accuracy_badge.short_description = '准确率'

    def f1_score_badge(self, obj):
        """F1分数徽章"""
        value = obj.f1_score
        if value >= 0.8:
            color = '#28a745'  # 绿色
        elif value >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, '{:.1%}'.format(value)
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
        confidence = obj.confidence
        if confidence >= 0.8:
            color = '#28a745'  # 绿色
        elif confidence >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, '{:.1%}'.format(confidence)
        )
    confidence_badge.short_description = '置信度'

    def success_rate_badge(self, obj):
        """成功率徽章"""
        success_rate = obj.success_rate
        if success_rate >= 0.8:
            color = '#28a745'  # 绿色
        elif success_rate >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, '{:.1%}'.format(success_rate)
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
        confidence = obj.confidence
        if confidence >= 0.8:
            color = '#28a745'  # 绿色
        elif confidence >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, '{:.1%}'.format(confidence)
        )
    confidence_badge.short_description = '置信度'

    def success_rate_badge(self, obj):
        """成功率徽章"""
        success_rate = obj.success_rate
        if success_rate >= 0.8:
            color = '#28a745'  # 绿色
        elif success_rate >= 0.6:
            color = '#ffc107'  # 黄色
        else:
            color = '#dc3545'  # 红色

        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 6px; '
            'border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            color, '{:.1%}'.format(success_rate)
        )
    success_rate_badge.short_description = '成功率'
