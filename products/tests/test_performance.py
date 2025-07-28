"""
AI驱动智能匹配系统性能测试

测试系统在高负载下的性能表现，包括并发处理、大数据量处理、响应时间等
创建日期：2025-07-28
"""

import time
import threading
import concurrent.futures
from unittest.mock import patch
from django.test import TestCase, TransactionTestCase
from django.contrib.auth.models import User
from django.utils import timezone
from django.db import connection
from django.test.utils import override_settings

from products.models import (
    AsyncImportTask, ImportRowData, KnowledgeBase, KnowledgeEntry,
    ReviewQueue, AIAnalysisHistory, CodeMappingRule
)
from products.services.ai_analysis_manager import AIAnalysisManager
from products.services.continuous_learning_service import ContinuousLearningService
from products.services.realtime_monitoring_service import RealtimeMonitoringService


class PerformanceTestCase(TransactionTestCase):
    """性能测试基类"""
    
    def setUp(self):
        """测试前准备"""
        self.admin_user = User.objects.create_user(
            username='perf_admin',
            email='admin@perf.com',
            password='testpass123',
            is_staff=True
        )
        
        # 创建测试知识库
        self.knowledge_base = KnowledgeBase.objects.create(
            name='perf_test_kb',
            description='性能测试知识库',
            version='1.0'
        )
    
    def measure_time(self, func, *args, **kwargs):
        """测量函数执行时间"""
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        execution_time = end_time - start_time
        return result, execution_time
    
    def create_test_data(self, count: int):
        """创建测试数据"""
        task = AsyncImportTask.objects.create(
            task_name=f'性能测试_{count}条',
            created_by=self.admin_user,
            total_rows=count
        )
        
        rows = []
        for i in range(count):
            rows.append(ImportRowData(
                task=task,
                row_number=i + 1,
                raw_data={
                    '产品编码': f'PERF-{i:06d}',
                    '产品描述': f'性能测试产品 {i}',
                    '品牌': 'PerfTestBrand',
                    '系列': f'系列{i % 10}'
                },
                status='pending'
            ))
        
        ImportRowData.objects.bulk_create(rows, batch_size=1000)
        return task, rows


class DatabasePerformanceTest(PerformanceTestCase):
    """数据库性能测试"""
    
    def test_bulk_insert_performance(self):
        """测试批量插入性能"""
        print("\n📊 测试批量插入性能")
        
        test_sizes = [100, 1000, 5000, 10000]
        
        for size in test_sizes:
            task, rows = self.measure_time(self.create_test_data, size)
            execution_time = rows  # measure_time返回的第二个值
            
            # 验证数据插入成功
            actual_count = ImportRowData.objects.filter(task=task[0]).count()
            self.assertEqual(actual_count, size)
            
            # 性能要求：每秒至少插入1000条记录
            records_per_second = size / execution_time
            print(f"  {size}条记录插入耗时: {execution_time:.2f}秒, 速度: {records_per_second:.0f}条/秒")
            
            if size <= 1000:
                self.assertLess(execution_time, 2.0, f"插入{size}条记录应在2秒内完成")
            elif size <= 5000:
                self.assertLess(execution_time, 10.0, f"插入{size}条记录应在10秒内完成")
    
    def test_query_performance(self):
        """测试查询性能"""
        print("\n🔍 测试查询性能")
        
        # 创建测试数据
        task, _ = self.create_test_data(5000)
        
        # 测试简单查询
        start_time = time.time()
        count = ImportRowData.objects.filter(task=task).count()
        simple_query_time = time.time() - start_time
        
        self.assertEqual(count, 5000)
        self.assertLess(simple_query_time, 0.5, "简单计数查询应在0.5秒内完成")
        
        # 测试复杂查询
        start_time = time.time()
        results = ImportRowData.objects.filter(
            task=task,
            status='pending'
        ).select_related('task').order_by('row_number')[:100]
        
        # 强制执行查询
        list(results)
        complex_query_time = time.time() - start_time
        
        self.assertLess(complex_query_time, 1.0, "复杂查询应在1秒内完成")
        
        print(f"  简单查询耗时: {simple_query_time:.3f}秒")
        print(f"  复杂查询耗时: {complex_query_time:.3f}秒")
    
    def test_concurrent_database_access(self):
        """测试并发数据库访问"""
        print("\n🔄 测试并发数据库访问")
        
        def create_concurrent_task(thread_id):
            """并发创建任务的函数"""
            task = AsyncImportTask.objects.create(
                task_name=f'并发测试_{thread_id}',
                created_by=self.admin_user,
                total_rows=100
            )
            
            rows = []
            for i in range(100):
                rows.append(ImportRowData(
                    task=task,
                    row_number=i + 1,
                    raw_data={
                        '产品编码': f'CONC-{thread_id}-{i:03d}',
                        '产品描述': f'并发测试产品 {thread_id}-{i}',
                        '品牌': f'Brand{thread_id}'
                    },
                    status='pending'
                ))
            
            ImportRowData.objects.bulk_create(rows)
            return task.id
        
        # 并发执行
        start_time = time.time()
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(create_concurrent_task, i) for i in range(10)]
            task_ids = [future.result() for future in concurrent.futures.as_completed(futures)]
        
        concurrent_time = time.time() - start_time
        
        # 验证结果
        self.assertEqual(len(task_ids), 10)
        total_rows = ImportRowData.objects.filter(task_id__in=task_ids).count()
        self.assertEqual(total_rows, 1000)
        
        self.assertLess(concurrent_time, 10.0, "10个并发任务应在10秒内完成")
        print(f"  10个并发任务耗时: {concurrent_time:.2f}秒")


