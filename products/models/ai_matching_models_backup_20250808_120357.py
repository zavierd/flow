"""
AI驱动智能匹配系统数据模型

包含异步导入任务、知识库、审核队列、AI分析历史等核心数据模型
基于现有的导入系统进行扩展，支持AI分析和人工审核流程
"""

import uuid
import json
from django.db import models
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from django.utils import timezone
from django.utils.html import format_html
from .base import BaseModel, TimestampedModel
from .mixins import ValidationMixin


class AsyncImportTask(BaseModel):
    """异步导入任务模型 - 支持AI分析和人工审核的增强版导入任务"""
    
    TASK_STATUS_CHOICES = [
        ('pending', '等待处理'),
        ('processing', '处理中'),
        ('ai_analyzing', 'AI分析中'),
        ('waiting_review', '等待人工审核'),
        ('completed', '已完成'),
        ('failed', '失败'),
        ('cancelled', '已取消'),
        ('partial_success', '部分成功'),
    ]
    
    IMPORT_TYPE_CHOICES = [
        ('ai_data', 'AI数据格式'),
        ('royana', '传统Royana格式'),
        ('excel', 'Excel文件'),
        ('csv', 'CSV文件'),
        ('json', 'JSON数据'),
        ('paste', '粘贴数据'),
    ]
    
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name="任务ID"
    )
    
    name = models.CharField(
        max_length=200,
        verbose_name="任务名称",
        help_text="导入任务的名称"
    )
    
    import_type = models.CharField(
        max_length=20,
        choices=IMPORT_TYPE_CHOICES,
        default='ai_data',
        verbose_name="导入类型"
    )
    
    status = models.CharField(
        max_length=20,
        choices=TASK_STATUS_CHOICES,
        default='pending',
        verbose_name="任务状态"
    )
    
    # 统计字段
    total_rows = models.IntegerField(
        default=0,
        verbose_name="总行数"
    )
    
    processed_rows = models.IntegerField(
        default=0,
        verbose_name="已处理行数"
    )
    
    success_rows = models.IntegerField(
        default=0,
        verbose_name="成功行数"
    )
    
    failed_rows = models.IntegerField(
        default=0,
        verbose_name="失败行数"
    )
    
    ai_analysis_rows = models.IntegerField(
        default=0,
        verbose_name="AI分析行数"
    )
    
    pending_review_rows = models.IntegerField(
        default=0,
        verbose_name="待审核行数"
    )
    
    approved_rows = models.IntegerField(
        default=0,
        verbose_name="审核通过行数"
    )
    
    rejected_rows = models.IntegerField(
        default=0,
        verbose_name="审核拒绝行数"
    )
    
    # 时间字段
    started_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="开始时间"
    )
    
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="完成时间"
    )
    
    # 配置和结果
    import_config = models.JSONField(
        default=dict,
        verbose_name="导入配置",
        help_text="导入任务的配置参数"
    )
    
    error_summary = models.JSONField(
        default=dict,
        verbose_name="错误摘要",
        help_text="导入过程中的错误统计"
    )
    
    ai_analysis_summary = models.JSONField(
        default=dict,
        verbose_name="AI分析摘要",
        help_text="AI分析结果的统计信息"
    )
    
    # 关联字段
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name="创建人"
    )
    
    class Meta:
        verbose_name = "异步导入任务"
        verbose_name_plural = "异步导入任务"
        db_table = "ai_async_import_tasks"
        db_table_comment = "AI驱动的异步导入任务表"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=['status'], name='idx_async_task_status'),
            models.Index(fields=['import_type'], name='idx_async_task_type'),
            models.Index(fields=['created_by'], name='idx_async_task_creator'),
            models.Index(fields=['created_at'], name='idx_async_task_created'),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"
    
    @property
    def progress_percentage(self):
        """计算进度百分比"""
        if self.total_rows == 0:
            return 0
        return (self.processed_rows / self.total_rows) * 100
    
    @property
    def success_rate(self):
        """计算成功率"""
        if self.processed_rows == 0:
            return 0
        return (self.success_rows / self.processed_rows) * 100
    
    @property
    def ai_analysis_rate(self):
        """计算AI分析率"""
        if self.processed_rows == 0:
            return 0
        return (self.ai_analysis_rows / self.processed_rows) * 100
    
    def update_statistics(self, **kwargs):
        """更新统计信息"""
        for field, value in kwargs.items():
            if hasattr(self, field):
                setattr(self, field, value)
        self.save()
    
    def start_processing(self):
        """开始处理"""
        self.status = 'processing'
        self.started_at = timezone.now()
        self.save()
    
    def complete_task(self):
        """完成任务"""
        self.status = 'completed'
        self.completed_at = timezone.now()
        self.save()


