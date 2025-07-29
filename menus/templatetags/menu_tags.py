"""
菜单管理模板标签
提供动态菜单渲染功能
"""

from django import template
from django.core.cache import cache
from django.conf import settings
from django.utils.safestring import mark_safe
from django.contrib.auth.models import AnonymousUser
import json

from ..models import Menu, MenuPermission, MenuPermissionManager
from ..cache import MenuCacheManager

register = template.Library()


@register.simple_tag(takes_context=True)
def render_menu(context, menu_code=None, template_name='menus/menu.html', permission_type='view', use_cache=True):
    """
    渲染菜单 - 增强版，支持权限类型和动态渲染

    Args:
        context: 模板上下文
        menu_code: 菜单编码，如果为空则渲染所有根菜单
        template_name: 模板名称
        permission_type: 权限类型 (view, access, manage, admin)
        use_cache: 是否使用缓存

    Returns:
        渲染后的HTML
    """
    request = context.get('request')
    if not request or not hasattr(request, 'user'):
        return ''

    user = request.user

    # 匿名用户返回空
    if isinstance(user, AnonymousUser):
        return ''

    # 尝试从Redis缓存获取渲染的HTML
    if use_cache:
        cached_html = MenuCacheManager.get_rendered_html(user.id, template_name, permission_type)
        if cached_html is not None:
            return mark_safe(cached_html)

    # 使用MenuPermissionManager获取用户可访问的菜单
    try:
        if menu_code:
            # 获取特定菜单
            try:
                root_menu = Menu.objects.get(code=menu_code, is_active=True)
                if root_menu.has_permission(user, permission_type, request):
                    menu_tree = [build_menu_tree(root_menu, user, permission_type, request)]
                else:
                    menu_tree = []
            except Menu.DoesNotExist:
                return ''
        else:
            # 尝试从缓存获取用户菜单树
            if use_cache:
                cached_menu_tree = MenuCacheManager.get_user_menu_tree(user.id, permission_type)
                if cached_menu_tree is not None:
                    menu_tree = cached_menu_tree
                else:
                    # 缓存未命中，构建菜单树并缓存
                    menu_tree_roots = MenuPermissionManager.build_user_menu_tree(user, permission_type, request)
                    menu_tree = []
                    for menu in menu_tree_roots:
                        menu_data = build_menu_tree(menu, user, permission_type, request)
                        if menu_data:
                            menu_tree.append(menu_data)

                    # 缓存菜单树
                    MenuCacheManager.cache_user_menu_tree(user.id, menu_tree, permission_type)
            else:
                # 不使用缓存，直接构建
                menu_tree_roots = MenuPermissionManager.build_user_menu_tree(user, permission_type, request)
                menu_tree = []
                for menu in menu_tree_roots:
                    menu_data = build_menu_tree(menu, user, permission_type, request)
                    if menu_data:
                        menu_tree.append(menu_data)

        # 渲染模板
        menu_template = template.loader.get_template(template_name)
        rendered_html = menu_template.render({
            'menu_tree': menu_tree,
            'user': user,
            'request': request,
            'permission_type': permission_type,
            'current_menu': getattr(request, 'current_menu', None),
        })

        # 缓存渲染结果
        if use_cache:
            MenuCacheManager.cache_rendered_html(user.id, template_name, rendered_html, permission_type)

        return mark_safe(rendered_html)

    except Exception as e:
        # 渲染失败时返回空，避免影响页面显示
        if getattr(settings, 'DEBUG', False):
            return mark_safe(f'<!-- Menu render error: {e} -->')
        return ''


