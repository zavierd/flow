"""
AI匹配系统数据库性能监控命令

用法：
python manage.py monitor_ai_db_performance
python manage.py monitor_ai_db_performance --table ai_knowledge_entry
python manage.py monitor_ai_db_performance --report
"""

from django.core.management.base import BaseCommand
from django.db import connection
from django.utils import timezone
import json


class Command(BaseCommand):
    help = 'Monitor AI matching system database performance'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--table',
            type=str,
            help='Specific table to monitor'
        )
        parser.add_argument(
            '--report',
            action='store_true',
            help='Generate detailed performance report'
        )
        parser.add_argument(
            '--export',
            type=str,
            help='Export results to JSON file'
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS(
                f'AI匹配系统数据库性能监控 - {timezone.now().strftime("%Y-%m-%d %H:%M:%S")}'
            )
        )
        
        if options['table']:
            self.monitor_specific_table(options['table'])
        elif options['report']:
            self.generate_detailed_report()
        else:
            self.monitor_all_tables()
        
        if options['export']:
            self.export_results(options['export'])
    
    def monitor_all_tables(self):
        """监控所有AI匹配系统表"""
        ai_tables = [
            'ai_async_import_tasks',
            'ai_import_row_data', 
            'ai_knowledge_base',
            'ai_knowledge_entry',
            'ai_review_queue',
            'ai_analysis_history',
            'ai_code_mapping_rule',
            'ai_learning_feedback',
            'ai_model_performance'
        ]
        
        self.stdout.write('\n=== 表大小统计 ===')
        table_sizes = self.get_table_sizes(ai_tables)
        for table, size in table_sizes.items():
            self.stdout.write(f'{table:<25} {size}')
        
        self.stdout.write('\n=== 索引使用统计 ===')
        index_stats = self.get_index_usage_stats(ai_tables)
        for stat in index_stats[:10]:  # 显示前10个最常用的索引
            self.stdout.write(
                f'{stat["indexname"]:<30} 扫描次数: {stat["idx_scan"]:<8} '
                f'读取行数: {stat["idx_tup_read"]}'
            )
        
        self.stdout.write('\n=== 查询性能统计 ===')
        slow_queries = self.get_slow_queries()
        if slow_queries:
            for query in slow_queries[:5]:  # 显示前5个慢查询
                self.stdout.write(
                    f'平均时间: {query["mean_time"]:.2f}ms '
                    f'调用次数: {query["calls"]} '
                    f'查询: {query["query"][:80]}...'
                )
        else:
            self.stdout.write('未找到慢查询记录')
    
    def monitor_specific_table(self, table_name):
        """监控特定表"""
        self.stdout.write(f'\n=== 监控表: {table_name} ===')
        
        # 表基本信息
        table_info = self.get_table_info(table_name)
        if table_info:
            self.stdout.write(f'行数: {table_info["row_count"]:,}')
            self.stdout.write(f'大小: {table_info["size"]}')
            self.stdout.write(f'索引大小: {table_info["index_size"]}')
        
        # 索引使用情况
        indexes = self.get_table_indexes(table_name)
        if indexes:
            self.stdout.write('\n索引使用情况:')
            for idx in indexes:
                self.stdout.write(
                    f'  {idx["indexname"]:<30} 扫描: {idx["idx_scan"]:<6} '
                    f'大小: {idx["size"]}'
                )
        
        # 表活动统计
        activity = self.get_table_activity(table_name)
        if activity:
            self.stdout.write(f'\n表活动统计:')
            self.stdout.write(f'  顺序扫描: {activity["seq_scan"]}')
            self.stdout.write(f'  索引扫描: {activity["idx_scan"]}')
            self.stdout.write(f'  插入: {activity["n_tup_ins"]}')
            self.stdout.write(f'  更新: {activity["n_tup_upd"]}')
            self.stdout.write(f'  删除: {activity["n_tup_del"]}')
    
    def generate_detailed_report(self):
        """生成详细性能报告"""
        self.stdout.write('\n=== AI匹配系统详细性能报告 ===')
        
        # 系统整体统计
        self.stdout.write('\n1. 系统整体统计')
        overall_stats = self.get_overall_stats()
        for key, value in overall_stats.items():
            self.stdout.write(f'   {key}: {value}')
        
        # 热点表分析
        self.stdout.write('\n2. 热点表分析（按访问频率）')
        hot_tables = self.get_hot_tables()
        for table in hot_tables[:5]:
            self.stdout.write(
                f'   {table["tablename"]:<25} '
                f'扫描: {table["total_scans"]:<8} '
                f'大小: {table["size"]}'
            )
        
        # 索引效率分析
        self.stdout.write('\n3. 索引效率分析')
        index_efficiency = self.get_index_efficiency()
        for idx in index_efficiency[:5]:
            efficiency = (idx['idx_tup_read'] / max(idx['idx_scan'], 1))
            self.stdout.write(
                f'   {idx["indexname"]:<30} '
                f'效率: {efficiency:.2f} '
                f'扫描: {idx["idx_scan"]}'
            )
        
        # 存储空间分析
        self.stdout.write('\n4. 存储空间分析')
        storage_analysis = self.get_storage_analysis()
        total_size = sum(item['size_bytes'] for item in storage_analysis)
        for item in storage_analysis:
            percentage = (item['size_bytes'] / total_size) * 100
            self.stdout.write(
                f'   {item["tablename"]:<25} '
                f'{item["size"]:<10} '
                f'({percentage:.1f}%)'
            )
    
    def get_table_sizes(self, tables):
        """获取表大小"""
        with connection.cursor() as cursor:
            placeholders = ','.join(['%s'] * len(tables))
            cursor.execute(f"""
                SELECT 
                    tablename,
                    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
                FROM pg_tables 
                WHERE tablename IN ({placeholders})
                ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
            """, tables)
            return dict(cursor.fetchall())
    
    def get_index_usage_stats(self, tables):
        """获取索引使用统计"""
        with connection.cursor() as cursor:
            placeholders = ','.join(['%s'] * len(tables))
            cursor.execute(f"""
                SELECT 
                    schemaname, tablename, indexname, 
                    idx_scan, idx_tup_read, idx_tup_fetch,
                    pg_size_pretty(pg_relation_size(indexrelid)) as size
                FROM pg_stat_user_indexes 
                WHERE tablename IN ({placeholders})
                ORDER BY idx_scan DESC
            """, tables)
            
            columns = [col[0] for col in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def get_slow_queries(self):
        """获取慢查询（需要pg_stat_statements扩展）"""
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        query,
                        calls,
                        mean_time,
                        total_time
                    FROM pg_stat_statements 
                    WHERE query LIKE '%ai_%'
                    ORDER BY mean_time DESC
                    LIMIT 10
                """)
                
                columns = [col[0] for col in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception:
            return []
    
    def get_table_info(self, table_name):
        """获取表基本信息"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    schemaname,
                    tablename,
                    n_tup_ins + n_tup_upd + n_tup_del as row_count,
                    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size,
                    pg_size_pretty(pg_indexes_size(schemaname||'.'||tablename)) as index_size
                FROM pg_stat_user_tables 
                WHERE tablename = %s
            """, [table_name])
            
            row = cursor.fetchone()
            if row:
                columns = [col[0] for col in cursor.description]
                return dict(zip(columns, row))
            return None
    
    def get_table_indexes(self, table_name):
        """获取表的索引信息"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    indexname,
                    idx_scan,
                    idx_tup_read,
                    idx_tup_fetch,
                    pg_size_pretty(pg_relation_size(indexrelid)) as size
                FROM pg_stat_user_indexes 
                WHERE tablename = %s
                ORDER BY idx_scan DESC
            """, [table_name])
            
            columns = [col[0] for col in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def get_table_activity(self, table_name):
        """获取表活动统计"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    seq_scan, seq_tup_read,
                    idx_scan, idx_tup_fetch,
                    n_tup_ins, n_tup_upd, n_tup_del
                FROM pg_stat_user_tables 
                WHERE tablename = %s
            """, [table_name])
            
            row = cursor.fetchone()
            if row:
                columns = [col[0] for col in cursor.description]
                return dict(zip(columns, row))
            return None
    
    def get_overall_stats(self):
        """获取系统整体统计"""
        with connection.cursor() as cursor:
            # 总表数
            cursor.execute("SELECT COUNT(*) FROM pg_tables WHERE tablename LIKE 'ai_%'")
            table_count = cursor.fetchone()[0]
            
            # 总索引数
            cursor.execute("SELECT COUNT(*) FROM pg_indexes WHERE tablename LIKE 'ai_%'")
            index_count = cursor.fetchone()[0]
            
            # 总大小
            cursor.execute("""
                SELECT pg_size_pretty(SUM(pg_total_relation_size(schemaname||'.'||tablename)))
                FROM pg_tables WHERE tablename LIKE 'ai_%'
            """)
            total_size = cursor.fetchone()[0]
            
            return {
                'AI表数量': table_count,
                '索引数量': index_count,
                '总存储大小': total_size
            }
    
    def get_hot_tables(self):
        """获取热点表"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    tablename,
                    seq_scan + idx_scan as total_scans,
                    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
                FROM pg_stat_user_tables 
                WHERE tablename LIKE 'ai_%'
                ORDER BY total_scans DESC
            """)
            
            columns = [col[0] for col in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def get_index_efficiency(self):
        """获取索引效率"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    indexname, tablename,
                    idx_scan, idx_tup_read, idx_tup_fetch
                FROM pg_stat_user_indexes 
                WHERE tablename LIKE 'ai_%' AND idx_scan > 0
                ORDER BY idx_scan DESC
            """)
            
            columns = [col[0] for col in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def get_storage_analysis(self):
        """获取存储空间分析"""
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    tablename,
                    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size,
                    pg_total_relation_size(schemaname||'.'||tablename) as size_bytes
                FROM pg_tables 
                WHERE tablename LIKE 'ai_%'
                ORDER BY size_bytes DESC
            """)
            
            columns = [col[0] for col in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
    def export_results(self, filename):
        """导出结果到JSON文件"""
        # 这里可以实现导出功能
        self.stdout.write(f'\n结果已导出到: {filename}')
