"""
导入系统3.0 Admin配置
支持品牌选择和AI智能分析的管理界面
"""

import json
import logging
from django import forms
from django.contrib import admin, messages
from django.contrib.admin import helpers
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from products.models import ImportTask
from products.services.ai_data_import_service_v3 import AIDataImportServiceV3
from .base import BaseModelAdmin
from .mixins import BulkActionMixin

logger = logging.getLogger(__name__)

class SampleDataImportForm(forms.Form):
    """样本册数据导入表单"""
    
    BRAND_CHOICES = [
        ('royana', '罗亚纳整木定制'),
        ('novo', '诺沃系列'),
        ('talos', '塔洛斯系列'),
        ('luna', '月亮女神系列'),
        ('hera', '赫拉系列'),
    ]
    
    task_name = forms.CharField(
        label='任务名称',
        max_length=200,
        help_text='为本次导入任务指定一个名称',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': '例如：ROYANA产品样本册导入_20240124'
        })
    )
    
    brand_code = forms.ChoiceField(
        label='品牌选择',
        choices=BRAND_CHOICES,
        initial='royana',
        help_text='选择要导入的产品品牌，不同品牌使用不同的AI分析规则',
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    sample_data = forms.CharField(
        label='样本册数据',
        help_text='粘贴样本册中的产品数据，支持Markdown表格格式',
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 15,
            'placeholder': '''请粘贴样本册数据，支持以下格式：

|Description|code|Ⅱ|Ⅲ|Ⅳ|Ⅴ|Remarks|
|---|---|---|---|---|---|---|
|单门底柜|N-U30-7256-L/R|2800|3200|3600|4000|标准单门底柜|
|双门底柜|N-U90-7256|4200|4800|5400|6000|标准双门底柜|'''
        })
    )
    
    def clean_sample_data(self):
        """验证样本数据"""
        data = self.cleaned_data['sample_data']
        
        if not data or not data.strip():
            raise forms.ValidationError('样本数据不能为空')
        
        # 基本格式检查
        if '|' not in data and ',' not in data:
            raise forms.ValidationError('无法识别的数据格式，请使用Markdown表格或CSV格式')
        
        # 检查是否包含必要的字段
        if 'Description' not in data and 'description' not in data and '产品描述' not in data:
            raise forms.ValidationError('数据中缺少产品描述字段')
        
        if 'code' not in data and 'Code' not in data and '产品编码' not in data:
            raise forms.ValidationError('数据中缺少产品编码字段')
        
        return data

