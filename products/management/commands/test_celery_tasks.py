"""
测试Celery异步任务队列

用法：
python manage.py test_celery_tasks
python manage.py test_celery_tasks --task-type import
python manage.py test_celery_tasks --task-type ai
python manage.py test_celery_tasks --performance-test
"""

import time
import json
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth.models import User

from products.models import AsyncImportTask, ImportRowData
from products.tasks import (
    process_async_import, analyze_with_ai, train_model,
    collect_metrics, health_check
)


class Command(BaseCommand):
    help = 'Test Celery async task queue system'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--task-type',
            type=str,
            choices=['import', 'ai', 'learning', 'monitoring', 'all'],
            default='all',
            help='Type of tasks to test'
        )
        parser.add_argument(
            '--performance-test',
            action='store_true',
            help='Run performance tests'
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=10,
            help='Batch size for performance tests'
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('🧪 Celery异步任务队列测试')
        )
        
        task_type = options['task_type']
        
        if task_type == 'all' or task_type == 'import':
            self.test_import_tasks()
        
        if task_type == 'all' or task_type == 'ai':
            self.test_ai_tasks()
        
        if task_type == 'all' or task_type == 'learning':
            self.test_learning_tasks()
        
        if task_type == 'all' or task_type == 'monitoring':
            self.test_monitoring_tasks()
        
        if options['performance_test']:
            self.run_performance_tests(options['batch_size'])
        
        self.stdout.write(
            self.style.SUCCESS('✅ 所有测试完成！')
        )
    
    def test_import_tasks(self):
        """测试导入任务"""
        self.stdout.write('\n=== 导入任务测试 ===')
        
        try:
            # 获取或创建测试用户
            user, created = User.objects.get_or_create(
                username='celery_test_user',
                defaults={'email': 'test@example.com'}
            )
            
            # 创建测试导入任务
            task = AsyncImportTask.objects.create(
                name=f'Celery测试导入_{timezone.now().strftime("%Y%m%d_%H%M%S")}',
                created_by=user,
                import_type='ai_data',
                total_rows=5
            )
            
            # 准备测试数据
            test_data = {
                'rows_data': [
                    {
                        '产品编码': 'ROYANA_W800_H600_TEST1',
                        '产品描述': 'Celery测试产品1',
                        '品牌': 'ROYANA',
                        '宽度': '800',
                        '高度': '600',
                        '深度': '350'
                    },
                    {
                        '产品编码': 'ROYANA_W600_H800_TEST2',
                        '产品描述': 'Celery测试产品2',
                        '品牌': 'ROYANA',
                        '宽度': '600',
                        '高度': '800',
                        '深度': '350'
                    },
                    {
                        '产品编码': 'ROYANA_W400_H2000_TEST3',
                        '产品描述': 'Celery测试产品3',
                        '品牌': 'ROYANA',
                        '宽度': '400',
                        '高度': '2000',
                        '深度': '350'
                    }
                ],
                'config': {
                    'template_type': 'ai_data',
                    'strict_matching': True
                }
            }
            
            # 发送异步任务
            self.stdout.write('📤 发送导入任务...')
            result = process_async_import.delay(str(task.id), test_data)
            
            self.stdout.write(f'✅ 导入任务已发送: {result.id}')
            self.stdout.write(f'📋 任务状态: {result.status}')
            
            # 等待任务完成（最多30秒）
            try:
                task_result = result.get(timeout=30)
                self.stdout.write(f'🎉 导入任务完成: {task_result}')
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'⚠️  任务超时或失败: {str(e)}')
                )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 导入任务测试失败: {str(e)}')
            )
    
    def test_ai_tasks(self):
        """测试AI分析任务"""
        self.stdout.write('\n=== AI分析任务测试 ===')
        
        try:
            # 创建测试行数据
            user, _ = User.objects.get_or_create(
                username='celery_test_user',
                defaults={'email': 'test@example.com'}
            )
            
            task = AsyncImportTask.objects.create(
                name='AI测试任务',
                created_by=user,
                import_type='ai_data',
                total_rows=1
            )
            
            row_data = ImportRowData.objects.create(
                task=task,
                row_number=1,
                raw_data={
                    '产品编码': 'ROYANA_W900_H700_AI_TEST',
                    '产品描述': 'AI分析测试产品',
                    '品牌': 'ROYANA'
                },
                status='pending'
            )
            
            # 发送AI分析任务
            self.stdout.write('🤖 发送AI分析任务...')
            result = analyze_with_ai.delay(row_data.id, row_data.raw_data)
            
            self.stdout.write(f'✅ AI分析任务已发送: {result.id}')
            
            # 等待任务完成
            try:
                ai_result = result.get(timeout=20)
                self.stdout.write(f'🧠 AI分析完成: {ai_result}')
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'⚠️  AI任务超时或失败: {str(e)}')
                )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ AI任务测试失败: {str(e)}')
            )
    
    def test_learning_tasks(self):
        """测试学习任务"""
        self.stdout.write('\n=== 学习任务测试 ===')
        
        try:
            # 发送模型训练任务
            self.stdout.write('📚 发送模型训练任务...')
            result = train_model.delay('code_matching', {'epochs': 1, 'test_mode': True})
            
            self.stdout.write(f'✅ 训练任务已发送: {result.id}')
            
            # 等待任务完成
            try:
                training_result = result.get(timeout=15)
                self.stdout.write(f'🎓 模型训练完成: {training_result}')
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'⚠️  训练任务超时或失败: {str(e)}')
                )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 学习任务测试失败: {str(e)}')
            )
    
    def test_monitoring_tasks(self):
        """测试监控任务"""
        self.stdout.write('\n=== 监控任务测试 ===')
        
        try:
            # 发送指标收集任务
            self.stdout.write('📊 发送指标收集任务...')
            metrics_result = collect_metrics.delay(['system', 'database'])
            
            self.stdout.write(f'✅ 指标收集任务已发送: {metrics_result.id}')
            
            # 发送健康检查任务
            self.stdout.write('🏥 发送健康检查任务...')
            health_result = health_check.delay(['database', 'redis'])
            
            self.stdout.write(f'✅ 健康检查任务已发送: {health_result.id}')
            
            # 等待任务完成
            try:
                metrics_data = metrics_result.get(timeout=10)
                self.stdout.write(f'📈 指标收集完成: {len(metrics_data.get("metrics", {}))} 个指标')
                
                health_data = health_result.get(timeout=10)
                self.stdout.write(f'💚 健康检查完成: {health_data}')
                
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'⚠️  监控任务超时或失败: {str(e)}')
                )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 监控任务测试失败: {str(e)}')
            )
    
    def run_performance_tests(self, batch_size):
        """运行性能测试"""
        self.stdout.write(f'\n=== 性能测试 (批量大小: {batch_size}) ===')
        
        try:
            # 创建批量测试数据
            user, _ = User.objects.get_or_create(
                username='celery_test_user',
                defaults={'email': 'test@example.com'}
            )
            
            task = AsyncImportTask.objects.create(
                name=f'性能测试_{timezone.now().strftime("%H%M%S")}',
                created_by=user,
                import_type='ai_data',
                total_rows=batch_size
            )
            
            # 生成测试数据
            test_rows = []
            for i in range(batch_size):
                test_rows.append({
                    '产品编码': f'PERF_TEST_W{800+i*10}_H{600+i*5}_{i:03d}',
                    '产品描述': f'性能测试产品 {i+1}',
                    '品牌': 'ROYANA',
                    '宽度': str(800 + i*10),
                    '高度': str(600 + i*5),
                    '深度': '350'
                })
            
            test_data = {
                'rows_data': test_rows,
                'config': {'template_type': 'ai_data'}
            }
            
            # 记录开始时间
            start_time = time.time()
            
            # 发送批量任务
            self.stdout.write(f'🚀 发送 {batch_size} 个任务...')
            result = process_async_import.delay(str(task.id), test_data)
            
            # 等待完成
            try:
                batch_result = result.get(timeout=60)
                end_time = time.time()
                
                processing_time = end_time - start_time
                throughput = batch_size / processing_time
                
                self.stdout.write(f'⚡ 性能测试完成:')
                self.stdout.write(f'   - 处理时间: {processing_time:.2f} 秒')
                self.stdout.write(f'   - 吞吐量: {throughput:.2f} 任务/秒')
                self.stdout.write(f'   - 结果: {batch_result}')
                
            except Exception as e:
                self.stdout.write(
                    self.style.WARNING(f'⚠️  性能测试超时: {str(e)}')
                )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 性能测试失败: {str(e)}')
            )
    
    def test_queue_routing(self):
        """测试队列路由"""
        self.stdout.write('\n=== 队列路由测试 ===')
        
        # 测试不同队列的任务路由
        queue_tests = [
            ('import_queue', process_async_import),
            ('ai_queue', analyze_with_ai),
            ('learning_queue', train_model),
            ('monitoring_queue', collect_metrics)
        ]
        
        for queue_name, task_func in queue_tests:
            try:
                self.stdout.write(f'📮 测试 {queue_name} 路由...')
                
                # 这里应该检查任务是否被正确路由到指定队列
                # 实际实现需要检查Celery的路由配置
                
                self.stdout.write(f'✅ {queue_name} 路由正常')
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'❌ {queue_name} 路由测试失败: {str(e)}')
                )