class ImportRowData(BaseModel):
    """导入行数据模型 - 存储每行数据的处理状态和结果"""
    
    ROW_STATUS_CHOICES = [
        ('pending', '等待处理'),
        ('processing', '处理中'),
        ('matched', '匹配成功'),
        ('ai_analyzed', 'AI分析完成'),
        ('waiting_review', '等待审核'),
        ('approved', '审核通过'),
        ('rejected', '审核拒绝'),
        ('imported', '已导入'),
        ('failed', '失败'),
    ]
    
    task = models.ForeignKey(
        AsyncImportTask,
        on_delete=models.CASCADE,
        related_name='rows',
        verbose_name="导入任务"
    )
    
    row_number = models.IntegerField(
        verbose_name="行号"
    )
    
    status = models.CharField(
        max_length=20,
        choices=ROW_STATUS_CHOICES,
        default='pending',
        verbose_name="状态"
    )
    
    # 原始数据
    raw_data = models.JSONField(
        verbose_name="原始数据",
        help_text="从文件或粘贴中获取的原始数据"
    )
    
    # 匹配结果
    match_result = models.JSONField(
        null=True,
        blank=True,
        verbose_name="匹配结果",
        help_text="严格匹配的结果"
    )
    
    match_confidence = models.FloatField(
        null=True,
        blank=True,
        verbose_name="匹配置信度",
        help_text="匹配结果的置信度 0-1"
    )
    
    # AI分析结果
    ai_analysis = models.JSONField(
        null=True,
        blank=True,
        verbose_name="AI分析结果",
        help_text="AI智能分析的结果"
    )
    
    ai_confidence = models.FloatField(
        null=True,
        blank=True,
        verbose_name="AI置信度",
        help_text="AI分析结果的置信度 0-1"
    )
    
    ai_reasoning = models.TextField(
        blank=True,
        verbose_name="AI推理过程",
        help_text="AI分析的推理过程和依据"
    )
    
    # 人工审核
    review_required = models.BooleanField(
        default=False,
        verbose_name="需要审核"
    )
    
    reviewer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_rows',
        verbose_name="审核人"
    )
    
    review_result = models.JSONField(
        null=True,
        blank=True,
        verbose_name="审核结果",
        help_text="人工审核的结果"
    )
    
    review_comments = models.TextField(
        blank=True,
        verbose_name="审核备注"
    )
    
    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="审核时间"
    )
    
    # 最终结果
    final_data = models.JSONField(
        null=True,
        blank=True,
        verbose_name="最终数据",
        help_text="经过处理和审核后的最终数据"
    )
    
    imported_product_id = models.IntegerField(
        null=True,
        blank=True,
        verbose_name="导入产品ID",
        help_text="成功导入后的产品ID"
    )
    
    error_message = models.TextField(
        blank=True,
        verbose_name="错误信息"
    )
    
    class Meta:
        verbose_name = "导入行数据"
        verbose_name_plural = "导入行数据"
        db_table = "ai_import_row_data"
        db_table_comment = "导入行数据处理状态表"
        ordering = ['task', 'row_number']
        indexes = [
            models.Index(fields=['task', 'row_number'], name='idx_row_data_task_row'),
            models.Index(fields=['status'], name='idx_row_data_status'),
            models.Index(fields=['review_required'], name='idx_row_data_review'),
            models.Index(fields=['reviewer'], name='idx_row_data_reviewer'),
        ]
        unique_together = ['task', 'row_number']
    
    def __str__(self):
        return f"{self.task.name} - 第{self.row_number}行"


class KnowledgeBase(BaseModel):
    """知识库模型 - RAG系统的知识库管理"""

    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="知识库名称"
    )

    version = models.CharField(
        max_length=20,
        default="1.0",
        verbose_name="版本"
    )

    description = models.TextField(
        blank=True,
        verbose_name="描述"
    )

    # 统计信息
    total_entries = models.IntegerField(
        default=0,
        verbose_name="总条目数"
    )

    quality_score = models.FloatField(
        default=0.0,
        verbose_name="质量评分",
        help_text="知识库整体质量评分 0-100"
    )

    # RAG配置
    embedding_model = models.CharField(
        max_length=100,
        default='text-embedding-ada-002',
        verbose_name="嵌入模型"
    )

    chunk_size = models.IntegerField(
        default=512,
        verbose_name="分块大小"
    )

    overlap_size = models.IntegerField(
        default=50,
        verbose_name="重叠大小"
    )

    class Meta:
        verbose_name = "知识库"
        verbose_name_plural = "知识库"
        db_table = "ai_knowledge_base"
        db_table_comment = "RAG知识库管理表"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} v{self.version}"