class ImportTaskV3Admin(BaseModelAdmin, BulkActionMixin):
    """导入任务3.0管理"""
    
    list_display = [
        'name', 'get_brand_info', 'task_type', 'status_badge',
        'get_import_stats', 'get_error_summary', 'created_by', 'created_at', 'get_action_buttons'
    ]
    list_filter = ['status', 'task_type', 'created_at', 'created_by']
    search_fields = ['name', 'created_by__username']
    readonly_fields = [
        'id', 'task_type', 'status', 'created_at', 'updated_at',
        'get_metadata_display', 'get_error_display', 'get_related_errors'
    ]
    ordering = ['-created_at']

    fieldsets = [
        ('基本信息', {
            'fields': ['id', 'name', 'task_type', 'status', 'created_by', 'created_at', 'updated_at']
        }),
        ('导入结果', {
            'fields': ['get_metadata_display'],
            'classes': ['collapse']
        }),
        ('错误信息', {
            'fields': ['get_error_display', 'get_related_errors'],
            'classes': ['collapse']
        }),
    ]
    
    # 自定义URL
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                'sample-import/',
                self.admin_site.admin_view(self.sample_import_view),
                name='products_importtask_sample_import'
            ),

            path(
                '<path:object_id>/view-result/',
                self.admin_site.admin_view(self.view_result),
                name='products_importtask_view_result'
            ),
        ]
        return custom_urls + urls
    
    def get_brand_info(self, obj):
        """显示品牌信息"""
        if obj.result_summary and 'brand_code' in obj.result_summary:
            brand_code = obj.result_summary['brand_code']
            brand_names = AIDataImportServiceV3.SUPPORTED_BRANDS
            brand_name = brand_names.get(brand_code, brand_code)
            return format_html(
                '<span class="badge badge-info">{}</span>',
                brand_name
            )
        return '-'
    get_brand_info.short_description = '品牌'

    def status_badge(self, obj):
        """状态徽章"""
        colors = {
            'pending': '#ffc107',
            'processing': '#17a2b8',
            'completed': '#28a745',
            'failed': '#dc3545',
            'partial': '#fd7e14'
        }
        color = colors.get(obj.status, '#6c757d')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 8px; '
            'border-radius: 12px; font-size: 12px; font-weight: bold;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = '状态'
    
    def get_import_stats(self, obj):
        """显示导入统计"""
        if obj.result_summary and 'stats' in obj.result_summary:
            stats = obj.result_summary['stats']
            imported = stats.get('imported_rows', 0)
            errors = stats.get('error_rows', 0)

            if imported > 0:
                return format_html(
                    '<span class="text-success">成功: {}</span><br>'
                    '<span class="text-danger">失败: {}</span>',
                    imported, errors
                )
            else:
                return format_html('<span class="text-muted">-</span>')
        return '-'
    get_import_stats.short_description = '导入统计'

    def get_error_summary(self, obj):
        """错误摘要"""
        if obj.error_details:
            return format_html(
                '<span class="text-danger" title="{}">有错误</span>',
                obj.error_details[:100] + '...' if len(obj.error_details) > 100 else obj.error_details
            )
        elif obj.result_summary and 'stats' in obj.result_summary:
            stats = obj.result_summary['stats']
            error_count = stats.get('error_rows', 0)
            if error_count > 0:
                return format_html(
                    '<span class="text-warning">{} 个错误</span>',
                    error_count
                )
        return format_html('<span class="text-success">无错误</span>')
    get_error_summary.short_description = '错误摘要'
    
    def get_action_buttons(self, obj):
        """显示操作按钮"""
        actions = []

        if obj.status == 'completed':
            actions.append(format_html(
                '<a href="{}" class="btn btn-sm btn-info">查看结果</a>',
                reverse('admin:products_importtask_view_result', args=[obj.pk])
            ))

        return format_html(' '.join(actions)) if actions else '-'
    get_action_buttons.short_description = '操作'
    
    def get_metadata_display(self, obj):
        """显示元数据"""
        if obj.result_summary:
            return format_html(
                '<pre>{}</pre>',
                json.dumps(obj.result_summary, indent=2, ensure_ascii=False)
            )
        return '-'
    get_metadata_display.short_description = '元数据'
    
    def get_error_display(self, obj):
        """显示错误信息"""
        if obj.error_details:
            return format_html(
                '<div class="text-danger">{}</div>',
                obj.error_details
            )
        return '-'
    get_error_display.short_description = '错误信息'

    def get_related_errors(self, obj):
        """显示相关的导入错误"""
        from products.models import ImportError

        errors = ImportError.objects.filter(task=obj).order_by('row_number')[:10]
        if not errors:
            return format_html('<span class="text-success">无错误记录</span>')

        error_html = ['<div class="import-errors">']
        for error in errors:
            error_html.append(format_html(
                '<div class="error-item" style="margin-bottom: 5px; padding: 5px; background: #f8f9fa; border-left: 3px solid #dc3545;">'
                '<strong>第{}行:</strong> {} - {}'
                '</div>',
                error.row_number,
                error.field_name or '系统错误',
                error.error_message[:100] + '...' if len(error.error_message) > 100 else error.error_message
            ))

        total_errors = ImportError.objects.filter(task=obj).count()
        if total_errors > 10:
            error_html.append(format_html(
                '<div class="text-muted">还有 {} 个错误未显示...</div>',
                total_errors - 10
            ))

        error_html.append('</div>')
        return format_html(''.join(error_html))
    get_related_errors.short_description = '导入错误'



    def sample_import_view(self, request):
        """样本册导入视图"""
        if request.method == 'POST':
            form = SampleDataImportForm(request.POST)
            if form.is_valid():
                return self._process_sample_import(request, form)
        else:
            form = SampleDataImportForm()
        
        context = {
            'title': '样本册数据导入',
            'form': form,
            'opts': self.model._meta,
            'has_change_permission': True,
            'sample_template': self._get_sample_template(),
        }
        
        return render(request, 'admin/products/import_v3/sample_import.html', context)
    
    def _process_sample_import(self, request, form):
        """处理样本册导入"""
        try:
            # 创建导入任务
            task = AIDataImportServiceV3.create_import_task(
                name=form.cleaned_data['task_name'],
                user=request.user,
                brand_code=form.cleaned_data['brand_code']
            )
            
            # 执行导入
            import_service = AIDataImportServiceV3(task, form.cleaned_data['brand_code'])
            result = import_service.process_sample_data_import(form.cleaned_data['sample_data'])
            
            # 更新任务元数据
            task.result_summary = {
                **task.result_summary,
                'stats': result.get('stats', {}),
                'import_result': result.get('import_result', {})
            }
            task.save()
            
            if result.get('success'):
                messages.success(request, f"导入成功！{result.get('message', '')}")
                return HttpResponseRedirect(
                    reverse('admin:products_importtask_view_result', args=[task.pk])
                )
            else:
                messages.error(request, f"导入失败：{result.get('error', '未知错误')}")
                
        except Exception as e:
            logger.error(f"样本册导入处理失败: {e}")
            messages.error(request, f"导入处理失败：{str(e)}")
        
        # 返回表单页面
        form = SampleDataImportForm(request.POST)
        context = {
            'title': '样本册数据导入',
            'form': form,
            'opts': self.model._meta,
            'has_change_permission': True,
            'sample_template': self._get_sample_template(),
        }
        
        return render(request, 'admin/products/import_v3/sample_import.html', context)
    
    def view_result(self, request, object_id):
        """查看导入结果"""
        try:
            task = self.get_object(request, object_id)
            if not task:
                messages.error(request, '导入任务不存在')
                return HttpResponseRedirect(reverse('admin:products_importtask_changelist'))
            
            context = {
                'title': f'导入结果 - {task.name}',
                'task': task,
                'opts': self.model._meta,
                'has_change_permission': True,
            }
            
            return render(request, 'admin/products/import_v3/view_result.html', context)
            
        except Exception as e:
            logger.error(f"查看导入结果失败: {e}")
            messages.error(request, f"查看结果失败：{str(e)}")
            return HttpResponseRedirect(reverse('admin:products_importtask_changelist'))
    
    def _get_sample_template(self):
        """获取样本模板"""
        return """
|Description|code|Ⅱ|Ⅲ|Ⅳ|Ⅴ|Remarks|
|---|---|---|---|---|---|---|
|单门底柜|N-U30-7256-L/R|2800|3200|3600|4000|标准单门底柜|
|双门底柜|N-U90-7256|4200|4800|5400|6000|标准双门底柜|
|单门单抽底柜|N-US30-10-7256-L/R|3200|3600|4000|4400|带外部抽屉|
"""

# 注册ImportTask到ImportTaskV3Admin
admin.site.register(ImportTask, ImportTaskV3Admin)
