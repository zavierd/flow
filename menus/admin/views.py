"""
菜单管理自定义Admin视图
提供菜单预览、权限检查等高级功能
"""

from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from django.urls import path
from django.contrib.auth.decorators import permission_required
from django.views.decorators.http import require_http_methods
from django.core.serializers import serialize
import json

from ..models import Menu, MenuPermission
from ..context_processors import clear_menu_cache


@staff_member_required
@permission_required('menus.view_menu', raise_exception=True)
def menu_preview(request):
    """菜单预览功能"""
    # 获取当前用户可访问的菜单
    user = request.user
    root_menus = Menu.objects.filter(parent=None, is_active=True).order_by('order')
    
    menu_tree = []
    for menu in root_menus:
        if menu.has_permission(user):
            menu_data = {
                'id': menu.id,
                'name': menu.name,
                'code': menu.code,
                'url': menu.url,
                'icon': menu.icon,
                'is_external': menu.is_external,
                'target': menu.target,
                'children': []
            }
            
            # 获取子菜单
            children = menu.get_children_for_user(user)
            for child in children:
                child_data = {
                    'id': child.id,
                    'name': child.name,
                    'code': child.code,
                    'url': child.url,
                    'icon': child.icon,
                    'is_external': child.is_external,
                    'target': child.target,
                }
                menu_data['children'].append(child_data)
            
            menu_tree.append(menu_data)
    
    context = {
        'title': '菜单预览',
        'menu_tree': menu_tree,
        'user': user,
    }
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'menu_tree': menu_tree})
    
    return render(request, 'admin/menus/menu_preview.html', context)


@staff_member_required
@permission_required('menus.change_menu', raise_exception=True)
def check_permissions(request):
    """权限检查功能"""
    issues = []
    warnings = []
    
    # 检查所有菜单
    all_menus = Menu.objects.filter(is_active=True)
    
    for menu in all_menus:
        # 检查是否有权限配置
        if not menu.permissions.exists() and not menu.groups.exists():
            warnings.append({
                'type': 'no_permission',
                'menu': menu.name,
                'message': f'菜单 "{menu.name}" 未配置任何权限要求，所有用户都可访问'
            })
        
        # 检查URL是否有效
        if menu.url and not menu.is_external:
            if not menu.url.startswith('/'):
                issues.append({
                    'type': 'invalid_url',
                    'menu': menu.name,
                    'message': f'菜单 "{menu.name}" 的内部URL应以"/"开头'
                })
        
        # 检查父子关系
        if menu.parent and not menu.parent.is_active:
            issues.append({
                'type': 'inactive_parent',
                'menu': menu.name,
                'message': f'菜单 "{menu.name}" 的父菜单已禁用'
            })
    
    # 检查权限冲突
    permissions = MenuPermission.objects.all()
    for perm in permissions:
        if perm.is_denied:
            # 检查是否有允许权限与拒绝权限冲突
            conflicting = MenuPermission.objects.filter(
                menu=perm.menu,
                permission_type=perm.permission_type,
                is_denied=False
            )
            if perm.user:
                conflicting = conflicting.filter(user=perm.user)
            elif perm.group:
                conflicting = conflicting.filter(group=perm.group)
            
            if conflicting.exists():
                warnings.append({
                    'type': 'permission_conflict',
                    'menu': perm.menu.name,
                    'message': f'菜单 "{perm.menu.name}" 存在权限冲突'
                })
    
    context = {
        'title': '权限检查结果',
        'issues': issues,
        'warnings': warnings,
        'total_menus': all_menus.count(),
        'issues_count': len(issues),
        'warnings_count': len(warnings),
    }
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse(context)
    
    return render(request, 'admin/menus/permission_check.html', context)


@staff_member_required
@permission_required('menus.view_menu', raise_exception=True)
@require_http_methods(["GET"])
def export_menu_structure(request):
    """导出菜单结构"""
    format_type = request.GET.get('format', 'json')
    
    # 获取所有菜单
    menus = Menu.objects.filter(is_active=True).order_by('tree_id', 'lft')
    
    if format_type == 'json':
        # 构建树形结构
        menu_tree = []
        menu_dict = {}
        
        for menu in menus:
            menu_data = {
                'id': menu.id,
                'name': menu.name,
                'code': menu.code,
                'url': menu.url,
                'icon': menu.icon,
                'order': menu.order,
                'is_external': menu.is_external,
                'target': menu.target,
                'level': menu.level,
                'children': []
            }
            menu_dict[menu.id] = menu_data
            
            if menu.parent_id:
                parent = menu_dict.get(menu.parent_id)
                if parent:
                    parent['children'].append(menu_data)
            else:
                menu_tree.append(menu_data)
        
        response = JsonResponse({'menu_structure': menu_tree}, json_dumps_params={'indent': 2, 'ensure_ascii': False})
        response['Content-Disposition'] = 'attachment; filename="menu_structure.json"'
        return response
    
    elif format_type == 'csv':
        import csv
        from io import StringIO
        
        output = StringIO()
        writer = csv.writer(output)
        
        # 写入标题行
        writer.writerow(['ID', '名称', '编码', 'URL', '图标', '层级', '父菜单', '排序', '状态'])
        
        # 写入数据行
        for menu in menus:
            writer.writerow([
                menu.id,
                menu.name,
                menu.code,
                menu.url,
                menu.icon,
                menu.level,
                menu.parent.name if menu.parent else '',
                menu.order,
                '激活' if menu.is_active else '禁用'
            ])
        
        response = HttpResponse(output.getvalue(), content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="menu_structure.csv"'
        return response
    
    else:
        return JsonResponse({'error': '不支持的导出格式'}, status=400)


@staff_member_required
@permission_required('menus.change_menu', raise_exception=True)
@require_http_methods(["POST"])
def bulk_update_order(request):
    """批量更新菜单排序"""
    try:
        data = json.loads(request.body)
        menu_orders = data.get('menu_orders', [])
        
        updated_count = 0
        for item in menu_orders:
            menu_id = item.get('id')
            new_order = item.get('order')
            
            if menu_id and new_order is not None:
                Menu.objects.filter(id=menu_id).update(order=new_order)
                updated_count += 1
        
        return JsonResponse({
            'success': True,
            'message': f'成功更新 {updated_count} 个菜单的排序',
            'updated_count': updated_count
        })
    
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'更新失败: {str(e)}'
        }, status=400)


@staff_member_required
@permission_required('menus.change_menu', raise_exception=True)
@require_http_methods(["POST"])
def clear_cache(request):
    """清除菜单缓存"""
    try:
        user_id = request.POST.get('user_id')

        if user_id:
            clear_menu_cache(int(user_id))
            message = f'已清除用户 {user_id} 的菜单缓存'
        else:
            clear_menu_cache()
            message = '已清除所有菜单缓存'

        return JsonResponse({
            'success': True,
            'message': message
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'清除缓存失败: {str(e)}'
        }, status=400)


@staff_member_required
def menu_demo(request):
    """菜单系统演示页面"""
    return render(request, 'menus/demo.html', {
        'title': '动态菜单系统演示',
    })
