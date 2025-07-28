"""
测试AI匹配系统数据模型

用法：
python manage.py test_ai_models
python manage.py test_ai_models --create-sample-data
python manage.py test_ai_models --performance-test
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from django.db import transaction
import uuid
import json
import time

from products.models import (
    AsyncImportTask, ImportRowData, KnowledgeBase, KnowledgeEntry,
    ReviewQueue, AIAnalysisHistory, CodeMappingRule, LearningFeedback,
    ModelPerformanceMetrics
)


class Command(BaseCommand):
    help = 'Test AI matching system database models'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--create-sample-data',
            action='store_true',
            help='Create sample data for testing'
        )
        parser.add_argument(
            '--performance-test',
            action='store_true',
            help='Run performance tests'
        )
        parser.add_argument(
            '--cleanup',
            action='store_true',
            help='Clean up test data'
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('🧪 AI匹配系统数据模型测试')
        )
        
        if options['cleanup']:
            self.cleanup_test_data()
            return
        
        # 基础模型测试
        self.test_basic_models()
        
        if options['create_sample_data']:
            self.create_sample_data()
        
        if options['performance_test']:
            self.run_performance_tests()
        
        self.stdout.write(
            self.style.SUCCESS('✅ 所有测试完成！')
        )
    
    def test_basic_models(self):
        """测试基础模型创建和查询"""
        self.stdout.write('\n=== 基础模型测试 ===')
        
        # 获取或创建测试用户
        user, created = User.objects.get_or_create(
            username='test_ai_user',
            defaults={'email': 'test@example.com'}
        )
        
        # 1. 测试知识库模型
        kb, created = KnowledgeBase.objects.get_or_create(
            name='test_knowledge_base',
            defaults={
                'description': '测试知识库',
                'version': '1.0'
            }
        )
        self.stdout.write(f'✅ 知识库模型: {kb.name}')
        
        # 2. 测试异步导入任务模型
        task, created = AsyncImportTask.objects.get_or_create(
            name='test_import_task',
            defaults={
                'created_by': user,
                'import_type': 'ai_data',
                'total_rows': 100
            }
        )
        self.stdout.write(f'✅ 异步导入任务: {task.name}')
        
        # 3. 测试知识条目模型
        entry, created = KnowledgeEntry.objects.get_or_create(
            knowledge_base=kb,
            input_pattern='test_pattern',
            defaults={
                'source_type': 'manual_input',
                'output_mapping': {'test': 'mapping'},
                'confidence_score': 0.9
            }
        )
        self.stdout.write(f'✅ 知识条目: {entry.input_pattern}')
        
        # 4. 测试代码映射规则模型
        rule, created = CodeMappingRule.objects.get_or_create(
            original_code='TEST001',
            brand='TEST_BRAND',
            defaults={
                'standardized_code': 'STD_TEST001',
                'category': 'TEST_CATEGORY',
                'confidence': 0.95
            }
        )
        self.stdout.write(f'✅ 代码映射规则: {rule.original_code}')
        
        # 5. 测试导入行数据模型
        row_data, created = ImportRowData.objects.get_or_create(
            task=task,
            row_number=1,
            defaults={
                'raw_data': {'test': 'data'},
                'status': 'pending'
            }
        )
        self.stdout.write(f'✅ 导入行数据: 第{row_data.row_number}行')
        
        # 6. 测试AI分析历史模型
        analysis, created = AIAnalysisHistory.objects.get_or_create(
            input_code='TEST001',
            defaults={
                'model_used': 'gpt-4',
                'prompt_template': 'test prompt',
                'ai_response': {'result': 'test'},
                'confidence': 0.85,
                'processing_time': 1.5,
                'related_row': row_data
            }
        )
        self.stdout.write(f'✅ AI分析历史: {analysis.input_code}')
        
        # 7. 测试模型性能指标
        metrics, created = ModelPerformanceMetrics.objects.get_or_create(
            model_version='test-v1.0',
            knowledge_base_version='1.0',
            defaults={
                'accuracy': 0.92,
                'precision': 0.89,
                'recall': 0.94,
                'f1_score': 0.91,
                'retrieval_accuracy': 0.88,
                'generation_quality': 0.90,
                'context_relevance': 0.87,
                'test_dataset_size': 1000
            }
        )
        self.stdout.write(f'✅ 模型性能指标: {metrics.model_version}')
        
        self.stdout.write(self.style.SUCCESS('🎉 基础模型测试完成'))
    
    def create_sample_data(self):
        """创建示例数据"""
        self.stdout.write('\n=== 创建示例数据 ===')
        
        user = User.objects.get(username='test_ai_user')
        
        # 创建知识库和条目
        kb = KnowledgeBase.objects.get(name='test_knowledge_base')
        
        sample_entries = [
            {
                'input_pattern': 'ROYANA_W600_H800_D350',
                'output_mapping': {
                    'width': 600,
                    'height': 800,
                    'depth': 350,
                    'category': '吊柜'
                },
                'confidence_score': 0.95,
                'usage_count': 25
            },
            {
                'input_pattern': 'ROYANA_W800_H600_D350',
                'output_mapping': {
                    'width': 800,
                    'height': 600,
                    'depth': 350,
                    'category': '地柜'
                },
                'confidence_score': 0.92,
                'usage_count': 18
            },
            {
                'input_pattern': 'ROYANA_W400_H2000_D350',
                'output_mapping': {
                    'width': 400,
                    'height': 2000,
                    'depth': 350,
                    'category': '高柜'
                },
                'confidence_score': 0.88,
                'usage_count': 12
            }
        ]
        
        for entry_data in sample_entries:
            KnowledgeEntry.objects.get_or_create(
                knowledge_base=kb,
                input_pattern=entry_data['input_pattern'],
                defaults={
                    'source_type': 'ai_analysis',
                    'output_mapping': entry_data['output_mapping'],
                    'confidence_score': entry_data['confidence_score'],
                    'usage_count': entry_data['usage_count'],
                    'human_verified': True
                }
            )
        
        self.stdout.write(f'✅ 创建了 {len(sample_entries)} 个知识条目')
        
        # 创建代码映射规则
        sample_rules = [
            ('ROYANA_W600', 'STD_W600', 'ROYANA', '吊柜', 0.95),
            ('ROYANA_W800', 'STD_W800', 'ROYANA', '地柜', 0.92),
            ('ROYANA_W400', 'STD_W400', 'ROYANA', '高柜', 0.88),
        ]
        
        for original, standard, brand, category, confidence in sample_rules:
            CodeMappingRule.objects.get_or_create(
                original_code=original,
                brand=brand,
                defaults={
                    'standardized_code': standard,
                    'category': category,
                    'confidence': confidence,
                    'source': 'ai',
                    'usage_count': 10
                }
            )
        
        self.stdout.write(f'✅ 创建了 {len(sample_rules)} 个映射规则')
        
        # 创建导入任务和行数据
        task = AsyncImportTask.objects.create(
            name=f'示例导入任务_{timezone.now().strftime("%Y%m%d_%H%M%S")}',
            created_by=user,
            import_type='ai_data',
            total_rows=50,
            status='processing'
        )
        
        # 创建一些行数据
        for i in range(1, 11):
            ImportRowData.objects.create(
                task=task,
                row_number=i,
                raw_data={
                    'code': f'ROYANA_W{600 + i*50}',
                    'description': f'测试产品 {i}',
                    'width': 600 + i*50,
                    'height': 800,
                    'depth': 350
                },
                status='ai_analyzed' if i <= 5 else 'pending',
                ai_confidence=0.8 + (i * 0.02)
            )
        
        self.stdout.write(f'✅ 创建了导入任务和 10 行数据')
        
        self.stdout.write(self.style.SUCCESS('🎉 示例数据创建完成'))
    
    def run_performance_tests(self):
        """运行性能测试"""
        self.stdout.write('\n=== 性能测试 ===')
        
        # 测试批量插入性能
        start_time = time.time()
        
        with transaction.atomic():
            kb = KnowledgeBase.objects.get(name='test_knowledge_base')
            entries = []
            for i in range(1000):
                entries.append(KnowledgeEntry(
                    knowledge_base=kb,
                    source_type='performance_test',
                    input_pattern=f'PERF_TEST_{i}',
                    output_mapping={'test': i},
                    confidence_score=0.5 + (i % 50) / 100
                ))
            
            KnowledgeEntry.objects.bulk_create(entries, batch_size=100)
        
        insert_time = time.time() - start_time
        self.stdout.write(f'✅ 批量插入1000条记录耗时: {insert_time:.2f}秒')
        
        # 测试查询性能
        start_time = time.time()
        
        # 复杂查询测试
        results = KnowledgeEntry.objects.filter(
            knowledge_base__name='test_knowledge_base',
            confidence_score__gte=0.8,
            human_verified=True
        ).select_related('knowledge_base').order_by('-usage_count')[:10]
        
        list(results)  # 强制执行查询
        query_time = time.time() - start_time
        self.stdout.write(f'✅ 复杂查询耗时: {query_time:.3f}秒')
        
        # 清理测试数据
        KnowledgeEntry.objects.filter(source_type='performance_test').delete()
        
        self.stdout.write(self.style.SUCCESS('🎉 性能测试完成'))
    
    def cleanup_test_data(self):
        """清理测试数据"""
        self.stdout.write('\n=== 清理测试数据 ===')
        
        # 删除测试数据
        AsyncImportTask.objects.filter(name__contains='test').delete()
        KnowledgeBase.objects.filter(name__contains='test').delete()
        CodeMappingRule.objects.filter(brand='TEST_BRAND').delete()
        User.objects.filter(username='test_ai_user').delete()
        
        self.stdout.write(self.style.SUCCESS('✅ 测试数据清理完成'))
