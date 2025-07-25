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

# 添加自定义管理工具
class CustomAdminSite(admin.AdminSite):
    """自定义Admin站点，添加数据清理工具"""

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('clear-data-tool/', self.admin_view(self.clear_data_tool_view), name='clear_data_tool'),
            path('sample-import-v3/', self.admin_view(self.sample_import_v3_view), name='sample_import_v3'),
        ]
        return custom_urls + urls

    @method_decorator(staff_member_required)
    def clear_data_tool_view(self, request):
        """数据清理工具视图"""
        context = {
            'title': '产品数据清理工具',
            'site_header': self.site_header,
            'site_title': self.site_title,
            'has_permission': True,
        }
        return render(request, 'admin/clear_data_tool.html', context)

    @method_decorator(staff_member_required)
    def sample_import_v3_view(self, request):
        """样本册导入3.0视图"""
        from django.http import HttpResponseRedirect
        from django.urls import reverse
        # 重定向到ImportTask的样本导入页面
        return HttpResponseRedirect(reverse('admin:products_importtask_sample_import'))

# 使用自定义Admin站点
# admin.site = CustomAdminSite(name='admin')