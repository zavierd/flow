"""
增强AI分析器演示命令
展示多轮AI分析和结果验证功能
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
import json

from products.services.import_system_v3.enhanced_ai_analyzer import enhanced_ai_analyzer


class Command(BaseCommand):
    help = '演示增强AI分析器的多轮分析和验证功能'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--product-code',
            type=str,
            default='N-U30-7256-L',
            help='产品编码'
        )
        parser.add_argument(
            '--product-description',
            type=str,
            default='NOVO系列底柜 宽30高72深56',
            help='产品描述'
        )
        parser.add_argument(
            '--show-config',
            action='store_true',
            help='显示分析器配置'
        )
        parser.add_argument(
            '--test-validation',
            action='store_true',
            help='测试验证功能'
        )
        parser.add_argument(
            '--test-confidence',
            action='store_true',
            help='测试置信度计算'
        )
        parser.add_argument(
            '--test-feedback',
            action='store_true',
            help='测试反馈生成'
        )
    
    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('🚀 增强AI分析器演示')
        )
        self.stdout.write('=' * 60)
        
        if options['show_config']:
            self.show_analyzer_config()
            return
        
        if options['test_validation']:
            self.test_validation_features()
            return
        
        if options['test_confidence']:
            self.test_confidence_calculation()
            return
        
        if options['test_feedback']:
            self.test_feedback_generation()
            return
        
        # 演示完整的增强分析
        product_code = options['product_code']
        product_description = options['product_description']
        
        self.demonstrate_enhanced_analysis(product_code, product_description)
    
    def show_analyzer_config(self):
        """显示分析器配置"""
        self.stdout.write(
            self.style.WARNING('\n⚙️ 增强AI分析器配置:')
        )
        
        config = enhanced_ai_analyzer.config
        validation_rules = enhanced_ai_analyzer.validation_rules
        
        self.stdout.write(f"\n📋 分析配置:")
        for key, value in config.items():
            self.stdout.write(f"  {key}: {value}")
        
        self.stdout.write(f"\n📏 验证规则:")
        self.stdout.write(f"  尺寸范围:")
        for dim, (min_val, max_val) in validation_rules['dimension_ranges'].items():
            self.stdout.write(f"    {dim}: {min_val}-{max_val} cm")
        
        self.stdout.write(f"  必需字段: {len(validation_rules['required_fields'])} 个")
        for field in validation_rules['required_fields']:
            self.stdout.write(f"    - {field}")
        
        self.stdout.write(f"  格式模式: {len(validation_rules['format_patterns'])} 个")
        for field, pattern in validation_rules['format_patterns'].items():
            self.stdout.write(f"    {field}: {pattern}")
    
    def demonstrate_enhanced_analysis(self, product_code, product_description):
        """演示增强分析功能"""
        self.stdout.write(
            self.style.WARNING(f'\n🔍 增强AI分析演示')
        )
        
        self.stdout.write(f"\n📝 输入数据:")
        self.stdout.write(f"产品编码: {product_code}")
        self.stdout.write(f"产品描述: {product_description}")
        
        # 执行增强分析
        self.stdout.write(f"\n🤖 开始增强AI分析...")
        
        try:
            result = enhanced_ai_analyzer.analyze_product_enhanced(
                product_code=product_code,
                product_description=product_description,
                context={'demo_mode': True}
            )
            
            self.stdout.write(f"✅ 分析完成")
            
            # 显示分析结果
            self.display_analysis_result(result)
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"❌ 分析失败: {str(e)}")
            )
    
    def display_analysis_result(self, result):
        """显示分析结果"""
        self.stdout.write(f"\n📊 分析结果:")
        self.stdout.write(f"  成功状态: {'✅ 成功' if result.success else '❌ 失败'}")
        self.stdout.write(f"  总置信度: {result.confidence:.3f}")
        self.stdout.write(f"  分析轮次: {result.total_rounds}")
        self.stdout.write(f"  处理时间: {result.processing_time:.3f}秒")
        
        if result.error_message:
            self.stdout.write(f"  错误信息: {result.error_message}")
        
        # 显示最终结果
        if result.final_result:
            self.stdout.write(f"\n📋 最终结果:")
            for key, value in result.final_result.items():
                self.stdout.write(f"  {key}: {value}")
        
        # 显示分析轮次详情
        if result.analysis_rounds:
            self.stdout.write(f"\n🔄 分析轮次详情:")
            for round_data in result.analysis_rounds:
                self.display_round_details(round_data)
        
        # 显示验证摘要
        if result.validation_summary:
            self.stdout.write(f"\n✅ 验证摘要:")
            validation = result.validation_summary
            self.stdout.write(f"  整体有效: {'是' if validation.get('overall_valid', False) else '否'}")
            self.stdout.write(f"  验证分数: {validation.get('validation_score', 0):.3f}")
            
            if validation.get('critical_issues'):
                self.stdout.write(f"  关键问题:")
                for issue in validation['critical_issues']:
                    self.stdout.write(f"    - {issue}")
            
            if validation.get('warnings'):
                self.stdout.write(f"  警告:")
                for warning in validation['warnings']:
                    self.stdout.write(f"    - {warning}")
        
        # 显示改进建议
        if result.improvement_suggestions:
            self.stdout.write(f"\n💡 改进建议:")
            for suggestion in result.improvement_suggestions:
                self.stdout.write(f"  - {suggestion}")
    
    def display_round_details(self, round_data):
        """显示轮次详情"""
        self.stdout.write(f"  第{round_data.round_number}轮:")
        self.stdout.write(f"    模板: {round_data.template_used}")
        self.stdout.write(f"    成功: {'是' if round_data.success else '否'}")
        self.stdout.write(f"    置信度: {round_data.confidence:.3f}")
        self.stdout.write(f"    处理时间: {round_data.processing_time:.3f}秒")
        
        if round_data.error_message:
            self.stdout.write(f"    错误: {round_data.error_message}")
        
        # 显示验证结果
        validation = round_data.validation_result
        if validation:
            self.stdout.write(f"    验证: {'通过' if validation.get('is_valid', False) else '失败'}")
            if validation.get('issues'):
                self.stdout.write(f"    问题: {'; '.join(validation['issues'])}")
    
    def test_validation_features(self):
        """测试验证功能"""
        self.stdout.write(
            self.style.WARNING('\n🔍 测试验证功能')
        )
        
        # 测试用例
        test_cases = [
            {
                'name': '完整正确数据',
                'data': {
                    '产品描述': 'NOVO系列底柜',
                    '产品编码': 'N-U30-7256-L',
                    '系列': 'NOVO',
                    '类型代码': 'U',
                    '宽度': 30.0,
                    '高度': 72.0,
                    '深度': 56.0
                }
            },
            {
                'name': '缺少必需字段',
                'data': {
                    '产品编码': 'N-U30-7256-L',
                    '宽度': 30.0
                }
            },
            {
                'name': '尺寸超出范围',
                'data': {
                    '产品描述': 'NOVO系列底柜',
                    '产品编码': 'N-U30-7256-L',
                    '系列': 'NOVO',
                    '类型代码': 'U',
                    '宽度': 300.0,  # 超出范围
                    '高度': 500.0,  # 超出范围
                    '深度': 200.0   # 超出范围
                }
            },
            {
                'name': '格式错误',
                'data': {
                    '产品描述': 'NOVO系列底柜',
                    '产品编码': 'INVALID-CODE',
                    '系列': 'INVALID-SERIES',
                    '类型代码': 'U',
                    '宽度': 30.0,
                    '高度': 72.0,
                    '深度': 56.0
                }
            }
        ]
        
        for i, case in enumerate(test_cases, 1):
            self.stdout.write(f"\n{i}. 测试用例: {case['name']}")
            
            # 执行验证
            validation_result = enhanced_ai_analyzer._validate_round_result(case['data'])
            
            self.stdout.write(f"   验证结果: {'✅ 通过' if validation_result['is_valid'] else '❌ 失败'}")
            self.stdout.write(f"   验证分数: {validation_result['score']:.3f}")
            
            if validation_result['issues']:
                self.stdout.write(f"   问题:")
                for issue in validation_result['issues']:
                    self.stdout.write(f"     - {issue}")
            
            if validation_result['warnings']:
                self.stdout.write(f"   警告:")
                for warning in validation_result['warnings']:
                    self.stdout.write(f"     - {warning}")
    
    def test_confidence_calculation(self):
        """测试置信度计算"""
        self.stdout.write(
            self.style.WARNING('\n🎯 测试置信度计算')
        )
        
        test_cases = [
            {
                'name': '高质量数据',
                'parsed_result': {
                    '产品描述': 'NOVO系列底柜',
                    '产品编码': 'N-U30-7256-L',
                    '系列': 'NOVO',
                    '类型代码': 'U',
                    '宽度': 30.0,
                    '高度': 72.0,
                    '深度': 56.0
                },
                'input_data': {
                    'product_code': 'N-U30-7256-L',
                    'product_description': 'NOVO系列底柜'
                }
            },
            {
                'name': '中等质量数据',
                'parsed_result': {
                    '产品编码': 'N-U30-7256-L',
                    '宽度': 30.0,
                    '高度': 72.0,
                    '深度': 56.0
                    # 缺少一些字段
                },
                'input_data': {
                    'product_code': 'N-U30-7256-L',
                    'product_description': 'NOVO系列底柜'
                }
            },
            {
                'name': '低质量数据',
                'parsed_result': {
                    '产品编码': 'INVALID',
                    '宽度': 500.0,  # 超出范围
                    '高度': 10.0,   # 超出范围
                    '深度': 200.0   # 超出范围
                },
                'input_data': {
                    'product_code': 'N-U30-7256-L',
                    'product_description': 'NOVO系列底柜'
                }
            }
        ]
        
        for i, case in enumerate(test_cases, 1):
            self.stdout.write(f"\n{i}. 测试用例: {case['name']}")
            
            confidence = enhanced_ai_analyzer._calculate_confidence(
                case['parsed_result'], 
                case['input_data']
            )
            
            self.stdout.write(f"   置信度: {confidence:.3f}")
            
            # 分析置信度等级
            if confidence >= 0.8:
                level = "高"
                color = self.style.SUCCESS
            elif confidence >= 0.6:
                level = "中"
                color = self.style.WARNING
            else:
                level = "低"
                color = self.style.ERROR
            
            self.stdout.write(color(f"   等级: {level}"))
    
    def test_feedback_generation(self):
        """测试反馈生成"""
        self.stdout.write(
            self.style.WARNING('\n💬 测试反馈生成')
        )
        
        # 模拟分析轮次
        from products.services.import_system_v3.enhanced_ai_analyzer import AnalysisRound
        
        test_rounds = [
            AnalysisRound(
                round_number=1,
                template_used='comprehensive_dimension_extraction',
                input_data={},
                ai_response='',
                parsed_result={
                    '宽度': 30.0,
                    '高度': 72.0,
                    '深度': 56.0
                },
                confidence=0.9,
                validation_result={
                    'is_valid': True,
                    'issues': [],
                    'warnings': []
                },
                processing_time=1.0,
                success=True
            ),
            AnalysisRound(
                round_number=2,
                template_used='comprehensive_dimension_extraction',
                input_data={},
                ai_response='',
                parsed_result={},
                confidence=0.5,
                validation_result={
                    'is_valid': False,
                    'issues': ['缺少必需字段'],
                    'warnings': ['尺寸超出范围']
                },
                processing_time=1.0,
                success=True
            ),
            AnalysisRound(
                round_number=3,
                template_used='comprehensive_dimension_extraction',
                input_data={},
                ai_response='',
                parsed_result={},
                confidence=0.0,
                validation_result={},
                processing_time=0.0,
                success=False,
                error_message='AI调用失败'
            )
        ]
        
        for i, round_data in enumerate(test_rounds, 1):
            self.stdout.write(f"\n{i}. 第{round_data.round_number}轮反馈:")
            
            feedback = enhanced_ai_analyzer._generate_feedback_from_round(round_data)
            
            self.stdout.write(f"   反馈内容: {feedback}")
            
            # 分析反馈类型
            if '正确' in feedback:
                feedback_type = "正面反馈"
                color = self.style.SUCCESS
            elif '失败' in feedback:
                feedback_type = "错误反馈"
                color = self.style.ERROR
            else:
                feedback_type = "改进建议"
                color = self.style.WARNING
            
            self.stdout.write(color(f"   类型: {feedback_type}"))
