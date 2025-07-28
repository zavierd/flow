"""
AI分析服务管理命令

用法：
python manage.py manage_ai_analysis --test
python manage.py manage_ai_analysis --batch-test
python manage.py manage_ai_analysis --health-check
python manage.py manage_ai_analysis --stats
"""

import json
from django.core.management.base import BaseCommand
from django.utils import timezone

from products.services.ai_analysis_manager import AIAnalysisManager
from products.services.ai_analysis_service import AIAnalysisService


class Command(BaseCommand):
    help = 'Manage AI analysis services'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--test',
            action='store_true',
            help='Test AI analysis with sample data'
        )
        parser.add_argument(
            '--batch-test',
            action='store_true',
            help='Test batch AI analysis'
        )
        parser.add_argument(
            '--health-check',
            action='store_true',
            help='Perform health check on all AI services'
        )
        parser.add_argument(
            '--stats',
            action='store_true',
            help='Show AI analysis statistics'
        )
        parser.add_argument(
            '--benchmark',
            action='store_true',
            help='Run performance benchmark'
        )
        parser.add_argument(
            '--service',
            type=str,
            help='Specify service to use for testing'
        )
        parser.add_argument(
            '--count',
            type=int,
            default=5,
            help='Number of test items for batch testing'
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('🤖 AI分析服务管理')
        )
        
        if options['test']:
            self.test_ai_analysis(options.get('service'))
        
        elif options['batch_test']:
            self.test_batch_analysis(options['count'])
        
        elif options['health_check']:
            self.health_check_services()
        
        elif options['stats']:
            self.show_statistics()
        
        elif options['benchmark']:
            self.run_benchmark()
        
        else:
            self.show_help()
    
    def test_ai_analysis(self, preferred_service: str = None):
        """测试AI分析"""
        self.stdout.write('\n=== AI分析测试 ===')
        
        # 测试数据
        test_cases = [
            {
                'code': 'ROYANA_W800_H600_D350_TEST',
                'description': 'ROYANA品牌地柜，宽800高600深350',
                'context': {'brand': 'ROYANA', 'test': True}
            },
            {
                'code': 'NOVO_W600_H800_D350_TEST',
                'description': 'NOVO品牌吊柜，宽600高800深350',
                'context': {'brand': 'NOVO', 'test': True}
            },
            {
                'code': 'UNKNOWN_W400_H2000_D350',
                'description': '未知品牌高柜',
                'context': {'test': True}
            }
        ]
        
        manager = AIAnalysisManager()
        
        for i, test_case in enumerate(test_cases, 1):
            self.stdout.write(f'\n📋 测试案例 {i}:')
            self.stdout.write(f'  输入代码: {test_case["code"]}')
            self.stdout.write(f'  描述: {test_case["description"]}')
            
            try:
                result = manager.analyze(
                    input_code=test_case['code'],
                    description=test_case['description'],
                    context=test_case['context'],
                    preferred_service=preferred_service
                )
                
                if result['success']:
                    self.stdout.write(
                        self.style.SUCCESS(f'  ✅ 分析成功')
                    )
                    self.stdout.write(f'  服务: {result.get("service_used", "未知")}')
                    self.stdout.write(f'  置信度: {result.get("confidence", 0):.3f}')
                    self.stdout.write(f'  处理时间: {result.get("processing_time", 0):.3f}秒')
                    
                    mapping = result.get('suggested_mapping', {})
                    self.stdout.write(f'  标准化代码: {mapping.get("standardized_code", "未知")}')
                    self.stdout.write(f'  分类: {mapping.get("category", "未知")}')
                    self.stdout.write(f'  品牌: {mapping.get("brand", "未知")}')
                    
                    if result.get('reasoning'):
                        self.stdout.write(f'  推理: {result["reasoning"][:100]}...')
                    
                else:
                    self.stdout.write(
                        self.style.ERROR(f'  ❌ 分析失败: {result.get("error", "未知错误")}')
                    )
                    
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'  ❌ 测试异常: {str(e)}')
                )
    
    def test_batch_analysis(self, count: int):
        """测试批量分析"""
        self.stdout.write(f'\n=== 批量AI分析测试 (数量: {count}) ===')
        
        # 生成测试数据
        test_items = []
        for i in range(count):
            test_items.append({
                'code': f'BATCH_TEST_W{800+i*50}_H{600+i*20}_D350_{i:03d}',
                'description': f'批量测试产品 {i+1}',
                'context': {'batch_test': True, 'index': i}
            })
        
        manager = AIAnalysisManager()
        
        self.stdout.write(f'🚀 开始批量分析 {len(test_items)} 个项目...')
        
        start_time = timezone.now()
        
        try:
            results = manager.batch_analyze(
                items=test_items,
                analysis_type='code_matching',
                parallel=True
            )
            
            end_time = timezone.now()
            total_time = (end_time - start_time).total_seconds()
            
            # 统计结果
            successful = sum(1 for r in results if r.get('success'))
            failed = len(results) - successful
            
            avg_confidence = sum(r.get('confidence', 0) for r in results if r.get('success')) / max(successful, 1)
            
            # 服务使用统计
            service_usage = {}
            for result in results:
                service = result.get('service_used', '未知')
                service_usage[service] = service_usage.get(service, 0) + 1
            
            self.stdout.write(
                self.style.SUCCESS(f'✅ 批量分析完成！')
            )
            self.stdout.write(f'📊 总耗时: {total_time:.2f}秒')
            self.stdout.write(f'📈 吞吐量: {len(results)/total_time:.2f} 项目/秒')
            self.stdout.write(f'✅ 成功: {successful} 个')
            self.stdout.write(f'❌ 失败: {failed} 个')
            self.stdout.write(f'⭐ 平均置信度: {avg_confidence:.3f}')
            
            self.stdout.write('\n🔧 服务使用统计:')
            for service, count in service_usage.items():
                self.stdout.write(f'  - {service}: {count} 个')
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 批量分析失败: {str(e)}')
            )
    
    def health_check_services(self):
        """健康检查所有服务"""
        self.stdout.write('\n=== AI服务健康检查 ===')
        
        manager = AIAnalysisManager()
        
        try:
            # 获取服务状态
            service_status = manager.get_service_status()
            
            self.stdout.write('\n📊 服务状态:')
            for service_name, status in service_status.items():
                status_icon = '✅' if status['status'] == 'active' else '❌'
                self.stdout.write(f'  {status_icon} {service_name}:')
                self.stdout.write(f'    状态: {status["status"]}')
                self.stdout.write(f'    当前负载: {status["current_load"]}/{status["max_concurrent"]}')
                self.stdout.write(f'    优先级: {status["priority"]}')
                
                if status.get('error'):
                    self.stdout.write(f'    错误: {status["error"]}')
            
            # 执行健康检查
            self.stdout.write('\n🏥 执行健康检查...')
            health_results = manager.health_check()
            
            healthy_count = 0
            for service_name, health in health_results.items():
                if health['healthy']:
                    healthy_count += 1
                    self.stdout.write(
                        self.style.SUCCESS(f'  ✅ {service_name}: 健康 (响应时间: {health.get("response_time", 0):.3f}秒)')
                    )
                else:
                    self.stdout.write(
                        self.style.ERROR(f'  ❌ {service_name}: 不健康 - {health.get("error", "未知错误")}')
                    )
            
            self.stdout.write(f'\n📈 健康服务: {healthy_count}/{len(health_results)}')
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 健康检查失败: {str(e)}')
            )
    
    def show_statistics(self):
        """显示统计信息"""
        self.stdout.write('\n=== AI分析统计信息 ===')
        
        try:
            # 创建AI分析服务实例
            ai_service = AIAnalysisService()
            
            # 获取不同时间范围的统计
            time_ranges = [1, 6, 24, 168]  # 1小时, 6小时, 24小时, 7天
            
            for hours in time_ranges:
                stats = ai_service.get_analysis_statistics(hours)
                
                if stats['total_analyses'] > 0:
                    self.stdout.write(f'\n📊 最近 {hours} 小时统计:')
                    self.stdout.write(f'  总分析数: {stats["total_analyses"]}')
                    self.stdout.write(f'  平均置信度: {stats["average_confidence"]:.3f}')
                    self.stdout.write(f'  平均处理时间: {stats["average_processing_time"]:.3f}秒')
                    self.stdout.write(f'  总成本: ${stats["total_cost"]:.4f}')
                    
                    # 置信度分布
                    dist = stats['confidence_distribution']
                    self.stdout.write(f'  置信度分布:')
                    self.stdout.write(f'    高 (≥0.8): {dist["high"]} 个')
                    self.stdout.write(f'    中 (0.6-0.8): {dist["medium"]} 个')
                    self.stdout.write(f'    低 (<0.6): {dist["low"]} 个')
                    
                    # 分析类型分布
                    if stats['type_distribution']:
                        self.stdout.write(f'  分析类型分布:')
                        for analysis_type, count in stats['type_distribution'].items():
                            self.stdout.write(f'    {analysis_type}: {count} 个')
            
            # 显示模型性能指标
            self.show_model_performance()
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 获取统计信息失败: {str(e)}')
            )
    
    def show_model_performance(self):
        """显示模型性能指标"""
        try:
            from products.models import ModelPerformanceMetrics
            
            latest_metrics = ModelPerformanceMetrics.objects.order_by('-test_date').first()
            
            if latest_metrics:
                self.stdout.write('\n🎯 最新模型性能指标:')
                self.stdout.write(f'  模型版本: {latest_metrics.model_version}')
                self.stdout.write(f'  知识库版本: {latest_metrics.knowledge_base_version}')
                self.stdout.write(f'  准确率: {latest_metrics.accuracy:.3f}')
                self.stdout.write(f'  精确率: {latest_metrics.precision:.3f}')
                self.stdout.write(f'  召回率: {latest_metrics.recall:.3f}')
                self.stdout.write(f'  F1分数: {latest_metrics.f1_score:.3f}')
                self.stdout.write(f'  检索准确率: {latest_metrics.retrieval_accuracy:.3f}')
                self.stdout.write(f'  生成质量: {latest_metrics.generation_quality:.3f}')
                self.stdout.write(f'  测试时间: {latest_metrics.test_date}')
            else:
                self.stdout.write('\n📊 暂无模型性能指标数据')
                
        except Exception as e:
            self.stdout.write(f'获取模型性能指标失败: {str(e)}')
    
    def run_benchmark(self):
        """运行性能基准测试"""
        self.stdout.write('\n=== AI分析性能基准测试 ===')
        
        # 基准测试配置
        test_sizes = [1, 5, 10, 20]
        
        manager = AIAnalysisManager()
        
        for size in test_sizes:
            self.stdout.write(f'\n🏃 测试批量大小: {size}')
            
            # 生成测试数据
            test_items = [
                {
                    'code': f'BENCHMARK_W{800+i*10}_H{600+i*5}_D350_{i:03d}',
                    'description': f'基准测试产品 {i+1}',
                    'context': {'benchmark': True}
                }
                for i in range(size)
            ]
            
            # 执行测试
            start_time = timezone.now()
            
            try:
                results = manager.batch_analyze(test_items, parallel=True)
                
                end_time = timezone.now()
                duration = (end_time - start_time).total_seconds()
                
                successful = sum(1 for r in results if r.get('success'))
                throughput = size / duration if duration > 0 else 0
                
                self.stdout.write(f'  ⏱️  耗时: {duration:.2f}秒')
                self.stdout.write(f'  🚀 吞吐量: {throughput:.2f} 项目/秒')
                self.stdout.write(f'  ✅ 成功率: {successful}/{size} ({successful/size*100:.1f}%)')
                
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'  ❌ 基准测试失败: {str(e)}')
                )
    
    def show_help(self):
        """显示帮助信息"""
        self.stdout.write('\n=== AI分析服务管理命令帮助 ===')
        self.stdout.write('')
        self.stdout.write('可用操作:')
        self.stdout.write('  --test           测试AI分析功能')
        self.stdout.write('  --batch-test     测试批量分析功能')
        self.stdout.write('  --health-check   健康检查所有服务')
        self.stdout.write('  --stats          显示分析统计信息')
        self.stdout.write('  --benchmark      运行性能基准测试')
        self.stdout.write('')
        self.stdout.write('可选参数:')
        self.stdout.write('  --service NAME   指定使用的服务')
        self.stdout.write('  --count N        批量测试的数量')
        self.stdout.write('')
        self.stdout.write('使用示例:')
        self.stdout.write('  python manage.py manage_ai_analysis --test')
        self.stdout.write('  python manage.py manage_ai_analysis --batch-test --count 10')
        self.stdout.write('  python manage.py manage_ai_analysis --health-check')
