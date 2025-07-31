"""
增强审核界面URL配置
"""

from django.urls import path
from products.views.enhanced_review_interface import (
    enhanced_review_interface,
    enhanced_review_detail,
    enhanced_submit_review,
    quick_claim_and_start,
    api_enhanced_dashboard_data,
    api_enhanced_ai_analysis
)

app_name = 'enhanced_review'

urlpatterns = [
    # 增强审核界面
    path('enhanced/', enhanced_review_interface, name='enhanced_interface'),
    
    # 增强审核详情
    path('enhanced/<int:review_id>/', enhanced_review_detail, name='enhanced_detail'),
    
    # 增强审核提交
    path('enhanced/<int:review_id>/submit/', enhanced_submit_review, name='enhanced_submit_review'),
    
    # 快速认领并开始
    path('quick-claim-start/', quick_claim_and_start, name='quick_claim_and_start'),
    
    # API接口
    path('api/dashboard-data/', api_enhanced_dashboard_data, name='api_enhanced_dashboard_data'),
    path('api/enhanced-analysis/<int:review_id>/', api_enhanced_ai_analysis, name='api_enhanced_ai_analysis'),
]