@register.simple_tag(takes_context=True)
def get_user_menus(context, permission_type='view', include_stats=True):
    """
    获取当前用户可访问的菜单数据 - 增强版

    Args:
        context: 模板上下文
        permission_type: 权限类型
        include_stats: 是否包含统计信息

    Returns:
        菜单数据字典
    """
    request = context.get('request')
    if not request or not hasattr(request, 'user'):
        return {}

    user = request.user

    # 匿名用户返回空数据
    if isinstance(user, AnonymousUser):
        return {
            'menus': [],
            'menu_count': 0,
            'has_menus': False,
            'permission_type': permission_type,
            'user_permissions': {}
        }

    # 尝试从Redis缓存获取用户权限数据
    cached_permissions = MenuCacheManager.get_user_permissions(user.id)
    if cached_permissions is not None and cached_permissions.get('permission_type') == permission_type:
        # 如果缓存的权限类型匹配，直接使用缓存数据
        return cached_permissions

    try:
        # 使用MenuPermissionManager获取菜单
        accessible_menus = MenuPermissionManager.get_user_accessible_menus(user, permission_type, request)
        menu_tree_roots = MenuPermissionManager.build_user_menu_tree(user, permission_type, request)

        menu_data = {
            'menus': [],
            'menu_count': 0,
            'has_menus': False,
            'permission_type': permission_type,
            'user_permissions': {}
        }

        # 构建菜单数据
        for menu in menu_tree_roots:
            menu_item = build_menu_tree(menu, user, permission_type, request)
            if menu_item:
                menu_data['menus'].append(menu_item)
                menu_data['menu_count'] += 1

        menu_data['has_menus'] = menu_data['menu_count'] > 0

        # 包含统计信息
        if include_stats:
            menu_data.update({
                'total_accessible_menus': len(accessible_menus),
                'root_menu_count': len(menu_tree_roots),
                'user_id': user.id,
                'username': user.username,
                'is_superuser': user.is_superuser,
            })

            # 获取用户权限摘要
            if accessible_menus:
                permission_summary = {}
                for menu in accessible_menus[:5]:  # 只统计前5个菜单的权限
                    summary = menu.get_permission_summary(user)
                    permission_summary[menu.code] = summary
                menu_data['user_permissions'] = permission_summary

        # 缓存用户权限数据
        MenuCacheManager.cache_user_permissions(user.id, menu_data)

        return menu_data

    except Exception as e:
        # 出错时返回空数据
        if getattr(settings, 'DEBUG', False):
            print(f"get_user_menus error: {e}")

        return {
            'menus': [],
            'menu_count': 0,
            'has_menus': False,
            'permission_type': permission_type,
            'user_permissions': {},
            'error': str(e) if getattr(settings, 'DEBUG', False) else None
        }


@register.simple_tag
def menu_json(menu_tree):
    """
    将菜单树转换为JSON格式
    
    Args:
        menu_tree: 菜单树数据
    
    Returns:
        JSON字符串
    """
    return mark_safe(json.dumps(menu_tree, ensure_ascii=False))


@register.filter
def has_menu_permission(menu, user):
    """
    检查用户是否有菜单权限

    Args:
        menu: 菜单对象
        user: 用户对象

    Returns:
        布尔值
    """
    if not menu or not user:
        return False

    return menu.has_permission(user)


@register.simple_tag
def check_menu_permission(menu, user, permission_type='view', request=None):
    """
    检查用户对菜单的特定权限类型

    Args:
        menu: 菜单对象
        user: 用户对象
        permission_type: 权限类型
        request: 请求对象

    Returns:
        布尔值
    """
    if not menu or not user:
        return False

    return menu.has_permission(user, permission_type, request)


@register.simple_tag(takes_context=True)
def render_dynamic_menu(context, menu_style='sidebar', permission_type='view', max_depth=3):
    """
    渲染动态菜单 - 根据样式自动选择模板

    Args:
        context: 模板上下文
        menu_style: 菜单样式 (sidebar, navbar, dropdown, breadcrumb)
        permission_type: 权限类型
        max_depth: 最大深度

    Returns:
        渲染后的HTML
    """
    template_map = {
        'sidebar': 'menus/sidebar_menu.html',
        'navbar': 'menus/navbar_menu.html',
        'dropdown': 'menus/dropdown_menu.html',
        'breadcrumb': 'menus/breadcrumb_menu.html',
        'mobile': 'menus/mobile_menu.html',
        'admin': 'menus/admin_menu.html',
        'responsive': 'menus/responsive_menu.html',
        'card': 'menus/card_menu.html',
        'list': 'menus/list_menu.html',
    }

    template_name = template_map.get(menu_style, 'menus/menu.html')

    return render_menu(context, template_name=template_name, permission_type=permission_type)


