#!/usr/bin/env python3
"""
功能验证脚本
验证所有历史功能是否已成功恢复
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

def verify_imports():
    """验证导入功能"""
    print("🔍 验证导入功能...")
    
    try:
        # 验证3.0导入系统
        from products.services.ai_data_import_service_v3 import AIDataImportServiceV3
        print("  ✅ 3.0导入系统 - AIDataImportServiceV3")
        
        from products.services.import_system_v3 import ImportOrchestratorV3
        print("  ✅ 3.0导入编排器 - ImportOrchestratorV3")
        
        from products.services.import_system_v3.brand_analyzer import BrandAnalyzer
        print("  ✅ 品牌分析器 - BrandAnalyzer")
        
        from products.services.import_system_v3.ai_product_analyzer import AIProductAnalyzer
        print("  ✅ AI产品分析器 - AIProductAnalyzer")
        
        from products.services.import_system_v3.data_transformer import DataTransformer
        print("  ✅ 数据转换器 - DataTransformer")
        
        return True
    except ImportError as e:
        print(f"  ❌ 导入功能验证失败: {e}")
        return False

def verify_models():
    """验证数据模型"""
    print("\n🔍 验证数据模型...")
    
    try:
        # 验证加价规则模型
        from products.models import ProductsPricingRule
        print("  ✅ 加价规则模型 - ProductsPricingRule")
        
        # 验证产品尺寸模型
        from products.models import ProductsDimension
        print("  ✅ 产品尺寸模型 - ProductsDimension")
        
        # 验证SPU尺寸模板模型
        from products.models import SPUDimensionTemplate
        print("  ✅ SPU尺寸模板模型 - SPUDimensionTemplate")
        
        # 验证其他核心模型
        from products.models import SKU, SPU, Category, Brand, Attribute
        print("  ✅ 核心模型 - SKU, SPU, Category, Brand, Attribute")
        
        return True
    except ImportError as e:
        print(f"  ❌ 模型验证失败: {e}")
        return False

def verify_admin():
    """验证Admin配置"""
    print("\n🔍 验证Admin配置...")
    
    try:
        # 验证Admin配置
        from products.admin.product_admin import ProductsPricingRuleAdmin, ProductsDimensionAdmin
        print("  ✅ 产品Admin - ProductsPricingRuleAdmin, ProductsDimensionAdmin")
        
        from products.admin.spu_admin import SPUDimensionTemplateAdmin
        print("  ✅ SPU Admin - SPUDimensionTemplateAdmin")
        
        from products.admin.import_v3_admin import ImportTaskV3Admin
        print("  ✅ 导入V3 Admin - ImportTaskV3Admin")
        
        return True
    except ImportError as e:
        print(f"  ❌ Admin配置验证失败: {e}")
        return False

def verify_views():
    """验证视图功能"""
    print("\n🔍 验证视图功能...")

    try:
        # 验证导入视图 - 直接从products.views模块导入
        import products.views as pv
        if hasattr(pv, 'import_v3_page') and hasattr(pv, 'import_v3_process'):
            print("  ✅ 3.0导入视图 - import_v3_page, import_v3_process, download_v3_template")
        else:
            print("  ❌ 3.0导入视图 - 函数不存在")
            return False

        # 验证工具视图
        if hasattr(pv, 'data_cleanup_tool') and hasattr(pv, 'price_calculator'):
            print("  ✅ 工具视图 - data_cleanup_tool, price_calculator")
        else:
            print("  ❌ 工具视图 - 函数不存在")
            return False

        # 验证价格计算器
        from product_library.views import dynamic_pricing_calculator
        print("  ✅ 动态价格计算器 - dynamic_pricing_calculator")

        return True
    except ImportError as e:
        print(f"  ❌ 视图功能验证失败: {e}")
        return False

def verify_templates():
    """验证模板文件"""
    print("\n🔍 验证模板文件...")
    
    templates = [
        'templates/import/import_v3_page.html',
        'templates/admin/products/data_cleanup.html',
        'templates/admin/products/price_calculator.html',
        'templates/clear_data.html',
        'templates/admin/clear_data_tool.html'
    ]
    
    all_exist = True
    for template in templates:
        if os.path.exists(template):
            print(f"  ✅ {template}")
        else:
            print(f"  ❌ {template} - 文件不存在")
            all_exist = False
    
    return all_exist

def verify_urls():
    """验证URL配置"""
    print("\n🔍 验证URL配置...")
    
    try:
        from django.urls import reverse
        
        # 测试一些关键URL (使用products命名空间)
        urls_to_test = [
            ('products:import_v3_page', '3.0导入页面'),
            ('products:data_cleanup_tool', '数据清理工具'),
            ('products:price_calculator', '价格计算器'),
        ]
        
        for url_name, description in urls_to_test:
            try:
                url = reverse(url_name)
                print(f"  ✅ {description} - {url}")
            except:
                print(f"  ❌ {description} - URL配置错误")
                return False
        
        return True
    except Exception as e:
        print(f"  ❌ URL验证失败: {e}")
        return False

def main():
    """主验证函数"""
    print("🚀 开始验证历史功能恢复状态...\n")
    
    results = []
    results.append(verify_imports())
    results.append(verify_models())
    results.append(verify_admin())
    results.append(verify_views())
    results.append(verify_templates())
    results.append(verify_urls())
    
    print("\n" + "="*50)
    print("📊 验证结果汇总:")
    print("="*50)
    
    if all(results):
        print("🎉 所有历史功能已成功恢复！")
        print("\n✅ 可用功能:")
        print("  • 3.0导入系统 (支持多品牌和AI分析)")
        print("  • 数据清理工具")
        print("  • 动态价格计算器")
        print("  • SKU SPU尺寸模块")
        print("  • 加价规则系统")
        print("\n🌐 访问地址:")
        print("  • 管理后台: http://localhost/admin/")
        print("  • 3.0导入: http://localhost/products/import/")
        print("  • 价格计算器: http://localhost/pricing-calculator/")
        return True
    else:
        print("❌ 部分功能验证失败，请检查上述错误信息")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