class KnowledgeEntry(BaseModel):
    """知识条目模型 - 存储具体的知识内容"""

    SOURCE_TYPE_CHOICES = [
        ('mapping_rule', '映射规则'),
        ('ai_analysis', 'AI分析'),
        ('manual_input', '人工输入'),
        ('user_feedback', '用户反馈'),
        ('system_learning', '系统学习'),
    ]

    knowledge_base = models.ForeignKey(
        KnowledgeBase,
        on_delete=models.CASCADE,
        related_name='entries',
        verbose_name="知识库"
    )

    # 来源信息
    source_type = models.CharField(
        max_length=50,
        choices=SOURCE_TYPE_CHOICES,
        verbose_name="来源类型"
    )

    source_id = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="来源ID",
        help_text="关联的原始数据ID"
    )

    # 结构化知识
    input_pattern = models.TextField(
        verbose_name="输入模式",
        help_text="输入数据的模式或特征"
    )

    output_mapping = models.JSONField(
        verbose_name="输出映射",
        help_text="标准化的输出结果"
    )

    context_data = models.JSONField(
        default=dict,
        verbose_name="上下文数据",
        help_text="相关的上下文信息"
    )

    # 语义信息
    semantic_tags = models.JSONField(
        default=list,
        verbose_name="语义标签",
        help_text="用于检索的语义标签"
    )

    category_hierarchy = models.JSONField(
        default=list,
        verbose_name="分类层次",
        help_text="分类层次结构"
    )

    # 质量指标
    confidence_score = models.FloatField(
        default=0.0,
        verbose_name="置信度",
        help_text="知识条目的可信度 0-1"
    )

    usage_count = models.IntegerField(
        default=0,
        verbose_name="使用次数"
    )

    success_rate = models.FloatField(
        default=1.0,
        verbose_name="成功率",
        help_text="使用该知识的成功率 0-1"
    )

    human_verified = models.BooleanField(
        default=False,
        verbose_name="人工验证",
        help_text="是否经过人工验证"
    )

    # 向量嵌入
    embedding_vector = models.JSONField(
        null=True,
        blank=True,
        verbose_name="嵌入向量",
        help_text="文本的向量表示"
    )

    embedding_model = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="嵌入模型"
    )

    class Meta:
        verbose_name = "知识条目"
        verbose_name_plural = "知识条目"
        db_table = "ai_knowledge_entry"
        db_table_comment = "知识库条目表"
        ordering = ["-usage_count", "-success_rate"]
        indexes = [
            models.Index(fields=['knowledge_base'], name='idx_entry_kb'),
            models.Index(fields=['source_type'], name='idx_entry_source'),
            models.Index(fields=['confidence_score'], name='idx_entry_confidence'),
            models.Index(fields=['human_verified'], name='idx_entry_verified'),
            models.Index(fields=['usage_count'], name='idx_entry_usage'),
        ]

    def __str__(self):
        return f"{self.knowledge_base.name} - {self.input_pattern[:50]}"

    def increment_usage(self):
        """增加使用次数"""
        self.usage_count += 1
        self.save(update_fields=['usage_count'])

    def update_success_rate(self, success: bool):
        """更新成功率"""
        # 简单的移动平均算法
        if self.usage_count > 0:
            current_success_count = self.success_rate * self.usage_count
            if success:
                current_success_count += 1
            self.success_rate = current_success_count / (self.usage_count + 1)
        else:
            self.success_rate = 1.0 if success else 0.0
        self.save(update_fields=['success_rate'])