@register.simple_tag(takes_context=True)
def get_menu_permissions_summary(context, menu_codes=None):
    """
    获取菜单权限摘要

    Args:
        context: 模板上下文
        menu_codes: 菜单编码列表，为空则获取所有菜单

    Returns:
        权限摘要字典
    """
    request = context.get('request')
    if not request or not hasattr(request, 'user'):
        return {}

    user = request.user

    if isinstance(user, AnonymousUser):
        return {}

    summary = {
        'user_id': user.id,
        'username': user.username,
        'is_superuser': user.is_superuser,
        'menus': {},
        'total_menus': 0,
        'accessible_menus': 0,
        'permission_types': ['view', 'access', 'manage', 'admin']
    }

    # 获取菜单
    if menu_codes:
        menus = Menu.objects.filter(code__in=menu_codes, is_active=True)
    else:
        menus = Menu.objects.filter(is_active=True)[:10]  # 限制数量避免性能问题

    for menu in menus:
        menu_summary = menu.get_permission_summary(user)
        summary['menus'][menu.code] = {
            'id': menu.id,
            'name': menu.name,
            'code': menu.code,
            'url': menu.url,
            'permissions': menu_summary['permissions'],
            'sources': menu_summary['sources'],
            'has_any_permission': menu_summary['has_any_permission']
        }

        summary['total_menus'] += 1
        if menu_summary['has_any_permission']:
            summary['accessible_menus'] += 1

    return summary


@register.simple_tag
def get_menu_by_code(menu_code):
    """
    根据编码获取菜单对象

    Args:
        menu_code: 菜单编码

    Returns:
        菜单对象或None
    """
    try:
        return Menu.objects.get(code=menu_code, is_active=True)
    except Menu.DoesNotExist:
        return None


@register.simple_tag(takes_context=True)
def render_menu_item(context, menu, permission_type='view', show_children=True):
    """
    渲染单个菜单项

    Args:
        context: 模板上下文
        menu: 菜单对象
        permission_type: 权限类型
        show_children: 是否显示子菜单

    Returns:
        菜单项HTML
    """
    request = context.get('request')
    if not request or not hasattr(request, 'user'):
        return ''

    user = request.user

    if isinstance(user, AnonymousUser) or not menu.has_permission(user, permission_type, request):
        return ''

    menu_data = build_menu_tree(menu, user, permission_type, request, max_depth=1 if not show_children else 3)

    if not menu_data:
        return ''

    # 渲染单个菜单项模板
    try:
        menu_template = template.loader.get_template('menus/menu_item.html')
        rendered_html = menu_template.render({
            'menu_item': menu_data,
            'user': user,
            'request': request,
            'permission_type': permission_type,
            'show_children': show_children,
        })
        return mark_safe(rendered_html)
    except template.TemplateDoesNotExist:
        # 如果模板不存在，返回简单的HTML
        css_class = menu_data.get('css_class_string', '')
        icon = f'<i class="{menu_data["icon"]}"></i> ' if menu_data.get('icon') else ''
        target = f' target="{menu_data["target"]}"' if menu_data.get('target') != '_self' else ''

        html = f'''
        <li class="menu-item {css_class}">
            <a href="{menu_data["url"]}" {target}>
                {icon}{menu_data["name"]}
            </a>
        </li>
        '''
        return mark_safe(html)


@register.simple_tag(takes_context=True)
def render_responsive_menu(context, breakpoint='lg', mobile_style='mobile', desktop_style='navbar'):
    """
    渲染响应式菜单 - 根据设备类型自动选择模板

    Args:
        context: 模板上下文
        breakpoint: 响应式断点 (sm, md, lg, xl)
        mobile_style: 移动端菜单样式
        desktop_style: 桌面端菜单样式

    Returns:
        响应式菜单HTML
    """
    request = context.get('request')
    if not request:
        return ''

    # 检测用户代理
    user_agent = request.META.get('HTTP_USER_AGENT', '').lower()
    is_mobile = any(device in user_agent for device in ['mobile', 'android', 'iphone', 'ipad'])

    # 根据设备类型选择模板
    if is_mobile:
        template_style = mobile_style
    else:
        template_style = desktop_style

    # 渲染对应的菜单
    return render_dynamic_menu(context, template_style)


