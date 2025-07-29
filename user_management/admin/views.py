"""
用户权限管理自定义Admin视图
提供权限矩阵、批量分配、继承树等高级功能
"""

from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.views.decorators.http import require_http_methods
from django.contrib.auth.models import User, Permission
from django.contrib.contenttypes.models import ContentType
from django.db.models import Count, Q
from django.utils import timezone
import json

from ..models import Role, CustomPermission, PermissionGroup, ObjectPermission


@staff_member_required
@permission_required('user_management.view_role', raise_exception=True)
def role_permission_matrix(request):
    """角色权限矩阵视图"""
    # 获取所有角色
    roles = Role.objects.filter(is_active=True).select_related('group').prefetch_related(
        'group__permissions'
    )
    
    # 获取权限分组
    permission_groups = PermissionGroup.objects.filter(is_active=True).prefetch_related(
        'permissions'
    ).order_by('order', 'name')
    
    # 构建权限矩阵数据
    matrix_data = []
    for group in permission_groups:
        group_data = {
            'group': group,
            'permissions': [],
        }
        
        for permission in group.permissions.all():
            perm_data = {
                'permission': permission,
                'roles': {}
            }
            
            # 检查每个角色是否有此权限
            for role in roles:
                has_permission = permission in role.get_all_permissions()
                is_inherited = permission not in role.group.permissions.all() and has_permission
                
                perm_data['roles'][role.id] = {
                    'has_permission': has_permission,
                    'is_inherited': is_inherited,
                    'role': role
                }
            
            group_data['permissions'].append(perm_data)
        
        matrix_data.append(group_data)
    
    context = {
        'title': '角色权限矩阵',
        'roles': roles,
        'matrix_data': matrix_data,
        'permission_groups': permission_groups,
    }
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'matrix_data': [
                {
                    'group_name': group['group'].name,
                    'permissions': [
                        {
                            'permission_name': perm['permission'].name,
                            'roles': {
                                str(role_id): data['has_permission'] 
                                for role_id, data in perm['roles'].items()
                            }
                        } for perm in group['permissions']
                    ]
                } for group in matrix_data
            ]
        })
    
    return render(request, 'admin/user_management/role_permission_matrix.html', context)


@staff_member_required
@permission_required('user_management.change_role', raise_exception=True)
@require_http_methods(["POST"])
def bulk_assign_permissions(request):
    """批量分配权限"""
    try:
        data = json.loads(request.body)
        role_ids = data.get('role_ids', [])
        permission_ids = data.get('permission_ids', [])
        action = data.get('action', 'add')  # add 或 remove
        
        if not role_ids or not permission_ids:
            return JsonResponse({
                'success': False,
                'message': '请选择角色和权限'
            }, status=400)
        
        roles = Role.objects.filter(id__in=role_ids)
        permissions = Permission.objects.filter(id__in=permission_ids)
        
        updated_count = 0
        for role in roles:
            for permission in permissions:
                if action == 'add':
                    role.add_permission(permission)
                elif action == 'remove':
                    role.remove_permission(permission)
                updated_count += 1
        
        return JsonResponse({
            'success': True,
            'message': f'成功{"分配" if action == "add" else "移除"} {updated_count} 个权限',
            'updated_count': updated_count
        })
    
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'操作失败: {str(e)}'
        }, status=400)


@staff_member_required
@permission_required('user_management.view_role', raise_exception=True)
def permission_inheritance_tree(request):
    """权限继承树视图"""
    role_id = request.GET.get('role_id')
    
    if role_id:
        # 显示特定角色的继承树
        role = get_object_or_404(Role, id=role_id)
        tree_data = role.get_permission_tree()
    else:
        # 显示所有根角色的继承树
        root_roles = Role.objects.filter(parent=None, is_active=True)
        tree_data = []
        for role in root_roles:
            tree_data.append(role.get_permission_tree())
    
    def format_tree_for_display(node):
        """格式化树形数据用于显示"""
        role = node['role']
        permissions = node['permissions']
        children = node['children']
        
        return {
            'id': role.id,
            'name': role.group.name,
            'code': role.code,
            'level': role.level,
            'direct_permissions': len(permissions),
            'total_permissions': len(role.get_all_permissions()),
            'children': [format_tree_for_display(child) for child in children]
        }
    
    if isinstance(tree_data, list):
        formatted_data = [format_tree_for_display(tree) for tree in tree_data]
    else:
        formatted_data = format_tree_for_display(tree_data)
    
    context = {
        'title': '权限继承树',
        'tree_data': formatted_data,
        'selected_role': role if role_id else None,
    }
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'tree_data': formatted_data})
    
    return render(request, 'admin/user_management/permission_inheritance_tree.html', context)