class ReviewQueue(BaseModel):
    """审核队列模型 - 管理需要人工审核的任务"""

    PRIORITY_CHOICES = [
        ('low', '低'),
        ('normal', '普通'),
        ('high', '高'),
        ('urgent', '紧急'),
    ]

    QUEUE_STATUS_CHOICES = [
        ('pending', '待认领'),
        ('assigned', '已认领'),
        ('in_review', '审核中'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    # 🔧 新增：数据类型选择
    DATA_TYPE_CHOICES = [
        ('master', '主数据'),
        ('child', '子数据'),
        ('standalone', '独立数据'),
    ]

    row_data = models.OneToOneField(
        ImportRowData,
        on_delete=models.CASCADE,
        verbose_name="行数据"
    )

    # 🔧 新增：数据类型字段
    data_type = models.CharField(
        max_length=20,
        choices=DATA_TYPE_CHOICES,
        default='standalone',
        verbose_name="数据类型",
        help_text="标识是主数据、子数据还是独立数据"
    )

    # 🔧 新增：主数据引用
    master_review = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='child_reviews',
        verbose_name="主审核记录",
        help_text="子数据关联的主数据审核记录"
    )

    # 🔧 新增：相似组标识
    similarity_group_id = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="相似组ID",
        help_text="相似产品组的唯一标识"
    )

    # 🔧 新增：相似度分数
    similarity_score = models.FloatField(
        null=True,
        blank=True,
        verbose_name="相似度分数",
        help_text="与主数据的相似度分数"
    )

    priority = models.CharField(
        max_length=10,
        choices=PRIORITY_CHOICES,
        default='normal',
        verbose_name="优先级"
    )

    queue_status = models.CharField(
        max_length=20,
        choices=QUEUE_STATUS_CHOICES,
        default='pending',
        verbose_name="队列状态"
    )

    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_reviews',
        verbose_name="分配给"
    )

    assigned_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="分配时间"
    )

    # AI分析摘要（便于审核）
    ai_summary = models.JSONField(
        verbose_name="AI分析摘要",
        help_text="AI分析结果的摘要信息"
    )

    suggested_action = models.CharField(
        max_length=50,
        blank=True,
        verbose_name="建议操作",
        help_text="系统建议的操作"
    )

    estimated_time = models.IntegerField(
        default=5,
        verbose_name="预估时间",
        help_text="预估审核时间（分钟）"
    )

    # 用户审核相关字段
    user_suggestions = models.JSONField(
        null=True,
        blank=True,
        verbose_name="用户建议",
        help_text="用户在审核过程中输入的建议和修正"
    )

    user_corrections = models.JSONField(
        null=True,
        blank=True,
        verbose_name="用户纠正",
        help_text="用户对AI识别结果的纠正数据"
    )

    final_result = models.JSONField(
        null=True,
        blank=True,
        verbose_name="最终结果",
        help_text="审核确认后的最终数据结果"
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="完成时间",
        help_text="审核完成的时间"
    )

    is_template = models.BooleanField(
        default=False,
        verbose_name="作为模板",
        help_text="是否作为同类型数据的处理模板"
    )

    review_notes = models.TextField(
        blank=True,
        verbose_name="审核备注",
        help_text="审核过程中的备注和说明"
    )

    class Meta:
        verbose_name = "审核队列"
        verbose_name_plural = "审核队列"
        db_table = "ai_review_queue"
        db_table_comment = "人工审核队列表"
        ordering = ['-priority', 'created_at']
        indexes = [
            models.Index(fields=['priority', 'created_at'], name='idx_queue_priority'),
            models.Index(fields=['queue_status'], name='idx_queue_status'),
            models.Index(fields=['assigned_to'], name='idx_queue_assigned'),
        ]

    def __str__(self):
        return f"审核队列 - {self.row_data.task.name} 第{self.row_data.row_number}行"

    def assign_to_user(self, user: User):
        """分配给用户"""
        self.assigned_to = user
        self.assigned_at = timezone.now()
        self.queue_status = 'assigned'
        self.save()

    def start_review(self):
        """开始审核"""
        self.queue_status = 'in_review'
        self.save()

    def complete_review(self):
        """完成审核"""
        self.queue_status = 'completed'
        self.save()

    def get_original_data_display(self):
        """原始数据展示 - 显示所有原始导入数据"""
        if self.row_data and self.row_data.raw_data:
            data_items = []
            # 按重要性排序显示字段 - 使用真正的原始Excel字段名
            field_order = [
                'code', 'Description', 'II', 'III', 'IV', 'V', 'Remarks'
            ]

            # 按顺序显示字段
            for field in field_order:
                if field in self.row_data.raw_data:
                    value = self.row_data.raw_data[field]
                    if value or value == 0:  # 包括0值但排除空字符串
                        data_items.append(f"<strong>{field}:</strong> {value}")

            # 显示其他未列出的字段
            for key, value in self.row_data.raw_data.items():
                if key not in field_order and (value or value == 0):
                    data_items.append(f"<strong>{key}:</strong> {value}")

            return format_html('<br>'.join(data_items))
        return '-'

    def get_final_result_display(self):
        """最终结果展示"""
        if self.final_result:
            if 'final_decision' in self.final_result:
                decision = self.final_result['final_decision']
                items = []
                for key, value in decision.items():
                    if value:
                        items.append(f"<strong>{key}:</strong> {value}")
                return format_html('<br>'.join(items))
            return '已处理'
        return '未完成'


