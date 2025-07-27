from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .view_modules.system_status_view import system_status_view, system_status_api

# 创建路由器并注册视图集
router = DefaultRouter()
router.register(r'categories', views.CategoryViewSet, basename='category')
router.register(r'brands', views.BrandViewSet, basename='brand')
router.register(r'attributes', views.AttributeViewSet, basename='attribute')
router.register(r'spus', views.SPUViewSet, basename='spu')
router.register(r'products', views.ProductViewSet, basename='product')
router.register(r'filters', views.FilterViewSet, basename='filter')

app_name = 'products'

urlpatterns = [
    # API 路由 - REST framework路由
    path('', include(router.urls)),
    
    # Ajax API 路由 - 用于Admin界面
    path('ajax/spu/<int:spu_id>/attributes/', views.get_spu_attributes_ajax, name='spu_attributes_ajax'),
    path('ajax/attribute/<int:attribute_id>/values/', views.get_attribute_values_ajax, name='attribute_values_ajax'),
    path('ajax/sku/<int:sku_id>/config/', views.sku_config_ajax, name='sku_config_ajax'),
    
    # Admin专用API路由
    path('admin/attribute/<int:attribute_id>/values/', views.attribute_values_api, name='admin_attribute_values'),
    path('admin/attributes/', views.AttributeAPIView.as_view(), name='admin_attributes'),
    path('admin/category/<int:category_id>/attributes/', views.CategoryAttributesAPIView.as_view(), name='admin_category_attributes'),
    path('admin/clear-cache/', views.clear_attribute_cache, name='admin_clear_cache'),
    
    # 动态价格计算API路由
    path('api/pricing/calculate/', views.calculate_dynamic_price, name='calculate_dynamic_price'),
    
    # 获取SKU信息
    path('api/skus/<int:sku_id>/', views.get_sku_info, name='get_sku_info'),

    # 获取SKU尺寸信息
    path('api/sku/<int:sku_id>/dimensions/', views.get_sku_dimensions, name='get_sku_dimensions'),

    # 获取SPU的加价规则
    path('api/pricing/rules/<int:spu_id>/', views.get_pricing_rules, name='get_pricing_rules'),
    
    # 获取SPU下的SKU列表（管理界面用）
    path('api/sku-by-spu/', views.get_sku_by_spu, name='get_sku_by_spu'),
    
    # 获取SPU的尺寸模板（SKU同步用）
    path('api/spu-dimension-templates/', views.get_spu_dimension_templates, name='get_spu_dimension_templates'),

    # 导入系统3.0 - 统一导入接口
    path('import/', views.import_v3_page, name='import_v3_page'),
    path('import/process/', views.import_v3_process, name='import_v3_process'),
    path('import/template/download/', views.download_v3_template, name='download_v3_template'),



    # 系统状态监控
    path('admin/system-status/', system_status_view, name='system_status'),
    path('admin/system-status-api/', system_status_api, name='system_status_api'),

    # 数据清理工具API
    path('admin/data-summary/', views.get_data_summary_api, name='get_data_summary_api'),
    path('admin/clear-data/', views.clear_product_data_api, name='clear_product_data_api'),

    # 工具页面路由在主项目URLs中定义
]