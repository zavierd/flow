"""
测试任务自动分配和优先级管理命令
"""

from django.core.management.base import BaseCommand
from products.services.import_system_v3.task_assignment_manager import get_assignment_manager
from products.models import ReviewQueue, AsyncImportTask, ImportRowData
from django.contrib.auth.models import User, Group
import json


class Command(BaseCommand):
    help = '测试任务自动分配和优先级管理功能'

    def add_arguments(self, parser):
        parser.add_argument(
            '--create-test-data',
            action='store_true',
            help='创建测试数据'
        )
        parser.add_argument(
            '--auto-assign',
            action='store_true',
            help='执行自动分配'
        )
        parser.add_argument(
            '--show-stats',
            action='store_true',
            help='显示分配统计'
        )
        parser.add_argument(
            '--reassign-overdue',
            type=int,
            default=24,
            help='重新分配超时任务（小时）'
        )
        parser.add_argument(
            '--max-assignments',
            type=int,
            default=10,
            help='最大分配任务数'
        )

    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('🔧 任务自动分配和优先级管理测试')
        )
        
        assignment_manager = get_assignment_manager()
        
        if options['create_test_data']:
            self.create_test_data()
        
        if options['show_stats']:
            self.show_assignment_statistics(assignment_manager)
        
        if options['auto_assign']:
            self.test_auto_assignment(assignment_manager, options['max_assignments'])
        
        if options['reassign_overdue']:
            self.test_overdue_reassignment(assignment_manager, options['reassign_overdue'])

    def create_test_data(self):
        """创建测试数据"""
        self.stdout.write('\n📋 创建测试数据...')
        
        # 创建测试用户和审核员
        admin_user = User.objects.filter(is_superuser=True).first()
        if not admin_user:
            admin_user = User.objects.create_user(
                username='admin',
                email='admin@test.com',
                is_staff=True,
                is_superuser=True
            )
        
        # 创建审核员组
        reviewer_group, created = Group.objects.get_or_create(name='reviewers')
        
        # 创建测试审核员
        reviewers = []
        for i in range(3):
            username = f'reviewer_{i+1}'
            reviewer, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': f'{username}@test.com',
                    'is_staff': True,
                    'first_name': f'审核员{i+1}',
                }
            )
            reviewer.groups.add(reviewer_group)
            reviewers.append(reviewer)
        
        self.stdout.write(f'✅ 创建了 {len(reviewers)} 个审核员')
        
        # 创建测试异步导入任务
        async_task = AsyncImportTask.objects.create(
            name='测试AI导入任务',
            import_type='ai_data',
            created_by=admin_user,
            total_rows=10
        )
        
        # 创建测试审核队列项
        test_items = [
            {
                'product_code': 'N-U30-7256-L/R',
                'priority': 'urgent',
                'ai_summary': {'product_code': 'N-U30-7256-L/R', 'review_reason': '尺寸完全缺失'},
                'row_data': {'产品编码': 'N-U30-7256-L/R', '产品描述': 'ROYANA NOVO地柜'},
                'ai_analysis_result': {'_dimension_check': {'completeness_score': 0.0}}
            },
            {
                'product_code': 'N-U45-7256',
                'priority': 'high',
                'ai_summary': {'product_code': 'N-U45-7256', 'review_reason': '尺寸部分缺失'},
                'row_data': {'产品编码': 'N-U45-7256', '产品描述': 'ROYANA NOVO地柜'},
                'ai_analysis_result': {'_dimension_check': {'completeness_score': 0.5}}
            },
            {
                'product_code': 'T-W60-7230-L',
                'priority': 'normal',
                'ai_summary': {'product_code': 'T-W60-7230-L', 'review_reason': 'AI分析需要确认'},
                'row_data': {'产品编码': 'T-W60-7230-L', '产品描述': 'ROYANA TOSCANA吊柜'},
                'ai_analysis_result': {'_dimension_check': {'completeness_score': 0.8}}
            },
            {
                'product_code': 'L-U90-7256-R',
                'priority': 'low',
                'ai_summary': {'product_code': 'L-U90-7256-R', 'review_reason': '常规审核'},
                'row_data': {'产品编码': 'L-U90-7256-R', '产品描述': 'ROYANA LUNA地柜'},
                'ai_analysis_result': {'_dimension_check': {'completeness_score': 0.9}}
            },
            {
                'product_code': 'N-UC120-7256',
                'priority': 'high',
                'ai_summary': {'product_code': 'N-UC120-7256', 'review_reason': '转角柜特殊处理'},
                'row_data': {'产品编码': 'N-UC120-7256', '产品描述': 'ROYANA NOVO转角地柜'},
                'ai_analysis_result': {'_dimension_check': {'completeness_score': 0.3}}
            }
        ]
        
        created_count = 0
        for i, item_data in enumerate(test_items, 1):
            # 先创建ImportRowData实例
            import_row_data = ImportRowData.objects.create(
                task=async_task,
                row_number=i,
                raw_data=item_data['row_data'],
                status='ai_analyzed'
            )

            # 再创建ReviewQueue实例
            queue_item = ReviewQueue.objects.create(
                row_data=import_row_data,
                priority=item_data['priority'],
                ai_summary=item_data['ai_summary']
            )
            created_count += 1
        
        self.stdout.write(f'✅ 创建了 {created_count} 个测试审核队列项')
        self.stdout.write(f'✅ 测试数据创建完成')

    def show_assignment_statistics(self, assignment_manager):
        """显示分配统计"""
        self.stdout.write('\n📊 分配统计信息:')
        
        try:
            stats = assignment_manager.get_assignment_statistics()
            
            # 队列状态统计
            self.stdout.write('\n  队列状态分布:')
            for status, count in stats.get('queue_status', {}).items():
                self.stdout.write(f'    {status}: {count}')
            
            # 优先级分布
            self.stdout.write('\n  优先级分布:')
            for priority, count in stats.get('priority_distribution', {}).items():
                self.stdout.write(f'    {priority}: {count}')
            
            # 审核员工作负载
            self.stdout.write('\n  审核员工作负载:')
            workload = stats.get('reviewer_workload', {})
            if workload:
                for reviewer, count in workload.items():
                    self.stdout.write(f'    {reviewer}: {count} 个任务')
            else:
                self.stdout.write('    暂无分配的任务')
                
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 获取统计信息失败: {e}')
            )

    def test_auto_assignment(self, assignment_manager, max_assignments):
        """测试自动分配"""
        self.stdout.write(f'\n🤖 测试自动分配 (最大 {max_assignments} 个任务):')
        
        try:
            result = assignment_manager.auto_assign_pending_tasks(max_assignments)
            
            self.stdout.write(f'  分配结果:')
            self.stdout.write(f'    已分配: {result["assigned_count"]} 个')
            self.stdout.write(f'    待分配: {result["total_pending"]} 个')
            
            if result.get('error'):
                self.stdout.write(f'    错误: {result["error"]}')
            
            # 显示分配详情
            if result['assignments']:
                self.stdout.write('\n  分配详情:')
                for assignment in result['assignments']:
                    self.stdout.write(
                        f'    任务 {assignment["task_id"]} -> '
                        f'{assignment["reviewer_name"]} '
                        f'(优先级: {assignment["priority"]}, '
                        f'评分: {assignment["assignment_score"]:.2f})'
                    )
                    self.stdout.write(f'      原因: {assignment["assignment_reason"]}')
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 自动分配测试失败: {e}')
            )

    def test_overdue_reassignment(self, assignment_manager, overdue_hours):
        """测试超时任务重新分配"""
        self.stdout.write(f'\n⏰ 测试超时任务重新分配 ({overdue_hours} 小时):')
        
        try:
            result = assignment_manager.reassign_overdue_tasks(overdue_hours)
            
            self.stdout.write(f'  重新分配结果:')
            self.stdout.write(f'    重新分配: {result["reassigned_count"]} 个')
            
            if result.get('message'):
                self.stdout.write(f'    消息: {result["message"]}')
            
            if result['reassignments']:
                self.stdout.write('\n  重新分配详情:')
                for reassignment in result['reassignments']:
                    self.stdout.write(
                        f'    任务 {reassignment["task_id"]} '
                        f'(原分配: {reassignment["old_assignee"]}, '
                        f'超时: {reassignment["overdue_hours"]:.1f} 小时)'
                    )
            
            # 显示自动重新分配结果
            auto_result = result.get('auto_assignment_result')
            if auto_result:
                self.stdout.write(f'\n  自动重新分配: {auto_result["assigned_count"]} 个')
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 超时任务重新分配测试失败: {e}')
            )

    def test_priority_calculation(self, assignment_manager):
        """测试优先级计算"""
        self.stdout.write('\n🎯 测试优先级计算:')
        
        test_cases = [
            {
                'name': '尺寸完全缺失',
                'data': {
                    '产品编码': 'N-U30-7256-L/R',
                    '_dimension_check': {'completeness_score': 0.0},
                    '_service_status': 'ai_analyzed'
                }
            },
            {
                'name': 'AI服务不可用',
                'data': {
                    '产品编码': 'N-U45-7256',
                    '_dimension_check': {'completeness_score': 0.5},
                    '_service_status': 'ai_force_required_but_unavailable'
                }
            },
            {
                'name': '正常情况',
                'data': {
                    '产品编码': 'T-W60-7230-L',
                    '_dimension_check': {'completeness_score': 0.9},
                    '_service_status': 'ai_analyzed'
                }
            }
        ]
        
        for case in test_cases:
            try:
                priority = assignment_manager.calculate_task_priority(case['data'])
                self.stdout.write(f'  {case["name"]}: {priority}')
            except Exception as e:
                self.stdout.write(f'  {case["name"]}: 计算失败 - {e}')
        
        self.stdout.write('\n🎉 任务自动分配和优先级管理测试完成!')
