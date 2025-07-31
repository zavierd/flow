"""
升级版产品数据清理管理命令 V2.0
支持模块化清理、RAG数据清理、AI匹配系统数据清理
"""

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from products.services.data_cleaner_v2 import DataCleanerV2


class Command(BaseCommand):
    help = '升级版产品数据清理工具 - 支持模块化清理'

    def add_arguments(self, parser):
        parser.add_argument(
            '--confirm',
            action='store_true',
            help='确认执行清理操作（必需）',
        )
        parser.add_argument(
            '--modules',
            nargs='+',
            help='指定要清理的模块 (products, attributes, categories, brands, etc.)',
        )
        parser.add_argument(
            '--all',
            action='store_true',
            help='清理所有数据',
        )
        parser.add_argument(
            '--list-modules',
            action='store_true',
            help='列出所有可用的模块',
        )
        parser.add_argument(
            '--summary',
            action='store_true',
            help='显示数据摘要',
        )
        parser.add_argument(
            '--preview',
            action='store_true',
            help='预览删除操作（不执行实际删除）',
        )
        parser.add_argument(
            '--optimize',
            action='store_true',
            help='清理后执行数据库优化',
        )

    def handle(self, *args, **options):
        cleaner = DataCleanerV2()
        
        # 列出所有模块
        if options['list_modules']:
            self._list_modules(cleaner)
            return
        
        # 显示数据摘要
        if options['summary']:
            self._show_summary(cleaner)
            return
        
        # 预览模式
        if options['preview']:
            if options['all']:
                modules = list(cleaner.data_modules.keys())
            elif options['modules']:
                modules = options['modules']
            else:
                self.stdout.write(
                    self.style.ERROR('预览模式需要指定 --modules 或 --all')
                )
                return
            
            self._show_preview(cleaner, modules)
            return
        
        # 执行清理
        if options['all']:
            self._clear_all_data(cleaner, options['confirm'], options.get('optimize', False))
        elif options['modules']:
            self._clear_modules(cleaner, options['modules'], options['confirm'], options.get('optimize', False))
        else:
            self.stdout.write(
                self.style.ERROR('请指定要清理的模块 (--modules) 或使用 --all 清理所有数据')
            )
            self.stdout.write('使用 --list-modules 查看所有可用模块')

    def _list_modules(self, cleaner: DataCleanerV2):
        """列出所有可用模块"""
        self.stdout.write('📋 可用的数据模块:')
        self.stdout.write('=' * 60)
        
        # 按优先级排序
        sorted_modules = sorted(
            cleaner.data_modules.items(),
            key=lambda x: x[1]['priority']
        )
        
        for module_key, module_info in sorted_modules:
            self.stdout.write(
                f"{module_info['icon']} {module_key:<20} - {module_info['name']}"
            )
            self.stdout.write(f"   {module_info['description']}")
            self.stdout.write('')
        
        self.stdout.write('💡 使用示例:')
        self.stdout.write('  python manage.py clear_data_v2 --modules products attributes --confirm')
        self.stdout.write('  python manage.py clear_data_v2 --all --confirm')
        self.stdout.write('  python manage.py clear_data_v2 --modules rag_knowledge --preview')

    def _show_summary(self, cleaner: DataCleanerV2):
        """显示数据摘要"""
        self.stdout.write('📊 数据库状态概览')
        self.stdout.write('=' * 60)
        
        try:
            summary = cleaner.get_data_summary()
            
            if summary['total_records'] == 0:
                self.stdout.write(
                    self.style.SUCCESS('✅ 数据库是空的，无数据需要清理')
                )
                return
            
            # 按优先级排序显示
            sorted_modules = sorted(
                summary['modules'].items(),
                key=lambda x: x[1]['priority']
            )
            
            for module_key, module_data in sorted_modules:
                if module_data['record_count'] > 0:
                    self.stdout.write(
                        f"{module_data['icon']} {module_data['name']:<20} "
                        f"{module_data['record_count']:>8,} 条记录"
                    )
                    
                    # 显示模型详情
                    for model_name, count in module_data['models'].items():
                        if count > 0:
                            self.stdout.write(f"   └─ {model_name}: {count:,} 条")
            
            self.stdout.write('')
            self.stdout.write(f"📈 总计: {summary['total_records']:,} 条记录")
            self.stdout.write(f"🕒 最后更新: {summary['last_updated']}")
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 获取数据摘要失败: {e}')
            )

    def _show_preview(self, cleaner: DataCleanerV2, modules: list):
        """显示预览信息"""
        self.stdout.write('🔍 预览删除操作')
        self.stdout.write('=' * 60)
        
        try:
            # 验证模块
            validation = cleaner.validate_modules(modules)
            if validation['invalid_keys']:
                self.stdout.write(
                    self.style.ERROR(f"❌ 无效的模块: {', '.join(validation['invalid_keys'])}")
                )
                self.stdout.write(f"可用模块: {', '.join(validation['available_modules'])}")
                return
            
            # 获取预览信息
            preview = cleaner.get_module_preview(validation['valid_keys'])
            
            if preview['total_records'] == 0:
                self.stdout.write(
                    self.style.SUCCESS('✅ 指定模块无数据需要清理')
                )
                return
            
            self.stdout.write('将要删除的数据:')
            self.stdout.write('')
            
            for module_key, module_data in preview['modules'].items():
                self.stdout.write(
                    f"{module_data['icon']} {module_data['name']:<20} "
                    f"{module_data['record_count']:>8,} 条记录"
                )
                
                # 显示模型详情
                for model_name, count in module_data['models'].items():
                    if count > 0:
                        self.stdout.write(f"   └─ {model_name}: {count:,} 条")
            
            self.stdout.write('')
            self.stdout.write(f"📈 总计: {preview['total_records']:,} 条记录")
            self.stdout.write(f"⏱️ 预估时间: {preview['estimated_time']} 秒")
            
            # 显示依赖警告
            dependency_info = cleaner.get_dependency_info(validation['valid_keys'])
            if dependency_info['warnings']:
                self.stdout.write('')
                self.stdout.write(self.style.WARNING('⚠️ 重要提醒:'))
                for warning in dependency_info['warnings']:
                    self.stdout.write(f"   • {warning}")
            
            self.stdout.write('')
            self.stdout.write(
                self.style.WARNING('⚠️ 要执行实际删除，请添加 --confirm 参数')
            )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 预览失败: {e}')
            )

    def _clear_modules(self, cleaner: DataCleanerV2, modules: list, confirm: bool, optimize: bool):
        """清理指定模块"""
        if not confirm:
            self.stdout.write(
                self.style.ERROR('❌ 危险操作：清理数据需要 --confirm 参数')
            )
            self.stdout.write('使用 --preview 预览删除操作')
            return
        
        self.stdout.write(f'🗑️ 开始清理指定模块: {", ".join(modules)}')
        self.stdout.write('')
        
        try:
            start_time = timezone.now()
            result = cleaner.clear_modules(modules, confirm=True)
            end_time = timezone.now()
            duration = (end_time - start_time).total_seconds()
            
            if result['success']:
                self.stdout.write('')
                self.stdout.write('✅ 模块清理完成！')
                self.stdout.write('')
                
                # 显示删除统计
                self.stdout.write('📊 删除统计:')
                for module_name, count in result['deletion_stats'].items():
                    if count > 0:
                        self.stdout.write(f'  • {module_name}: {count:,} 条记录')
                
                self.stdout.write('')
                self.stdout.write(f'🎯 总计删除: {result["total_deleted"]:,} 条记录')
                self.stdout.write(f'⏱️ 耗时: {duration:.2f} 秒')
                
                # 执行优化
                if optimize:
                    self._run_optimization(cleaner)
                
            else:
                self.stdout.write(
                    self.style.ERROR(f'❌ 清理失败: {result["error"]}')
                )
                
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 清理过程中发生错误: {e}')
            )

    def _clear_all_data(self, cleaner: DataCleanerV2, confirm: bool, optimize: bool):
        """清理所有数据"""
        if not confirm:
            self.stdout.write(
                self.style.ERROR('❌ 危险操作：清空所有数据需要 --confirm 参数')
            )
            self.stdout.write('使用方法: python manage.py clear_data_v2 --all --confirm')
            return

        self.stdout.write('🗑️ 开始清空所有产品数据...')
        self.stdout.write('')

        try:
            # 显示当前统计
            summary = cleaner.get_data_summary()
            self.stdout.write(f'📊 当前数据统计: {summary["total_records"]:,} 条记录')

            # 执行清理
            start_time = timezone.now()
            result = cleaner.clear_all_data(confirm=True)
            end_time = timezone.now()
            duration = (end_time - start_time).total_seconds()

            if result['success']:
                self.stdout.write('')
                self.stdout.write('✅ 全部数据清理完成！')
                self.stdout.write('')

                # 显示删除统计
                self.stdout.write('📊 删除统计:')
                for module_name, count in result['deletion_stats'].items():
                    if count > 0:
                        self.stdout.write(f'  • {module_name}: {count:,} 条记录')

                self.stdout.write('')
                self.stdout.write(f'🎯 总计删除: {result["total_deleted"]:,} 条记录')
                self.stdout.write(f'⏱️ 耗时: {duration:.2f} 秒')

                # 执行优化
                if optimize:
                    self._run_optimization(cleaner)

            else:
                self.stdout.write(
                    self.style.ERROR(f'❌ 清理失败: {result["error"]}')
                )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ 清理过程中发生错误: {e}')
            )

    def _run_optimization(self, cleaner: DataCleanerV2):
        """运行数据库优化"""
        self.stdout.write('')
        self.stdout.write('🔧 正在执行数据库优化...')

        try:
            optimization_result = cleaner.optimize_after_cleanup()

            if optimization_result['success']:
                results = optimization_result['optimization_results']
                self.stdout.write('✅ 数据库优化完成！')
                self.stdout.write(f'  • 重置序列: {results.get("sequences_reset", 0)} 个')
                self.stdout.write(f'  • 缓存清理: {"完成" if results.get("cache_cleared") else "跳过"}')
                self.stdout.write(f'  • 统计更新: {"完成" if results.get("statistics_updated") else "跳过"}')
            else:
                self.stdout.write(
                    self.style.WARNING(f'⚠️ 优化部分失败: {optimization_result["error"]}')
                )

        except Exception as e:
            self.stdout.write(
                self.style.WARNING(f'⚠️ 优化失败: {e}')
            )
