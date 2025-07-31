"""
SimpleUI动态菜单集成模块
将数据库中的动态菜单转换为SimpleUI格式
"""

import logging
from django.core.cache import cache
from django.conf import settings

logger = logging.getLogger(__name__)


def get_dynamic_simpleui_config(request=None):
    """
    获取动态的SimpleUI配置
    从数据库读取菜单数据并转换为SimpleUI格式
    
    Args:
        request: Django请求对象（可选）
        
    Returns:
        dict: SimpleUI配置字典
    """
    try:
        # 获取当前用户（如果有request的话）
        user = getattr(request, 'user', None) if request else None
        
        # 生成缓存键
        cache_key = f"simpleui_config_{user.id if user and user.is_authenticated else 'anonymous'}"
        
        # 尝试从缓存获取
        cached_config = cache.get(cache_key)
        if cached_config:
            return cached_config
        
        # 导入Menu模型
        from .models import Menu
        
        # 获取所有激活的根菜单
        root_menus = Menu.objects.filter(
            parent=None, 
            is_active=True
        ).order_by('order')
        
        # 构建动态菜单列表
        dynamic_menus = []
        
        for menu in root_menus:
            # 检查用户权限（如果有用户的话）
            if user and user.is_authenticated:
                if not menu.has_permission(user):
                    continue
            
            # 构建菜单项
            menu_item = {
                'name': menu.name,
                'icon': menu.icon or 'fas fa-circle',
                'url': menu.url or '#',
            }
            
            # 获取子菜单
            children = menu.get_children().filter(is_active=True).order_by('order')
            if children.exists():
                models = []
                for child in children:
                    # 检查子菜单权限
                    if user and user.is_authenticated:
                        if not child.has_permission(user):
                            continue
                    
                    child_item = {
                        'name': child.name,
                        'icon': child.icon or 'fas fa-circle',
                        'url': child.url or '#',
                    }
                    
                    # 检查是否有三级菜单
                    grandchildren = child.get_children().filter(is_active=True).order_by('order')
                    if grandchildren.exists():
                        child_models = []
                        for grandchild in grandchildren:
                            # 检查三级菜单权限
                            if user and user.is_authenticated:
                                if not grandchild.has_permission(user):
                                    continue
                            
                            grandchild_item = {
                                'name': grandchild.name,
                                'icon': grandchild.icon or 'fas fa-circle',
                                'url': grandchild.url or '#',
                            }
                            child_models.append(grandchild_item)
                        
                        if child_models:
                            child_item['models'] = child_models
                    
                    models.append(child_item)
                
                if models:
                    menu_item['models'] = models
            
            dynamic_menus.append(menu_item)
        
        # 构建完整的SimpleUI配置
        config = {
            'system_keep': False,  # 不保留系统默认菜单
            'dynamic': True,       # 启用动态菜单
            'menus': dynamic_menus
        }
        
        # 缓存配置（5分钟）
        cache.set(cache_key, config, 300)
        
        logger.info(f"成功生成SimpleUI动态配置，包含 {len(dynamic_menus)} 个根菜单")
        return config
        
    except Exception as e:
        logger.error(f"生成SimpleUI动态配置失败: {e}")
        # 返回默认配置
        return {
            'system_keep': True,  # 出错时保留系统菜单
            'dynamic': False,
            'menus': []
        }


def clear_simpleui_cache(user_id=None):
    """
    清除SimpleUI配置缓存
    
    Args:
        user_id: 用户ID，如果为None则清除所有缓存
    """
    try:
        if user_id:
            cache_key = f"simpleui_config_{user_id}"
            cache.delete(cache_key)
        else:
            # 清除所有SimpleUI相关缓存
            cache.delete_pattern("simpleui_config_*")
        
        logger.info(f"已清除SimpleUI配置缓存 (user_id: {user_id})")
        
    except Exception as e:
        logger.error(f"清除SimpleUI配置缓存失败: {e}")


class SimpleUIMenuManager:
    """
    SimpleUI菜单管理器
    提供菜单配置的统一管理接口
    """
    
    @staticmethod
    def get_config(request=None):
        """获取SimpleUI配置"""
        return get_dynamic_simpleui_config(request)
    
    @staticmethod
    def clear_cache(user_id=None):
        """清除缓存"""
        clear_simpleui_cache(user_id)
    
    @staticmethod
    def refresh_config():
        """刷新配置（清除所有缓存）"""
        clear_simpleui_cache()


# 全局管理器实例
simpleui_manager = SimpleUIMenuManager()