@register.simple_tag(takes_context=True)
def render_breadcrumb_navigation(context, show_home=True, max_items=5):
    """
    渲染面包屑导航

    Args:
        context: 模板上下文
        show_home: 是否显示首页链接
        max_items: 最大显示项目数

    Returns:
        面包屑导航HTML
    """
    request = context.get('request')
    if not request:
        return ''

    # 获取当前菜单
    current_menu = getattr(request, 'current_menu', None)
    if not current_menu:
        return ''

    # 构建面包屑路径
    breadcrumb_path = []
    menu = current_menu

    while menu and len(breadcrumb_path) < max_items:
        breadcrumb_path.insert(0, {
            'id': menu.id,
            'name': menu.name,
            'url': menu.url,
            'icon': menu.icon,
            'is_external': menu.is_external,
            'target': menu.target,
        })
        menu = menu.parent

    # 如果路径太长，进行截断
    if len(breadcrumb_path) > max_items:
        breadcrumb_path = breadcrumb_path[-max_items:]
        breadcrumb_path.insert(0, {'name': '...', 'url': '#'})

    # 渲染面包屑模板
    try:
        breadcrumb_template = template.loader.get_template('menus/breadcrumb_menu.html')
        rendered_html = breadcrumb_template.render({
            'breadcrumb_path': breadcrumb_path,
            'current_menu': current_menu,
            'show_home': show_home,
            'request': request,
        })
        return mark_safe(rendered_html)
    except template.TemplateDoesNotExist:
        return ''


@register.simple_tag(takes_context=True)
def render_menu_card_grid(context, permission_type='view', columns=3, show_icons=True):
    """
    渲染卡片网格菜单

    Args:
        context: 模板上下文
        permission_type: 权限类型
        columns: 列数
        show_icons: 是否显示图标

    Returns:
        卡片网格菜单HTML
    """
    request = context.get('request')
    if not request or not hasattr(request, 'user'):
        return ''

    user = request.user

    if isinstance(user, AnonymousUser):
        return ''

    # 获取用户可访问的菜单
    try:
        accessible_menus = MenuPermissionManager.get_user_accessible_menus(user, permission_type, request)

        # 只获取根菜单
        root_menus = [menu for menu in accessible_menus if menu.parent is None]

        # 构建卡片数据
        menu_cards = []
        for menu in root_menus:
            card_data = {
                'id': menu.id,
                'name': menu.name,
                'url': menu.url,
                'icon': menu.icon if show_icons else None,
                'description': getattr(menu, 'description', ''),
                'children_count': menu.get_children().filter(is_active=True).count(),
                'permissions': menu.get_permission_summary(user)['permissions'],
            }
            menu_cards.append(card_data)

        # 生成卡片HTML
        cards_html = '<div class="menu-card-grid" style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; padding: 20px;">'

        for card in menu_cards:
            icon_html = f'<i class="{card["icon"]}" style="font-size: 2rem; color: #007bff; margin-bottom: 10px;"></i>' if card['icon'] else ''
            children_badge = f'<span class="badge bg-secondary">{card["children_count"]} 项</span>' if card['children_count'] > 0 else ''

            card_html = f'''
            <div class="menu-card" style="background: white; border-radius: 8px; padding: 20px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); text-align: center; transition: transform 0.3s ease;">
                {icon_html}
                <h5 style="margin: 10px 0; color: #333;">{card["name"]}</h5>
                <p style="color: #666; font-size: 14px; margin-bottom: 15px;">{card["description"]}</p>
                <div style="margin-bottom: 15px;">{children_badge}</div>
                <a href="{card["url"]}" class="btn btn-primary btn-sm">访问</a>
            </div>
            '''
            cards_html += card_html

        cards_html += '</div>'

        return mark_safe(cards_html)

    except Exception as e:
        if getattr(settings, 'DEBUG', False):
            return mark_safe(f'<!-- Menu card grid error: {e} -->')
        return ''


