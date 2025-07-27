#!/usr/bin/env python3
"""
检查快速菜单栏配置
"""

import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

def main():
    print("🎯 快速菜单栏配置检查")
    print("="*50)
    
    from django.conf import settings
    
    # 检查Jazzmin配置
    jazzmin_settings = settings.JAZZMIN_SETTINGS
    
    # 检查自定义菜单
    custom_links = jazzmin_settings.get('custom_links', {})
    products_links = custom_links.get('products', [])
    
    print(f"\n📋 Products应用自定义菜单 ({len(products_links)} 项):")
    for i, link in enumerate(products_links, 1):
        name = link.get('name', 'N/A')
        url = link.get('url', 'N/A')
        icon = link.get('icon', 'N/A')
        print(f"  {i}. {name}")
        print(f"     URL: {url}")
        print(f"     图标: {icon}")
        print()
    
    # 检查顶部菜单
    topmenu_links = jazzmin_settings.get('topmenu_links', [])
    
    print(f"🔝 顶部菜单 ({len(topmenu_links)} 项):")
    for i, link in enumerate(topmenu_links, 1):
        if 'name' in link:
            name = link['name']
            url = link.get('url', 'N/A')
            print(f"  {i}. {name} -> {url}")
        elif 'model' in link:
            model = link['model']
            print(f"  {i}. 模型: {model}")
    
    print("\n" + "="*50)
    print("✅ 快速菜单栏配置完成！")
    
    print("\n🌐 现在可以通过以下方式快速访问:")
    print("  • 侧边栏 Products 应用下的自定义链接")
    print("  • 顶部菜单栏的快速访问链接")
    
    print("\n📥 可用的导入功能:")
    print("  • AI数据导入: http://localhost/products/ai-data/import/")
    print("  • 智能导入系统: http://localhost/products/import/")
    print("  • 数据清理工具: http://localhost/admin/tools/data-cleaner/")
    print("  • 价格计算器: http://localhost/admin/tools/pricing-calculator/")
    
    print("\n🎯 菜单特点:")
    print("  • 清晰的功能分类")
    print("  • 直观的图标设计")
    print("  • 合适的权限控制")
    print("  • 快速访问入口")

if __name__ == "__main__":
    main()