class AIAnalysisHistory(BaseModel):
    """AI分析历史模型 - 记录AI分析的详细历史"""

    ANALYSIS_TYPE_CHOICES = [
        ('code_matching', '代码匹配'),
        ('pattern_recognition', '模式识别'),
        ('semantic_analysis', '语义分析'),
        ('quality_check', '质量检查'),
        ('recommendation', '推荐建议'),
    ]

    # 输入信息
    input_code = models.CharField(
        max_length=100,
        verbose_name="输入代码"
    )

    input_description = models.TextField(
        blank=True,
        verbose_name="输入描述"
    )

    context_data = models.JSONField(
        default=dict,
        verbose_name="上下文数据",
        help_text="分析时的上下文信息"
    )

    # 分析配置
    analysis_type = models.CharField(
        max_length=50,
        choices=ANALYSIS_TYPE_CHOICES,
        default='code_matching',
        verbose_name="分析类型"
    )

    model_used = models.CharField(
        max_length=100,
        verbose_name="使用模型",
        help_text="使用的AI模型名称"
    )

    prompt_template = models.TextField(
        verbose_name="提示模板",
        help_text="使用的提示词模板"
    )

    # 分析结果
    ai_response = models.JSONField(
        verbose_name="AI响应",
        help_text="AI模型的原始响应"
    )

    confidence = models.FloatField(
        verbose_name="置信度",
        help_text="AI分析结果的置信度 0-1"
    )

    processing_time = models.FloatField(
        verbose_name="处理时间",
        help_text="AI分析耗时（秒）"
    )

    tokens_used = models.IntegerField(
        default=0,
        verbose_name="使用Token数"
    )

    cost = models.DecimalField(
        max_digits=10,
        decimal_places=4,
        default=0,
        verbose_name="成本",
        help_text="API调用成本（美元）"
    )

    # 反馈信息
    user_feedback = models.CharField(
        max_length=20,
        choices=[
            ('correct', '正确'),
            ('incorrect', '错误'),
            ('partial', '部分正确'),
            ('unclear', '不清楚'),
        ],
        null=True,
        blank=True,
        verbose_name="用户反馈"
    )

    feedback_comments = models.TextField(
        blank=True,
        verbose_name="反馈备注"
    )

    feedback_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ai_feedbacks',
        verbose_name="反馈人"
    )

    feedback_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="反馈时间"
    )

    # 关联信息
    related_row = models.ForeignKey(
        ImportRowData,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ai_analyses',
        verbose_name="关联行数据"
    )

    knowledge_entries_used = models.ManyToManyField(
        KnowledgeEntry,
        blank=True,
        verbose_name="使用的知识条目",
        help_text="分析时参考的知识库条目"
    )

    class Meta:
        verbose_name = "AI分析历史"
        verbose_name_plural = "AI分析历史"
        db_table = "ai_analysis_history"
        db_table_comment = "AI分析历史记录表"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=['input_code'], name='idx_analysis_code'),
            models.Index(fields=['analysis_type'], name='idx_analysis_type'),
            models.Index(fields=['model_used'], name='idx_analysis_model'),
            models.Index(fields=['confidence'], name='idx_analysis_confidence'),
            models.Index(fields=['user_feedback'], name='idx_analysis_feedback'),
            models.Index(fields=['created_at'], name='idx_analysis_created'),
        ]

    def __str__(self):
        return f"AI分析 - {self.input_code} ({self.confidence:.2f})"

    def add_feedback(self, user: User, feedback: str, comments: str = ""):
        """添加用户反馈"""
        self.user_feedback = feedback
        self.feedback_comments = comments
        self.feedback_by = user
        self.feedback_at = timezone.now()
        self.save()

        # 更新相关知识条目的成功率
        success = feedback in ['correct', 'partial']
        for entry in self.knowledge_entries_used.all():
            entry.update_success_rate(success)


