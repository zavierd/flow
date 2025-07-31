#!/usr/bin/env python3
"""
清理AI导入系统数据
"""

import os
import sys
import django

# 设置Django环境
sys.path.append('/Users/zavier/Desktop/Flow')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

from products.services.data_cleaner_v2 import DataCleanerV2

def clear_ai_data():
    """清理AI导入系统数据"""
    print("🧹 开始清理AI导入系统数据...")
    
    try:
        cleaner = DataCleanerV2()

        # 清理AI导入系统数据
        ai_modules = ['ai_import', 'ai_review', 'ai_analysis', 'import_system']
        result = cleaner.clear_modules(ai_modules, confirm=True)
        print(f"✅ AI导入系统数据清理完成: {result}")

        print("🎉 所有数据清理完成!")
        
    except Exception as e:
        print(f"❌ 清理过程中出现错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    clear_ai_data()
