"""
查看导入日志的管理命令
用于查看详细的数据处理过程日志
"""

import os
from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = '查看导入过程的详细日志'

    def add_arguments(self, parser):
        parser.add_argument(
            '--log-type',
            type=str,
            choices=['import', 'data_processing', 'all'],
            default='all',
            help='日志类型 (import/data_processing/all)'
        )
        parser.add_argument(
            '--lines',
            type=int,
            default=50,
            help='显示的行数 (默认: 50)'
        )
        parser.add_argument(
            '--follow',
            action='store_true',
            help='实时跟踪日志 (类似 tail -f)'
        )
        parser.add_argument(
            '--search',
            type=str,
            help='搜索特定内容'
        )
        parser.add_argument(
            '--task-id',
            type=str,
            help='过滤特定任务ID的日志'
        )

    def handle(self, *args, **options):
        log_type = options['log_type']
        lines = options['lines']
        follow = options['follow']
        search_term = options['search']
        task_id = options['task_id']

        # 确定日志文件路径
        logs_dir = os.path.join(settings.BASE_DIR, 'logs')
        
        if log_type == 'import' or log_type == 'all':
            import_log = os.path.join(logs_dir, 'import_detail.log')
            if os.path.exists(import_log):
                self.stdout.write(self.style.SUCCESS(f'\n📋 导入详细日志 ({import_log}):'))
                self.stdout.write('=' * 80)
                self._display_log(import_log, lines, search_term, task_id)
        
        if log_type == 'data_processing' or log_type == 'all':
            data_log = os.path.join(logs_dir, 'data_processing.log')
            if os.path.exists(data_log):
                self.stdout.write(self.style.SUCCESS(f'\n📊 数据处理日志 ({data_log}):'))
                self.stdout.write('=' * 80)
                self._display_log(data_log, lines, search_term, task_id)

        if follow:
            self.stdout.write(self.style.WARNING('\n🔄 实时跟踪模式 (按 Ctrl+C 退出)...'))
            self._follow_logs(logs_dir, log_type, search_term, task_id)

    def _display_log(self, log_file, lines, search_term=None, task_id=None):
        """显示日志内容"""
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                log_lines = f.readlines()
            
            # 过滤日志
            filtered_lines = []
            for line in log_lines:
                # 任务ID过滤
                if task_id and task_id not in line:
                    continue
                
                # 搜索词过滤
                if search_term and search_term.lower() not in line.lower():
                    continue
                
                filtered_lines.append(line)
            
            # 显示最后N行
            display_lines = filtered_lines[-lines:] if lines > 0 else filtered_lines
            
            for line in display_lines:
                # 根据日志级别着色
                if 'ERROR' in line or '❌' in line or '💥' in line:
                    self.stdout.write(self.style.ERROR(line.rstrip()))
                elif 'WARNING' in line or '⚠️' in line or '🟡' in line:
                    self.stdout.write(self.style.WARNING(line.rstrip()))
                elif 'SUCCESS' in line or '✅' in line or '🟢' in line:
                    self.stdout.write(self.style.SUCCESS(line.rstrip()))
                elif '🚀' in line or '📋' in line or '🤖' in line:
                    self.stdout.write(self.style.HTTP_INFO(line.rstrip()))
                else:
                    self.stdout.write(line.rstrip())
            
            self.stdout.write(f'\n显示了 {len(display_lines)} 行日志')
            
        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(f'日志文件不存在: {log_file}'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'读取日志文件失败: {e}'))

    def _follow_logs(self, logs_dir, log_type, search_term=None, task_id=None):
        """实时跟踪日志"""
        import time
        import subprocess
        
        try:
            if log_type == 'import':
                log_files = [os.path.join(logs_dir, 'import_detail.log')]
            elif log_type == 'data_processing':
                log_files = [os.path.join(logs_dir, 'data_processing.log')]
            else:
                log_files = [
                    os.path.join(logs_dir, 'import_detail.log'),
                    os.path.join(logs_dir, 'data_processing.log')
                ]
            
            # 使用 tail -f 跟踪日志
            for log_file in log_files:
                if os.path.exists(log_file):
                    self.stdout.write(f'\n🔄 跟踪: {log_file}')
                    
                    # 启动 tail -f 进程
                    process = subprocess.Popen(
                        ['tail', '-f', log_file],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        universal_newlines=True
                    )
                    
                    try:
                        while True:
                            line = process.stdout.readline()
                            if line:
                                # 应用过滤条件
                                if task_id and task_id not in line:
                                    continue
                                if search_term and search_term.lower() not in line.lower():
                                    continue
                                
                                # 着色输出
                                if 'ERROR' in line or '❌' in line:
                                    self.stdout.write(self.style.ERROR(line.rstrip()))
                                elif 'WARNING' in line or '⚠️' in line:
                                    self.stdout.write(self.style.WARNING(line.rstrip()))
                                elif 'SUCCESS' in line or '✅' in line:
                                    self.stdout.write(self.style.SUCCESS(line.rstrip()))
                                else:
                                    self.stdout.write(line.rstrip())
                            else:
                                time.sleep(0.1)
                    except KeyboardInterrupt:
                        process.terminate()
                        break
                        
        except KeyboardInterrupt:
            self.stdout.write(self.style.SUCCESS('\n\n✅ 日志跟踪已停止'))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'\n❌ 跟踪日志失败: {e}'))

    def _get_log_stats(self, log_file):
        """获取日志统计信息"""
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            stats = {
                'total_lines': len(lines),
                'error_count': sum(1 for line in lines if 'ERROR' in line or '❌' in line),
                'warning_count': sum(1 for line in lines if 'WARNING' in line or '⚠️' in line),
                'success_count': sum(1 for line in lines if 'SUCCESS' in line or '✅' in line),
            }
            
            return stats
        except:
            return None
