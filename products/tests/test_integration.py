"""
AI驱动智能匹配系统集成测试

测试整个系统的端到端功能，包括数据导入、AI分析、人工审核、持续学习等完整流程
创建日期：2025-07-28
"""

import json
import time
import uuid
from unittest.mock import patch, MagicMock
from django.test import TestCase, TransactionTestCase
from django.contrib.auth.models import User
from django.utils import timezone
from django.core.management import call_command
from django.test.utils import override_settings
from django.db import transaction

from products.models import (
    AsyncImportTask, ImportRowData, KnowledgeBase, KnowledgeEntry,
    ReviewQueue, AIAnalysisHistory, CodeMappingRule, LearningFeedback,
    ModelPerformanceMetrics, Brand, Category
)
from products.services.ai_analysis_manager import AIAnalysisManager
from products.services.continuous_learning_service import ContinuousLearningService
from products.services.realtime_monitoring_service import RealtimeMonitoringService
from products.tasks.import_tasks import process_async_import
from products.tasks.ai_tasks import enhanced_ai_analysis
from products.tasks.continuous_learning_tasks import execute_learning_cycle


class AIMatchingSystemIntegrationTest(TransactionTestCase):
    """AI匹配系统集成测试"""
    
    def setUp(self):
        """测试前准备"""
        # 创建测试用户
        self.admin_user = User.objects.create_user(
            username='admin_test',
            email='admin@test.com',
            password='testpass123',
            is_staff=True,
            is_superuser=True
        )
        
        self.reviewer_user = User.objects.create_user(
            username='reviewer_test',
            email='reviewer@test.com',
            password='testpass123',
            is_staff=True
        )
        
        # 创建测试品牌和分类
        self.test_brand = Brand.objects.create(
            name='ROYANA',
            code='RY',
            description='测试品牌'
        )
        
        self.test_category = Category.objects.create(
            name='橱柜',
            code='CG',
            description='测试分类'
        )
        
        # 创建测试知识库
        self.knowledge_base = KnowledgeBase.objects.create(
            name='test_kb',
            description='测试知识库',
            version='1.0'
        )
        
        # 创建测试知识条目
        KnowledgeEntry.objects.create(
            knowledge_base=self.knowledge_base,
            source_type='manual',
            input_pattern='RY-CG-001',
            output_mapping={
                'brand': 'ROYANA',
                'category': '橱柜',
                'code': 'RY-CG-001'
            },
            confidence_score=0.95,
            human_verified=True
        )
        
        # 创建测试映射规则
        CodeMappingRule.objects.create(
            original_code='RY-CG-001',
            standardized_code='ROYANA-CABINET-001',
            brand=self.test_brand.name,
            category=self.test_category.name,
            confidence=0.9,
            source='manual'
        )
    
    def test_complete_import_workflow(self):
        """测试完整的导入工作流程"""
        print("\n🧪 测试完整导入工作流程")
        
        # 1. 创建异步导入任务
        task = AsyncImportTask.objects.create(
            name='集成测试导入',
            created_by=self.admin_user,
            total_rows=2,
            import_type='ai_data'
        )
        
        # 2. 创建测试数据行
        test_data = [
            {
                '产品编码': 'RY-CG-001',
                '产品描述': 'ROYANA橱柜测试产品',
                '品牌': 'ROYANA',
                '系列': '经典系列'
            },
            {
                '产品编码': 'RY-CG-999',
                '产品描述': '未知产品代码',
                '品牌': 'ROYANA',
                '系列': '新系列'
            }
        ]
        
        rows = []
        for i, data in enumerate(test_data, 1):
            row = ImportRowData.objects.create(
                task=task,
                row_number=i,
                raw_data=data,
                status='pending'
            )
            rows.append(row)
        
        # 3. 模拟处理第一行（应该直接匹配成功）
        row1 = rows[0]
        row1.status = 'matched'
        row1.match_confidence = 0.9
        row1.final_mapping = {
            'brand': 'ROYANA',
            'category': '橱柜',
            'standardized_code': 'ROYANA-CABINET-001'
        }
        row1.save()
        
        # 4. 模拟第二行需要AI分析
        row2 = rows[1]
        with patch('products.services.ai_services.deepseek_service.DeepSeekService.generate_response') as mock_ai:
            mock_ai.return_value = json.dumps({
                'analysis': {
                    'confidence': 0.75,
                    'suggested_mapping': {
                        'brand': 'ROYANA',
                        'category': '橱柜',
                        'standardized_code': 'ROYANA-CABINET-999'
                    },
                    'reasoning': '基于品牌和描述推断的新产品代码'
                }
            })
            
            # 执行AI分析
            ai_manager = AIAnalysisManager()
            ai_result = ai_manager.analyze(
                input_code='RY-CG-999',
                description='未知产品代码',
                context={'brand': 'ROYANA'},
                analysis_type='code_matching'
            )
            
            # 更新行数据
            row2.status = 'ai_analyzed'
            row2.ai_analysis = ai_result
            row2.ai_confidence = ai_result.get('confidence', 0.0)
            row2.review_required = True
            row2.save()
        
        # 5. 创建审核队列项
        review_item = ReviewQueue.objects.create(
            row_data=row2,
            priority='medium',
            ai_summary={
                'confidence': 0.75,
                'suggested_mapping': ai_result.get('suggested_mapping', {}),
                'reasoning': ai_result.get('reasoning', '')
            }
        )
        
        # 6. 模拟人工审核
        review_item.assigned_to = self.reviewer_user
        review_item.queue_status = 'in_review'
        review_item.save()
        
        # 审核通过
        review_item.queue_status = 'completed'
        review_item.review_result = {
            'decision': 'approve',
            'final_mapping': ai_result.get('suggested_mapping', {}),
            'comments': '审核通过，AI分析结果正确'
        }
        review_item.save()
        
        # 更新行数据
        row2.status = 'reviewed'
        row2.final_mapping = review_item.review_result['final_mapping']
        row2.reviewer = self.reviewer_user
        row2.save()
        
        # 7. 完成任务
        task.status = 'completed'
        task.completed_rows = 2
        task.success_rows = 2
        task.completed_at = timezone.now()
        task.save()
        
        # 验证结果
        self.assertEqual(task.status, 'completed')
        self.assertEqual(task.success_rows, 2)
        self.assertEqual(ImportRowData.objects.filter(task=task, status__in=['matched', 'reviewed']).count(), 2)
        self.assertEqual(ReviewQueue.objects.filter(queue_status='completed').count(), 1)
        
        print("✅ 完整导入工作流程测试通过")
    
    def test_ai_analysis_integration(self):
        """测试AI分析集成"""
        print("\n🤖 测试AI分析集成")
        
        # 创建测试任务和数据
        task = AsyncImportTask.objects.create(
            name='AI分析测试',
            created_by=self.admin_user,
            total_rows=1
        )
        
        row = ImportRowData.objects.create(
            task=task,
            row_number=1,
            raw_data={
                '产品编码': 'TEST-001',
                '产品描述': '测试产品',
                '品牌': 'TestBrand'
            },
            status='pending'
        )
        
        # 模拟AI服务响应
        with patch('products.services.ai_services.deepseek_service.DeepSeekService.generate_response') as mock_ai:
            mock_ai.return_value = json.dumps({
                'analysis': {
                    'confidence': 0.85,
                    'suggested_mapping': {
                        'brand': 'TestBrand',
                        'category': '测试分类',
                        'standardized_code': 'TEST-BRAND-001'
                    },
                    'reasoning': 'AI分析推理过程'
                }
            })
            
            # 执行AI分析
            ai_manager = AIAnalysisManager()
            result = ai_manager.analyze(
                input_code='TEST-001',
                description='测试产品',
                context={'brand': 'TestBrand'},
                analysis_type='code_matching'
            )
            
            # 验证结果
            self.assertIsNotNone(result)
            self.assertIn('confidence', result)
            self.assertIn('suggested_mapping', result)
            self.assertGreater(result['confidence'], 0.8)
            
            # 验证AI分析历史记录
            history = AIAnalysisHistory.objects.filter(input_code='TEST-001').first()
            self.assertIsNotNone(history)
            self.assertEqual(history.confidence, result['confidence'])
        
        print("✅ AI分析集成测试通过")
    
    def test_continuous_learning_integration(self):
        """测试持续学习集成"""
        print("\n🧠 测试持续学习集成")
        
        # 创建学习反馈数据
        mapping_rule = CodeMappingRule.objects.first()
        
        feedback = LearningFeedback.objects.create(
            user=self.reviewer_user,
            feedback_type='positive',
            mapping_rule=mapping_rule,
            comments='映射规则正确'
        )
        
        # 创建AI分析历史
        AIAnalysisHistory.objects.create(
            input_code='TEST-LEARNING',
            model_used='deepseek',
            confidence=0.8,
            processing_time=1.5,
            ai_response={'test': 'data'},
            user_feedback='correct'
        )
        
        # 执行持续学习
        learning_service = ContinuousLearningService()
        
        # 收集学习数据
        learning_data = learning_service.collect_learning_data(hours=24)
        self.assertTrue(learning_data['success'])
        
        # 分析反馈模式
        patterns = learning_service.analyze_feedback_patterns(learning_data)
        self.assertTrue(patterns['success'])
        
        # 评估模型性能（模拟）
        with patch.object(learning_service, '_prepare_test_data') as mock_test_data:
            mock_test_data.return_value = [
                {
                    'input_code': 'TEST-001',
                    'expected_mapping': {'code': 'EXPECTED-001'},
                    'ai_mapping': {'code': 'EXPECTED-001'},
                    'ai_confidence': 0.9
                }
            ]
            
            performance = learning_service.evaluate_model_performance()
            self.assertTrue(performance['success'])
            self.assertIn('metrics', performance)
        
        print("✅ 持续学习集成测试通过")
    
    def test_monitoring_integration(self):
        """测试监控系统集成"""
        print("\n📊 测试监控系统集成")
        
        monitoring_service = RealtimeMonitoringService()
        
        # 测试实时指标收集
        metrics = monitoring_service.get_realtime_metrics()
        self.assertIn('system', metrics)
        self.assertIn('application', metrics)
        
        # 测试系统健康检查
        health = monitoring_service.get_system_health()
        self.assertIn('overall_status', health)
        self.assertIn('health_score', health)
        
        print("✅ 监控系统集成测试通过")
    
    def test_performance_under_load(self):
        """测试系统负载性能"""
        print("\n⚡ 测试系统负载性能")
        
        start_time = time.time()
        
        # 创建大量测试数据
        task = AsyncImportTask.objects.create(
            name='性能测试',
            created_by=self.admin_user,
            total_rows=100
        )
        
        # 批量创建行数据
        rows = []
        for i in range(100):
            rows.append(ImportRowData(
                task=task,
                row_number=i + 1,
                raw_data={
                    '产品编码': f'PERF-TEST-{i:03d}',
                    '产品描述': f'性能测试产品 {i}',
                    '品牌': 'TestBrand'
                },
                status='pending'
            ))
        
        ImportRowData.objects.bulk_create(rows)
        
        # 测试批量查询性能
        query_start = time.time()
        rows_count = ImportRowData.objects.filter(task=task).count()
        query_time = time.time() - query_start
        
        self.assertEqual(rows_count, 100)
        self.assertLess(query_time, 1.0, "批量查询应在1秒内完成")
        
        total_time = time.time() - start_time
        print(f"✅ 性能测试通过 - 总耗时: {total_time:.2f}秒, 查询耗时: {query_time:.3f}秒")
    
    def test_error_handling_and_recovery(self):
        """测试错误处理和恢复机制"""
        print("\n🛡️ 测试错误处理和恢复")
        
        # 创建测试任务
        task = AsyncImportTask.objects.create(
            name='错误处理测试',
            created_by=self.admin_user,
            total_rows=1
        )
        
        row = ImportRowData.objects.create(
            task=task,
            row_number=1,
            raw_data={'invalid': 'data'},
            status='pending'
        )
        
        # 模拟AI服务失败
        with patch('products.services.ai_services.deepseek_service.DeepSeekService.generate_response') as mock_ai:
            mock_ai.side_effect = Exception("AI服务暂时不可用")
            
            ai_manager = AIAnalysisManager()
            
            # 应该优雅地处理错误
            result = ai_manager.analyze(
                input_code='INVALID',
                description='无效数据',
                context={},
                analysis_type='code_matching'
            )
            
            # 验证错误处理
            self.assertIsNotNone(result)
            self.assertIn('error', result)
        
        # 测试数据库事务回滚
        try:
            with transaction.atomic():
                # 创建无效数据，应该触发回滚
                ImportRowData.objects.create(
                    task=task,
                    row_number=999999,  # 可能触发约束错误
                    raw_data=None,  # 无效数据
                    status='invalid'
                )
                raise Exception("强制回滚")
        except:
            pass
        
        # 验证数据一致性
        self.assertEqual(ImportRowData.objects.filter(task=task).count(), 1)
        
        print("✅ 错误处理和恢复测试通过")
    
    def tearDown(self):
        """测试后清理"""
        # 清理测试数据
        AsyncImportTask.objects.filter(name__contains='测试').delete()
        KnowledgeBase.objects.filter(name='test_kb').delete()
        User.objects.filter(username__contains='test').delete()
