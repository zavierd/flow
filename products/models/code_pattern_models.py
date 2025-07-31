"""
产品编码模式识别数据模型
用于存储和管理产品编码的解析模式，支持模式版本管理和质量评估
"""

import re
import json
from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.contrib.auth.models import User
from .base import BaseModel


class ProductCodePattern(BaseModel):
    """产品编码模式模型 - 存储编码解析的正则表达式和提取规则"""
    
    CABINET_TYPE_CHOICES = [
        ('base', '地柜'),
        ('wall', '吊柜'),
        ('tall', '高柜'),
        ('island', '岛台'),
        ('peninsula', '半岛台'),
        ('corner', '转角柜'),
        ('filler', '填充条'),
        ('panel', '装饰板'),
        ('countertop', '台面'),
        ('other', '其他'),
    ]
    
    brand = models.CharField(
        max_length=50,
        verbose_name="品牌代码",
        help_text="如：royana, oppein等"
    )
    
    series = models.CharField(
        max_length=100,
        verbose_name="产品系列",
        help_text="如：NOVO, TOSCANA, LUNA等"
    )
    
    cabinet_type = models.CharField(
        max_length=20,
        choices=CABINET_TYPE_CHOICES,
        verbose_name="柜体类型"
    )
    
    pattern_name = models.CharField(
        max_length=200,
        verbose_name="模式名称",
        help_text="便于识别的模式名称"
    )
    
    regex_pattern = models.TextField(
        verbose_name="正则表达式",
        help_text="用于匹配产品编码的正则表达式"
    )
    
    extraction_rules = models.JSONField(
        verbose_name="提取规则",
        help_text="字段名到正则捕获组的映射，如：{'width': 1, 'height': 2, 'depth': 3}",
        default=dict
    )
    
    version = models.IntegerField(
        default=1,
        verbose_name="版本号",
        help_text="模式版本，用于版本管理"
    )
    
    is_active = models.BooleanField(
        default=True,
        verbose_name="是否启用",
        help_text="是否启用此模式"
    )
    
    priority = models.IntegerField(
        default=100,
        verbose_name="优先级",
        help_text="数字越小优先级越高，用于多模式匹配时的选择"
    )
    
    success_rate = models.FloatField(
        default=0.0,
        verbose_name="成功率",
        help_text="基于示例数据计算的解析成功率（0-1）"
    )
    
    total_examples = models.IntegerField(
        default=0,
        verbose_name="总示例数",
        help_text="关联的示例总数"
    )
    
    successful_examples = models.IntegerField(
        default=0,
        verbose_name="成功示例数",
        help_text="成功解析的示例数"
    )
    
    last_evaluated_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="最后评估时间"
    )
    
    description = models.TextField(
        blank=True,
        verbose_name="模式描述",
        help_text="模式的详细描述和使用说明"
    )
    
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="创建者"
    )

    class Meta:
        verbose_name = "产品编码模式"
        verbose_name_plural = "产品编码模式"
        db_table_comment = "产品编码模式表 - 存储编码解析的正则表达式和提取规则"
        ordering = ['priority', '-version', '-created_at']
        indexes = [
            models.Index(fields=['brand', 'series'], name='idx_pattern_brand_series'),
            models.Index(fields=['cabinet_type'], name='idx_pattern_cabinet_type'),
            models.Index(fields=['is_active', 'priority'], name='idx_pattern_active_priority'),
            models.Index(fields=['version'], name='idx_pattern_version'),
        ]
        unique_together = [
            ['brand', 'series', 'cabinet_type', 'pattern_name', 'version']
        ]

    def __str__(self):
        return f"{self.brand}-{self.series}-{self.cabinet_type} v{self.version} ({self.pattern_name})"
    
    def clean(self):
        """数据验证"""
        super().clean()
        
        # 验证正则表达式
        try:
            re.compile(self.regex_pattern)
        except re.error as e:
            raise ValidationError({'regex_pattern': f'无效的正则表达式: {e}'})
        
        # 验证提取规则
        if not isinstance(self.extraction_rules, dict):
            raise ValidationError({'extraction_rules': '提取规则必须是字典格式'})
        
        # 验证提取规则中的捕获组编号
        if self.extraction_rules:
            try:
                pattern = re.compile(self.regex_pattern)
                max_group = pattern.groups
                
                for field_name, group_num in self.extraction_rules.items():
                    if not isinstance(group_num, int) or group_num < 1 or group_num > max_group:
                        raise ValidationError({
                            'extraction_rules': f'字段 {field_name} 的捕获组编号 {group_num} 无效，应在 1-{max_group} 范围内'
                        })
            except re.error:
                pass  # 正则表达式错误已在上面检查
    
    def test_pattern(self, code: str) -> dict:
        """
        测试模式是否匹配给定的产品编码
        
        Args:
            code: 产品编码
            
        Returns:
            匹配结果和提取的数据
        """
        result = {
            'matched': False,
            'extracted_data': {},
            'error': None
        }
        
        try:
            match = re.match(self.regex_pattern, code)
            if match:
                result['matched'] = True
                
                # 根据提取规则提取数据
                for field_name, group_num in self.extraction_rules.items():
                    try:
                        value = match.group(group_num)
                        result['extracted_data'][field_name] = value
                    except IndexError:
                        result['error'] = f'捕获组 {group_num} 不存在'
                        break
            
        except Exception as e:
            result['error'] = str(e)
        
        return result
    
    def update_success_rate(self):
        """更新成功率统计"""
        examples = self.code_examples.all()
        self.total_examples = examples.count()
        self.successful_examples = examples.filter(is_successful=True).count()
        
        if self.total_examples > 0:
            self.success_rate = self.successful_examples / self.total_examples
        else:
            self.success_rate = 0.0
        
        self.last_evaluated_at = timezone.now()
        self.save(update_fields=['success_rate', 'total_examples', 'successful_examples', 'last_evaluated_at'])
    
    def create_new_version(self, **kwargs):
        """
        创建新版本的模式
        
        Args:
            **kwargs: 要更新的字段
            
        Returns:
            新版本的模式实例
        """
        # 获取当前最大版本号
        max_version = ProductCodePattern.objects.filter(
            brand=self.brand,
            series=self.series,
            cabinet_type=self.cabinet_type,
            pattern_name=self.pattern_name
        ).aggregate(models.Max('version'))['version__max'] or 0
        
        # 创建新版本
        new_pattern = ProductCodePattern.objects.create(
            brand=self.brand,
            series=self.series,
            cabinet_type=self.cabinet_type,
            pattern_name=self.pattern_name,
            regex_pattern=kwargs.get('regex_pattern', self.regex_pattern),
            extraction_rules=kwargs.get('extraction_rules', self.extraction_rules),
            version=max_version + 1,
            is_active=kwargs.get('is_active', True),
            priority=kwargs.get('priority', self.priority),
            description=kwargs.get('description', self.description),
            created_by=kwargs.get('created_by', self.created_by)
        )
        
        # 可选：禁用旧版本
        if kwargs.get('deactivate_old_versions', False):
            ProductCodePattern.objects.filter(
                brand=self.brand,
                series=self.series,
                cabinet_type=self.cabinet_type,
                pattern_name=self.pattern_name,
                version__lt=new_pattern.version
            ).update(is_active=False)
        
        return new_pattern


