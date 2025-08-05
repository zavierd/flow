"""
自定义模板过滤器 - 用于Admin界面的数据处理
"""
import json
from django import template
from django.utils.safestring import mark_safe

register = template.Library()

@register.filter
def format_json(value):
    """
    格式化JSON数据为可读的字符串
    """
    if not value:
        return "{}"
    
    try:
        if isinstance(value, str):
            # 如果是字符串，尝试解析为JSON
            parsed = json.loads(value)
        else:
            # 如果已经是字典或列表，直接使用
            parsed = value
        
        # 格式化为缩进的JSON字符串
        formatted = json.dumps(parsed, indent=2, ensure_ascii=False)
        return formatted
    except (json.JSONDecodeError, TypeError):
        # 如果解析失败，返回原始值
        return str(value) if value else "{}"

@register.filter
def json_pretty(value):
    """
    美化JSON显示
    """
    return format_json(value)

@register.filter
def safe_json(value):
    """
    安全的JSON处理，确保返回有效的JSON字符串
    """
    try:
        if not value:
            return "{}"
        
        if isinstance(value, str):
            # 验证是否为有效JSON
            json.loads(value)
            return value
        else:
            # 转换为JSON字符串
            return json.dumps(value, ensure_ascii=False)
    except (json.JSONDecodeError, TypeError):
        return "{}"

@register.filter
def get_ai_analysis_display(review_obj):
    """
    获取完整的AI分析结果用于编辑器显示
    """
    try:
        # 优先使用row_data.ai_analysis
        if hasattr(review_obj, 'row_data') and review_obj.row_data.ai_analysis:
            ai_analysis = review_obj.row_data.ai_analysis
            return format_json(ai_analysis)
        
        # 备用：使用ai_summary
        if hasattr(review_obj, 'ai_summary') and review_obj.ai_summary:
            return format_json(review_obj.ai_summary)
        
        return "{}"
    except Exception:
        return "{}"
