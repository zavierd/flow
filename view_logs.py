#!/usr/bin/env python3
"""
简单的日志查看脚本
"""

import sys
import re

def view_logs(log_file, search_term=None, lines=20):
    """查看日志文件"""
    try:
        with open(log_file, 'r', encoding='utf-8') as f:
            content = f.readlines()
        
        print(f"📋 日志文件: {log_file}")
        print(f"📊 总行数: {len(content)}")
        print("=" * 80)
        
        if search_term:
            # 搜索匹配的行
            matches = []
            for i, line in enumerate(content):
                if search_term.lower() in line.lower():
                    matches.append((i+1, line.strip()))
            
            print(f"🔍 搜索 '{search_term}' 的结果: {len(matches)} 个匹配")
            print("-" * 80)
            
            for line_num, line in matches[-lines:]:  # 显示最后N个匹配
                print(f"{line_num:4d}: {line}")
        else:
            # 显示最后N行
            print(f"📄 最后 {lines} 行:")
            print("-" * 80)
            
            for i, line in enumerate(content[-lines:]):
                line_num = len(content) - lines + i + 1
                print(f"{line_num:4d}: {line.strip()}")
        
        print("=" * 80)
        
    except FileNotFoundError:
        print(f"❌ 文件不存在: {log_file}")
    except Exception as e:
        print(f"❌ 读取文件失败: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python3 view_logs.py <log_file> [search_term] [lines]")
        print("示例:")
        print("  python3 view_logs.py logs/data_processing.log")
        print("  python3 view_logs.py logs/data_processing.log 'RY-001'")
        print("  python3 view_logs.py logs/data_processing.log 'AI分析' 10")
        sys.exit(1)
    
    log_file = sys.argv[1]
    search_term = sys.argv[2] if len(sys.argv) > 2 else None
    lines = int(sys.argv[3]) if len(sys.argv) > 3 else 20
    
    view_logs(log_file, search_term, lines)
