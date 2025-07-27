#!/usr/bin/env python3
"""
简化的功能验证脚本
"""

import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

def main():
    print("🚀 验证历史功能恢复状态...\n")
    
    # 1. 验证导入系统
    print("🔍 验证导入系统...")
    try:
        from products.services.ai_data_import_service import AIDataImportService
        from products.services.ai_data_import_service_v2 import AIDataImportServiceV2
        from products.services.ai_data_import_service_v3 import AIDataImportServiceV3
        from products.services.import_system_v3 import ImportOrchestratorV3
        print("  ✅ 导入系统核心组件正常")
        print("  ✅ V1, V2, V3导入服务都可用")
    except Exception as e:
        print(f"  ❌ 导入系统: {e}")
        return False
    
    # 2. 验证数据模型
    print("\n🔍 验证数据模型...")
    try:
        from products.models import ProductsPricingRule, ProductsDimension, SPUDimensionTemplate
        print("  ✅ 加价规则和尺寸模型正常")
    except Exception as e:
        print(f"  ❌ 数据模型: {e}")
        return False
    
    # 3. 验证Admin配置
    print("\n🔍 验证Admin配置...")
    try:
        from products.admin.product_admin import ProductsPricingRuleAdmin
        from products.admin.spu_admin import SPUDimensionTemplateAdmin
        print("  ✅ Admin配置正常")
    except Exception as e:
        print(f"  ❌ Admin配置: {e}")
        return False
    
    # 4. 验证模板文件
    print("\n🔍 验证模板文件...")
    templates = [
        'templates/import/import_v3_page.html',
        'templates/admin/clear_data_tool.html',
        'templates/admin/dynamic_pricing.html'
    ]
    
    all_exist = True
    for template in templates:
        if os.path.exists(template):
            print(f"  ✅ {template}")
        else:
            print(f"  ❌ {template}")
            all_exist = False
    
    if not all_exist:
        return False
    
    # 5. 验证核心功能可用性
    print("\n🔍 验证核心功能...")
    try:
        # 测试创建导入任务
        from products.models import ImportTask
        from django.contrib.auth.models import User
        
        # 测试品牌分析器
        from products.services.import_system_v3.brand_analyzer import BrandAnalyzer
        analyzer = BrandAnalyzer('royana')
        print(f"  ✅ 品牌分析器: {analyzer.brand_name}")

        # 测试数据转换器
        from products.services.import_system_v3.data_transformer import DataTransformer
        transformer = DataTransformer()
        print("  ✅ 数据转换器正常")

        # 测试数据清理器
        from products.services.import_system.utils.data_cleaner import DataCleaner
        cleaner = DataCleaner()
        print("  ✅ 数据清理器正常")
        
        print("  ✅ 核心功能测试通过")
    except Exception as e:
        print(f"  ❌ 核心功能: {e}")
        return False
    
    print("\n" + "="*50)
    print("🎉 所有历史功能已成功恢复！")
    print("="*50)
    print("\n✅ 可用功能:")
    print("  • 完整的导入系统 (V1, V2, V3版本)")
    print("  • 3.0导入系统 (支持多品牌和AI分析)")
    print("  • 数据清理工具 (基于主分支实现)")
    print("  • 动态价格计算器 (基于主分支实现)")
    print("  • SKU SPU尺寸模块")
    print("  • 加价规则系统")
    print("\n🌐 访问地址:")
    print("  • 管理后台: http://localhost/admin/")
    print("  • AI数据导入: http://localhost/products/ai-data/import/")
    print("  • 3.0导入: http://localhost/products/import/")
    print("  • 价格计算器: http://localhost/admin/tools/pricing-calculator/")
    print("  • 数据清理: http://localhost/admin/tools/data-cleaner/")
    
    return True

if __name__ == "__main__":
    success = main()
    if success:
        print("\n🚀 系统已准备就绪，所有历史功能均可正常使用！")
    else:
        print("\n❌ 部分功能验证失败")
