"""
Products Views 兼容性入口文件
原始views.py已备份为views_original_backup.py
现在使用模块化结构，参考admin模块的优化方式

模块化结构：
- products/views/base.py - 基础配置和工具
- products/views/api_viewsets.py - REST API视图集
- products/views/ajax_views.py - AJAX交互视图
- products/views/import_views.py - 数据导入视图
- products/views/tool_views.py - 工具页面和API
- products/views/template_views.py - 模板下载和其他
"""

# 导入基础配置和工具
from .views.base import *

# 导入API ViewSets (REST Framework)
from .views.api_viewsets import (
    CategoryViewSet, BrandViewSet, AttributeViewSet,
    SPUViewSet, ProductViewSet, FilterViewSet
)

# 导入AJAX视图
from .views.ajax_views import (
    attribute_values_api, clear_attribute_cache, sku_config_ajax,
    get_spu_attributes_ajax, get_attribute_values_ajax, AttributeAPIView,
    CategoryAttributesAPIView
)

# 导入导入相关视图
from .views.import_views import (
    ai_data_import_page, ai_data_import_unified, import_ai_data,
    import_v3_page, import_v3_process, download_v3_template
)

# 导入工具视图
from .views.tool_views import (
    clear_product_data_api, get_data_summary_api, clear_data_tool_view,
    calculate_dynamic_price, get_sku_dimensions, get_sku_info
)

# 导入模板和其他视图
from .views.template_views import (
    download_template, list_templates, download_ai_template,
    debug_paste_view, get_pricing_rules, get_sku_by_spu,
    get_spu_dimension_templates
)

# 导入系统状态视图（从现有模块）
from .view_modules.system_status_view import system_status_view, system_status_api

# 保持日志记录器的兼容性
import logging
logger = logging.getLogger(__name__)