class CodeMappingRule(BaseModel):
    """代码映射规则模型 - 存储产品代码的映射规则"""

    SOURCE_CHOICES = [
        ('system', '系统规则'),
        ('ai', 'AI生成'),
        ('manual', '人工创建'),
        ('learned', '学习获得'),
    ]

    original_code = models.CharField(
        max_length=100,
        db_index=True,
        verbose_name="原始代码"
    )

    standardized_code = models.CharField(
        max_length=100,
        verbose_name="标准化代码"
    )

    brand = models.CharField(
        max_length=50,
        verbose_name="品牌"
    )

    category = models.CharField(
        max_length=100,
        verbose_name="分类"
    )

    confidence = models.FloatField(
        verbose_name="置信度",
        help_text="规则的可信度 0-1"
    )

    source = models.CharField(
        max_length=20,
        choices=SOURCE_CHOICES,
        default='system',
        verbose_name="来源"
    )

    usage_count = models.IntegerField(
        default=0,
        verbose_name="使用次数"
    )

    success_rate = models.FloatField(
        default=1.0,
        verbose_name="成功率",
        help_text="使用该规则的成功率 0-1"
    )

    # 扩展信息
    pattern_info = models.JSONField(
        default=dict,
        verbose_name="模式信息",
        help_text="代码模式的详细信息"
    )

    validation_rules = models.JSONField(
        default=dict,
        verbose_name="验证规则",
        help_text="应用该规则时的验证条件"
    )

    class Meta:
        verbose_name = "代码映射规则"
        verbose_name_plural = "代码映射规则"
        db_table = "ai_code_mapping_rule"
        db_table_comment = "产品代码映射规则表"
        ordering = ["-usage_count", "-success_rate"]
        indexes = [
            models.Index(fields=['original_code'], name='idx_mapping_original'),
            models.Index(fields=['brand', 'category'], name='idx_mapping_brand_cat'),
            models.Index(fields=['source'], name='idx_mapping_source'),
            models.Index(fields=['confidence'], name='idx_mapping_confidence'),
            models.Index(fields=['usage_count'], name='idx_mapping_usage'),
        ]
        unique_together = ['original_code', 'brand']

    def __str__(self):
        return f"{self.original_code} → {self.standardized_code}"

    def increment_usage(self, success: bool = True):
        """增加使用次数并更新成功率"""
        current_success_count = self.success_rate * self.usage_count
        if success:
            current_success_count += 1

        self.usage_count += 1
        self.success_rate = current_success_count / self.usage_count
        self.save()


class LearningFeedback(BaseModel):
    """学习反馈模型 - 收集用户反馈用于系统学习"""

    FEEDBACK_TYPE_CHOICES = [
        ('positive', '正面反馈'),
        ('negative', '负面反馈'),
        ('correction', '纠正'),
        ('suggestion', '建议'),
    ]

    mapping_rule = models.ForeignKey(
        CodeMappingRule,
        on_delete=models.CASCADE,
        related_name='feedbacks',
        verbose_name="映射规则"
    )

    feedback_type = models.CharField(
        max_length=20,
        choices=FEEDBACK_TYPE_CHOICES,
        verbose_name="反馈类型"
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        verbose_name="反馈用户"
    )

    comments = models.TextField(
        blank=True,
        verbose_name="反馈内容"
    )

    suggested_correction = models.JSONField(
        null=True,
        blank=True,
        verbose_name="建议修正",
        help_text="用户建议的修正内容"
    )

    processed = models.BooleanField(
        default=False,
        verbose_name="已处理",
        help_text="反馈是否已被系统处理"
    )

    processed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="处理时间"
    )

    class Meta:
        verbose_name = "学习反馈"
        verbose_name_plural = "学习反馈"
        db_table = "ai_learning_feedback"
        db_table_comment = "用户学习反馈表"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=['mapping_rule'], name='idx_feedback_rule'),
            models.Index(fields=['feedback_type'], name='idx_feedback_type'),
            models.Index(fields=['user'], name='idx_feedback_user'),
            models.Index(fields=['processed'], name='idx_feedback_processed'),
        ]

    def __str__(self):
        return f"{self.get_feedback_type_display()} - {self.mapping_rule}"

    def mark_processed(self):
        """标记为已处理"""
        self.processed = True
        self.processed_at = timezone.now()
        self.save()


