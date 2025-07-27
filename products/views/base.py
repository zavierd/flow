"""
Products Views 基础配置
包含通用的导入、装饰器和工具函数
"""

from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_GET, require_POST
from django.contrib.admin.views.decorators import staff_member_required
from django.core.cache import cache
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django.conf import settings
from django.db.models import Q, Min, Max, Count, Prefetch
from django.utils import timezone
from decimal import Decimal
import json
import logging
import os

# Django REST Framework imports
from rest_framework import viewsets, filters, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django_filters.rest_framework import DjangoFilterBackend

# 模型导入
from products.models import (
    Category, Brand, Attribute, AttributeValue, SPU, SKU, SPUAttribute,
    ProductsPricingRule, ProductsDimension, SPUDimensionTemplate,
    ImportTask, ImportTemplate, ImportError, SKUAttributeValue, ProductImage
)

# 序列化器导入
from products.serializers import (
    CategorySerializer, BrandSerializer, AttributeSerializer,
    SPUSerializer, SKUListSerializer, SKUDetailSerializer, FilterSerializer
)

logger = logging.getLogger(__name__)

# ============================================================================
# 缓存工具函数
# ============================================================================

def dev_cache_page(timeout):
    """开发环境缓存装饰器 - 禁用所有页面缓存"""
    def decorator(func):
        return func  # 直接返回原函数，不缓存
    return decorator

def get_cache(key, default=None):
    """开发环境禁用缓存的get方法"""
    return default  # 直接返回默认值，不从缓存读取

def set_cache(key, value, timeout):
    """开发环境禁用缓存的set方法"""
    pass  # 不执行任何缓存操作

# ============================================================================
# 通用工具函数
# ============================================================================

def get_client_ip(request):
    """获取客户端IP地址"""
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

def safe_json_response(data, status_code=200):
    """安全的JSON响应"""
    try:
        return JsonResponse(data, status=status_code, json_dumps_params={'ensure_ascii': False})
    except Exception as e:
        logger.error(f"JSON响应错误: {e}")
        return JsonResponse({'error': '响应格式错误'}, status=500)

def validate_required_fields(data, required_fields):
    """验证必需字段"""
    missing_fields = []
    for field in required_fields:
        if field not in data or not data[field]:
            missing_fields.append(field)
    
    if missing_fields:
        return False, f"缺少必需字段: {', '.join(missing_fields)}"
    return True, None

# ============================================================================
# 通用装饰器
# ============================================================================

def ajax_required(view_func):
    """要求AJAX请求的装饰器"""
    def wrapper(request, *args, **kwargs):
        if not request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'error': '仅支持AJAX请求'}, status=400)
        return view_func(request, *args, **kwargs)
    return wrapper

def json_required(view_func):
    """要求JSON数据的装饰器"""
    def wrapper(request, *args, **kwargs):
        if request.content_type != 'application/json':
            return JsonResponse({'error': '请求必须是JSON格式'}, status=400)
        try:
            request.json = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'JSON格式错误'}, status=400)
        return view_func(request, *args, **kwargs)
    return wrapper

# ============================================================================
# 基础视图类
# ============================================================================

class BaseAPIView(View):
    """基础API视图类"""
    
    def dispatch(self, request, *args, **kwargs):
        """统一的请求分发处理"""
        try:
            return super().dispatch(request, *args, **kwargs)
        except Exception as e:
            logger.error(f"API请求错误: {e}")
            return JsonResponse({'error': '服务器内部错误'}, status=500)
    
    def get_json_data(self, request):
        """获取JSON数据"""
        try:
            return json.loads(request.body)
        except json.JSONDecodeError:
            return None

class BaseViewSet(viewsets.ReadOnlyModelViewSet):
    """基础ViewSet类"""

    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]

    def get_queryset(self):
        """获取查询集，子类可以重写"""
        return self.queryset

    def handle_exception(self, exc):
        """统一异常处理"""
        logger.error(f"ViewSet错误: {exc}")
        return super().handle_exception(exc)


# ============================================================================
# 导出列表 - 确保所有需要的组件都能被正确导入
# ============================================================================

__all__ = [
    # Django基础组件
    'render', 'get_object_or_404', 'JsonResponse', 'View',
    'csrf_exempt', 'require_http_methods', 'require_GET', 'require_POST',
    'staff_member_required', 'cache', 'method_decorator', 'cache_page',
    'settings', 'Q', 'Min', 'Max', 'Count', 'Prefetch', 'timezone',
    'Decimal', 'json', 'logging', 'os',

    # REST Framework组件
    'viewsets', 'filters', 'status', 'action', 'api_view', 'permission_classes',
    'Response', 'IsAuthenticated', 'AllowAny', 'DjangoFilterBackend',

    # 模型
    'Category', 'Brand', 'Attribute', 'AttributeValue', 'SPU', 'SKU', 'SPUAttribute',
    'ProductsPricingRule', 'ProductsDimension', 'SPUDimensionTemplate',
    'ImportTask', 'ImportTemplate', 'ImportError', 'SKUAttributeValue', 'ProductImage',

    # 序列化器
    'CategorySerializer', 'BrandSerializer', 'AttributeSerializer',
    'SPUSerializer', 'SKUListSerializer', 'SKUDetailSerializer', 'FilterSerializer',

    # 工具函数
    'dev_cache_page', 'get_cache', 'set_cache', 'get_client_ip',
    'safe_json_response', 'validate_required_fields',

    # 装饰器
    'ajax_required', 'json_required',

    # 基础类
    'BaseAPIView', 'BaseViewSet',

    # 日志记录器
    'logger',
]