@register.simple_tag
def get_menu_statistics():
    """
    获取菜单统计信息

    Returns:
        菜单统计数据
    """
    try:
        from django.db import models

        stats = {
            'total_menus': Menu.objects.count(),
            'active_menus': Menu.objects.filter(is_active=True).count(),
            'root_menus': Menu.objects.filter(parent=None, is_active=True).count(),
            'total_permissions': MenuPermission.objects.count(),
            'permission_types': list(MenuPermission.objects.values('permission_type').annotate(
                count=models.Count('id')
            )),
        }
        return stats
    except Exception as e:
        if getattr(settings, 'DEBUG', False):
            print(f"get_menu_statistics error: {e}")
            import traceback
            traceback.print_exc()
        return {
            'total_menus': 0,
            'active_menus': 0,
            'root_menus': 0,
            'total_permissions': 0,
            'permission_types': [],
            'error': str(e) if getattr(settings, 'DEBUG', False) else None
        }


@register.filter
def device_class(request):
    """
    根据设备类型返回CSS类

    Args:
        request: 请求对象

    Returns:
        设备类型CSS类
    """
    if not request:
        return ''

    user_agent = request.META.get('HTTP_USER_AGENT', '').lower()

    if 'mobile' in user_agent:
        return 'device-mobile'
    elif 'tablet' in user_agent or 'ipad' in user_agent:
        return 'device-tablet'
    else:
        return 'device-desktop'


@register.simple_tag(takes_context=True)
def menu_debug_info(context):
    """
    显示菜单调试信息（仅在DEBUG模式下）

    Args:
        context: 模板上下文

    Returns:
        调试信息HTML
    """
    if not getattr(settings, 'DEBUG', False):
        return ''

    request = context.get('request')
    if not request:
        return ''

    debug_info = {
        'current_path': request.path,
        'current_menu': getattr(request, 'current_menu', None),
        'user_authenticated': request.user.is_authenticated,
        'user_superuser': getattr(request.user, 'is_superuser', False),
        'cache_stats': MenuCacheManager.get_cache_stats(),
    }

    debug_html = f'''
    <div class="menu-debug-info" style="position: fixed; bottom: 10px; right: 10px; background: rgba(0,0,0,0.8); color: white; padding: 10px; border-radius: 5px; font-size: 12px; z-index: 10000; max-width: 300px;">
        <strong>菜单调试信息</strong><br>
        路径: {debug_info["current_path"]}<br>
        当前菜单: {debug_info["current_menu"].name if debug_info["current_menu"] else "无"}<br>
        用户认证: {"是" if debug_info["user_authenticated"] else "否"}<br>
        超级用户: {"是" if debug_info["user_superuser"] else "否"}<br>
        缓存连接: {"是" if debug_info["cache_stats"].get("redis_connected") else "否"}<br>
        缓存键数: {debug_info["cache_stats"].get("menu_cache_keys", 0)}
    </div>
    '''

    return mark_safe(debug_html)


@register.inclusion_tag('menus/breadcrumb.html', takes_context=True)
def render_breadcrumb(context, current_menu_code=None):
    """
    渲染面包屑导航
    
    Args:
        context: 模板上下文
        current_menu_code: 当前菜单编码
    
    Returns:
        面包屑HTML
    """
    breadcrumb = []
    
    if current_menu_code:
        try:
            current_menu = Menu.objects.get(code=current_menu_code, is_active=True)
            breadcrumb = current_menu.get_breadcrumb()
        except Menu.DoesNotExist:
            pass
    
    return {
        'breadcrumb': breadcrumb,
        'request': context.get('request'),
    }