class ModelPerformanceMetrics(BaseModel):
    """模型性能指标模型 - 记录AI模型的性能表现"""

    model_version = models.CharField(
        max_length=50,
        verbose_name="模型版本"
    )

    knowledge_base_version = models.CharField(
        max_length=20,
        verbose_name="知识库版本"
    )

    # 性能指标
    accuracy = models.FloatField(
        verbose_name="准确率",
        help_text="模型预测的准确率 0-1"
    )

    precision = models.FloatField(
        verbose_name="精确率",
        help_text="模型预测的精确率 0-1"
    )

    recall = models.FloatField(
        verbose_name="召回率",
        help_text="模型预测的召回率 0-1"
    )

    f1_score = models.FloatField(
        verbose_name="F1分数",
        help_text="F1综合评分 0-1"
    )

    # RAG特定指标
    retrieval_accuracy = models.FloatField(
        verbose_name="检索准确率",
        help_text="知识检索的准确率 0-1"
    )

    generation_quality = models.FloatField(
        verbose_name="生成质量",
        help_text="生成内容的质量评分 0-1"
    )

    context_relevance = models.FloatField(
        verbose_name="上下文相关性",
        help_text="检索上下文的相关性 0-1"
    )

    # 测试信息
    test_dataset_size = models.IntegerField(
        verbose_name="测试数据集大小"
    )

    test_date = models.DateTimeField(
        default=timezone.now,
        verbose_name="测试日期"
    )

    test_config = models.JSONField(
        default=dict,
        verbose_name="测试配置",
        help_text="测试时的配置参数"
    )

    class Meta:
        verbose_name = "模型性能指标"
        verbose_name_plural = "模型性能指标"
        db_table = "ai_model_performance"
        db_table_comment = "AI模型性能指标表"
        ordering = ["-test_date"]
        indexes = [
            models.Index(fields=['model_version'], name='idx_perf_model'),
            models.Index(fields=['test_date'], name='idx_perf_date'),
            models.Index(fields=['accuracy'], name='idx_perf_accuracy'),
        ]
        unique_together = ['model_version', 'knowledge_base_version', 'test_date']

    def __str__(self):
        return f"{self.model_version} - 准确率: {self.accuracy:.3f}"

    @property
    def overall_score(self):
        """计算综合评分"""
        return (self.accuracy + self.precision + self.recall + self.f1_score) / 4


class DimensionExtractionRule(BaseModel):
    """尺寸提取规则模型 - 存储从人工审核中学习到的尺寸提取规则"""

    RULE_TYPE_CHOICES = [
        ('code_pattern', '编码模式'),
        ('description_pattern', '描述模式'),
        ('hybrid_pattern', '混合模式'),
    ]

    DIMENSION_TYPE_CHOICES = [
        ('width', '宽度'),
        ('height', '高度'),
        ('depth', '深度'),
        ('all', '全部尺寸'),
    ]

    rule_name = models.CharField(
        max_length=100,
        verbose_name="规则名称",
        help_text="规则的描述性名称"
    )

    rule_type = models.CharField(
        max_length=20,
        choices=RULE_TYPE_CHOICES,
        default='code_pattern',
        verbose_name="规则类型"
    )

    dimension_type = models.CharField(
        max_length=10,
        choices=DIMENSION_TYPE_CHOICES,
        default='all',
        verbose_name="尺寸类型"
    )

    pattern = models.TextField(
        verbose_name="提取模式",
        help_text="正则表达式或其他模式定义"
    )

    brand = models.CharField(
        max_length=50,
        default='royana',
        verbose_name="适用品牌"
    )

    product_code_example = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="产品编码示例"
    )

    extracted_dimensions = models.JSONField(
        default=dict,
        verbose_name="提取的尺寸",
        help_text="示例: {'width': 300, 'height': 720, 'depth': 350}"
    )

    confidence = models.FloatField(
        default=0.0,
        verbose_name="置信度",
        help_text="规则的可信度 (0.0-1.0)"
    )

    usage_count = models.PositiveIntegerField(
        default=0,
        verbose_name="使用次数"
    )

    success_count = models.PositiveIntegerField(
        default=0,
        verbose_name="成功次数"
    )

    success_rate = models.FloatField(
        default=0.0,
        verbose_name="成功率"
    )

    source = models.CharField(
        max_length=20,
        default='learned',
        verbose_name="规则来源",
        help_text="learned: 从审核中学习, manual: 手动添加"
    )

    metadata = models.JSONField(
        default=dict,
        verbose_name="元数据",
        help_text="包含学习来源、创建时间等信息"
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="是否启用"
    )

    class Meta:
        db_table = 'products_dimension_extraction_rule'
        verbose_name = "尺寸提取规则"
        verbose_name_plural = "尺寸提取规则"
        indexes = [
            models.Index(fields=['brand', 'rule_type']),
            models.Index(fields=['confidence', 'success_rate']),
            models.Index(fields=['is_active', 'created_at']),
        ]
        unique_together = [
            ('rule_name', 'brand', 'rule_type')
        ]

    def __str__(self):
        return f"{self.rule_name} ({self.brand}) - 置信度: {self.confidence:.2f}"

    def increment_usage(self, success: bool = True):
        """增加使用统计"""
        self.usage_count += 1
        if success:
            self.success_count += 1

        # 重新计算成功率
        self.success_rate = self.success_count / self.usage_count if self.usage_count > 0 else 0.0
        self.save()

    def update_confidence(self, new_confidence: float):
        """更新置信度（加权平均）"""
        if self.usage_count > 0:
            # 使用加权平均更新置信度
            weight_old = self.usage_count
            weight_new = 1
            total_weight = weight_old + weight_new

            self.confidence = (self.confidence * weight_old + new_confidence * weight_new) / total_weight
        else:
            self.confidence = new_confidence

        self.save()


