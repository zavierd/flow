"""
持续学习管理命令

提供持续学习系统的命令行管理工具
创建日期：2025-07-28
"""

import json
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from datetime import timedelta

from products.services.continuous_learning_service import ContinuousLearningService
from products.tasks.continuous_learning_tasks import (
    execute_learning_cycle,
    evaluate_model_performance,
    update_knowledge_base_from_feedback
)


class Command(BaseCommand):
    help = '持续学习系统管理命令'

    def add_arguments(self, parser):
        subparsers = parser.add_subparsers(dest='action', help='可用的操作')

        # 执行学习周期
        cycle_parser = subparsers.add_parser('cycle', help='执行学习周期')
        cycle_parser.add_argument(
            '--hours',
            type=int,
            default=24,
            help='学习数据收集时间范围（小时）'
        )
        cycle_parser.add_argument(
            '--no-auto-apply',
            action='store_true',
            help='不自动应用学习结果'
        )
        cycle_parser.add_argument(
            '--async',
            action='store_true',
            help='异步执行'
        )

        # 收集学习数据
        collect_parser = subparsers.add_parser('collect', help='收集学习数据')
        collect_parser.add_argument(
            '--hours',
            type=int,
            default=24,
            help='数据收集时间范围（小时）'
        )
        collect_parser.add_argument(
            '--feedback-types',
            nargs='+',
            help='反馈类型过滤'
        )

        # 分析反馈模式
        analyze_parser = subparsers.add_parser('analyze', help='分析反馈模式')
        analyze_parser.add_argument(
            '--hours',
            type=int,
            default=24,
            help='分析时间范围（小时）'
        )

        # 评估模型性能
        evaluate_parser = subparsers.add_parser('evaluate', help='评估模型性能')
        evaluate_parser.add_argument(
            '--days',
            type=int,
            default=7,
            help='测试数据时间范围（天）'
        )
        evaluate_parser.add_argument(
            '--async',
            action='store_true',
            help='异步执行'
        )

        # 更新知识库
        update_parser = subparsers.add_parser('update-kb', help='更新知识库')
        update_parser.add_argument(
            '--hours',
            type=int,
            default=24,
            help='反馈收集时间范围（小时）'
        )
        update_parser.add_argument(
            '--min-confidence',
            type=float,
            default=0.8,
            help='最小置信度阈值'
        )
        update_parser.add_argument(
            '--async',
            action='store_true',
            help='异步执行'
        )

        # 生成报告
        report_parser = subparsers.add_parser('report', help='生成学习报告')
        report_parser.add_argument(
            '--hours',
            type=int,
            default=24,
            help='报告时间范围（小时）'
        )
        report_parser.add_argument(
            '--output',
            help='输出文件路径'
        )

        # 状态检查
        status_parser = subparsers.add_parser('status', help='检查学习系统状态')

    def handle(self, *args, **options):
        action = options['action']

        if not action:
            self.print_help('manage.py', 'continuous_learning')
            return

        try:
            if action == 'cycle':
                self.handle_cycle(options)
            elif action == 'collect':
                self.handle_collect(options)
            elif action == 'analyze':
                self.handle_analyze(options)
            elif action == 'evaluate':
                self.handle_evaluate(options)
            elif action == 'update-kb':
                self.handle_update_kb(options)
            elif action == 'report':
                self.handle_report(options)
            elif action == 'status':
                self.handle_status(options)
            else:
                raise CommandError(f'未知操作: {action}')

        except Exception as e:
            raise CommandError(f'执行操作失败: {str(e)}')

    def handle_cycle(self, options):
        """处理学习周期命令"""
        hours = options['hours']
        auto_apply = not options['no_auto_apply']
        is_async = options['async']

        self.stdout.write(f'执行学习周期: {hours}小时范围, 自动应用: {auto_apply}')

        if is_async:
            # 异步执行
            task = execute_learning_cycle.delay(hours, auto_apply)
            self.stdout.write(
                self.style.SUCCESS(f'学习周期任务已提交: {task.id}')
            )
        else:
            # 同步执行
            learning_service = ContinuousLearningService()
            result = learning_service.execute_learning_cycle(hours, auto_apply)

            if result['success']:
                self.stdout.write(
                    self.style.SUCCESS(f'学习周期执行成功: {result["cycle_id"]}')
                )
                self.print_cycle_results(result['results'])
            else:
                self.stdout.write(
                    self.style.ERROR(f'学习周期执行失败: {result.get("error")}')
                )

    def handle_collect(self, options):
        """处理数据收集命令"""
        hours = options['hours']
        feedback_types = options.get('feedback_types')

        self.stdout.write(f'收集学习数据: {hours}小时范围')

        learning_service = ContinuousLearningService()
        result = learning_service.collect_learning_data(hours, feedback_types)

        if result['success']:
            stats = result['stats']
            self.stdout.write(self.style.SUCCESS('数据收集完成:'))
            self.stdout.write(f'  审核反馈: {stats["review_feedback_count"]} 条')
            self.stdout.write(f'  用户反馈: {stats["user_feedback_count"]} 条')
            self.stdout.write(f'  AI历史: {stats["ai_history_count"]} 条')
        else:
            self.stdout.write(
                self.style.ERROR(f'数据收集失败: {result.get("error")}')
            )

    def handle_analyze(self, options):
        """处理分析命令"""
        hours = options['hours']

        self.stdout.write(f'分析反馈模式: {hours}小时范围')

        learning_service = ContinuousLearningService()
        
        # 先收集数据
        learning_data = learning_service.collect_learning_data(hours)
        if not learning_data['success']:
            self.stdout.write(
                self.style.ERROR(f'数据收集失败: {learning_data.get("error")}')
            )
            return

        # 分析模式
        patterns = learning_service.analyze_feedback_patterns(learning_data)
        if patterns['success']:
            self.stdout.write(self.style.SUCCESS('模式分析完成:'))
            self.print_pattern_analysis(patterns['patterns'])
        else:
            self.stdout.write(
                self.style.ERROR(f'模式分析失败: {patterns.get("error")}')
            )

    def handle_evaluate(self, options):
        """处理评估命令"""
        days = options['days']
        is_async = options['async']

        self.stdout.write(f'评估模型性能: {days}天测试数据')

        if is_async:
            # 异步执行
            task = evaluate_model_performance.delay(days)
            self.stdout.write(
                self.style.SUCCESS(f'性能评估任务已提交: {task.id}')
            )
        else:
            # 同步执行
            learning_service = ContinuousLearningService()
            result = learning_service.evaluate_model_performance(days=days)

            if result['success']:
                self.stdout.write(self.style.SUCCESS('性能评估完成:'))
                self.print_performance_metrics(result['metrics'])
                
                if result.get('historical_comparison', {}).get('has_historical_data'):
                    self.print_historical_comparison(result['historical_comparison'])
            else:
                self.stdout.write(
                    self.style.ERROR(f'性能评估失败: {result.get("error")}')
                )

    def handle_update_kb(self, options):
        """处理知识库更新命令"""
        hours = options['hours']
        min_confidence = options['min_confidence']
        is_async = options['async']

        self.stdout.write(f'更新知识库: {hours}小时反馈, 最小置信度 {min_confidence}')

        if is_async:
            # 异步执行
            task = update_knowledge_base_from_feedback.delay(hours, min_confidence)
            self.stdout.write(
                self.style.SUCCESS(f'知识库更新任务已提交: {task.id}')
            )
        else:
            # 同步执行
            learning_service = ContinuousLearningService()
            
            # 收集和分析数据
            learning_data = learning_service.collect_learning_data(hours)
            if not learning_data['success']:
                self.stdout.write(
                    self.style.ERROR(f'数据收集失败: {learning_data.get("error")}')
                )
                return

            patterns = learning_service.analyze_feedback_patterns(learning_data)
            if not patterns['success']:
                self.stdout.write(
                    self.style.ERROR(f'模式分析失败: {patterns.get("error")}')
                )
                return

            # 更新知识库
            result = learning_service.update_knowledge_base(patterns['patterns'])
            if result['success']:
                self.stdout.write(self.style.SUCCESS('知识库更新完成:'))
                self.stdout.write(f'  新增条目: {result["new_entries_created"]}')
                self.stdout.write(f'  更新规则: {result["rules_updated"]}')
            else:
                self.stdout.write(
                    self.style.ERROR(f'知识库更新失败: {result.get("error")}')
                )

    def handle_report(self, options):
        """处理报告生成命令"""
        hours = options['hours']
        output_file = options.get('output')

        self.stdout.write(f'生成学习报告: {hours}小时范围')

        learning_service = ContinuousLearningService()
        
        # 收集数据
        learning_data = learning_service.collect_learning_data(hours)
        if not learning_data['success']:
            self.stdout.write(
                self.style.ERROR(f'数据收集失败: {learning_data.get("error")}')
            )
            return

        # 分析模式
        patterns = learning_service.analyze_feedback_patterns(learning_data)
        if not patterns['success']:
            self.stdout.write(
                self.style.ERROR(f'模式分析失败: {patterns.get("error")}')
            )
            return

        # 评估性能
        performance = learning_service.evaluate_model_performance()
        if not performance['success']:
            self.stdout.write(
                self.style.ERROR(f'性能评估失败: {performance.get("error")}')
            )
            return

        # 生成报告
        report = learning_service.generate_learning_report(learning_data, patterns, performance)
        if report['success']:
            report_data = report['report']
            
            if output_file:
                # 保存到文件
                with open(output_file, 'w', encoding='utf-8') as f:
                    json.dump(report_data, f, ensure_ascii=False, indent=2)
                self.stdout.write(
                    self.style.SUCCESS(f'报告已保存到: {output_file}')
                )
            else:
                # 输出到控制台
                self.stdout.write(self.style.SUCCESS('学习报告生成完成:'))
                self.print_learning_report(report_data)
        else:
            self.stdout.write(
                self.style.ERROR(f'报告生成失败: {report.get("error")}')
            )

    def handle_status(self, options):
        """处理状态检查命令"""
        self.stdout.write('检查持续学习系统状态...')

        try:
            from products.models import LearningFeedback, ModelPerformanceMetrics
            from django.core.cache import cache

            # 检查反馈数据
            total_feedback = LearningFeedback.objects.count()
            unprocessed_feedback = LearningFeedback.objects.filter(processed=False).count()
            
            # 检查性能记录
            latest_performance = ModelPerformanceMetrics.objects.order_by('-test_date').first()
            
            # 检查缓存状态
            last_execution = cache.get('last_learning_cycle_execution')
            
            self.stdout.write(self.style.SUCCESS('系统状态:'))
            self.stdout.write(f'  总反馈数: {total_feedback}')
            self.stdout.write(f'  未处理反馈: {unprocessed_feedback}')
            
            if latest_performance:
                self.stdout.write(f'  最新性能评估: {latest_performance.test_date}')
                self.stdout.write(f'  准确率: {latest_performance.accuracy:.2%}')
            else:
                self.stdout.write('  最新性能评估: 无记录')
            
            if last_execution:
                self.stdout.write(f'  上次学习周期: {last_execution}')
            else:
                self.stdout.write('  上次学习周期: 无记录')

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'状态检查失败: {str(e)}')
            )

    def print_cycle_results(self, results):
        """打印学习周期结果"""
        self.stdout.write('学习周期结果:')
        self.stdout.write(f'  数据收集: {results.get("data_collected", {})}')
        self.stdout.write(f'  模式分析: {results.get("patterns_analyzed", 0)} 个改进机会')
        
        kb_updates = results.get("knowledge_base_updates", {})
        self.stdout.write(f'  知识库更新: 新增 {kb_updates.get("new_entries_created", 0)} 条目')
        
        metrics = results.get("performance_metrics", {})
        if metrics:
            self.stdout.write(f'  性能指标: 准确率 {metrics.get("accuracy", 0):.2%}')

    def print_pattern_analysis(self, patterns):
        """打印模式分析结果"""
        review_patterns = patterns.get('review_patterns', {})
        if review_patterns:
            self.stdout.write('审核模式:')
            decision_dist = review_patterns.get('decision_distribution', {})
            for decision, count in decision_dist.items():
                self.stdout.write(f'  {decision}: {count}')

        improvements = patterns.get('improvement_opportunities', [])
        if improvements:
            self.stdout.write(f'改进机会: {len(improvements)} 个')

    def print_performance_metrics(self, metrics):
        """打印性能指标"""
        self.stdout.write('性能指标:')
        for metric, value in metrics.items():
            if isinstance(value, float):
                self.stdout.write(f'  {metric}: {value:.2%}')
            else:
                self.stdout.write(f'  {metric}: {value}')

    def print_historical_comparison(self, comparison):
        """打印历史比较"""
        self.stdout.write('与历史性能比较:')
        changes = comparison.get('changes', {})
        for metric, change_data in changes.items():
            change_percent = change_data.get('change_percent', 0)
            improved = change_data.get('improved', False)
            status = '↑' if improved else '↓'
            self.stdout.write(f'  {metric}: {change_percent:+.1f}% {status}')

    def print_learning_report(self, report):
        """打印学习报告摘要"""
        summary = report.get('summary', {})
        self.stdout.write('报告摘要:')
        self.stdout.write(f'  报告ID: {report.get("report_id")}')
        self.stdout.write(f'  生成时间: {report.get("generated_at")}')
        
        recommendations = summary.get('recommendations', [])
        if recommendations:
            self.stdout.write(f'  建议数量: {len(recommendations)}')
            for rec in recommendations[:3]:  # 显示前3个建议
                self.stdout.write(f'    - {rec.get("title", "未知建议")}')
