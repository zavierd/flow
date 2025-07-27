"""
Products Import Views
数据导入相关的视图函数
"""

import os
from io import BytesIO
from django.utils import timezone

from .base import (
    render, JsonResponse, require_POST, require_GET, csrf_exempt,
    staff_member_required, logger
)
from products.models import ImportTask


@staff_member_required
def ai_data_import_page(request):
    """AI数据导入页面"""
    context = {
        'title': 'AI数据格式导入',
        'description': '支持AI模型输出的15列标准化数据格式导入',
    }
    return render(request, 'admin/ai_data_import.html', context)


@staff_member_required
def ai_data_import_unified(request):
    """统一的AI数据导入页面"""
    context = {
        'title': '数据导入中心',
        'description': '支持多种数据格式的统一导入界面',
    }
    return render(request, 'admin/ai_data_import_unified.html', context)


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
            # 文件上传
            uploaded_file = request.FILES['file']
            allowed_extensions = ['.csv', '.xlsx', '.xls']
            file_extension = os.path.splitext(uploaded_file.name)[1].lower()

            if file_extension not in allowed_extensions:
                return JsonResponse({
                    'error': f'不支持的文件格式，支持的格式：{", ".join(allowed_extensions)}'
                }, status=400)

            if file_extension == '.csv':
                csv_content = uploaded_file.read().decode('utf-8')
            else:
                # 处理Excel文件，转换为CSV
                import pandas as pd

                try:
                    # 读取Excel文件
                    excel_data = BytesIO(uploaded_file.read())
                    df = pd.read_excel(excel_data)

                    # 转换为CSV格式
                    csv_content = df.to_csv(index=False)
                except Exception as e:
                    return JsonResponse({'error': f'Excel文件读取失败: {str(e)}'}, status=400)

            file_name = uploaded_file.name

        elif 'csv_data' in request.POST:
            # 直接传递CSV数据
            csv_content = request.POST['csv_data']
            file_name = f'paste_data_{timezone.now().strftime("%Y%m%d_%H%M%S")}.csv'

        else:
            return JsonResponse({'error': '请提供CSV文件或CSV数据'}, status=400)

        if not csv_content:
            return JsonResponse({'error': 'CSV数据为空'}, status=400)

        # 获取模板类型，默认为AI数据格式
        template_type = request.POST.get('template_type', 'ai_data')

        # 创建导入任务
        task = ImportTask.objects.create(
            name=request.POST.get('name', f'数据导入_{timezone.now().strftime("%Y%m%d_%H%M%S")}'),
            task_type=template_type,
            created_by=request.user,
            status='pending'
        )

        # 使用统一的AI数据导入服务，支持多种模板类型
        from products.services.ai_data_import_service_v2 import AIDataImportServiceV2
        import_service = AIDataImportServiceV2(task)

        if template_type == 'ai_data':
            result = import_service.process_ai_data_import(csv_content)
        else:
            # 对于传统Royana格式，先转换为AI数据格式再处理
            try:
                # 这里可以添加格式转换逻辑
                # 暂时直接使用AI数据导入处理
                result = import_service.process_ai_data_import(csv_content)
            except Exception as e:
                logger.error(f"传统格式处理失败: {str(e)}")
                return JsonResponse({
                    'success': False,
                    'error': f'数据格式不兼容，请使用AI数据格式或检查数据格式: {str(e)}'
                }, status=400)

        return JsonResponse({
            'success': result['success'],
            'task_id': task.id,
            'total_rows': result['total_rows'],
            'success_rows': result['success_rows'],
            'error_rows': result['error_rows'],
            'message': f'导入完成：成功 {result["success_rows"]} 行，失败 {result["error_rows"]} 行'
        })

    except Exception as e:
        logger.error(f"AI数据导入失败: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': f'导入失败: {str(e)}'
        }, status=500)


@staff_member_required
def import_v3_page(request):
    """3.0导入系统页面"""
    context = {
        'title': '样本册导入 3.0',
        'description': '支持品牌选择和AI智能分析的新一代导入系统',
        'brands': [
            {'code': 'royana', 'name': '罗亚纳整木定制'},
            {'code': 'novo', 'name': 'NOVO系列'},
            {'code': 'talos', 'name': 'TALOS系列'},
            {'code': 'luna', 'name': 'LUNA系列'},
            {'code': 'hera', 'name': 'HERA系列'},
        ]
    }
    return render(request, 'import/import_v3_page.html', context)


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
