"""
产品统计数据的 context processor
按照 Django 官方文档规范为模板提供统计数据
"""

def admin_stats(request):
    """
    为 admin 模板提供统计数据
    按照 Django context processor 官方文档规范
    """
    # 只在 admin 页面提供统计数据
    if not request.path.startswith('/admin/'):
        return {}
    
    try:
        from .models import Category, Brand, SPU, SKU
        
        stats = {
            'category_count': Category.objects.count(),
            'brand_count': Brand.objects.count(),
            'spu_count': SPU.objects.count(),
            'sku_count': SKU.objects.count(),
            'active_sku_count': SKU.objects.filter(status='active').count(),
            'low_stock_count': SKU.objects.filter(stock_quantity__lte=10).count(),
        }
        
        return {'stats': stats}
        
    except Exception as e:
        # 如果数据库未初始化或模型不存在，返回默认值
        return {
            'stats': {
                'category_count': 0,
                'brand_count': 0,
                'spu_count': 0,
                'sku_count': 0,
                'active_sku_count': 0,
                'low_stock_count': 0,
            }
        }
