"""
测试AI服务健康检查命令
"""

from django.core.management.base import BaseCommand
from products.services.import_system_v3.ai_service_health_checker import (
    get_health_checker, 
    is_ai_service_available, 
    get_ai_service_status,
    force_ai_health_check
)
import json


class Command(BaseCommand):
    help = '测试AI服务健康检查功能'

    def add_arguments(self, parser):
        parser.add_argument(
            '--service',
            type=str,
            default='deepseek',
            help='要检查的服务名称 (默认: deepseek)'
        )
        parser.add_argument(
            '--force-check',
            action='store_true',
            help='强制执行健康检查'
        )
        parser.add_argument(
            '--status-only',
            action='store_true',
            help='仅显示当前状态，不执行检查'
        )

    def handle(self, *args, **options):
        service_name = options['service']
        
        self.stdout.write(
            self.style.SUCCESS(f'🔧 AI服务健康检查测试 - 服务: {service_name}')
        )
        
        try:
            health_checker = get_health_checker()
            
            if options['status_only']:
                # 仅显示状态
                self.show_service_status(service_name)
            elif options['force_check']:
                # 强制健康检查
                self.stdout.write('🔍 执行强制健康检查...')
                result = force_ai_health_check(service_name)
                self.show_check_result(result)
                self.show_service_status(service_name)
            else:
                # 完整测试
                self.run_full_test(service_name)
                
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 测试失败: {e}')
            )
    
    def show_service_status(self, service_name):
        """显示服务状态"""
        self.stdout.write('\n📊 当前服务状态:')
        
        # 检查可用性
        is_available = is_ai_service_available(service_name)
        status_text = '✅ 可用' if is_available else '❌ 不可用'
        self.stdout.write(f'  服务可用性: {status_text}')
        
        # 获取详细状态
        status = get_ai_service_status(service_name)
        
        if 'error' in status:
            self.stdout.write(f'  错误: {status["error"]}')
            return
        
        self.stdout.write(f'  最后检查: {status.get("last_check", "未知")}')
        self.stdout.write(f'  连续失败次数: {status.get("consecutive_failures", 0)}')
        
        if status.get('last_error'):
            self.stdout.write(f'  最后错误: {status["last_error"]}')
        
        if status.get('circuit_breaker_open'):
            self.stdout.write('  🔴 熔断器状态: 开启')
            remaining = status.get('circuit_breaker_remaining_time', 0)
            if remaining > 0:
                self.stdout.write(f'  ⏱️ 恢复倒计时: {remaining:.0f}秒')
        else:
            self.stdout.write('  🟢 熔断器状态: 关闭')
    
    def show_check_result(self, result):
        """显示检查结果"""
        self.stdout.write('\n🔍 健康检查结果:')
        
        if result.get('available'):
            self.stdout.write('  ✅ 服务可用')
            if result.get('response_time'):
                self.stdout.write(f'  ⏱️ 响应时间: {result["response_time"]:.2f}秒')
        else:
            self.stdout.write('  ❌ 服务不可用')
            if result.get('error'):
                self.stdout.write(f'  错误: {result["error"]}')
        
        self.stdout.write(f'  检查时间: {result.get("timestamp", "未知")}')
    
    def run_full_test(self, service_name):
        """运行完整测试"""
        self.stdout.write('\n🧪 开始完整健康检查测试...')
        
        # 1. 显示初始状态
        self.stdout.write('\n1️⃣ 初始状态:')
        self.show_service_status(service_name)
        
        # 2. 执行健康检查
        self.stdout.write('\n2️⃣ 执行健康检查:')
        result = force_ai_health_check(service_name)
        self.show_check_result(result)
        
        # 3. 显示更新后的状态
        self.stdout.write('\n3️⃣ 更新后状态:')
        self.show_service_status(service_name)
        
        # 4. 测试可用性检查
        self.stdout.write('\n4️⃣ 可用性检查测试:')
        is_available = is_ai_service_available(service_name)
        self.stdout.write(f'  is_ai_service_available(): {is_available}')
        
        # 5. 测试降级策略
        self.stdout.write('\n5️⃣ 降级策略测试:')
        health_checker = get_health_checker()
        strategy = health_checker.get_fallback_strategy(service_name)
        self.stdout.write(f'  推荐策略: {strategy}')
        
        if strategy == 'use_fallback_parser':
            self.stdout.write('  📝 建议: 使用备用解析器')
        else:
            self.stdout.write('  🤖 建议: 使用AI服务')
        
        self.stdout.write('\n🎉 完整测试完成!')