@staff_member_required
@permission_required('auth.change_user', raise_exception=True)
def user_role_assignment(request):
    """用户角色分配视图"""
    role_id = request.GET.get('role_id')
    user_id = request.GET.get('user_id')
    
    # 获取所有角色和用户
    roles = Role.objects.filter(is_active=True).select_related('group').annotate(
        users_count=Count('group__user')
    )
    users = User.objects.filter(is_active=True).prefetch_related('groups')
    
    # 构建用户角色矩阵
    user_role_matrix = []
    for user in users:
        user_roles = user.groups.filter(role__isnull=False)
        user_data = {
            'user': user,
            'roles': {role.id: role.group in user_roles for role in roles}
        }
        user_role_matrix.append(user_data)
    
    # 如果指定了角色，获取该角色的用户
    selected_role = None
    role_users = []
    if role_id:
        selected_role = get_object_or_404(Role, id=role_id)
        role_users = selected_role.group.user_set.all()
    
    # 如果指定了用户，获取该用户的角色
    selected_user = None
    user_roles = []
    if user_id:
        selected_user = get_object_or_404(User, id=user_id)
        user_roles = Role.objects.filter(group__user=selected_user)
    
    context = {
        'title': '用户角色分配',
        'roles': roles,
        'users': users,
        'user_role_matrix': user_role_matrix,
        'selected_role': selected_role,
        'role_users': role_users,
        'selected_user': selected_user,
        'user_roles': user_roles,
    }
    
    if request.method == 'POST':
        # 处理角色分配
        action = request.POST.get('action')
        target_user_id = request.POST.get('user_id')
        target_role_id = request.POST.get('role_id')
        
        if target_user_id and target_role_id:
            user = get_object_or_404(User, id=target_user_id)
            role = get_object_or_404(Role, id=target_role_id)
            
            if action == 'assign':
                user.groups.add(role.group)
                messages.success(request, f'成功为用户 {user.username} 分配角色 {role.group.name}')
            elif action == 'remove':
                user.groups.remove(role.group)
                messages.success(request, f'成功移除用户 {user.username} 的角色 {role.group.name}')
        
        return JsonResponse({'success': True, 'message': '操作成功'})
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'user_role_matrix': [
                {
                    'user_id': data['user'].id,
                    'username': data['user'].username,
                    'roles': data['roles']
                } for data in user_role_matrix
            ]
        })
    
    return render(request, 'admin/user_management/user_role_assignment.html', context)


@staff_member_required
@permission_required('user_management.view_custompermission', raise_exception=True)
def permission_analytics(request):
    """权限分析视图"""
    # 权限统计
    total_permissions = Permission.objects.count()
    custom_permissions = CustomPermission.objects.count()
    sensitive_permissions = CustomPermission.objects.filter(is_sensitive=True).count()
    approval_permissions = CustomPermission.objects.filter(requires_approval=True).count()
    
    # 角色统计
    total_roles = Role.objects.count()
    active_roles = Role.objects.filter(is_active=True).count()
    system_roles = Role.objects.filter(is_system_role=True).count()
    
    # 用户统计
    total_users = User.objects.count()
    active_users = User.objects.filter(is_active=True).count()
    users_with_roles = User.objects.filter(groups__role__isnull=False).distinct().count()
    
    # 对象权限统计
    object_permissions = ObjectPermission.objects.filter(is_active=True).count()
    expired_permissions = ObjectPermission.objects.filter(
        expires_at__lt=timezone.now(), is_active=True
    ).count()
    
    # 权限级别分布
    level_distribution = {}
    for level, name in CustomPermission.PERMISSION_LEVELS:
        count = CustomPermission.objects.filter(level=level).count()
        if count > 0:
            level_distribution[name] = count
    
    # 权限分类分布
    category_distribution = {}
    for category, name in CustomPermission.PERMISSION_CATEGORIES:
        count = CustomPermission.objects.filter(category=category).count()
        if count > 0:
            category_distribution[name] = count
    
    # 应用权限分布
    app_distribution = {}
    for ct in ContentType.objects.all():
        perm_count = Permission.objects.filter(content_type=ct).count()
        if perm_count > 0:
            app_distribution[ct.app_label] = app_distribution.get(ct.app_label, 0) + perm_count
    
    context = {
        'title': '权限分析报告',
        'stats': {
            'permissions': {
                'total': total_permissions,
                'custom': custom_permissions,
                'sensitive': sensitive_permissions,
                'approval': approval_permissions,
            },
            'roles': {
                'total': total_roles,
                'active': active_roles,
                'system': system_roles,
            },
            'users': {
                'total': total_users,
                'active': active_users,
                'with_roles': users_with_roles,
            },
            'object_permissions': {
                'total': object_permissions,
                'expired': expired_permissions,
            }
        },
        'distributions': {
            'level': level_distribution,
            'category': category_distribution,
            'app': app_distribution,
        }
    }
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse(context)
    
    return render(request, 'admin/user_management/permission_analytics.html', context)


@staff_member_required
@permission_required('user_management.change_role', raise_exception=True)
@require_http_methods(["POST"])
def sync_role_permissions(request):
    """同步角色权限"""
    try:
        role_id = request.POST.get('role_id')
        
        if role_id:
            role = get_object_or_404(Role, id=role_id)
            role.update_inherited_permissions()
            message = f'角色 "{role.group.name}" 权限同步成功'
        else:
            # 同步所有角色
            updated_count = 0
            for role in Role.objects.filter(is_active=True, inherit_permissions=True):
                role.update_inherited_permissions()
                updated_count += 1
            message = f'成功同步 {updated_count} 个角色的权限'
        
        return JsonResponse({
            'success': True,
            'message': message
        })
    
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'同步失败: {str(e)}'
        }, status=400)
