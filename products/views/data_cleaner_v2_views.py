"""
升级版数据清理工具API视图 V2.0
支持模块化清理、RAG数据清理、AI匹配系统数据清理
"""

import json
import logging
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from products.services.data_cleaner_v2 import DataCleanerV2

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
@staff_member_required
def clear_data_v2_api(request):
    """升级版数据清理API"""
    try:
        # 获取参数
        action = request.POST.get('action', 'summary')  # summary, preview, clear
        modules = request.POST.getlist('modules', [])  # 指定模块列表
        clear_all = request.POST.get('clear_all', 'false').lower() == 'true'  # 是否清理所有
        optimize = request.POST.get('optimize', 'false').lower() == 'true'  # 是否优化

        cleaner = DataCleanerV2()

        if action == 'summary':
            # 获取数据摘要
            summary = cleaner.get_data_summary()
            return JsonResponse({
                'success': True,
                'action': 'summary',
                'data': summary
            })

        elif action == 'preview':
            # 预览删除操作
            if clear_all:
                modules = list(cleaner.data_modules.keys())
            
            if not modules:
                return JsonResponse({
                    'success': False,
                    'error': '请指定要预览的模块'
                }, status=400)
            
            # 验证模块
            validation = cleaner.validate_modules(modules)
            if validation['invalid_keys']:
                return JsonResponse({
                    'success': False,
                    'error': f"无效的模块: {', '.join(validation['invalid_keys'])}",
                    'available_modules': validation['available_modules']
                }, status=400)
            
            # 获取预览信息
            preview = cleaner.get_module_preview(validation['valid_keys'])
            dependency_info = cleaner.get_dependency_info(validation['valid_keys'])
            
            return JsonResponse({
                'success': True,
                'action': 'preview',
                'data': {
                    'preview': preview,
                    'dependency_info': dependency_info,
                    'modules_to_clear': validation['valid_keys']
                }
            })

        elif action == 'clear':
            # 执行清理
            if clear_all:
                modules = list(cleaner.data_modules.keys())
            
            if not modules:
                return JsonResponse({
                    'success': False,
                    'error': '请指定要清理的模块'
                }, status=400)
            
            # 验证模块
            validation = cleaner.validate_modules(modules)
            if validation['invalid_keys']:
                return JsonResponse({
                    'success': False,
                    'error': f"无效的模块: {', '.join(validation['invalid_keys'])}"
                }, status=400)
            
            # 执行清理
            if clear_all:
                result = cleaner.clear_all_data(confirm=True)
            else:
                result = cleaner.clear_modules(validation['valid_keys'], confirm=True)
            
            # 执行优化
            optimization_result = None
            if optimize and result['success']:
                optimization_result = cleaner.optimize_after_cleanup()
            
            return JsonResponse({
                'success': result['success'],
                'action': 'clear',
                'data': {
                    'clear_result': result,
                    'optimization_result': optimization_result
                }
            })

        else:
            return JsonResponse({
                'success': False,
                'error': f'不支持的操作: {action}'
            }, status=400)

    except Exception as e:
        logger.error(f"数据清理API失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'操作失败: {str(e)}'
        }, status=500)


@require_GET
@staff_member_required
def get_modules_api(request):
    """获取所有可用模块API"""
    try:
        cleaner = DataCleanerV2()
        
        # 按优先级排序
        sorted_modules = sorted(
            cleaner.data_modules.items(),
            key=lambda x: x[1]['priority']
        )
        
        modules_data = []
        for module_key, module_info in sorted_modules:
            modules_data.append({
                'key': module_key,
                'name': module_info['name'],
                'description': module_info['description'],
                'icon': module_info['icon'],
                'priority': module_info['priority']
            })
        
        return JsonResponse({
            'success': True,
            'data': {
                'modules': modules_data,
                'total_modules': len(modules_data)
            }
        })
        
    except Exception as e:
        logger.error(f"获取模块列表失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'获取模块列表失败: {str(e)}'
        }, status=500)


@staff_member_required
def data_cleaner_v2_page(request):
    """升级版数据清理工具页面视图"""
    from django.contrib.admin import site

    context = {
        'title': '升级版产品数据清理工具 V2.0',
        'has_permission': True,
        'site_title': site.site_title,
        'site_header': site.site_header,
        'site_url': '/',
        'has_permission': request.user.is_active and request.user.is_staff,
        'available_apps': site.get_app_list(request),
        'is_popup': False,
        'is_nav_sidebar_enabled': True,
    }
    return render(request, 'admin/tools/data_cleaner_v2.html', context)


@csrf_exempt
@require_POST
@staff_member_required
def validate_modules_api(request):
    """验证模块API"""
    try:
        modules = request.POST.getlist('modules', [])
        
        if not modules:
            return JsonResponse({
                'success': False,
                'error': '请提供要验证的模块列表'
            }, status=400)
        
        cleaner = DataCleanerV2()
        validation = cleaner.validate_modules(modules)
        
        return JsonResponse({
            'success': True,
            'data': validation
        })
        
    except Exception as e:
        logger.error(f"模块验证失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'模块验证失败: {str(e)}'
        }, status=500)


@csrf_exempt
@require_POST
@staff_member_required
def get_dependency_info_api(request):
    """获取依赖信息API"""
    try:
        modules = request.POST.getlist('modules', [])
        
        if not modules:
            return JsonResponse({
                'success': False,
                'error': '请提供要检查的模块列表'
            }, status=400)
        
        cleaner = DataCleanerV2()
        dependency_info = cleaner.get_dependency_info(modules)
        
        return JsonResponse({
            'success': True,
            'data': dependency_info
        })
        
    except Exception as e:
        logger.error(f"获取依赖信息失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'获取依赖信息失败: {str(e)}'
        }, status=500)


@csrf_exempt
@require_POST
@staff_member_required
def optimize_database_api(request):
    """数据库优化API"""
    try:
        cleaner = DataCleanerV2()
        result = cleaner.optimize_after_cleanup()
        
        return JsonResponse({
            'success': result['success'],
            'data': result
        })
        
    except Exception as e:
        logger.error(f"数据库优化失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'数据库优化失败: {str(e)}'
        }, status=500)
