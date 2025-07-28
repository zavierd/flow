"""
Products Template Views
模板下载和其他辅助视图
"""

from django.http import HttpResponse
from django.utils import timezone
import csv
import io

from .base import require_GET, JsonResponse, logger
from products.models import ImportTemplate, SPUDimensionTemplate


@require_GET
def download_template(request):
    """下载导入模板"""
    try:
        template_type = request.GET.get('type', 'ai_data')
        
        if template_type == 'ai_data':
            # AI数据格式模板
            template_content = _generate_ai_data_template()
            filename = f'AI数据导入模板_{timezone.now().strftime("%Y%m%d")}.csv'
        elif template_type == 'royana':
            # 传统Royana格式模板
            template_content = _generate_royana_template()
            filename = f'Royana导入模板_{timezone.now().strftime("%Y%m%d")}.csv'
        else:
            return JsonResponse({'error': '不支持的模板类型'}, status=400)
        
        # 创建HTTP响应
        response = HttpResponse(template_content, content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        response['Content-Length'] = len(template_content.encode('utf-8'))
        
        return response
        
    except Exception as e:
        logger.error(f"模板下载失败: {str(e)}")
        return JsonResponse({'error': f'模板下载失败: {str(e)}'}, status=500)


@require_GET
def list_templates(request):
    """获取可用模板列表"""
    try:
        templates = []
        
        # 系统内置模板
        builtin_templates = [
            {
                'id': 'ai_data',
                'name': 'AI数据格式模板',
                'description': 'AI模型输出的15列标准化数据格式',
                'type': 'builtin',
                'download_url': '/products/download-template/?type=ai_data'
            },
            {
                'id': 'royana',
                'name': 'Royana传统格式模板',
                'description': '传统的Royana产品数据格式',
                'type': 'builtin',
                'download_url': '/products/download-template/?type=royana'
            }
        ]
        templates.extend(builtin_templates)
        
        # 数据库中的自定义模板
        custom_templates = ImportTemplate.objects.filter(is_active=True)
        for template in custom_templates:
            templates.append({
                'id': template.id,
                'name': template.name,
                'description': template.description,
                'type': 'custom',
                'created_at': template.created_at.isoformat(),
                'download_url': f'/products/download-template/?id={template.id}'
            })
        
        return JsonResponse({
            'success': True,
            'templates': templates
        })
        
    except Exception as e:
        logger.error(f"获取模板列表失败: {str(e)}")
        return JsonResponse({'error': '获取模板列表失败'}, status=500)


@require_GET
def download_ai_template(request):
    """下载AI数据格式模板"""
    try:
        # 生成AI数据格式的CSV模板
        template_content = _generate_ai_data_template()
        
        response = HttpResponse(template_content, content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="AI数据导入模板_{timezone.now().strftime("%Y%m%d")}.csv"'
        
        return response
        
    except Exception as e:
        logger.error(f"AI模板下载失败: {str(e)}")
        return JsonResponse({'error': f'模板下载失败: {str(e)}'}, status=500)


@require_GET
def debug_paste_view(request):
    """调试粘贴数据视图"""
    return JsonResponse({'message': '调试接口正常'})


@require_GET
def get_pricing_rules(request, spu_id):
    """获取SPU的加价规则"""
    try:
        from products.models import ProductsPricingRule, SPU
        
        spu = SPU.objects.get(id=spu_id)
        rules = ProductsPricingRule.objects.filter(
            spu=spu,
            is_active=True
        ).order_by('priority')
        
        rules_data = []
        for rule in rules:
            rules_data.append({
                'id': rule.id,
                'name': rule.name,
                'rule_type': rule.rule_type,
                'calculation_method': rule.calculation_method,
                'value': float(rule.value) if rule.value else None,
                'priority': rule.priority,
                'description': rule.description,
                'conditions': rule.conditions
            })
        
        return JsonResponse({
            'success': True,
            'spu_id': spu_id,
            'rules': rules_data
        })
        
    except Exception as e:
        logger.error(f"获取加价规则失败: {str(e)}")
        return JsonResponse({'error': '获取加价规则失败'}, status=500)


@require_GET
def get_sku_by_spu(request):
    """根据SPU获取SKU列表"""
    try:
        spu_id = request.GET.get('spu_id')
        if not spu_id:
            return JsonResponse({'error': '缺少SPU ID'}, status=400)
        
        from products.models import SKU
        
        skus = SKU.objects.filter(
            spu_id=spu_id,
            status='active'
        ).select_related('brand').order_by('name')
        
        skus_data = []
        for sku in skus:
            skus_data.append({
                'id': sku.id,
                'name': sku.name,
                'code': sku.code,
                'price': float(sku.price) if sku.price else None,
                'brand': sku.brand.name if sku.brand else None,
                'status': sku.status
            })
        
        return JsonResponse({
            'success': True,
            'spu_id': spu_id,
            'skus': skus_data
        })
        
    except Exception as e:
        logger.error(f"获取SKU列表失败: {str(e)}")
        return JsonResponse({'error': '获取SKU列表失败'}, status=500)


@require_GET
def get_spu_dimension_templates(request):
    """获取SPU尺寸模板"""
    try:
        templates = SPUDimensionTemplate.objects.filter(
            is_active=True
        ).order_by('name')
        
        templates_data = []
        for template in templates:
            # 根据dimension_type获取对应的默认值
            default_value = float(template.default_value) if template.default_value else None

            template_data = {
                'id': template.id,
                'name': template.name,
                'description': template.description,
                'dimension_type': template.dimension_type,
                'default_value': default_value,
                'unit': template.unit,
                'spu': template.spu.name if template.spu else None
            }

            # 为了向后兼容，根据dimension_type设置对应的字段
            if template.dimension_type == 'width':
                template_data['default_width'] = default_value
            elif template.dimension_type == 'height':
                template_data['default_height'] = default_value
            elif template.dimension_type == 'depth':
                template_data['default_depth'] = default_value

            templates_data.append(template_data)
        
        return JsonResponse({
            'success': True,
            'templates': templates_data
        })
        
    except Exception as e:
        logger.error(f"获取尺寸模板失败: {str(e)}")
        return JsonResponse({'error': '获取尺寸模板失败'}, status=500)


def _generate_ai_data_template():
    """生成AI数据格式模板"""
    # AI数据格式的15列标准模板
    headers = [
        '产品描述 (Description)',
        '产品编码 (Code)',
        '系列 (Series)',
        '类型代码 (Type_Code)',
        '宽度 (Width_cm)',
        '高度 (Height_cm)',
        '深度 (Depth_cm)',
        '配置代码 (Config_Code)',
        '开门方向 (Door_Swing)',
        '等级Ⅰ',
        '等级Ⅱ',
        '等级Ⅲ',
        '等级Ⅳ',
        '等级Ⅴ',
        '备注 (Remarks)'
    ]
    
    # 示例数据行
    example_rows = [
        [
            '罗亚纳底柜 - 标准款',
            'RY-U30-7256',
            'NOVO',
            'U30',
            '30',
            '72',
            '56',
            '7256',
            '左开',
            '1200',
            '1350',
            '1500',
            '1800',
            '2200',
            '标准底柜配置'
        ],
        [
            '罗亚纳吊柜 - 豪华款',
            'RY-W30-9012',
            'TALOS',
            'W30',
            '30',
            '36',
            '35',
            '9012',
            '右开',
            '800',
            '900',
            '1000',
            '1200',
            '1500',
            '豪华吊柜配置'
        ]
    ]
    
    # 生成CSV内容
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(example_rows)
    
    return output.getvalue()


def _generate_royana_template():
    """生成Royana传统格式模板"""
    headers = [
        '产品名称',
        '产品编码',
        '分类',
        '品牌',
        '宽度',
        '高度',
        '深度',
        '价格',
        '描述'
    ]
    
    example_rows = [
        [
            '罗亚纳底柜',
            'RY-001',
            '底柜',
            '罗亚纳',
            '30',
            '72',
            '56',
            '1500',
            '标准底柜'
        ]
    ]
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(example_rows)
    
    return output.getvalue()
