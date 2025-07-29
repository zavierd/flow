"""
菜单管理上下文处理器
为模板提供动态菜单数据
"""

from django.core.cache import cache
from django.conf import settings
from .models import Menu


def dynamic_menu_context(request):
    """
    动态菜单上下文处理器
    为所有模板提供菜单数据
    """
    if not hasattr(request, 'user') or not request.user.is_authenticated:
        return {}
    
    user = request.user
    
    # 生成缓存键
    cache_key = f"menu_context_{user.id}_{user.is_superuser}"
    
    # 尝试从缓存获取
    cached_context = cache.get(cache_key)
    if cached_context is not None:
        return cached_context
    
    context = {}
    
    try:
        # 获取用户可访问的菜单
        root_menus = Menu.objects.filter(parent=None, is_active=True).order_by('order')
        
        user_menus = []
        for menu in root_menus:
            if menu.has_permission(user):
                menu_data = build_menu_data(menu, user)
                if menu_data:
                    user_menus.append(menu_data)
        
        context = {
            'dynamic_menus': user_menus,
            'menu_count': len(user_menus),
            'has_dynamic_menus': len(user_menus) > 0,
        }
        
        # 缓存结果（5分钟）
        cache.set(cache_key, context, 300)
        
    except Exception as e:
        # 如果出错，返回空上下文，避免影响页面渲染
        context = {
            'dynamic_menus': [],
            'menu_count': 0,
            'has_dynamic_menus': False,
        }
    
    return context


def jazzmin_menu_context(request):
    """
    为Jazzmin提供菜单数据的上下文处理器
    """
    if not hasattr(request, 'user') or not request.user.is_authenticated:
        return {}
    
    user = request.user
    
    # 生成缓存键
    cache_key = f"jazzmin_menu_{user.id}_{user.is_superuser}"
    
    # 尝试从缓存获取
    cached_context = cache.get(cache_key)
    if cached_context is not None:
        return cached_context
    
    context = {}
    
    try:
        # 构建Jazzmin兼容的菜单结构
        jazzmin_menus = build_jazzmin_menu_structure(user)
        
        context = {
            'jazzmin_dynamic_menus': jazzmin_menus,
            'jazzmin_menu_enabled': getattr(settings, 'JAZZMIN_DYNAMIC_MENU_ENABLED', True),
        }
        
        # 缓存结果（5分钟）
        cache.set(cache_key, context, 300)
        
    except Exception as e:
        context = {
            'jazzmin_dynamic_menus': [],
            'jazzmin_menu_enabled': False,
        }
    
    return context


def build_menu_data(menu, user, max_depth=3, current_depth=0):
    """
    构建菜单数据
    
    Args:
        menu: 菜单对象
        user: 用户对象
        max_depth: 最大深度
        current_depth: 当前深度
    
    Returns:
        菜单数据字典
    """
    if current_depth >= max_depth:
        return None
    
    menu_data = {
        'id': menu.id,
        'name': menu.name,
        'code': menu.code,
        'url': menu.url or '#',
        'icon': menu.icon or 'fas fa-circle',
        'is_external': menu.is_external,
        'target': menu.target,
        'level': menu.level,
        'order': menu.order,
        'children': []
    }
    
    # 获取子菜单
    children = menu.get_children_for_user(user)
    for child in children:
        child_data = build_menu_data(child, user, max_depth, current_depth + 1)
        if child_data:
            menu_data['children'].append(child_data)
    
    return menu_data


def build_jazzmin_menu_structure(user):
    """
    构建Jazzmin兼容的菜单结构
    
    Args:
        user: 用户对象
    
    Returns:
        Jazzmin菜单结构
    """
    jazzmin_menus = []
    
    # 获取根菜单
    root_menus = Menu.objects.filter(parent=None, is_active=True).order_by('order')
    
    for menu in root_menus:
        if menu.has_permission(user):
            jazzmin_menu = {
                'name': menu.name,
                'url': menu.url or '#',
                'icon': menu.icon or 'fas fa-circle',
                'new_window': menu.target == '_blank',
                'children': []
            }
            
            # 获取子菜单
            children = menu.get_children_for_user(user)
            for child in children:
                child_menu = {
                    'name': child.name,
                    'url': child.url or '#',
                    'icon': child.icon or 'fas fa-circle',
                    'new_window': child.target == '_blank',
                }
                jazzmin_menu['children'].append(child_menu)
            
            jazzmin_menus.append(jazzmin_menu)
    
    return jazzmin_menus


def clear_menu_cache(user_id=None):
    """
    清除菜单缓存
    
    Args:
        user_id: 用户ID，如果为空则清除所有菜单缓存
    """
    if user_id:
        # 清除特定用户的菜单缓存
        cache_patterns = [
            f"menu_context_{user_id}_*",
            f"jazzmin_menu_{user_id}_*",
            f"menu_root_{user_id}_*",
            f"user_menus_{user_id}_*",
        ]
        for pattern in cache_patterns:
            try:
                cache.delete_pattern(pattern)
            except AttributeError:
                # 如果缓存后端不支持delete_pattern，逐个删除
                for is_superuser in [True, False]:
                    cache.delete(pattern.replace('*', str(is_superuser)))
    else:
        # 清除所有菜单缓存
        try:
            cache.delete_pattern("menu_*")
            cache.delete_pattern("jazzmin_menu_*")
        except AttributeError:
            # 如果缓存后端不支持delete_pattern，清除整个缓存
            cache.clear()


def get_current_menu(request):
    """
    获取当前页面对应的菜单
    
    Args:
        request: HTTP请求对象
    
    Returns:
        当前菜单对象或None
    """
    if not hasattr(request, 'user') or not request.user.is_authenticated:
        return None
    
    current_path = request.path
    
    try:
        # 精确匹配
        menu = Menu.objects.filter(url=current_path, is_active=True).first()
        if menu and menu.has_permission(request.user):
            return menu
        
        # 前缀匹配
        menus = Menu.objects.filter(is_active=True).exclude(url='').order_by('-url')
        for menu in menus:
            if current_path.startswith(menu.url) and menu.has_permission(request.user):
                return menu
    except Exception:
        pass
    
    return None
