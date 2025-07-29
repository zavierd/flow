"""
清除菜单缓存的管理命令
"""

from django.core.management.base import BaseCommand
from django.core.cache import cache
from menus.context_processors import clear_menu_cache


class Command(BaseCommand):
    help = '清除菜单缓存'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--user-id',
            type=int,
            help='指定用户ID，只清除该用户的菜单缓存'
        )
        
        parser.add_argument(
            '--all',
            action='store_true',
            help='清除所有缓存（包括非菜单缓存）'
        )
    
    def handle(self, *args, **options):
        user_id = options.get('user_id')
        clear_all = options.get('all')
        
        if clear_all:
            cache.clear()
            self.stdout.write(
                self.style.SUCCESS('已清除所有缓存')
            )
        elif user_id:
            clear_menu_cache(user_id)
            self.stdout.write(
                self.style.SUCCESS(f'已清除用户 {user_id} 的菜单缓存')
            )
        else:
            clear_menu_cache()
            self.stdout.write(
                self.style.SUCCESS('已清除所有菜单缓存')
            )
