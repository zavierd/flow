"""
菜单缓存管理命令
提供菜单缓存的管理和维护功能
"""

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta

from menus.cache import MenuCacheManager
from menus.models import Menu, MenuPermission


class Command(BaseCommand):
    help = '菜单缓存管理命令'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--stats',
            action='store_true',
            help='显示缓存统计信息'
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            help='清除所有菜单缓存'
        )
        parser.add_argument(
            '--clear-user',
            type=int,
            help='清除指定用户的缓存'
        )
        parser.add_argument(
            '--warm-up',
            action='store_true',
            help='预热缓存'
        )
        parser.add_argument(
            '--warm-up-users',
            type=str,
            help='预热指定用户的缓存（用户ID列表，逗号分隔）'
        )
        parser.add_argument(
            '--test-performance',
            action='store_true',
            help='测试缓存性能'
        )
        parser.add_argument(
            '--invalidate-menu',
            type=int,
            help='清除指定菜单的缓存'
        )
    
    def handle(self, *args, **options):
        self.stdout.write('菜单缓存管理工具')
        self.stdout.write('=' * 50)
        
        if options['stats']:
            self.show_cache_stats()
        
        if options['clear']:
            self.clear_all_cache()
        
        if options['clear_user']:
            self.clear_user_cache(options['clear_user'])
        
        if options['warm_up']:
            self.warm_up_cache()
        
        if options['warm_up_users']:
            user_ids = [int(uid.strip()) for uid in options['warm_up_users'].split(',')]
            self.warm_up_cache(user_ids)
        
        if options['test_performance']:
            self.test_cache_performance()
        
        if options['invalidate_menu']:
            self.invalidate_menu_cache(options['invalidate_menu'])
        
        # 如果没有指定任何操作，显示帮助信息
        if not any([
            options['stats'], options['clear'], options['clear_user'],
            options['warm_up'], options['warm_up_users'], options['test_performance'],
            options['invalidate_menu']
        ]):
            self.show_help()
    
    def show_cache_stats(self):
        """显示缓存统计信息"""
        self.stdout.write('\n📊 缓存统计信息')
        self.stdout.write('-' * 30)
        
        stats = MenuCacheManager.get_cache_stats()
        
        if stats.get('redis_connected'):
            self.stdout.write(f'✅ Redis连接状态: 已连接')
            self.stdout.write(f'📦 Redis版本: {stats.get("redis_version", "未知")}')
            self.stdout.write(f'💾 内存使用: {stats.get("used_memory", "未知")}')
            self.stdout.write(f'🔑 总键数量: {stats.get("total_keys", 0)}')
            self.stdout.write(f'🍽️ 菜单缓存键: {stats.get("menu_cache_keys", 0)}')
            
            # 显示缓存键类型分布
            key_types = stats.get('key_types', {})
            if key_types:
                self.stdout.write('\n📋 缓存键类型分布:')
                for key_type, count in key_types.items():
                    self.stdout.write(f'  {key_type}: {count} 个')
        else:
            self.stdout.write(f'❌ Redis连接状态: 连接失败')
            self.stdout.write(f'❗ 错误信息: {stats.get("error", "未知错误")}')
        
        # 显示缓存配置
        self.stdout.write('\n⚙️ 缓存配置:')
        self.stdout.write(f'  缓存前缀: {stats.get("cache_prefix")}')
        self.stdout.write(f'  缓存版本: {stats.get("cache_version")}')
        
        timeouts = stats.get('cache_timeouts', {})
        if timeouts:
            self.stdout.write('\n⏰ 缓存超时配置:')
            for cache_type, timeout in timeouts.items():
                minutes = timeout // 60
                seconds = timeout % 60
                self.stdout.write(f'  {cache_type}: {minutes}分{seconds}秒')
    
    def clear_all_cache(self):
        """清除所有缓存"""
        self.stdout.write('\n🧹 清除所有菜单缓存')
        self.stdout.write('-' * 30)
        
        if MenuCacheManager.clear_all_menu_cache():
            self.stdout.write('✅ 所有菜单缓存已清除')
        else:
            self.stdout.write('❌ 清除缓存失败')
    
    def clear_user_cache(self, user_id):
        """清除用户缓存"""
        self.stdout.write(f'\n🧹 清除用户 {user_id} 的缓存')
        self.stdout.write('-' * 30)
        
        try:
            user = User.objects.get(id=user_id)
            if MenuCacheManager.invalidate_user_cache(user_id):
                self.stdout.write(f'✅ 用户 {user.username} 的缓存已清除')
            else:
                self.stdout.write(f'❌ 清除用户缓存失败')
        except User.DoesNotExist:
            self.stdout.write(f'❌ 用户 {user_id} 不存在')
    
    def warm_up_cache(self, user_ids=None):
        """预热缓存"""
        self.stdout.write('\n🔥 预热菜单缓存')
        self.stdout.write('-' * 30)
        
        if user_ids:
            self.stdout.write(f'预热指定用户: {user_ids}')
        else:
            self.stdout.write('预热所有活跃用户缓存')
        
        stats = MenuCacheManager.warm_up_cache(user_ids)
        
        self.stdout.write(f'✅ 处理用户数: {stats["users_processed"]}')
        self.stdout.write(f'🌳 缓存菜单树: {stats["menu_trees_cached"]}')
        self.stdout.write(f'🔐 缓存权限: {stats["permissions_cached"]}')
        
        if stats['errors'] > 0:
            self.stdout.write(f'❌ 错误数量: {stats["errors"]}')
        else:
            self.stdout.write('✅ 预热完成，无错误')
    
    def test_cache_performance(self):
        """测试缓存性能"""
        self.stdout.write('\n⚡ 测试缓存性能')
        self.stdout.write('-' * 30)
        
        # 获取测试用户
        test_user = User.objects.filter(is_active=True).first()
        if not test_user:
            self.stdout.write('❌ 没有找到测试用户')
            return
        
        import time
        
        # 测试菜单树缓存性能
        self.stdout.write(f'测试用户: {test_user.username} (ID: {test_user.id})')
        
        # 清除缓存
        MenuCacheManager.invalidate_user_cache(test_user.id)
        
        # 测试首次加载（无缓存）
        start_time = time.time()
        menu_tree = MenuCacheManager.get_user_menu_tree(test_user.id, 'view')
        first_load_time = time.time() - start_time
        
        if menu_tree is None:
            # 如果缓存为空，构建并缓存
            from menus.models import MenuPermissionManager
            start_time = time.time()
            menu_tree_roots = MenuPermissionManager.build_user_menu_tree(test_user, 'view')
            build_time = time.time() - start_time
            
            # 缓存菜单树
            start_time = time.time()
            MenuCacheManager.cache_user_menu_tree(test_user.id, menu_tree_roots, 'view')
            cache_time = time.time() - start_time
            
            self.stdout.write(f'🔨 构建菜单树时间: {build_time:.4f}秒')
            self.stdout.write(f'💾 缓存写入时间: {cache_time:.4f}秒')
        
        # 测试缓存读取
        start_time = time.time()
        cached_menu_tree = MenuCacheManager.get_user_menu_tree(test_user.id, 'view')
        cache_read_time = time.time() - start_time
        
        self.stdout.write(f'📖 缓存读取时间: {cache_read_time:.4f}秒')
        
        if cached_menu_tree:
            self.stdout.write(f'📊 菜单树大小: {len(cached_menu_tree)} 个根菜单')
        
        # 性能提升计算
        if menu_tree is None and 'build_time' in locals():
            improvement = (build_time / cache_read_time) if cache_read_time > 0 else 0
            self.stdout.write(f'🚀 性能提升: {improvement:.1f}倍')
    
    def invalidate_menu_cache(self, menu_id):
        """清除菜单缓存"""
        self.stdout.write(f'\n🧹 清除菜单 {menu_id} 的缓存')
        self.stdout.write('-' * 30)
        
        try:
            menu = Menu.objects.get(id=menu_id)
            if MenuCacheManager.invalidate_menu_cache(menu_id):
                self.stdout.write(f'✅ 菜单 "{menu.name}" 的缓存已清除')
            else:
                self.stdout.write(f'❌ 清除菜单缓存失败')
        except Menu.DoesNotExist:
            self.stdout.write(f'❌ 菜单 {menu_id} 不存在')
    
    def show_help(self):
        """显示帮助信息"""
        self.stdout.write('\n📖 使用说明')
        self.stdout.write('-' * 30)
        self.stdout.write('可用命令:')
        self.stdout.write('  --stats                    显示缓存统计信息')
        self.stdout.write('  --clear                    清除所有菜单缓存')
        self.stdout.write('  --clear-user <user_id>     清除指定用户的缓存')
        self.stdout.write('  --warm-up                  预热所有活跃用户的缓存')
        self.stdout.write('  --warm-up-users <ids>      预热指定用户的缓存')
        self.stdout.write('  --test-performance         测试缓存性能')
        self.stdout.write('  --invalidate-menu <id>     清除指定菜单的缓存')
        
        self.stdout.write('\n📝 使用示例:')
        self.stdout.write('  python manage.py menu_cache --stats')
        self.stdout.write('  python manage.py menu_cache --clear')
        self.stdout.write('  python manage.py menu_cache --warm-up')
        self.stdout.write('  python manage.py menu_cache --clear-user 1')
        self.stdout.write('  python manage.py menu_cache --warm-up-users "1,2,3"')
        self.stdout.write('  python manage.py menu_cache --test-performance')
        
        # 显示系统状态
        self.stdout.write('\n📊 系统状态:')
        total_menus = Menu.objects.count()
        active_menus = Menu.objects.filter(is_active=True).count()
        total_users = User.objects.filter(is_active=True).count()
        total_permissions = MenuPermission.objects.count()
        
        self.stdout.write(f'  菜单总数: {total_menus}')
        self.stdout.write(f'  活跃菜单: {active_menus}')
        self.stdout.write(f'  活跃用户: {total_users}')
        self.stdout.write(f'  菜单权限: {total_permissions}')
