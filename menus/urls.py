"""
菜单管理应用的URL配置
"""

from django.urls import path
from . import views

app_name = 'menus'

urlpatterns = [
    # 菜单演示页面
    path('demo/', views.menu_demo, name='demo'),

    # Admin集成演示
    path('admin-integration/', views.menu_admin_integration, name='admin_integration'),

    # 缓存状态页面
    path('cache-status/', views.menu_cache_status, name='cache_status'),

    # 权限检查页面
    path('permission-check/', views.menu_permission_check, name='permission_check'),
]
