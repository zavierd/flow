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
# 只保留V3版本的导入管理，删除旧版本
from .import_v3_admin import ImportTaskV3Admin
# 导入AI匹配系统Admin配置
from .ai_matching_admin import (
    AsyncImportTaskAdmin, ImportRowDataAdmin, ReviewQueueAdmin,
    CodeMappingRuleAdmin, KnowledgeBaseAdmin, KnowledgeEntryAdmin,
    AIAnalysisHistoryAdmin, LearningFeedbackAdmin, ModelPerformanceMetricsAdmin,
    DimensionExtractionRuleAdmin, BrandMappingRuleAdmin
)

# 自定义 Admin 站点配置
from django.contrib import admin
from django.urls import path
from django.shortcuts import render
from django.contrib.admin.views.decorators import staff_member_required
from django.utils.decorators import method_decorator

# ⚠️ 注意：项目使用SimpleUI主题，所有站点配置通过SIMPLEUI_SETTINGS管理
# 不要在这里设置admin.site.site_header等配置，会与SimpleUI冲突
#
# 原来的配置（已移除以避免冲突）：
# admin.site.site_header = '整木定制产品库管理系统'
# admin.site.site_title = '产品库管理'
# admin.site.index_title = '产品数据管理'
#
# 现在所有站点信息通过 settings.py 中的 SIMPLEUI_* 配置

# 按照 SimpleUI 官方文档，不使用自定义 AdminSite
# 所有自定义功能通过 URL 配置和视图实现