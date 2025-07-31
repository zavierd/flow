"""
Products Views 模块
将原本臃肿的views.py文件拆分为多个专门的模块
参考admin模块的优化方式进行模块化重构
"""

# 导入基础配置和工具
from .base import *

# 导入API ViewSets (REST Framework)
from .api_viewsets import (
    CategoryViewSet, BrandViewSet, AttributeViewSet,
    SPUViewSet, ProductViewSet, FilterViewSet
)

# 导入AJAX视图
from .ajax_views import (
    attribute_values_api, clear_attribute_cache, sku_config_ajax,
    get_spu_attributes_ajax, get_attribute_values_ajax, AttributeAPIView
)

# 导入3.0智能导入系统和AI数据导入
from .import_views import (
    import_v3_page, import_v3_process, download_v3_template,
    ai_data_import_page, ai_data_import_unified, import_ai_data,
    get_import_process_detail
)

# 导入工具视图
from .tool_views import (
    clear_product_data_api, get_data_summary_api, clear_data_tool_view,
    calculate_dynamic_price, get_sku_dimensions, get_sku_info
)

# 导入升级版数据清理工具视图
from .data_cleaner_v2_views import (
    data_cleaner_v2_page, clear_data_v2_api, get_modules_api,
    validate_modules_api, get_dependency_info_api, optimize_database_api
)

# 导入模板和其他视图
from .template_views import (
    download_template, list_templates, download_ai_template,
    debug_paste_view, get_pricing_rules, get_sku_by_spu,
    get_spu_dimension_templates
)

# 导入系统状态视图（从现有模块）
from products.view_modules.system_status_view import system_status_view, system_status_api

# ============================================================================
# 向后兼容性支持
# ============================================================================

# 为了保持向后兼容性，这里列出所有导出的视图函数和类
__all__ = [
    # 基础工具
    'dev_cache_page', 'get_cache', 'set_cache',
    'get_client_ip', 'safe_json_response', 'validate_required_fields',
    'ajax_required', 'json_required',
    'BaseAPIView', 'BaseViewSet',
    
    # API ViewSets
    'CategoryViewSet', 'BrandViewSet', 'AttributeViewSet',
    'SPUViewSet', 'ProductViewSet', 'FilterViewSet',
    
    # AJAX Views
    'attribute_values_api', 'clear_attribute_cache', 'sku_config_ajax',
    'get_spu_attributes_ajax', 'get_attribute_values_ajax', 'AttributeAPIView',
    
    # 3.0智能导入系统（唯一的导入方式）
    'import_v3_page', 'import_v3_process', 'download_v3_template',
    'ai_data_import_page', 'ai_data_import_unified',  # 兼容性重定向
    'get_import_process_detail',  # 详细过程API
    
    # Tool Views
    'clear_product_data_api', 'get_data_summary_api', 'clear_data_tool_view',
    'calculate_dynamic_price', 'get_sku_dimensions', 'get_sku_info',

    # 升级版数据清理工具V2.0
    'data_cleaner_v2_page', 'clear_data_v2_api', 'get_modules_api',
    'validate_modules_api', 'get_dependency_info_api', 'optimize_database_api',
    
    # Template Views
    'download_template', 'list_templates', 'download_ai_template',
    'debug_paste_view', 'get_pricing_rules', 'get_sku_by_spu',
    'get_spu_dimension_templates',
    
    # System Views
    'system_status_view', 'system_status_api',
]

# ============================================================================
# 模块化说明
# ============================================================================

"""
模块化结构说明：

1. base.py - 基础配置和工具函数
   - 通用导入和配置
   - 缓存工具函数
   - 通用装饰器
   - 基础视图类

2. api_viewsets.py - REST Framework API视图集
   - CategoryViewSet - 分类API
   - BrandViewSet - 品牌API
   - AttributeViewSet - 属性API
   - SPUViewSet - SPU API
   - ProductViewSet - 产品(SKU) API
   - FilterViewSet - 筛选器API

3. ajax_views.py - AJAX交互视图
   - 属性值获取
   - 缓存清理
   - SKU配置获取
   - SPU属性获取

4. import_views.py - 数据导入视图
   - AI数据导入
   - 3.0导入系统
   - 导入页面渲染

5. tool_views.py - 工具页面和API
   - 数据清理工具
   - 动态价格计算
   - SKU信息获取

6. template_views.py - 模板下载和其他
   - 模板下载
   - 模板列表
   - 尺寸模板获取

优势：
- 单一职责：每个模块负责特定功能
- 易于维护：功能分离，便于定位和修改
- 可扩展性：新功能可以独立添加到相应模块
- 向后兼容：保持原有的导入接口
- 清晰结构：参考admin模块的成功经验

使用方式：
- 直接导入：from products.views import CategoryViewSet
- 模块导入：from products.views.api_viewsets import CategoryViewSet
- 兼容导入：import products.views as views (保持原有方式)
"""
