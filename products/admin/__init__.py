"""
Products Admin模块
将原本臃肿的admin.py文件拆分为多个专门的模块
"""

# 导入基础配置
from .base import *
from .filters import *
from .mixins import *

# 导入各个模型的Admin配置
from .category_admin import CategoryAdmin
from .brand_admin import BrandAdmin
from .attribute_admin import AttributeAdmin, AttributeValueAdmin
from .spu_admin import SPUAdmin, SPUAttributeAdmin, SPUDimensionTemplateAdmin
from .sku_admin import SKUAdmin, SKUAttributeValueAdmin
from .product_admin import ProductImageAdmin, ProductsPricingRuleAdmin, ProductsDimensionAdmin
from .import_admin import ImportTaskAdmin, ImportErrorAdmin, ImportTemplateAdmin
# 导入V3 admin - 已修复依赖问题
from .import_v3_admin import ImportTaskV3Admin

# 自定义 Admin 站点配置
from django.contrib import admin
from django.urls import path
from django.shortcuts import render
from django.contrib.admin.views.decorators import staff_member_required
from django.utils.decorators import method_decorator

admin.site.site_header = '整木定制产品库管理系统'
admin.site.site_title = '产品库管理'
admin.site.index_title = '产品数据管理'

# 添加自定义首页模板上下文
def admin_index_context(request):
    """为admin首页添加自定义上下文"""
    return {
        'custom_links': [
            {
                'title': '🚀 样本册导入3.0',
                'url': '/admin/products/importtask/sample-import/',
                'description': '支持品牌选择和AI智能分析的新一代导入系统',
                'icon': '🚀',
                'category': '数据导入'
            },
            {
                'title': '📋 导入历史',
                'url': '/admin/products/importtask/',
                'description': '查看所有导入任务的历史记录',
                'icon': '📋',
                'category': '数据管理'
            }
        ]
    }

# 按照 Jazzmin 官方文档，不使用自定义 AdminSite
# 所有自定义功能通过 URL 配置和视图实现