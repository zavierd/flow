"""
菜单缓存管理器
提供高性能的菜单数据缓存功能，优化菜单加载性能
"""

import json
import hashlib
from typing import Dict, List, Optional, Any, Union
from datetime import datetime, timedelta

from django.core.cache import cache
from django.conf import settings
from django.contrib.auth.models import User
from django.utils import timezone
from django.db.models import Q

from .models import Menu, MenuPermission


class MenuCacheManager:
    """
    菜单缓存管理器
    提供菜单数据的高效缓存和管理功能
    """
    
    # 缓存键前缀
    CACHE_PREFIX = 'menu_cache'
    
    # 缓存时间配置（秒）
    CACHE_TIMEOUTS = {
        'menu_tree': 300,           # 菜单树缓存 5分钟
        'user_permissions': 600,    # 用户权限缓存 10分钟
        'menu_data': 1800,         # 菜单数据缓存 30分钟
        'rendered_html': 300,       # 渲染HTML缓存 5分钟
        'permission_summary': 900,  # 权限摘要缓存 15分钟
    }
    
    # 缓存版本（用于批量失效）
    CACHE_VERSION = 1
    
    @classmethod
    def _get_cache_key(cls, key_type: str, *args, **kwargs) -> str:
        """
        生成缓存键
        
        Args:
            key_type: 缓存类型
            *args: 位置参数
            **kwargs: 关键字参数
        
        Returns:
            缓存键字符串
        """
        # 构建基础键
        base_key = f"{cls.CACHE_PREFIX}:{key_type}"
        
        # 添加参数
        if args:
            args_str = ':'.join(str(arg) for arg in args)
            base_key += f":{args_str}"
        
        if kwargs:
            # 对kwargs进行排序以确保一致性
            sorted_kwargs = sorted(kwargs.items())
            kwargs_str = ':'.join(f"{k}={v}" for k, v in sorted_kwargs)
            base_key += f":{kwargs_str}"
        
        # 如果键太长，使用哈希
        if len(base_key) > 200:
            hash_obj = hashlib.md5(base_key.encode('utf-8'))
            base_key = f"{cls.CACHE_PREFIX}:{key_type}:hash:{hash_obj.hexdigest()}"
        
        return base_key
    
    @classmethod
    def get_user_menu_tree_cache_key(cls, user_id: int, permission_type: str = 'view') -> str:
        """获取用户菜单树缓存键"""
        return cls._get_cache_key('user_menu_tree', user_id, permission_type)
    
    @classmethod
    def get_user_permissions_cache_key(cls, user_id: int) -> str:
        """获取用户权限缓存键"""
        return cls._get_cache_key('user_permissions', user_id)
    
    @classmethod
    def get_menu_data_cache_key(cls, menu_id: int) -> str:
        """获取菜单数据缓存键"""
        return cls._get_cache_key('menu_data', menu_id)
    
    @classmethod
    def get_rendered_html_cache_key(cls, user_id: int, template_name: str, permission_type: str = 'view') -> str:
        """获取渲染HTML缓存键"""
        return cls._get_cache_key('rendered_html', user_id, template_name, permission_type)
    
    @classmethod
    def get_permission_summary_cache_key(cls, user_id: int, menu_codes: Optional[List[str]] = None) -> str:
        """获取权限摘要缓存键"""
        if menu_codes:
            menu_codes_str = ','.join(sorted(menu_codes))
            return cls._get_cache_key('permission_summary', user_id, menu_codes_str)
        return cls._get_cache_key('permission_summary', user_id, 'all')
    
    @classmethod
    def cache_user_menu_tree(cls, user_id: int, menu_tree: List[Dict], permission_type: str = 'view') -> bool:
        """
        缓存用户菜单树
        
        Args:
            user_id: 用户ID
            menu_tree: 菜单树数据
            permission_type: 权限类型
        
        Returns:
            是否缓存成功
        """
        try:
            cache_key = cls.get_user_menu_tree_cache_key(user_id, permission_type)
            cache_data = {
                'menu_tree': menu_tree,
                'cached_at': timezone.now().isoformat(),
                'permission_type': permission_type,
                'user_id': user_id,
                'version': cls.CACHE_VERSION
            }
            
            timeout = cls.CACHE_TIMEOUTS['menu_tree']
            cache.set(cache_key, cache_data, timeout, version=cls.CACHE_VERSION)
            return True
        
        except Exception as e:
            if getattr(settings, 'DEBUG', False):
                print(f"Menu tree cache error: {e}")
            return False
    
    @classmethod
    def get_user_menu_tree(cls, user_id: int, permission_type: str = 'view') -> Optional[List[Dict]]:
        """
        获取缓存的用户菜单树
        
        Args:
            user_id: 用户ID
            permission_type: 权限类型
        
        Returns:
            菜单树数据或None
        """
        try:
            cache_key = cls.get_user_menu_tree_cache_key(user_id, permission_type)
            cache_data = cache.get(cache_key, version=cls.CACHE_VERSION)
            
            if cache_data and isinstance(cache_data, dict):
                # 验证缓存数据的完整性
                if all(key in cache_data for key in ['menu_tree', 'cached_at', 'user_id']):
                    return cache_data['menu_tree']
            
            return None
        
        except Exception as e:
            if getattr(settings, 'DEBUG', False):
                print(f"Menu tree cache retrieval error: {e}")
            return None
    
    @classmethod
    def cache_user_permissions(cls, user_id: int, permissions_data: Dict) -> bool:
        """
        缓存用户权限数据
        
        Args:
            user_id: 用户ID
            permissions_data: 权限数据
        
        Returns:
            是否缓存成功
        """
        try:
            cache_key = cls.get_user_permissions_cache_key(user_id)
            cache_data = {
                'permissions': permissions_data,
                'cached_at': timezone.now().isoformat(),
                'user_id': user_id,
                'version': cls.CACHE_VERSION
            }
            
            timeout = cls.CACHE_TIMEOUTS['user_permissions']
            cache.set(cache_key, cache_data, timeout, version=cls.CACHE_VERSION)
            return True
        
        except Exception as e:
            if getattr(settings, 'DEBUG', False):
                print(f"User permissions cache error: {e}")
            return False
    
    @classmethod
    def get_user_permissions(cls, user_id: int) -> Optional[Dict]:
        """
        获取缓存的用户权限数据
        
        Args:
            user_id: 用户ID
        
        Returns:
            权限数据或None
        """
        try:
            cache_key = cls.get_user_permissions_cache_key(user_id)
            cache_data = cache.get(cache_key, version=cls.CACHE_VERSION)
            
            if cache_data and isinstance(cache_data, dict):
                if 'permissions' in cache_data:
                    return cache_data['permissions']
            
            return None
        
        except Exception as e:
            if getattr(settings, 'DEBUG', False):
                print(f"User permissions cache retrieval error: {e}")
            return None
    
    @classmethod
    def cache_rendered_html(cls, user_id: int, template_name: str, html_content: str, permission_type: str = 'view') -> bool:
        """
        缓存渲染的HTML内容
        
        Args:
            user_id: 用户ID
            template_name: 模板名称
            html_content: HTML内容
            permission_type: 权限类型
        
        Returns:
            是否缓存成功
        """
        try:
            cache_key = cls.get_rendered_html_cache_key(user_id, template_name, permission_type)
            cache_data = {
                'html_content': html_content,
                'template_name': template_name,
                'cached_at': timezone.now().isoformat(),
                'user_id': user_id,
                'permission_type': permission_type,
                'version': cls.CACHE_VERSION
            }
            
            timeout = cls.CACHE_TIMEOUTS['rendered_html']
            cache.set(cache_key, cache_data, timeout, version=cls.CACHE_VERSION)
            return True
        
        except Exception as e:
            if getattr(settings, 'DEBUG', False):
                print(f"Rendered HTML cache error: {e}")
            return False
    
    @classmethod
    def get_rendered_html(cls, user_id: int, template_name: str, permission_type: str = 'view') -> Optional[str]:
        """
        获取缓存的渲染HTML内容
        
        Args:
            user_id: 用户ID
            template_name: 模板名称
            permission_type: 权限类型
        
        Returns:
            HTML内容或None
        """
        try:
            cache_key = cls.get_rendered_html_cache_key(user_id, template_name, permission_type)
            cache_data = cache.get(cache_key, version=cls.CACHE_VERSION)
            
            if cache_data and isinstance(cache_data, dict):
                if 'html_content' in cache_data:
                    return cache_data['html_content']
            
            return None
        
        except Exception as e:
            if getattr(settings, 'DEBUG', False):
                print(f"Rendered HTML cache retrieval error: {e}")
            return None
    
    @classmethod
    def invalidate_user_cache(cls, user_id: int) -> bool:
        """
        清除用户相关的所有缓存
        
        Args:
            user_id: 用户ID
        
        Returns:
            是否清除成功
        """
        try:
            # 清除用户菜单树缓存
            for permission_type in ['view', 'access', 'manage', 'admin']:
                cache_key = cls.get_user_menu_tree_cache_key(user_id, permission_type)
                cache.delete(cache_key, version=cls.CACHE_VERSION)
            
            # 清除用户权限缓存
            cache_key = cls.get_user_permissions_cache_key(user_id)
            cache.delete(cache_key, version=cls.CACHE_VERSION)
            
            # 清除渲染HTML缓存（常用模板）
            common_templates = [
                'menus/menu.html',
                'menus/sidebar_menu.html',
                'menus/navbar_menu.html',
                'menus/dropdown_menu.html'
            ]
            
            for template_name in common_templates:
                for permission_type in ['view', 'access', 'manage', 'admin']:
                    cache_key = cls.get_rendered_html_cache_key(user_id, template_name, permission_type)
                    cache.delete(cache_key, version=cls.CACHE_VERSION)
            
            # 清除权限摘要缓存
            cache_key = cls.get_permission_summary_cache_key(user_id)
            cache.delete(cache_key, version=cls.CACHE_VERSION)
            
            return True
        
        except Exception as e:
            if getattr(settings, 'DEBUG', False):
                print(f"User cache invalidation error: {e}")
            return False
    
    @classmethod
    def invalidate_menu_cache(cls, menu_id: int) -> bool:
        """
        清除菜单相关的缓存
        
        Args:
            menu_id: 菜单ID
        
        Returns:
            是否清除成功
        """
        try:
            # 清除菜单数据缓存
            cache_key = cls.get_menu_data_cache_key(menu_id)
            cache.delete(cache_key, version=cls.CACHE_VERSION)
            
            # 由于菜单变更可能影响所有用户，这里可以选择清除所有用户缓存
            # 或者实现更精细的缓存失效策略
            
            return True
        
        except Exception as e:
            if getattr(settings, 'DEBUG', False):
                print(f"Menu cache invalidation error: {e}")
            return False
    
    @classmethod
    def clear_all_menu_cache(cls) -> bool:
        """
        清除所有菜单相关缓存
        
        Returns:
            是否清除成功
        """
        try:
            # 使用缓存版本号进行批量清除
            cls.CACHE_VERSION += 1
            
            # 或者使用模式匹配删除（如果Redis支持）
            try:
                from django_redis import get_redis_connection
                redis_conn = get_redis_connection("default")
                
                # 获取所有匹配的键
                pattern = f"{cls.CACHE_PREFIX}:*"
                keys = redis_conn.keys(pattern)
                
                if keys:
                    redis_conn.delete(*keys)
                
                return True
            
            except Exception:
                # 如果Redis操作失败，回退到版本号方式
                return True
        
        except Exception as e:
            if getattr(settings, 'DEBUG', False):
                print(f"Clear all menu cache error: {e}")
            return False
    
    @classmethod
    def get_cache_stats(cls) -> Dict[str, Any]:
        """
        获取缓存统计信息
        
        Returns:
            缓存统计数据
        """
        try:
            from django_redis import get_redis_connection
            redis_conn = get_redis_connection("default")
            
            # 获取Redis信息
            redis_info = redis_conn.info()
            
            # 统计菜单缓存键数量
            pattern = f"{cls.CACHE_PREFIX}:*"
            menu_cache_keys = redis_conn.keys(pattern)
            
            stats = {
                'redis_connected': True,
                'redis_version': redis_info.get('redis_version', 'unknown'),
                'used_memory': redis_info.get('used_memory_human', 'unknown'),
                'total_keys': redis_info.get('db0', {}).get('keys', 0) if 'db0' in redis_info else 0,
                'menu_cache_keys': len(menu_cache_keys),
                'cache_timeouts': cls.CACHE_TIMEOUTS,
                'cache_version': cls.CACHE_VERSION,
                'cache_prefix': cls.CACHE_PREFIX,
            }
            
            # 按类型统计缓存键
            key_types = {}
            for key in menu_cache_keys:
                key_str = key.decode('utf-8') if isinstance(key, bytes) else key
                parts = key_str.split(':')
                if len(parts) >= 3:
                    key_type = parts[2]
                    key_types[key_type] = key_types.get(key_type, 0) + 1
            
            stats['key_types'] = key_types
            
            return stats
        
        except Exception as e:
            return {
                'redis_connected': False,
                'error': str(e),
                'cache_timeouts': cls.CACHE_TIMEOUTS,
                'cache_version': cls.CACHE_VERSION,
                'cache_prefix': cls.CACHE_PREFIX,
            }
    
    @classmethod
    def warm_up_cache(cls, user_ids: Optional[List[int]] = None) -> Dict[str, int]:
        """
        预热缓存
        
        Args:
            user_ids: 要预热的用户ID列表，为空则预热所有活跃用户
        
        Returns:
            预热统计信息
        """
        from .models import MenuPermissionManager
        
        stats = {
            'users_processed': 0,
            'menu_trees_cached': 0,
            'permissions_cached': 0,
            'errors': 0
        }
        
        try:
            # 获取要预热的用户
            if user_ids:
                users = User.objects.filter(id__in=user_ids, is_active=True)
            else:
                # 获取最近活跃的用户（最多100个）
                users = User.objects.filter(
                    is_active=True,
                    last_login__gte=timezone.now() - timedelta(days=30)
                ).order_by('-last_login')[:100]
            
            for user in users:
                try:
                    stats['users_processed'] += 1
                    
                    # 预热菜单树缓存
                    for permission_type in ['view', 'access', 'manage']:
                        try:
                            menu_tree = MenuPermissionManager.build_user_menu_tree(user, permission_type)
                            if cls.cache_user_menu_tree(user.id, menu_tree, permission_type):
                                stats['menu_trees_cached'] += 1
                        except Exception:
                            stats['errors'] += 1
                    
                    # 预热用户权限缓存
                    try:
                        accessible_menus = MenuPermissionManager.get_user_accessible_menus(user, 'view')
                        permissions_data = {
                            'accessible_menu_ids': [menu.id for menu in accessible_menus],
                            'menu_count': len(accessible_menus),
                            'timestamp': timezone.now().isoformat()
                        }
                        if cls.cache_user_permissions(user.id, permissions_data):
                            stats['permissions_cached'] += 1
                    except Exception:
                        stats['errors'] += 1
                
                except Exception:
                    stats['errors'] += 1
            
            return stats
        
        except Exception as e:
            stats['errors'] += 1
            if getattr(settings, 'DEBUG', False):
                print(f"Cache warm-up error: {e}")
            return stats