class AIServicePerformanceTest(PerformanceTestCase):
    """AI服务性能测试"""
    
    def test_ai_analysis_response_time(self):
        """测试AI分析响应时间"""
        print("\n🤖 测试AI分析响应时间")
        
        ai_manager = AIAnalysisManager()
        
        # 模拟AI服务响应
        with patch('products.services.ai_services.deepseek_service.DeepSeekService.generate_response') as mock_ai:
            mock_ai.return_value = '{"analysis": {"confidence": 0.8, "suggested_mapping": {"code": "TEST"}}}'
            
            # 测试单次分析
            start_time = time.time()
            result = ai_manager.analyze(
                input_code='TEST-001',
                description='测试产品',
                context={'brand': 'TestBrand'},
                analysis_type='code_matching'
            )
            single_analysis_time = time.time() - start_time
            
            self.assertIsNotNone(result)
            self.assertLess(single_analysis_time, 2.0, "单次AI分析应在2秒内完成")
            
            # 测试批量分析
            test_codes = [f'BATCH-{i:03d}' for i in range(10)]
            
            start_time = time.time()
            results = []
            for code in test_codes:
                result = ai_manager.analyze(
                    input_code=code,
                    description=f'批量测试产品 {code}',
                    context={'brand': 'BatchBrand'},
                    analysis_type='code_matching'
                )
                results.append(result)
            
            batch_analysis_time = time.time() - start_time
            
            self.assertEqual(len(results), 10)
            self.assertLess(batch_analysis_time, 20.0, "10次AI分析应在20秒内完成")
            
            avg_time = batch_analysis_time / 10
            print(f"  单次分析耗时: {single_analysis_time:.3f}秒")
            print(f"  批量分析平均耗时: {avg_time:.3f}秒")
    
    def test_knowledge_base_retrieval_performance(self):
        """测试知识库检索性能"""
        print("\n📚 测试知识库检索性能")
        
        # 创建大量知识条目
        entries = []
        for i in range(1000):
            entries.append(KnowledgeEntry(
                knowledge_base=self.knowledge_base,
                source_type='performance_test',
                input_pattern=f'PERF-KB-{i:04d}',
                output_mapping={
                    'code': f'STANDARD-{i:04d}',
                    'category': f'Category{i % 10}'
                },
                confidence_score=0.8 + (i % 20) / 100,
                human_verified=i % 5 == 0
            ))
        
        KnowledgeEntry.objects.bulk_create(entries)
        
        # 测试检索性能
        start_time = time.time()
        results = KnowledgeEntry.objects.filter(
            knowledge_base=self.knowledge_base,
            confidence_score__gte=0.8
        ).order_by('-confidence_score')[:50]
        
        # 强制执行查询
        list(results)
        retrieval_time = time.time() - start_time
        
        self.assertLess(retrieval_time, 1.0, "知识库检索应在1秒内完成")
        print(f"  知识库检索耗时: {retrieval_time:.3f}秒")