class BrandMappingRule(BaseModel):
    """品牌映射规则模型 - 存储从人工审核中学习到的品牌映射规则"""

    MAPPING_TYPE_CHOICES = [
        ('series_code', '系列代码映射'),
        ('cabinet_type', '柜体类型映射'),
        ('brand_recognition', '品牌识别映射'),
        ('category_mapping', '分类映射'),
    ]

    rule_name = models.CharField(
        max_length=100,
        verbose_name="规则名称",
        help_text="规则的描述性名称"
    )

    mapping_type = models.CharField(
        max_length=20,
        choices=MAPPING_TYPE_CHOICES,
        default='series_code',
        verbose_name="映射类型"
    )

    brand = models.CharField(
        max_length=50,
        default='royana',
        verbose_name="适用品牌"
    )

    source_code = models.CharField(
        max_length=100,
        verbose_name="源代码",
        help_text="原始编码或标识"
    )

    target_value = models.CharField(
        max_length=100,
        verbose_name="目标值",
        help_text="映射后的值"
    )

    mapping_context = models.JSONField(
        default=dict,
        verbose_name="映射上下文",
        help_text="包含额外的映射信息和规则"
    )

    confidence = models.FloatField(
        default=0.0,
        verbose_name="置信度",
        help_text="映射规则的可信度 (0.0-1.0)"
    )

    usage_count = models.PositiveIntegerField(
        default=0,
        verbose_name="使用次数"
    )

    success_count = models.PositiveIntegerField(
        default=0,
        verbose_name="成功次数"
    )

    success_rate = models.FloatField(
        default=0.0,
        verbose_name="成功率"
    )

    source = models.CharField(
        max_length=20,
        default='learned',
        verbose_name="规则来源",
        help_text="learned: 从审核中学习, manual: 手动添加"
    )

    metadata = models.JSONField(
        default=dict,
        verbose_name="元数据",
        help_text="包含学习来源、创建时间等信息"
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="是否启用"
    )

    class Meta:
        db_table = 'products_brand_mapping_rule'
        verbose_name = "品牌映射规则"
        verbose_name_plural = "品牌映射规则"
        indexes = [
            models.Index(fields=['brand', 'mapping_type']),
            models.Index(fields=['source_code', 'brand']),
            models.Index(fields=['confidence', 'success_rate']),
            models.Index(fields=['is_active', 'created_at']),
        ]
        unique_together = [
            ('source_code', 'brand', 'mapping_type')
        ]

    def __str__(self):
        return f"{self.source_code} → {self.target_value} ({self.brand})"

    def increment_usage(self, success: bool = True):
        """增加使用统计"""
        self.usage_count += 1
        if success:
            self.success_count += 1

        # 重新计算成功率
        self.success_rate = self.success_count / self.usage_count if self.usage_count > 0 else 0.0
        self.save()

    def update_confidence(self, new_confidence: float):
        """更新置信度（加权平均）"""
        if self.usage_count > 0:
            # 使用加权平均更新置信度
            weight_old = self.usage_count
            weight_new = 1
            total_weight = weight_old + weight_new

            self.confidence = (self.confidence * weight_old + new_confidence * weight_new) / total_weight
        else:
            self.confidence = new_confidence

        self.save()
