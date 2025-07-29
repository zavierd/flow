from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
from django.core.paginator import Paginator
from django.db.models import Q, Count, Prefetch
from django.core.cache import cache
from django.conf import settings

from .models import Menu, MenuPermission


@login_required
def menu_demo(request):
    """
    菜单系统演示页面
    展示所有菜单功能和模板标签的使用
    """
    context = {
        'title': '菜单系统演示',
        'user': request.user,
        'debug': settings.DEBUG,
    }
    return render(request, 'menus/demo.html', context)


@staff_member_required
def menu_admin_integration(request):
    """
    Admin集成演示页面
    展示菜单系统在Django Admin中的集成效果
    """
    context = {
        'title': 'Admin菜单集成',
        'user': request.user,
    }
    return render(request, 'admin/base_site_with_menu.html', context)


@staff_member_required
def menu_cache_status(request):
    """
    菜单缓存状态页面
    """
    from .cache import MenuCacheManager

    cache_stats = MenuCacheManager.get_cache_stats()

    context = {
        'title': '菜单缓存状态',
        'cache_stats': cache_stats,
        'user': request.user,
    }
    return render(request, 'admin/menus/cache_status.html', context)


@staff_member_required
def menu_permission_check(request):
    """
    菜单权限检查页面
    """
    from .models import MenuPermissionManager

    # 获取用户的菜单权限摘要
    permission_summary = MenuPermissionManager.get_user_permission_summary(request.user)

    context = {
        'title': '菜单权限检查',
        'permission_summary': permission_summary,
        'user': request.user,
    }
    return render(request, 'admin/menus/permission_check.html', context)