class MonitoringPerformanceTest(PerformanceTestCase):
    """监控系统性能测试"""
    
    def test_metrics_collection_performance(self):
        """测试指标收集性能"""
        print("\n📊 测试指标收集性能")
        
        monitoring_service = RealtimeMonitoringService()
        
        # 测试实时指标收集
        start_time = time.time()
        metrics = monitoring_service.get_realtime_metrics()
        metrics_time = time.time() - start_time
        
        self.assertIsNotNone(metrics)
        self.assertLess(metrics_time, 5.0, "指标收集应在5秒内完成")
        
        # 测试系统健康检查
        start_time = time.time()
        health = monitoring_service.get_system_health()
        health_time = time.time() - start_time
        
        self.assertIsNotNone(health)
        self.assertLess(health_time, 3.0, "健康检查应在3秒内完成")
        
        print(f"  指标收集耗时: {metrics_time:.3f}秒")
        print(f"  健康检查耗时: {health_time:.3f}秒")
    
    def test_concurrent_monitoring_requests(self):
        """测试并发监控请求"""
        print("\n🔄 测试并发监控请求")
        
        monitoring_service = RealtimeMonitoringService()
        
        def get_metrics():
            """获取指标的函数"""
            return monitoring_service.get_realtime_metrics()
        
        # 并发请求
        start_time = time.time()
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(get_metrics) for _ in range(5)]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]
        
        concurrent_time = time.time() - start_time
        
        # 验证结果
        self.assertEqual(len(results), 5)
        for result in results:
            self.assertIsNotNone(result)
        
        self.assertLess(concurrent_time, 10.0, "5个并发监控请求应在10秒内完成")
        print(f"  5个并发请求耗时: {concurrent_time:.2f}秒")


class LearningPerformanceTest(PerformanceTestCase):
    """学习系统性能测试"""
    
    def test_learning_cycle_performance(self):
        """测试学习周期性能"""
        print("\n🧠 测试学习周期性能")
        
        learning_service = ContinuousLearningService()
        
        # 创建一些测试数据
        for i in range(10):
            AIAnalysisHistory.objects.create(
                input_code=f'LEARN-{i:03d}',
                model_used='test_model',
                confidence=0.8 + (i % 2) * 0.1,
                processing_time=1.0 + i * 0.1,
                ai_response={'test': f'data_{i}'},
                user_feedback='correct' if i % 2 == 0 else 'incorrect'
            )
        
        # 测试数据收集性能
        start_time = time.time()
        learning_data = learning_service.collect_learning_data(hours=24)
        collection_time = time.time() - start_time
        
        self.assertTrue(learning_data['success'])
        self.assertLess(collection_time, 5.0, "学习数据收集应在5秒内完成")
        
        # 测试模式分析性能
        start_time = time.time()
        patterns = learning_service.analyze_feedback_patterns(learning_data)
        analysis_time = time.time() - start_time
        
        self.assertTrue(patterns['success'])
        self.assertLess(analysis_time, 3.0, "模式分析应在3秒内完成")
        
        print(f"  数据收集耗时: {collection_time:.3f}秒")
        print(f"  模式分析耗时: {analysis_time:.3f}秒")


class MemoryUsageTest(PerformanceTestCase):
    """内存使用测试"""
    
    def test_memory_usage_under_load(self):
        """测试负载下的内存使用"""
        print("\n💾 测试内存使用情况")
        
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        # 创建大量数据
        task, _ = self.create_test_data(10000)
        
        # 执行一些操作
        ImportRowData.objects.filter(task=task).update(status='processed')
        
        # 检查内存使用
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory
        
        print(f"  初始内存: {initial_memory:.1f}MB")
        print(f"  最终内存: {final_memory:.1f}MB")
        print(f"  内存增长: {memory_increase:.1f}MB")
        
        # 内存增长不应超过500MB
        self.assertLess(memory_increase, 500, "内存增长应控制在500MB以内")
    
    def tearDown(self):
        """测试后清理"""
        # 清理测试数据
        AsyncImportTask.objects.filter(task_name__contains='性能测试').delete()
        AsyncImportTask.objects.filter(task_name__contains='并发测试').delete()
        KnowledgeBase.objects.filter(name='perf_test_kb').delete()
        AIAnalysisHistory.objects.filter(input_code__startswith='LEARN-').delete()
        User.objects.filter(username='perf_admin').delete()