class ProductCodeExample(BaseModel):
    """产品编码示例模型 - 存储编码解析的示例和结果"""
    
    SOURCE_CHOICES = [
        ('user_input', '用户输入'),
        ('system_generated', '系统生成'),
        ('import_data', '导入数据'),
        ('test_case', '测试用例'),
        ('ai_analysis', 'AI分析'),
    ]
    
    product_code = models.CharField(
        max_length=200,
        verbose_name="产品编码",
        help_text="产品编码示例"
    )
    
    product_code_pattern = models.ForeignKey(
        ProductCodePattern,
        on_delete=models.CASCADE,
        related_name="code_examples",
        verbose_name="关联模式"
    )
    
    extracted_data = models.JSONField(
        verbose_name="提取的数据",
        help_text="通过模式提取的结构化数据",
        default=dict
    )
    
    expected_data = models.JSONField(
        null=True,
        blank=True,
        verbose_name="期望的数据",
        help_text="人工标注的正确数据，用于验证提取结果",
        default=dict
    )
    
    is_successful = models.BooleanField(
        default=False,
        verbose_name="是否成功",
        help_text="是否成功提取数据"
    )
    
    confidence_score = models.FloatField(
        default=0.0,
        verbose_name="置信度",
        help_text="提取结果的置信度（0-1）"
    )
    
    source = models.CharField(
        max_length=20,
        choices=SOURCE_CHOICES,
        default='user_input',
        verbose_name="数据来源"
    )
    
    feedback = models.TextField(
        blank=True,
        verbose_name="人工反馈",
        help_text="人工审核的反馈意见"
    )
    
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_code_examples",
        verbose_name="审核者"
    )
    
    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="审核时间"
    )

    class Meta:
        verbose_name = "产品编码示例"
        verbose_name_plural = "产品编码示例"
        db_table_comment = "产品编码示例表 - 存储编码解析的示例和结果"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['product_code'], name='idx_example_product_code'),
            models.Index(fields=['product_code_pattern'], name='idx_example_pattern'),
            models.Index(fields=['is_successful'], name='idx_example_successful'),
            models.Index(fields=['source'], name='idx_example_source'),
        ]

    def __str__(self):
        return f"{self.product_code} ({'成功' if self.is_successful else '失败'})"
    
    def clean(self):
        """数据验证"""
        super().clean()
        
        # 验证提取的数据格式
        if not isinstance(self.extracted_data, dict):
            raise ValidationError({'extracted_data': '提取的数据必须是字典格式'})
        
        # 验证期望的数据格式
        if self.expected_data is not None and not isinstance(self.expected_data, dict):
            raise ValidationError({'expected_data': '期望的数据必须是字典格式'})
    
    def evaluate_extraction(self):
        """评估提取结果的准确性"""
        if not self.expected_data:
            # 如果没有期望数据，只能基于是否有提取结果来判断
            self.is_successful = bool(self.extracted_data)
            self.confidence_score = 1.0 if self.is_successful else 0.0
        else:
            # 比较提取结果与期望结果
            total_fields = len(self.expected_data)
            if total_fields == 0:
                self.is_successful = True
                self.confidence_score = 1.0
                return
            
            correct_fields = 0
            for field_name, expected_value in self.expected_data.items():
                extracted_value = self.extracted_data.get(field_name)
                if str(extracted_value) == str(expected_value):
                    correct_fields += 1
            
            self.confidence_score = correct_fields / total_fields
            self.is_successful = self.confidence_score >= 0.8  # 80%以上认为成功
        
        self.save(update_fields=['is_successful', 'confidence_score'])
    
    def save(self, *args, **kwargs):
        """保存时自动更新关联模式的成功率"""
        super().save(*args, **kwargs)
        
        # 更新关联模式的成功率
        if self.product_code_pattern:
            self.product_code_pattern.update_success_rate()
