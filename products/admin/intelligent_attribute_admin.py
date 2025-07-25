"""
智能属性学习管理界面
"""

from django.contrib import admin
from django.utils.html import format_html
from django.urls import path, reverse
from django.http import JsonResponse, HttpResponseRedirect
from django.shortcuts import render
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
import json

from products.models import ImportTask
from products.services.import_system_v3.intelligent_attribute_learner import intelligent_learner
from products.services.import_system_v3.dynamic_mapping_updater import dynamic_updater

class IntelligentAttributeAdmin:
    """智能属性学习管理"""
    
    def __init__(self, admin_site):
        self.admin_site = admin_site
    
    def get_urls(self):
        """获取自定义URL"""
        return [
            path(
                'learning-dashboard/',
                self.admin_site.admin_view(self.learning_dashboard_view),
                name='intelligent_attribute_dashboard'
            ),
            path(
                'learning-statistics/',
                self.admin_site.admin_view(self.learning_statistics_view),
                name='intelligent_attribute_statistics'
            ),
            path(
                'pending-updates/<str:brand_code>/',
                self.admin_site.admin_view(self.pending_updates_view),
                name='intelligent_attribute_pending_updates'
            ),
            path(
                'approve-update/',
                self.admin_site.admin_view(self.approve_update_view),
                name='intelligent_attribute_approve_update'
            ),
            path(
                'backup-history/<str:brand_code>/',
                self.admin_site.admin_view(self.backup_history_view),
                name='intelligent_attribute_backup_history'
            ),
        ]
    
    def learning_dashboard_view(self, request):
        """智能学习仪表板"""
        # 获取学习统计信息
        stats = intelligent_learner.get_learning_statistics()
        
        # 获取各品牌的待处理更新
        brand_updates = {}
        for brand in ['royana', 'novo', 'talos', 'luna', 'hera']:
            updates = intelligent_learner.get_pending_updates_for_brand(brand)
            if updates:
                brand_updates[brand] = len(updates)
        
        context = {
            'title': '智能属性学习仪表板',
            'stats': stats,
            'brand_updates': brand_updates,
            'has_permission': True,
        }
        
        return render(request, 'admin/products/intelligent_attribute/dashboard.html', context)
    
    def learning_statistics_view(self, request):
        """学习统计详情"""
        stats = intelligent_learner.get_learning_statistics()
        
        # 按品牌统计
        brand_stats = {}
        for entry in intelligent_learner.learning_history:
            brand = entry['brand_code']
            if brand not in brand_stats:
                brand_stats[brand] = {
                    'sessions': 0,
                    'total_attributes': 0,
                    'last_activity': None
                }
            
            brand_stats[brand]['sessions'] += 1
            brand_stats[brand]['total_attributes'] += len(entry.get('new_attributes', {}))
            
            if not brand_stats[brand]['last_activity'] or entry['timestamp'] > brand_stats[brand]['last_activity']:
                brand_stats[brand]['last_activity'] = entry['timestamp']
        
        context = {
            'title': '智能学习统计',
            'stats': stats,
            'brand_stats': brand_stats,
            'has_permission': True,
        }
        
        return render(request, 'admin/products/intelligent_attribute/statistics.html', context)
    
    def pending_updates_view(self, request, brand_code):
        """待处理更新列表"""
        updates = intelligent_learner.get_pending_updates_for_brand(brand_code)
        
        context = {
            'title': f'{brand_code.upper()} 品牌待处理更新',
            'brand_code': brand_code,
            'updates': updates,
            'has_permission': True,
        }
        
        return render(request, 'admin/products/intelligent_attribute/pending_updates.html', context)
    
    @csrf_exempt
    def approve_update_view(self, request):
        """批准更新"""
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                brand_code = data.get('brand_code')
                update_id = data.get('update_id')
                
                success = intelligent_learner.approve_attribute_update(brand_code, update_id)
                
                return JsonResponse({
                    'success': success,
                    'message': '更新已批准' if success else '批准失败'
                })
                
            except Exception as e:
                return JsonResponse({
                    'success': False,
                    'message': f'处理失败: {str(e)}'
                })
        
        return JsonResponse({'success': False, 'message': '无效请求'})
    
    def backup_history_view(self, request, brand_code):
        """备份历史"""
        backups = dynamic_updater.get_backup_files(brand_code)
        
        context = {
            'title': f'{brand_code.upper()} 品牌备份历史',
            'brand_code': brand_code,
            'backups': backups,
            'has_permission': True,
        }
        
        return render(request, 'admin/products/intelligent_attribute/backup_history.html', context)

# 创建智能属性管理实例
def register_intelligent_attribute_admin(admin_site):
    """注册智能属性管理到admin站点"""
    intelligent_admin = IntelligentAttributeAdmin(admin_site)
    
    # 添加到admin站点的URL配置中
    admin_site._registry_urls = getattr(admin_site, '_registry_urls', [])
    admin_site._registry_urls.extend(intelligent_admin.get_urls())
    
    return intelligent_admin
