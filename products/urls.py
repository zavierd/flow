from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .views import review_views, monitoring_views, continuous_learning_views, review_ajax_views, enhanced_review_submission
from .view_modules.system_status_view import system_status_view, system_status_api

app_name = 'products'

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

    # 3.0智能导入系统 - 唯一的导入方式
    path('import/', views.import_v3_page, name='import_page'),  # 主导入页面
    path('import/', views.import_v3_page, name='import_v3_page'),  # 保持兼容性
    path('import/process/', views.import_v3_process, name='import_process'),
    path('import/process/', views.import_v3_process, name='import_v3_process'),  # 保持兼容性
    path('import/template/download/', views.download_v3_template, name='download_template'),
    path('import/template/download/', views.download_v3_template, name='download_v3_template'),  # 保持兼容性
    path('import/process-detail/<str:task_id>/', views.get_import_process_detail, name='import_process_detail'),  # 详细过程API

    # 兼容性重定向 - 将旧的导入URL重定向到3.0系统
    path('ai-data/import/', views.ai_data_import_page, name='ai_data_import_page'),
    path('ai-data/import-unified/', views.ai_data_import_unified, name='ai_data_import_unified'),

    # 模板下载API - 前端需要的路由
    path('download-template/', views.download_template, name='download_template_unified'),



    # 系统状态监控
    path('admin/system-status/', system_status_view, name='system_status'),
    path('admin/system-status-api/', system_status_api, name='system_status_api'),

    # 数据清理工具API (旧版)
    path('admin/data-summary/', views.get_data_summary_api, name='get_data_summary_api'),
    path('admin/clear-data/', views.clear_product_data_api, name='clear_product_data_api'),

    # 升级版数据清理工具V2.0
    path('admin/tools/data-cleaner-v2/', views.data_cleaner_v2_page, name='data_cleaner_v2_page'),
    path('admin/tools/data-cleaner-v2/api/', views.clear_data_v2_api, name='clear_data_v2_api'),
    path('admin/tools/data-cleaner-v2/modules/', views.get_modules_api, name='get_modules_api'),
    path('admin/tools/data-cleaner-v2/validate/', views.validate_modules_api, name='validate_modules_api'),
    path('admin/tools/data-cleaner-v2/dependency/', views.get_dependency_info_api, name='get_dependency_info_api'),
    path('admin/tools/data-cleaner-v2/optimize/', views.optimize_database_api, name='optimize_database_api'),

    # 人工审核系统
    path('review/', include(([
        path('', review_views.review_dashboard, name='review_dashboard'),
        path('queue/', review_views.review_queue_list, name='queue_list'),
        path('queue/<int:review_id>/', review_views.review_detail, name='detail'),
        path('queue/<int:review_id>/assign/', review_views.assign_review, name='assign'),
        path('queue/<int:review_id>/start/', review_views.start_review, name='start'),
        path('queue/<int:review_id>/submit/', review_views.submit_review, name='submit'),
        path('api/queue/', review_views.api_review_queue, name='api_queue'),
        path('api/stats/', review_views.api_review_stats, name='api_stats'),
        path('api/queue/<int:review_id>/submit/', review_views.api_submit_review, name='api_submit'),
    ], 'review'), namespace='review')),

    # 审核AJAX接口 - 新的优化审核功能
    path('admin/products/reviewqueue/<int:review_id>/save_suggestions/',
         review_ajax_views.save_suggestions, name='save_suggestions'),
    path('admin/products/reviewqueue/<int:review_id>/reanalyze/',
         review_ajax_views.reanalyze_with_suggestions, name='reanalyze'),
    path('admin/products/reviewqueue/<int:review_id>/submit/',
         review_ajax_views.submit_final_result, name='submit_final_result'),
    path('admin/products/reviewqueue/<int:review_id>/smart_suggestions/',
         review_ajax_views.smart_suggestions, name='smart_suggestions'),
    path('admin/products/reviewqueue/<int:review_id>/save_ai_result/',
         review_ajax_views.save_ai_result, name='save_ai_result'),
    path('admin/products/reviewqueue/<int:review_id>/preview_similar/',
         review_ajax_views.preview_similar_data, name='preview_similar_data'),

    # 增强的审核提交接口
    path('admin/products/review/<int:review_id>/submit_complete/',
         enhanced_review_submission.submit_complete_review, name='submit_complete_review'),
    path('admin/products/review/<int:review_id>/similar_products/',
         enhanced_review_submission.get_similar_products, name='get_similar_products'),
    path('admin/products/review/<int:review_id>/batch_processing/',
         enhanced_review_submission.execute_batch_processing, name='execute_batch_processing'),
    path('admin/products/review/<int:review_id>/preview_batch_changes/',
         enhanced_review_submission.preview_batch_changes, name='preview_batch_changes'),
    path('admin/products/review/<int:review_id>/validate_corrections/',
         enhanced_review_submission.validate_corrections, name='validate_corrections'),

    # 实时监控系统
    path('monitoring/', include([
        path('', monitoring_views.monitoring_dashboard, name='monitoring_dashboard'),
        path('health/', monitoring_views.system_health_page, name='monitoring_health'),
        path('analytics/', monitoring_views.performance_analytics, name='monitoring_analytics'),
        path('alerts/', monitoring_views.alerts_management, name='monitoring_alerts'),
        path('api/metrics/', monitoring_views.api_realtime_metrics, name='monitoring_api_metrics'),
        path('api/health/', monitoring_views.api_system_health, name='monitoring_api_health'),
        path('api/history/', monitoring_views.api_historical_metrics, name='monitoring_api_history'),
        path('api/health-check/', monitoring_views.api_trigger_health_check, name='monitoring_api_health_check'),
        path('api/export/', monitoring_views.api_export_metrics, name='monitoring_api_export'),
        path('api/config/', monitoring_views.api_monitoring_config, name='monitoring_api_config'),
        path('api/thresholds/', monitoring_views.api_update_alert_thresholds, name='monitoring_api_thresholds'),
    ])),

    # 持续学习系统
    path('continuous-learning/', include([
        path('', continuous_learning_views.learning_dashboard, name='continuous_learning_dashboard'),
        path('reports/', continuous_learning_views.learning_reports, name='continuous_learning_reports'),
        path('feedback/', continuous_learning_views.feedback_management, name='continuous_learning_feedback'),
        path('api/status/', continuous_learning_views.api_learning_status, name='continuous_learning_api_status'),
        path('api/execute-cycle/', continuous_learning_views.api_execute_learning_cycle, name='continuous_learning_api_execute'),
        path('api/evaluate/', continuous_learning_views.api_evaluate_performance, name='continuous_learning_api_evaluate'),
        path('api/learning-data/', continuous_learning_views.api_learning_data, name='continuous_learning_api_data'),
        path('api/performance-history/', continuous_learning_views.api_performance_history, name='continuous_learning_api_history'),
        path('api/feedback-analytics/', continuous_learning_views.api_feedback_analytics, name='continuous_learning_api_analytics'),
        path('api/export-report/', continuous_learning_views.api_export_learning_report, name='continuous_learning_api_export'),
    ])),

    # 工具页面路由在主项目URLs中定义
]