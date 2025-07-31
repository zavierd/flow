"""
Products Import Views - 3.0智能导入系统
只保留3.0智能导入功能，废弃其他导入方式
"""

import os
from io import BytesIO
from django.utils import timezone
from django.shortcuts import redirect

from .base import (
    render, JsonResponse, require_POST, require_GET, csrf_exempt,
    staff_member_required, logger
)
from products.models import ImportTask


# 废弃的导入方式已移除，只保留3.0智能导入

# AI数据导入页面（恢复原功能）
@staff_member_required
def ai_data_import_page(request):
    """
    AI数据导入页面视图 (GET)
    显示AI数据导入界面
    """
    return render(request, 'import/import_page_simple.html', {
        'title': 'AI数据导入',
        'page_type': 'ai_data_import'
    })

@csrf_exempt
@staff_member_required
def ai_data_import_unified(request):
    """
    统一的AI数据导入视图，处理GET和POST请求
    """
    if request.method == 'GET':
        return ai_data_import_page(request)
    elif request.method == 'POST':
        return import_ai_data(request)
    else:
        return JsonResponse({'error': '不支持的请求方法'}, status=405)


@csrf_exempt
@require_POST
def import_ai_data(request):
    """
    AI数据格式导入视图
    处理AI模型输出的15列标准化数据格式
    """
    try:
        # 检查用户权限
        if not request.user.is_authenticated:
            return JsonResponse({'error': '请先登录'}, status=401)

        # 获取上传的文件或CSV数据
        csv_content = None
        file_name = 'ai_data.csv'

        if 'file' in request.FILES:
            uploaded_file = request.FILES['file']
            file_name = uploaded_file.name
            csv_content = uploaded_file.read().decode('utf-8')
        elif 'csv_data' in request.POST:
            csv_content = request.POST['csv_data']
        else:
            return JsonResponse({'error': '请提供数据文件或粘贴数据'}, status=400)

        if not csv_content:
            return JsonResponse({'error': '数据为空'}, status=400)

        # 获取模板类型
        template_type = request.POST.get('template_type', 'ai_data')
        task_name = request.POST.get('task_name', f'AI数据导入_{timezone.now().strftime("%Y%m%d_%H%M%S")}')

        # 创建导入任务
        task = ImportTask.objects.create(
            name=task_name,
            task_type='ai_data',
            created_by=request.user,
            status='pending'
        )

        # 使用AI数据导入服务
        from products.services.ai_data_import_service import AIDataImportService
        import_service = AIDataImportService(task)
        result = import_service.process_ai_data_import(csv_content)

        return JsonResponse({
            'success': result['success'],
            'task_id': task.id,
            'total_rows': result.get('total_rows', 0),
            'success_rows': result.get('success_rows', 0),
            'error_rows': result.get('error_rows', 0),
            'message': result.get('message', '导入完成')
        })

    except Exception as e:
        logger.error(f"AI数据导入失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'导入失败: {str(e)}'
        }, status=500)


@staff_member_required
def import_v3_page(request):
    """智能导入系统 - 唯一的产品数据导入方式"""
    context = {
        'title': '产品数据智能导入',
        'description': '支持品牌选择和AI智能分析的产品数据导入系统',
        'supported_brands': {
            'royana': '罗亚纳整木定制',
            'novo': 'NOVO系列',
            'talos': 'TALOS系列',
            'luna': 'LUNA系列',
            'hera': 'HERA系列',
        }
    }
    return render(request, 'admin/tools/data_import_simpleui.html', context)


@csrf_exempt
@require_POST
def import_v3_process(request):
    """3.0导入系统处理"""
    try:
        # 检查用户权限
        if not request.user.is_authenticated:
            return JsonResponse({'error': '请先登录'}, status=401)

        # 获取参数
        brand_code = request.POST.get('brand_code', 'royana')
        task_name = request.POST.get('task_name', f'样本册导入_{timezone.now().strftime("%Y%m%d_%H%M%S")}')
        
        # 获取数据
        csv_content = None
        if 'file' in request.FILES:
            uploaded_file = request.FILES['file']
            csv_content = uploaded_file.read().decode('utf-8')
        elif 'csv_data' in request.POST:
            csv_content = request.POST['csv_data']
        else:
            return JsonResponse({'error': '请提供数据文件或粘贴数据'}, status=400)

        if not csv_content:
            return JsonResponse({'error': '数据为空'}, status=400)

        # 创建导入任务
        task = ImportTask.objects.create(
            name=task_name,
            task_type='sample_v3',
            created_by=request.user,
            status='pending'
        )

        # 使用3.0导入系统
        from products.services.import_system_v3 import ImportOrchestratorV3
        orchestrator = ImportOrchestratorV3(task, brand_code)
        
        # 执行导入
        result = orchestrator.process_sample_data_import(csv_content)

        return JsonResponse({
            'success': result['success'],
            'task_id': task.id,
            'total_rows': result.get('total_rows', 0),
            'success_rows': result.get('success_rows', 0),
            'error_rows': result.get('error_rows', 0),
            'message': result.get('message', '导入完成'),
            'analysis_result': result.get('analysis_result', {}),
            'brand_info': result.get('brand_info', {})
        })

    except Exception as e:
        logger.error(f"3.0导入系统处理失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'导入失败: {str(e)}'
        }, status=500)


@require_GET
def download_v3_template(request):
    """下载3.0导入模板"""
    try:
        brand_code = request.GET.get('brand', 'royana')
        
        # 根据品牌生成模板
        from products.services.import_system_v3.brand_analyzer import BrandAnalyzer
        analyzer = BrandAnalyzer(brand_code)
        
        # 生成模板内容
        template_content = analyzer.generate_sample_template()
        
        response = JsonResponse({
            'success': True,
            'template_content': template_content,
            'brand_info': {
                'code': brand_code,
                'name': analyzer.brand_name,
                'description': f'{analyzer.brand_name}样本册数据导入模板'
            }
        })
        
        return response

    except Exception as e:
        logger.error(f"生成3.0模板失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'模板生成失败: {str(e)}'
        }, status=500)


@require_GET
def get_import_process_detail(request, task_id):
    """获取导入过程详细信息"""
    try:
        # 检查用户权限
        if not request.user.is_authenticated:
            return JsonResponse({'error': '请先登录'}, status=401)

        # 获取详细过程收集器
        from products.services.import_system_v3.detail_process_collector import get_collector

        try:
            collector = get_collector(task_id)

            # 获取最新步骤
            latest_count = int(request.GET.get('latest', 10))
            steps = collector.get_latest_steps(latest_count)
            summary = collector.get_summary()

            return JsonResponse({
                'success': True,
                'task_id': task_id,
                'steps': steps,
                'summary': summary,
                'total_steps': len(collector.get_all_steps())
            })

        except KeyError:
            # 收集器不存在，可能任务还没开始或已完成
            return JsonResponse({
                'success': True,
                'task_id': task_id,
                'steps': [],
                'summary': {'task_id': task_id, 'total_steps': 0},
                'total_steps': 0,
                'message': '任务详细信息不可用'
            })

    except Exception as e:
        logger.error(f"获取导入过程详细信息失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'获取详细信息失败: {str(e)}'
        }, status=500)
