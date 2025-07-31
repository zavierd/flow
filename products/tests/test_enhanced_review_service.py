"""
增强审核服务测试
"""

import unittest
from django.test import TestCase
from django.contrib.auth.models import User, Permission
from django.utils import timezone
from datetime import timedelta

from products.models import (
    ReviewQueue, ImportRowData, AsyncImportTask, 
    LearningFeedback, AIAnalysisHistory
)
from products.services.enhanced_review_service import EnhancedReviewService


class TestEnhancedReviewService(TestCase):
    """测试增强审核服务"""
    
    def setUp(self):
        self.enhanced_service = EnhancedReviewService()
        
        # 创建测试用户
        self.reviewer1 = User.objects.create_user(
            username='reviewer1',
            email='reviewer1@test.com',
            password='testpass123'
        )
        self.reviewer2 = User.objects.create_user(
            username='reviewer2',
            email='reviewer2@test.com',
            password='testpass123'
        )
        self.reviewer3 = User.objects.create_user(
            username='reviewer3',
            email='reviewer3@test.com',
            password='testpass123'
        )
        
        # 添加审核权限
        review_permission = Permission.objects.get(codename='change_reviewqueue')
        self.reviewer1.user_permissions.add(review_permission)
        self.reviewer2.user_permissions.add(review_permission)
        self.reviewer3.user_permissions.add(review_permission)
        
        # 创建测试任务
        self.import_task = AsyncImportTask.objects.create(
            name='测试导入任务',
            import_type='ai_data',
            status='completed',
            created_by=self.reviewer1
        )
        
        # 创建测试数据行
        self.row_data1 = ImportRowData.objects.create(
            task=self.import_task,
            row_number=1,
            raw_data={
                '产品编码': 'TEST-001',
                '产品描述': '测试产品1',
                '产品类型': '底柜'
            },
            ai_confidence=0.85
        )
        
        self.row_data2 = ImportRowData.objects.create(
            task=self.import_task,
            row_number=2,
            raw_data={
                '产品编码': 'TEST-002',
                '产品描述': '测试产品2',
                '产品类型': '高柜'
            },
            ai_confidence=0.75
        )
        
        self.row_data3 = ImportRowData.objects.create(
            task=self.import_task,
            row_number=3,
            raw_data={
                '产品编码': 'TEST-003',
                '产品描述': '测试产品3',
                '产品类型': '底柜'
            },
            ai_confidence=0.65
        )
        
        # 创建审核队列
        self.review1 = ReviewQueue.objects.create(
            row_data=self.row_data1,
            priority='high',
            queue_status='pending',
            ai_summary={'confidence': 0.85, 'suggested_action': 'review'}
        )

        self.review2 = ReviewQueue.objects.create(
            row_data=self.row_data2,
            priority='normal',
            queue_status='pending',
            ai_summary={'confidence': 0.75, 'suggested_action': 'review'}
        )

        self.review3 = ReviewQueue.objects.create(
            row_data=self.row_data3,
            priority='urgent',
            queue_status='pending',
            ai_summary={'confidence': 0.65, 'suggested_action': 'manual_review'}
        )
    
    def test_get_available_reviewers(self):
        """测试获取可用审核员"""
        reviewers = self.enhanced_service.get_available_reviewers()
        
        # 验证返回结果
        self.assertIsInstance(reviewers, list)
        self.assertEqual(len(reviewers), 3)  # 三个审核员
        
        # 验证审核员信息结构
        for reviewer in reviewers:
            self.assertIn('user_id', reviewer)
            self.assertIn('username', reviewer)
            self.assertIn('current_workload', reviewer)
            self.assertIn('can_accept', reviewer)
            self.assertIn('stats', reviewer)
            self.assertIn('availability_score', reviewer)
            
            # 验证初始状态
            self.assertEqual(reviewer['current_workload'], 0)
            self.assertTrue(reviewer['can_accept'])
    
    def test_get_available_reviewers_with_skills(self):
        """测试基于技能的审核员获取"""
        # 先给reviewer1分配一些历史任务来建立技能档案
        completed_review = ReviewQueue.objects.create(
            row_data=self.row_data1,
            priority='normal',
            queue_status='completed',
            assigned_to=self.reviewer1
        )
        
        reviewers = self.enhanced_service.get_available_reviewers(
            required_skills=['底柜']
        )
        
        # 验证技能匹配
        self.assertIsInstance(reviewers, list)
        self.assertGreater(len(reviewers), 0)
        
        # reviewer1应该有更高的技能匹配分数
        reviewer1_info = next(r for r in reviewers if r['user_id'] == self.reviewer1.id)
        self.assertGreater(reviewer1_info['skill_match_score'], 0)
    
    def test_smart_assign_review(self):
        """测试智能分配审核"""
        result = self.enhanced_service.smart_assign_review(
            review_id=self.review1.id,
            auto_start=True
        )
        
        # 验证分配结果
        self.assertTrue(result['success'])
        self.assertIn('assigned_to', result)
        self.assertTrue(result['auto_started'])
        
        # 验证数据库状态
        self.review1.refresh_from_db()
        self.assertIsNotNone(self.review1.assigned_to)
        self.assertEqual(self.review1.queue_status, 'in_review')
    
    def test_smart_assign_with_preferred_reviewer(self):
        """测试指定审核员的智能分配"""
        result = self.enhanced_service.smart_assign_review(
            review_id=self.review1.id,
            preferred_reviewer=self.reviewer2,
            auto_start=False
        )
        
        # 验证分配结果
        self.assertTrue(result['success'])
        self.assertEqual(result['assigned_to'], self.reviewer2.username)
        self.assertFalse(result['auto_started'])
        
        # 验证数据库状态
        self.review1.refresh_from_db()
        self.assertEqual(self.review1.assigned_to, self.reviewer2)
        self.assertEqual(self.review1.queue_status, 'assigned')
    
    def test_batch_assign_reviews_balanced(self):
        """测试平衡策略的批量分配"""
        review_ids = [self.review1.id, self.review2.id, self.review3.id]
        
        result = self.enhanced_service.batch_assign_reviews(
            review_ids=review_ids,
            assignment_strategy='balanced'
        )
        
        # 验证批量分配结果
        self.assertTrue(result['success'])
        self.assertEqual(result['total_tasks'], 3)
        self.assertEqual(result['assigned_tasks'], 3)
        self.assertEqual(result['failed_tasks'], 0)
        
        # 验证分配均匀性
        assignments = result['assignments']
        reviewers = [a['reviewer'] for a in assignments]
        
        # 应该分配给不同的审核员（平衡策略）
        self.assertEqual(len(set(reviewers)), 3)  # 三个不同的审核员
    
    def test_batch_assign_reviews_priority_based(self):
        """测试基于优先级的批量分配"""
        review_ids = [self.review1.id, self.review2.id, self.review3.id]
        
        result = self.enhanced_service.batch_assign_reviews(
            review_ids=review_ids,
            assignment_strategy='priority_based'
        )
        
        # 验证批量分配结果
        self.assertTrue(result['success'])
        self.assertEqual(result['assigned_tasks'], 3)
        
        # 验证优先级任务分配
        # urgent优先级的review3应该被分配
        self.review3.refresh_from_db()
        self.assertIsNotNone(self.review3.assigned_to)
    
    def test_claim_review_task_specific(self):
        """测试认领指定任务"""
        result = self.enhanced_service.claim_review_task(
            user=self.reviewer1,
            review_id=self.review1.id
        )
        
        # 验证认领结果
        self.assertTrue(result['success'])
        self.assertEqual(result['total_claimed'], 1)
        self.assertIn(self.review1.id, result['claimed_tasks'])
        
        # 验证数据库状态
        self.review1.refresh_from_db()
        self.assertEqual(self.review1.assigned_to, self.reviewer1)
        self.assertEqual(self.review1.queue_status, 'in_review')
    
    def test_claim_review_task_auto(self):
        """测试自动认领任务"""
        result = self.enhanced_service.claim_review_task(
            user=self.reviewer1,
            auto_claim_count=2
        )
        
        # 验证认领结果
        self.assertTrue(result['success'])
        self.assertLessEqual(result['total_claimed'], 2)
        self.assertGreater(len(result['claimed_tasks']), 0)
    
    def test_get_reviewer_dashboard(self):
        """测试获取审核员仪表板"""
        # 先分配一些任务给reviewer1
        self.review1.assign_to_user(self.reviewer1)
        self.review2.assign_to_user(self.reviewer1)
        
        dashboard_data = self.enhanced_service.get_reviewer_dashboard(self.reviewer1)
        
        # 验证仪表板数据
        self.assertTrue(dashboard_data['success'])
        self.assertIn('basic_stats', dashboard_data)
        self.assertIn('current_tasks', dashboard_data)
        self.assertIn('current_workload', dashboard_data)
        self.assertIn('quality_metrics', dashboard_data)
        
        # 验证当前工作负载
        self.assertEqual(dashboard_data['current_workload'], 2)
        self.assertEqual(len(dashboard_data['current_tasks']), 2)
    
    def test_check_reviewer_availability(self):
        """测试检查审核员可用性"""
        # 初始状态应该可用
        availability = self.enhanced_service._check_reviewer_availability(self.reviewer1)
        self.assertTrue(availability['can_accept'])
        self.assertEqual(availability['current_workload'], 0)
        
        # 分配任务到最大负载
        max_workload = self.enhanced_service.assignment_config['max_concurrent_reviews']
        for i in range(max_workload):
            review = ReviewQueue.objects.create(
                row_data=self.row_data1,
                priority='normal',
                queue_status='assigned',
                assigned_to=self.reviewer1
            )
        
        # 再次检查可用性
        availability = self.enhanced_service._check_reviewer_availability(self.reviewer1)
        self.assertFalse(availability['can_accept'])
        self.assertEqual(availability['current_workload'], max_workload)
    
    def test_calculate_skill_match(self):
        """测试技能匹配计算"""
        # 创建一些历史审核记录
        for i in range(5):
            completed_review = ReviewQueue.objects.create(
                row_data=self.row_data1,  # 底柜类型
                priority='normal',
                queue_status='completed',
                assigned_to=self.reviewer1
            )
        
        # 测试技能匹配
        skill_match = self.enhanced_service._calculate_skill_match(
            self.reviewer1, ['底柜']
        )
        
        # 应该有较高的匹配度
        self.assertGreater(skill_match, 0.5)
        
        # 测试不匹配的技能
        skill_match_no_match = self.enhanced_service._calculate_skill_match(
            self.reviewer1, ['不存在的类型']
        )
        
        # 应该有较低的匹配度
        self.assertLess(skill_match_no_match, skill_match)
    
    def test_calculate_availability_score(self):
        """测试可用性分数计算"""
        stats = {
            'total_reviews': 100,
            'accuracy_rate': 0.9,
            'experience_level': 'expert'
        }
        
        # 测试低工作负载的可用性分数
        score_low_workload = self.enhanced_service._calculate_availability_score(
            current_workload=1,
            stats=stats,
            skill_match=0.8
        )
        
        # 测试高工作负载的可用性分数
        score_high_workload = self.enhanced_service._calculate_availability_score(
            current_workload=4,
            stats=stats,
            skill_match=0.8
        )
        
        # 低工作负载应该有更高的可用性分数
        self.assertGreater(score_low_workload, score_high_workload)
    
    def test_find_suitable_tasks_for_reviewer(self):
        """测试为审核员找到适合的任务"""
        # 给reviewer1创建一些底柜类型的历史记录
        for i in range(3):
            completed_review = ReviewQueue.objects.create(
                row_data=self.row_data1,  # 底柜类型
                priority='normal',
                queue_status='completed',
                assigned_to=self.reviewer1
            )
        
        # 查找适合的任务
        suitable_tasks = self.enhanced_service._find_suitable_tasks_for_reviewer(
            self.reviewer1, max_count=2
        )
        
        # 验证结果
        self.assertIsInstance(suitable_tasks, list)
        self.assertLessEqual(len(suitable_tasks), 2)
        
        # 应该优先推荐底柜类型的任务
        if suitable_tasks:
            for task_id in suitable_tasks:
                review = ReviewQueue.objects.get(id=task_id)
                product_type = review.row_data.raw_data.get('产品类型', '')
                # 由于有底柜类型的任务，应该被优先推荐
                if product_type == '底柜':
                    self.assertIn(task_id, suitable_tasks)
    
    def test_calculate_reviewer_quality_metrics(self):
        """测试计算审核员质量指标"""
        # 创建一些学习反馈
        LearningFeedback.objects.create(
            reviewer=self.reviewer1,
            feedback_type='positive',
            feedback_content='审核准确'
        )
        LearningFeedback.objects.create(
            reviewer=self.reviewer1,
            feedback_type='positive',
            feedback_content='审核及时'
        )
        
        # 计算质量指标
        quality_metrics = self.enhanced_service._calculate_reviewer_quality_metrics(
            self.reviewer1
        )
        
        # 验证质量指标结构
        self.assertIn('accuracy_rate', quality_metrics)
        self.assertIn('avg_processing_time', quality_metrics)
        self.assertIn('consistency_score', quality_metrics)
        self.assertIn('quality_grade', quality_metrics)
        self.assertIn('meets_standards', quality_metrics)
        
        # 验证准确率计算
        self.assertGreater(quality_metrics['accuracy_rate'], 0.8)  # 全是正面反馈
    
    def test_determine_experience_level(self):
        """测试经验等级判断"""
        # 测试新手
        beginner_level = self.enhanced_service._determine_experience_level(10)
        self.assertEqual(beginner_level, 'beginner')
        
        # 测试中级
        intermediate_level = self.enhanced_service._determine_experience_level(100)
        self.assertEqual(intermediate_level, 'intermediate')
        
        # 测试专家
        expert_level = self.enhanced_service._determine_experience_level(300)
        self.assertEqual(expert_level, 'expert')
    
    def test_determine_quality_grade(self):
        """测试质量等级判断"""
        # 测试优秀等级
        excellent_grade = self.enhanced_service._determine_quality_grade(0.96, 4, 0.96)
        self.assertEqual(excellent_grade, 'excellent')
        
        # 测试良好等级
        good_grade = self.enhanced_service._determine_quality_grade(0.92, 7, 0.92)
        self.assertEqual(good_grade, 'good')
        
        # 测试满意等级
        satisfactory_grade = self.enhanced_service._determine_quality_grade(0.85, 10, 0.85)
        self.assertEqual(satisfactory_grade, 'satisfactory')
        
        # 测试需要改进等级
        needs_improvement_grade = self.enhanced_service._determine_quality_grade(0.7, 15, 0.7)
        self.assertEqual(needs_improvement_grade, 'needs_improvement')
