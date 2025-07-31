"""
创建所有Django模型的动态菜单
为系统中注册的所有32个模型创建对应的动态菜单项
"""

import os
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
django.setup()

from django.contrib import admin
from django.apps import apps
from menus.models import Menu


def create_all_model_menus():
    """为所有Django模型创建动态菜单"""
    print("=== 创建所有模型的动态菜单 ===")
    
    # 应用分组配置
    APP_GROUPS = {
        'auth': {
            'name': '用户认证',
            'icon': 'fas fa-users-cog',
            'order': 10,
            'url': ''
        },
        'products': {
            'name': '产品管理',
            'icon': 'fas fa-box',
            'order': 20,
            'url': ''
        },
        'menus': {
            'name': '菜单管理',
            'icon': 'fas fa-bars',
            'order': 30,
            'url': ''
        },
        'user_management': {
            'name': '权限管理',
            'icon': 'fas fa-shield-alt',
            'order': 40,
            'url': ''
        },
        'django_celery_beat': {
            'name': '任务调度',
            'icon': 'fas fa-clock',
            'order': 50,
            'url': ''
        },
        'django_celery_results': {
            'name': '任务结果',
            'icon': 'fas fa-chart-line',
            'order': 60,
            'url': ''
        },
        'system_tools': {
            'name': '系统工具',
            'icon': 'fas fa-tools',
            'order': 70,
            'url': ''
        }
    }
    
    # 模型图标映射
    MODEL_ICONS = {
        # auth应用
        'user': 'fas fa-user',
        'group': 'fas fa-users',
        
        # products应用
        'category': 'fas fa-sitemap',
        'brand': 'fas fa-tag',
        'attribute': 'fas fa-list',
        'attributevalue': 'fas fa-list-ul',
        'spu': 'fas fa-cube',
        'spuattribute': 'fas fa-link',
        'spudimensiontemplate': 'fas fa-ruler',
        'sku': 'fas fa-cubes',
        'skuattributevalue': 'fas fa-tags',
        'productimage': 'fas fa-images',
        'productspricingrule': 'fas fa-calculator',
        'productsdimension': 'fas fa-expand-arrows-alt',
        'importtask': 'fas fa-upload',
        
        # menus应用
        'menu': 'fas fa-bars',
        'menupermission': 'fas fa-key',
        
        # user_management应用
        'role': 'fas fa-user-tag',
        'userprofile': 'fas fa-id-card',
        'rolepermissiontemplate': 'fas fa-clipboard-list',
        'auditlog': 'fas fa-history',
        'custompermission': 'fas fa-lock',
        'permissiongroup': 'fas fa-layer-group',
        'objectpermission': 'fas fa-shield-alt',
        'fieldpermissionrule': 'fas fa-edit',
        
        # celery应用
        'periodictask': 'fas fa-sync',
        'clockedschedule': 'fas fa-clock',
        'crontabschedule': 'fas fa-calendar-alt',
        'solarschedule': 'fas fa-sun',
        'intervalschedule': 'fas fa-stopwatch',
        'taskresult': 'fas fa-check-circle',
        'groupresult': 'fas fa-layer-group'
    }
    
    # 首先创建应用分组菜单
    print("📁 创建应用分组菜单...")
    app_menus = {}
    
    for app_label, app_config in APP_GROUPS.items():
        menu, created = Menu.objects.get_or_create(
            name=app_config['name'],
            defaults={
                'url': app_config['url'],
                'icon': app_config['icon'],
                'order': app_config['order'],
                'is_active': True,
                'parent': None,
                'code': f"{app_label}_app"
            }
        )
        app_menus[app_label] = menu
        print(f"   {'✅ 创建' if created else '📝 更新'}: {app_config['name']}")
    
    # 创建模型菜单
    print("\n🔧 创建模型菜单...")
    created_count = 0
    updated_count = 0
    
    # 按应用分组处理模型
    apps_dict = {}
    for model, admin_class in admin.site._registry.items():
        app_label = model._meta.app_label
        if app_label not in apps_dict:
            apps_dict[app_label] = []
        apps_dict[app_label].append(model)
    
    for app_label, models in apps_dict.items():
        if app_label not in APP_GROUPS:
            print(f"   ⚠️  跳过未配置的应用: {app_label}")
            continue
            
        parent_menu = app_menus[app_label]
        print(f"\n   📂 处理应用: {app_label}")
        
        for i, model in enumerate(models, 1):
            model_name = model._meta.model_name
            verbose_name = getattr(model._meta, 'verbose_name_plural', 
                                 getattr(model._meta, 'verbose_name', model_name))
            
            # 构建URL
            url = f"/admin/{app_label}/{model_name}/"
            
            # 获取图标
            icon = MODEL_ICONS.get(model_name, 'fas fa-circle')
            
            # 创建或更新菜单
            menu, created = Menu.objects.get_or_create(
                name=verbose_name,
                parent=parent_menu,
                defaults={
                    'url': url,
                    'icon': icon,
                    'order': i * 10,
                    'is_active': True,
                    'code': f"{app_label}_{model_name}"
                }
            )
            
            if created:
                created_count += 1
                print(f"      ✅ 创建: {verbose_name} -> {url}")
            else:
                # 更新现有菜单
                menu.url = url
                menu.icon = icon
                menu.order = i * 10
                menu.code = f"{app_label}_{model_name}"
                menu.save()
                updated_count += 1
                print(f"      📝 更新: {verbose_name} -> {url}")
    
    print(f"\n📊 菜单创建完成:")
    print(f"   - 应用分组菜单: {len(app_menus)}")
    print(f"   - 新创建模型菜单: {created_count}")
    print(f"   - 更新模型菜单: {updated_count}")
    print(f"   - 总菜单数: {Menu.objects.filter(is_active=True).count()}")
    
    return {
        'app_groups': len(app_menus),
        'created': created_count,
        'updated': updated_count,
        'total': Menu.objects.filter(is_active=True).count()
    }


if __name__ == "__main__":
    create_all_model_menus()