def build_menu_tree(menu, user, permission_type='view', request=None, max_depth=3, current_depth=0):
    """
    构建菜单树 - 增强版，支持权限类型和详细信息

    Args:
        menu: 菜单对象
        user: 用户对象
        permission_type: 权限类型
        request: 请求对象
        max_depth: 最大深度
        current_depth: 当前深度

    Returns:
        菜单数据字典
    """
    if current_depth >= max_depth:
        return None

    # 检查权限
    if not menu.has_permission(user, permission_type, request):
        return None

    # 获取权限摘要
    permission_summary = menu.get_permission_summary(user)

    menu_data = {
        'id': menu.id,
        'name': menu.name,
        'code': menu.code,
        'url': menu.url,
        'icon': menu.icon,
        'is_external': menu.is_external,
        'target': menu.target,
        'level': getattr(menu, 'level', current_depth),
        'order': menu.order,
        'is_active': menu.is_active,
        'children': [],

        # 权限信息
        'permissions': permission_summary['permissions'],
        'permission_sources': permission_summary['sources'],
        'has_permission': permission_summary['has_any_permission'],
        'current_permission_type': permission_type,

        # 状态信息
        'is_current': False,
        'is_parent_of_current': False,
        'has_children': False,
        'children_count': 0,

        # 显示信息
        'css_classes': [],
        'data_attributes': {},
    }

    # 检查是否为当前菜单
    if request and hasattr(request, 'current_menu') and request.current_menu:
        if menu.id == request.current_menu.id:
            menu_data['is_current'] = True
            menu_data['css_classes'].append('active')
        elif request.current_menu in menu.get_descendants(include_self=False):
            menu_data['is_parent_of_current'] = True
            menu_data['css_classes'].append('parent-active')

    # 根据URL匹配当前页面
    if request and menu.url and request.path.startswith(menu.url.rstrip('/')):
        menu_data['is_current'] = True
        menu_data['css_classes'].append('active')

    # 获取子菜单
    children = menu.get_children_for_user(user, permission_type, request)
    for child in children:
        child_data = build_menu_tree(child, user, permission_type, request, max_depth, current_depth + 1)
        if child_data:
            menu_data['children'].append(child_data)
            menu_data['children_count'] += 1

    menu_data['has_children'] = menu_data['children_count'] > 0

    # 添加CSS类
    if menu_data['has_children']:
        menu_data['css_classes'].append('has-children')

    if menu.is_external:
        menu_data['css_classes'].append('external-link')

    # 添加数据属性
    menu_data['data_attributes'] = {
        'menu-id': menu.id,
        'menu-code': menu.code,
        'permission-type': permission_type,
        'has-children': str(menu_data['has_children']).lower(),
    }

    # 转换CSS类列表为字符串
    menu_data['css_class_string'] = ' '.join(menu_data['css_classes'])

    return menu_data


@register.simple_tag
def clear_menu_cache(user_id=None):
    """
    清除菜单缓存
    
    Args:
        user_id: 用户ID，如果为空则清除所有菜单缓存
    
    Returns:
        清除结果
    """
    if user_id:
        # 清除特定用户的菜单缓存
        cache_patterns = [
            f"menu_root_{user_id}_*",
            f"user_menus_{user_id}_*",
        ]
        for pattern in cache_patterns:
            cache.delete_pattern(pattern)
        return f"已清除用户 {user_id} 的菜单缓存"
    else:
        # 清除所有菜单缓存
        cache.delete_pattern("menu_*")
        cache.delete_pattern("user_menus_*")
        return "已清除所有菜单缓存"


@register.simple_tag(takes_context=True)
def get_active_menu(context, url_path=None):
    """
    获取当前激活的菜单
    
    Args:
        context: 模板上下文
        url_path: URL路径
    
    Returns:
        激活的菜单对象
    """
    request = context.get('request')
    if not request:
        return None
    
    current_path = url_path or request.path
    
    # 查找匹配的菜单
    try:
        # 精确匹配
        menu = Menu.objects.filter(url=current_path, is_active=True).first()
        if menu:
            return menu
        
        # 前缀匹配
        menus = Menu.objects.filter(is_active=True).exclude(url='').order_by('-url')
        for menu in menus:
            if current_path.startswith(menu.url):
                return menu
    except Exception:
        pass
    
    return None
