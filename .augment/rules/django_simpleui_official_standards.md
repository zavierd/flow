---
type: "always_apply"
---

# Django SimpleUI 官方标准规范

## **🚨 严格执行规范 - 违反者后果自负！**

### **绝对禁止的行为**
1. **❌ 绝对禁止混合模板继承体系** - 一个项目只能有一套模板继承体系
2. **❌ 绝对禁止在同一页面使用不同的UI风格** - 必须保持视觉一致性
3. **❌ 绝对禁止创建重复功能的模板文件** - 一个功能只能有一个模板
4. **❌ 绝对禁止忽略现有的公共基础设置** - 必须先了解现有架构
5. **❌ 绝对禁止过度工程化** - 在已有标准基础上重复定义

### **强制执行的检查清单**
- [ ] 检查项目中是否已有相同功能的模板文件
- [ ] 确认使用统一的模板继承体系
- [ ] 验证所有UI组件使用相同的设计风格
- [ ] 确保CSS变量和类名符合项目标准
- [ ] 测试页面在不同屏幕尺寸下的显示效果

## **核心理念**
- **基于 Element-UI + Vue**：SimpleUI 是基于 Element-UI 和 Vue 开发的 Django Admin 主题
- **零代码修改**：100% 兼容原生 Django Admin，无需修改任何代码
- **现代化设计**：采用 Element-UI 设计语言，提供 28+ 内置主题
- **多标签页面**：支持多标签页面，提升用户体验
- **🎯 绝对统一性**：整个项目必须使用统一的设计风格和模板体系

## **安装和配置规范**

### **基础安装**
```python
# 1. pip 安装
pip install django-simpleui

# 2. settings.py 配置 - simpleui 必须放在第一位
INSTALLED_APPS = [
    'simpleui',  # 必须放在第一位
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # ... 其他应用
]
```

### **主题配置**
```python
# settings.py 中的主题配置
SIMPLEUI_DEFAULT_THEME = 'admin.lte.css'  # 默认主题

# 可选主题列表：
# - admin.lte.css (Admin LTE)
# - element.css (Element-UI)
# - layui.css (Layui)
# - ant.design.css (Ant Design Pro)
# - simpleui.css (Simpleui-x)
# - purple.css, gray.css, green.css, orange.css, black.css
# - e-blue.css, e-green.css, e-red.css, e-purple.css, e-black.css
# - x-green.css, x-red.css, x-blue.css
```

### **图标配置**
```python
# 使用 FontAwesome 图标
SIMPLEUI_ICON = {
    '系统管理': 'fas fa-cogs',
    '用户管理': 'fas fa-users',
    '权限管理': 'fas fa-shield-alt',
    '产品管理': 'fas fa-box',
    'SPU管理': 'fas fa-cube',
    'SKU管理': 'fas fa-cubes',
    '分类管理': 'fas fa-sitemap',
    '品牌管理': 'fas fa-tag',
    '属性管理': 'fas fa-list',
    '审核管理': 'fas fa-check-circle',
}

# 关闭默认图标
SIMPLEUI_DEFAULT_ICON = False
```

## **菜单配置规范**

### **自定义菜单**
```python
SIMPLEUI_CONFIG = {
    'system_keep': False,  # 不保留系统默认菜单
    'dynamic': True,       # 开启动态菜单
    'menu_display': ['产品管理', '审核管理', '系统管理'],  # 菜单显示顺序
    'menus': [
        {
            'name': '产品管理',
            'icon': 'fas fa-box',
            'models': [
                {
                    'name': 'SPU管理',
                    'icon': 'fas fa-cube',
                    'url': 'products/spu/'
                },
                {
                    'name': 'SKU管理', 
                    'icon': 'fas fa-cubes',
                    'url': 'products/sku/'
                }
            ]
        },
        {
            'name': '审核管理',
            'icon': 'fas fa-check-circle',
            'models': [
                {
                    'name': '审核队列',
                    'icon': 'fas fa-list',
                    'url': 'products/review/queue_list/'
                },
                {
                    'name': '审核仪表板',
                    'icon': 'fas fa-tachometer-alt',
                    'url': 'products/review/dashboard/'
                }
            ]
        }
    ]
}
```

## **Admin 类开发规范**

### **基础 Admin 类**
```python
from django.contrib import admin
from django.utils.html import format_html

class BaseModelAdmin(admin.ModelAdmin):
    """SimpleUI 优化的基础 Admin 类"""
    
    # SimpleUI 推荐配置
    list_per_page = 25
    list_max_show_all = 100
    show_full_result_count = False
    
    # 通用字段
    readonly_fields = ['created_at', 'updated_at']
    
    def colored_status(self, obj):
        """彩色状态显示 - 使用 Element-UI 颜色"""
        if hasattr(obj, 'is_active'):
            if obj.is_active:
                return format_html(
                    '<span style="color: #67C23A; font-weight: bold;">●</span> 激活'
                )
            else:
                return format_html(
                    '<span style="color: #F56C6C; font-weight: bold;">●</span> 停用'
                )
        return '-'
    colored_status.short_description = '状态'
```

### **自定义按钮 (Actions)**
```python
@admin.register(Product)
class ProductAdmin(BaseModelAdmin):
    list_display = ['name', 'code', 'category', 'colored_status']
    actions = ['export_products', 'batch_activate']
    
    def export_products(self, request, queryset):
        # 导出逻辑
        pass
    
    # SimpleUI 按钮配置
    export_products.short_description = '导出产品'
    export_products.icon = 'fas fa-download'  # FontAwesome 图标
    export_products.type = 'success'          # Element-UI 按钮类型
    export_products.style = 'color: #67C23A;' # 自定义样式
    export_products.confirm = '确定要导出选中的产品吗？'  # 确认对话框
    
    def batch_activate(self, request, queryset):
        queryset.update(is_active=True)
    
    batch_activate.short_description = '批量激活'
    batch_activate.icon = 'fas fa-check'
    batch_activate.type = 'primary'
```

### **Layer 对话框按钮**
```python
from simpleui.admin import AjaxAdmin

class ProductAdmin(AjaxAdmin):
    actions = ['layer_input']
    
    def layer_input(self, request, queryset):
        post = request.POST
        if not post.get('_selected'):
            return JsonResponse({
                'status': 'error',
                'msg': '请先选中数据！'
            })
        
        # 处理表单数据
        name = post.get('name')
        category = post.get('category')
        
        return JsonResponse({
            'status': 'success',
            'msg': '处理成功！'
        })
    
    layer_input.short_description = '批量编辑'
    layer_input.type = 'primary'
    layer_input.icon = 'el-icon-edit'
    
    # Layer 对话框配置
    layer_input.layer = {
        'title': '批量编辑产品',
        'tips': '请填写要修改的产品信息',
        'confirm_button': '确认提交',
        'cancel_button': '取消',
        'width': '50%',
        'labelWidth': '80px',
        'params': [
            {
                'type': 'input',
                'key': 'name',
                'label': '产品名称',
                'require': True
            },
            {
                'type': 'select',
                'key': 'category',
                'label': '产品分类',
                'options': [
                    {'key': '1', 'label': '地柜'},
                    {'key': '2', 'label': '吊柜'},
                    {'key': '3', 'label': '高柜'}
                ]
            }
        ]
    }
```

## **模板扩展规范**

### **SimpleUI 标准基础模板**
```html
<!-- templates/admin/base_simpleui.html -->
{% extends "admin/base_site.html" %}
{% load static %}

{% block title %}
    {% block page_title %}{{ title }}{% endblock %} - Flow 产品管理系统
{% endblock %}

{% block extrahead %}
{{ block.super }}
<!-- SimpleUI 标准样式文件 -->
<link rel="stylesheet" href="{% static 'admin/css/simpleui_standard.css' %}">

<!-- Element-UI 设计变量 -->
<style>
:root {
    --el-color-primary: #409EFF;
    --el-color-success: #67C23A;
    --el-color-warning: #E6A23C;
    --el-color-danger: #F56C6C;
    --el-color-info: #909399;

    --el-border-color-base: #DCDFE6;
    --el-border-color-lighter: #EBEEF5;
    --el-text-color-primary: #303133;
    --el-text-color-secondary: #909399;
    --el-bg-color-page: #F2F3F5;
    --el-box-shadow-light: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
    --el-border-radius-base: 4px;
}

#content {
    background: var(--el-bg-color-page);
    min-height: 100vh;
    padding: 20px;
}
</style>
{% block extra_css %}{% endblock %}
{% endblock %}

{% block content %}
<!-- SimpleUI 页面头部 -->
{% block page_header %}
<div class="page-header">
    <h1>
        {% block page_icon %}<i class="fas fa-file-alt"></i>{% endblock %}
        {% block page_heading %}{{ title }}{% endblock %}
    </h1>
    {% block page_subtitle %}{% endblock %}
</div>
{% endblock %}

<!-- SimpleUI 主要内容区域 -->
<div class="main-content-area">
    {% block simpleui_content %}{% endblock %}
</div>
{% endblock %}

{% block extrajs %}
{{ block.super }}
<script src="{% static 'admin/js/simpleui_enhancements.js' %}"></script>
{% block extra_js %}{% endblock %}
{% endblock %}
```

### **自定义页面模板**
```html
<!-- templates/admin/products/review/dashboard.html -->
{% extends "admin/base_site.html" %}
{% load static %}

{% block title %}审核仪表板 - {{ block.super }}{% endblock %}

{% block extrahead %}
{{ block.super }}
<style>
/* 使用 Element-UI 样式变量 */
.review-card {
    background: #fff;
    border: 1px solid #EBEEF5;
    border-radius: 4px;
    box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
    padding: 20px;
    margin-bottom: 20px;
}

.el-button--primary {
    background-color: #409EFF;
    border-color: #409EFF;
}

.el-button--success {
    background-color: #67C23A;
    border-color: #67C23A;
}
</style>
{% endblock %}

{% block content %}
<div class="review-dashboard">
    <div class="review-card">
        <h2>审核统计</h2>
        <!-- 内容 -->
    </div>
</div>
{% endblock %}
```

## **静态文件规范**

### **SimpleUI 标准样式文件**
```css
/* static/admin/css/simpleui_standard.css */
/* 基于 Django SimpleUI 官方标准规范 */

:root {
    /* Element-UI 主色调 */
    --el-color-primary: #409EFF;
    --el-color-success: #67C23A;
    --el-color-warning: #E6A23C;
    --el-color-danger: #F56C6C;
    --el-color-info: #909399;

    /* 边框颜色 */
    --el-border-color-base: #DCDFE6;
    --el-border-color-light: #E4E7ED;
    --el-border-color-lighter: #EBEEF5;

    /* 文字颜色 */
    --el-text-color-primary: #303133;
    --el-text-color-regular: #606266;
    --el-text-color-secondary: #909399;
    --el-text-color-placeholder: #C0C4CC;

    /* 背景颜色 */
    --el-bg-color-page: #F2F3F5;
    --el-fill-color-light: #F5F7FA;

    /* 阴影和圆角 */
    --el-box-shadow-light: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
    --el-border-radius-base: 4px;
}

/* SimpleUI 页面容器 */
#content {
    background: var(--el-bg-color-page);
    min-height: 100vh;
    padding: 20px;
}

/* Element-UI 卡片组件 */
.el-card {
    background: #fff;
    border: 1px solid var(--el-border-color-lighter);
    border-radius: var(--el-border-radius-base);
    box-shadow: var(--el-box-shadow-light);
    margin-bottom: 20px;
    overflow: hidden;
    transition: all 0.3s ease;
}

.el-card:hover {
    box-shadow: 0px 12px 32px 4px rgba(0, 0, 0, 0.04);
}

.el-card__header {
    padding: 18px 20px;
    border-bottom: 1px solid var(--el-border-color-lighter);
}

.el-card__body {
    padding: 20px;
}

/* Element-UI 按钮组件 */
.el-button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 12px 20px;
    font-size: 14px;
    border-radius: var(--el-border-radius-base);
    border: 1px solid var(--el-border-color-base);
    cursor: pointer;
    transition: all 0.3s;
}

.el-button--primary {
    background-color: var(--el-color-primary);
    border-color: var(--el-color-primary);
    color: #fff;
}

.el-button--success {
    background-color: var(--el-color-success);
    border-color: var(--el-color-success);
    color: #fff;
}
```

### **SimpleUI 增强 JavaScript**
```javascript
// static/admin/js/simpleui_enhancements.js
// 基于 Django SimpleUI 官方标准规范

// SimpleUI 消息提示系统
const SimpleUIMessage = {
    show: function(message, type = 'info', duration = 3000) {
        const messageEl = document.createElement('div');
        messageEl.className = `el-message el-message--${type}`;
        messageEl.style.cssText = `
            position: fixed;
            top: 20px;
            left: 50%;
            transform: translateX(-50%);
            background: #fff;
            border: 1px solid var(--el-border-color-lighter);
            border-radius: var(--el-border-radius-base);
            padding: 15px 20px;
            box-shadow: var(--el-box-shadow-light);
            z-index: 9999;
            display: flex;
            align-items: center;
            gap: 8px;
            animation: slideInDown 0.3s ease;
        `;

        const colors = {
            success: '#67C23A',
            error: '#F56C6C',
            warning: '#E6A23C',
            info: '#409EFF'
        };

        const icons = {
            success: 'fas fa-check-circle',
            error: 'fas fa-times-circle',
            warning: 'fas fa-exclamation-triangle',
            info: 'fas fa-info-circle'
        };

        messageEl.innerHTML = `
            <i class="${icons[type]}" style="color: ${colors[type]};"></i>
            <span>${message}</span>
        `;

        document.body.appendChild(messageEl);
        setTimeout(() => messageEl.remove(), duration);
    },

    success: function(message, duration) {
        this.show(message, 'success', duration);
    },

    error: function(message, duration) {
        this.show(message, 'error', duration);
    }
};

// SimpleUI 确认对话框
const SimpleUIConfirm = {
    show: function(message, callback, options = {}) {
        const overlay = document.createElement('div');
        overlay.className = 'el-overlay';
        overlay.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.5);
            z-index: 10000;
            display: flex;
            align-items: center;
            justify-content: center;
        `;

        const dialog = document.createElement('div');
        dialog.innerHTML = `
            <div class="el-dialog__header">
                <h3><i class="fas fa-question-circle"></i> ${options.title || '确认操作'}</h3>
            </div>
            <div class="el-dialog__body">${message}</div>
            <div class="el-dialog__footer">
                <button class="el-button cancel-btn">${options.cancelText || '取消'}</button>
                <button class="el-button el-button--primary confirm-btn">${options.confirmText || '确认'}</button>
            </div>
        `;

        overlay.appendChild(dialog);
        document.body.appendChild(overlay);

        dialog.querySelector('.confirm-btn').onclick = () => {
            overlay.remove();
            callback(true);
        };

        dialog.querySelector('.cancel-btn').onclick = () => {
            overlay.remove();
            callback(false);
        };
    }
};

// 全局暴露
window.SimpleUI = {
    Message: SimpleUIMessage,
    Confirm: SimpleUIConfirm
};
```

## **配置优化规范**

### **首页配置**
```python
# settings.py 首页配置
SIMPLEUI_HOME_PAGE = '/admin/'
SIMPLEUI_HOME_TITLE = 'Flow 产品管理系统'
SIMPLEUI_HOME_ICON = 'fas fa-home'

# 首页模块显示
SIMPLEUI_HOME_INFO = True      # 显示服务器信息
SIMPLEUI_HOME_QUICK = True     # 显示快速操作
SIMPLEUI_HOME_ACTION = True    # 显示最近动作

# LOGO 配置
SIMPLEUI_LOGO = '/static/admin/img/logo.png'
```

### **性能优化配置**
```python
# 离线模式 - 生产环境推荐
SIMPLEUI_STATIC_OFFLINE = True

# 关闭使用分析
SIMPLEUI_ANALYSIS = False

# 关闭登录页粒子动画 - 提升性能
SIMPLEUI_LOGIN_PARTICLES = False

# 关闭 Loading 遮罩层
SIMPLEUI_LOADING = False
```

## **最佳实践**

### **开发规范**
1. **模板继承**：始终继承 `admin/base_site.html`
2. **图标使用**：统一使用 FontAwesome 图标
3. **颜色规范**：遵循 Element-UI 颜色规范
4. **响应式设计**：确保在移动设备上正常显示
5. **性能优化**：生产环境使用离线模式

### **部署规范**
```python
# 生产环境配置
DEBUG = False

# 静态文件配置
STATIC_ROOT = os.path.join(BASE_DIR, 'static')
STATICFILES_DIRS = [
    os.path.join(BASE_DIR, 'static'),
]

# 收集静态文件
# python manage.py collectstatic
```

### **国际化支持**
```python
# 支持的语言
LANGUAGE_CODE = 'zh-hans'  # 中文简体
# LANGUAGE_CODE = 'en-us'   # 英文

# SimpleUI 会自动根据 LANGUAGE_CODE 切换界面语言
```

## **审核页面 SimpleUI 标准实现**

### **审核列表页面**
```python
# products/admin/review_admin.py
from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.http import JsonResponse
from simpleui.admin import AjaxAdmin

@admin.register(ReviewQueue)
class ReviewQueueAdmin(BaseModelAdmin, BulkActionMixin):
    """审核队列管理 - 完全符合 SimpleUI 标准"""

    # 使用自定义模板
    change_form_template = 'admin/products/reviewqueue/change_form.html'

    # SimpleUI 优化的列表显示
    list_display = [
        'get_product_code', 'get_product_name', 'get_ai_confidence',
        'status_display', 'assigned_to', 'created_at', 'review_actions'
    ]

    # SimpleUI 过滤器配置
    list_filter = ['priority', 'queue_status', 'assigned_to', 'created_at']
    search_fields = ['row_data__raw_data', 'assigned_to__username']

    # SimpleUI 字段分组
    fieldsets = (
        ('基本信息', {
            'fields': ('row_data', 'priority', 'queue_status'),
            'classes': ('wide',)
        }),
        ('分配信息', {
            'fields': ('assigned_to', 'assigned_at'),
            'classes': ('collapse',)
        }),
        ('AI分析结果', {
            'fields': ('get_ai_summary_display', 'get_ai_confidence_display'),
            'classes': ('collapse',)
        }),
        ('时间信息', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    # SimpleUI 批量操作配置
    actions = ['batch_approve', 'batch_reject', 'batch_assign_to_me', 'export_review_data']

    def status_display(self, obj):
        """状态显示 - 使用 Element-UI 颜色"""
        status_colors = {
            'pending': '#E6A23C',    # warning
            'assigned': '#409EFF',   # primary
            'in_review': '#409EFF',  # primary
            'completed': '#67C23A',  # success
            'cancelled': '#909399'   # info
        }
        color = status_colors.get(obj.queue_status, '#909399')
        return format_html(
            '<span style="color: {}; font-weight: bold;">●</span> {}',
            color, obj.get_queue_status_display()
        )
    status_display.short_description = '审核状态'

    # SimpleUI 批量操作方法
    def batch_approve(self, request, queryset):
        """批量批准"""
        count = queryset.filter(queue_status__in=['pending', 'assigned', 'in_review']).update(
            queue_status='completed',
            assigned_to=request.user,
            assigned_at=timezone.now()
        )
        return JsonResponse({
            'status': 'success',
            'msg': f'成功批准 {count} 个审核任务'
        })

    batch_approve.short_description = '批量批准'
    batch_approve.icon = 'fas fa-check'
    batch_approve.type = 'success'
    batch_approve.confirm = '确定要批准选中的审核任务吗？'

    def batch_reject(self, request, queryset):
        """批量拒绝"""
        count = queryset.filter(queue_status__in=['pending', 'assigned', 'in_review']).update(
            queue_status='cancelled',
            assigned_to=request.user,
            assigned_at=timezone.now()
        )
        return JsonResponse({
            'status': 'success',
            'msg': f'成功拒绝 {count} 个审核任务'
        })

    batch_reject.short_description = '批量拒绝'
    batch_reject.icon = 'fas fa-times'
    batch_reject.type = 'danger'
    batch_reject.confirm = '确定要拒绝选中的审核任务吗？'

    def export_review_data(self, request, queryset):
        """导出审核数据"""
        return JsonResponse({
            'status': 'success',
            'msg': f'正在导出 {queryset.count()} 条审核数据...'
        })

    export_review_data.short_description = '导出数据'
    export_review_data.icon = 'fas fa-download'
    export_review_data.type = 'info'

    def review_actions(self, obj):
        """审核操作按钮"""
        if obj.status == 'pending':
            return format_html(
                '<a href="{}" class="el-button el-button--primary el-button--mini">'
                '<i class="fas fa-eye"></i> 审核</a>',
                reverse('admin:review_detail', args=[obj.id])
            )
        return '-'
    review_actions.short_description = '操作'

    # SimpleUI 批量操作配置
    def batch_approve(self, request, queryset):
        count = queryset.filter(status='pending').update(status='approved')
        return JsonResponse({
            'status': 'success',
            'msg': f'成功批准 {count} 个产品'
        })

    batch_approve.short_description = '批量批准'
    batch_approve.icon = 'fas fa-check'
    batch_approve.type = 'success'
    batch_approve.confirm = '确定要批准选中的产品吗？'

    def batch_reject(self, request, queryset):
        count = queryset.filter(status='pending').update(status='rejected')
        return JsonResponse({
            'status': 'success',
            'msg': f'成功拒绝 {count} 个产品'
        })

    batch_reject.short_description = '批量拒绝'
    batch_reject.icon = 'fas fa-times'
    batch_reject.type = 'danger'
    batch_reject.confirm = '确定要拒绝选中的产品吗？'
```

### **审核详情页面模板**
```html
<!-- templates/admin/products/review/detail.html -->
{% extends "admin/base_site.html" %}
{% load static %}

{% block title %}产品审核详情 - {{ block.super }}{% endblock %}

{% block extrahead %}
{{ block.super }}
<style>
.review-container {
    max-width: 1200px;
    margin: 20px auto;
    padding: 0 20px;
}

.review-header {
    background: #fff;
    border: 1px solid #EBEEF5;
    border-radius: 4px;
    padding: 20px;
    margin-bottom: 20px;
    box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
}

.review-content {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
}

.review-card {
    background: #fff;
    border: 1px solid #EBEEF5;
    border-radius: 4px;
    padding: 20px;
    box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
}

.confidence-slider {
    margin: 20px 0;
}

.el-slider {
    width: 100%;
}

.decision-buttons {
    display: flex;
    gap: 10px;
    margin-top: 20px;
}

.el-button {
    padding: 12px 20px;
    border-radius: 4px;
    border: 1px solid #DCDFE6;
    cursor: pointer;
    transition: all 0.3s;
}

.el-button--success {
    background-color: #67C23A;
    border-color: #67C23A;
    color: #fff;
}

.el-button--danger {
    background-color: #F56C6C;
    border-color: #F56C6C;
    color: #fff;
}
</style>
{% endblock %}

{% block content %}
<div class="review-container">
    <div class="review-header">
        <h1>产品审核详情</h1>
        <p>产品编码: {{ review.product_code }} | AI 置信度: {{ review.ai_confidence }}%</p>
    </div>

    <div class="review-content">
        <div class="review-card">
            <h3>原始数据</h3>
            <div class="original-data">
                <p><strong>产品名称:</strong> {{ review.original_name }}</p>
                <p><strong>产品描述:</strong> {{ review.original_description }}</p>
                <p><strong>原始编码:</strong> {{ review.original_code }}</p>
            </div>
        </div>

        <div class="review-card">
            <h3>AI 分析结果</h3>
            <div class="ai-analysis">
                <p><strong>建议名称:</strong> {{ review.suggested_name }}</p>
                <p><strong>建议分类:</strong> {{ review.suggested_category }}</p>
                <p><strong>建议编码:</strong> {{ review.suggested_code }}</p>

                <div class="confidence-slider">
                    <label>置信度: <span id="confidence-value">{{ review.ai_confidence }}%</span></label>
                    <input type="range"
                           id="confidence-slider"
                           min="0" max="100"
                           value="{{ review.ai_confidence }}"
                           class="el-slider">
                </div>
            </div>
        </div>
    </div>

    <div class="review-card">
        <h3>审核决策</h3>
        <form id="review-form" method="post">
            {% csrf_token %}
            <div class="form-group">
                <label for="review-notes">审核备注:</label>
                <textarea id="review-notes"
                         name="notes"
                         rows="4"
                         style="width: 100%; padding: 10px; border: 1px solid #DCDFE6; border-radius: 4px;"></textarea>
            </div>

            <div class="decision-buttons">
                <button type="button"
                        class="el-button el-button--success"
                        onclick="submitDecision('approved')">
                    <i class="fas fa-check"></i> 批准
                </button>
                <button type="button"
                        class="el-button el-button--danger"
                        onclick="submitDecision('rejected')">
                    <i class="fas fa-times"></i> 拒绝
                </button>
            </div>
        </form>
    </div>
</div>
{% endblock %}

{% block extrajs %}
{{ block.super }}
<script>
// 置信度滑块
document.getElementById('confidence-slider').addEventListener('input', function(e) {
    document.getElementById('confidence-value').textContent = e.target.value + '%';
});

// 提交审核决策
function submitDecision(decision) {
    const form = document.getElementById('review-form');
    const formData = new FormData(form);
    formData.append('decision', decision);
    formData.append('confidence', document.getElementById('confidence-slider').value);

    fetch(window.location.href, {
        method: 'POST',
        body: formData,
        headers: {
            'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value
        }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // 使用 SimpleUI 的消息提示
            showMessage(data.message, 'success');
            setTimeout(() => {
                window.location.href = '/admin/products/reviewqueue/';
            }, 1500);
        } else {
            showMessage(data.error || '操作失败', 'error');
        }
    })
    .catch(error => {
        showMessage('网络错误，请重试', 'error');
    });
}

// SimpleUI 风格的消息提示
function showMessage(message, type) {
    const messageEl = document.createElement('div');
    messageEl.className = `el-message el-message--${type}`;
    messageEl.style.cssText = `
        position: fixed;
        top: 20px;
        left: 50%;
        transform: translateX(-50%);
        background: #fff;
        border: 1px solid #EBEEF5;
        border-radius: 4px;
        padding: 15px 20px;
        box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
        z-index: 9999;
    `;

    const colors = {
        success: '#67C23A',
        error: '#F56C6C',
        warning: '#E6A23C',
        info: '#409EFF'
    };

    messageEl.innerHTML = `
        <i class="fas fa-${type === 'success' ? 'check' : type === 'error' ? 'times' : 'info'}"
           style="color: ${colors[type]}; margin-right: 8px;"></i>
        ${message}
    `;

    document.body.appendChild(messageEl);

    setTimeout(() => {
        messageEl.remove();
    }, 3000);
}
</script>
{% endblock %}
```

### **URL 配置**
```python
# products/urls.py
from django.urls import path
from . import views

app_name = 'products'

urlpatterns = [
    path('review/queue_list/', views.ReviewQueueListView.as_view(), name='review_queue_list'),
    path('review/detail/<int:pk>/', views.ReviewDetailView.as_view(), name='review_detail'),
    path('review/dashboard/', views.ReviewDashboardView.as_view(), name='review_dashboard'),
]
```

### **视图配置**
```python
# products/views.py
from django.contrib.admin.views.decorators import staff_member_required
from django.utils.decorators import method_decorator
from django.views.generic import TemplateView, DetailView
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from .models import ReviewQueue

@method_decorator(staff_member_required, name='dispatch')
class ReviewDetailView(DetailView):
    """审核详情页面"""
    model = ReviewQueue
    template_name = 'admin/products/review/detail.html'
    context_object_name = 'review'

    def post(self, request, *args, **kwargs):
        """处理审核决策"""
        review = self.get_object()
        decision = request.POST.get('decision')
        notes = request.POST.get('notes', '')
        confidence = request.POST.get('confidence', review.ai_confidence)

        if decision in ['approved', 'rejected']:
            review.status = decision
            review.review_notes = notes
            review.final_confidence = confidence
            review.reviewer = request.user
            review.save()

            return JsonResponse({
                'success': True,
                'message': f'产品已{review.get_status_display()}'
            })

        return JsonResponse({
            'success': False,
            'error': '无效的审核决策'
        })
```

## **常见问题和解决方案**

### **静态文件问题**
```bash
# 生产环境收集静态文件
python manage.py collectstatic --noinput

# 确保 STATIC_ROOT 配置正确
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
```

### **主题不生效**
```python
# 确保 simpleui 在 INSTALLED_APPS 第一位
INSTALLED_APPS = [
    'simpleui',  # 必须第一位
    'django.contrib.admin',
    # ...
]

# 清除浏览器缓存
# 检查 DEBUG 模式下的静态文件配置
```

### **图标不显示**
```python
# 确保使用正确的 FontAwesome 图标名称
SIMPLEUI_ICON = {
    '产品管理': 'fas fa-box',  # 正确格式
    # '产品管理': 'fa-box',    # 错误格式
}
```

## **🚨 严重错误案例分析与预防**

### **Django模板下划线字段访问问题**
**案例**：AI数据纠正界面无法访问以下划线开头的字段
- **错误原因**：Django模板不允许直接访问以下划线开头的属性
- **错误示例**：`{{ original.ai_summary.ai_analysis_result._ai_analysis_result.产品描述 }}`
- **解决方案**：在Admin类中预处理数据，提取下划线字段

#### **正确的数据预处理方法**
```python
# products/admin/ai_matching_admin.py
def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
    extra_context = extra_context or {}

    if object_id:
        obj = self.get_object(request, unquote(object_id))
        if obj:
            # 预处理AI分析结果，提取下划线开头的字段
            ai_processed_data = {}
            if obj.ai_summary and 'ai_analysis_result' in obj.ai_summary:
                ai_result = obj.ai_summary['ai_analysis_result']
                if '_ai_analysis_result' in ai_result:
                    ai_processed_data = ai_result['_ai_analysis_result']

            extra_context.update({
                'ai_processed_data': ai_processed_data,  # 预处理后的AI数据
            })

    return super().changeform_view(request, object_id, form_url, extra_context)
```

#### **模板中的正确访问方式**
```html
<!-- ❌ 错误：直接访问下划线字段 -->
{{ original.ai_summary.ai_analysis_result._ai_analysis_result.产品描述 }}

<!-- ✅ 正确：使用预处理后的数据 -->
{{ ai_processed_data.产品描述|default:"-" }}
```

### **模块化引用管理规范**

#### **避免重复内容的关键教训**
- HTML结构中出现重复的容器元素
- JavaScript代码被重复执行
- CSS样式冲突导致布局问题
- 容器嵌套冲突（Django Admin 容器 vs 自定义容器）

#### **解决方案**

##### **1. 统一容器管理**
```html
<!-- ✅ 正确：直接使用 Django Admin 容器 -->
<div id="content" class="colM">
    <div class="el-card">...</div>  <!-- 直接使用 Element-UI 组件 -->
</div>
```

##### **2. 左右对比布局标准**
```html
<!-- AI数据纠正界面的标准布局 -->
<div class="comparison-layout">
    <!-- 左侧：AI解析内容 -->
    <div class="ai-results-column">
        <h5><i class="fas fa-robot"></i> AI解析内容</h5>
        <div class="ai-section">
            <h6>产品基本信息</h6>
            <div class="ai-field-item">
                <label>产品名称</label>
                <div class="ai-value">{{ ai_processed_data.产品描述|default:"-" }}</div>
            </div>
        </div>
    </div>

    <!-- 右侧：用户纠正输入 -->
    <div class="correction-inputs-column">
        <h5><i class="fas fa-edit"></i> 用户纠正输入</h5>
        <div class="correction-section">
            <h6>产品基本信息</h6>
            <div class="correction-field-item">
                <label for="product-name">产品名称</label>
                <input type="text"
                       value="{{ ai_processed_data.产品描述|default:'' }}"
                       class="el-input correction-input">
            </div>
        </div>
    </div>
</div>
```

##### **3. CSS 响应式布局**
```css
/* 左右对比布局样式 */
.comparison-layout {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 24px;
    margin-top: 20px;
}

/* 响应式设计 */
@media (max-width: 768px) {
    .comparison-layout {
        grid-template-columns: 1fr;
        gap: 16px;
    }
}
```

#### **SimpleUI 标准检查清单**
- [ ] 确保继承 `admin/base_site.html`
- [ ] 使用 Element-UI 标准组件类名（.el-card, .el-button, .el-tag）
- [ ] 在Admin类中预处理下划线开头的字段
- [ ] 避免自定义容器，直接使用 Django Admin 的 `#content`
- [ ] 确保每个JavaScript文件只被引用一次
- [ ] 使用左右对比布局展示AI数据和用户输入
- [ ] 网格布局使用响应式设计
- [ ] 在不同屏幕尺寸下测试显示效果
- [ ] 验证模板语法正确性（运行 `python manage.py check`）

## **SimpleUI 项目结构规范**

### **推荐的文件组织**
```
static/admin/
├── css/
│   ├── simpleui_standard.css      # SimpleUI 标准样式
│   ├── review_enhanced.css        # 页面特定样式
│   └── ai_correction_system.css   # 功能模块样式
├── js/
│   ├── simpleui_enhancements.js   # SimpleUI 增强功能
│   └── custom_functions.js        # 自定义功能
└── img/
    └── logo.png                   # 项目 Logo

templates/admin/
├── base_simpleui.html             # SimpleUI 基础模板
├── products/
│   └── reviewqueue/
│       ├── change_form.html       # 审核表单页面
│       └── includes/              # 模块化组件
│           ├── header_info.html
│           ├── data_formatting_preview.html
│           └── javascript_functions.html
```

### **模板继承层次**
```
admin/base_site.html (Django Admin)
    ↓
admin/products/reviewqueue/change_form.html (具体页面)
```

### **AI数据纠正界面最佳实践**

#### **数据预处理标准**
```python
# Admin类中的标准数据预处理
def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
    extra_context = extra_context or {}

    if object_id:
        obj = self.get_object(request, unquote(object_id))
        if obj:
            # 预处理AI分析结果，提取下划线开头的字段
            ai_processed_data = {}
            if obj.ai_summary and 'ai_analysis_result' in obj.ai_summary:
                ai_result = obj.ai_summary['ai_analysis_result']
                if '_ai_analysis_result' in ai_result:
                    ai_processed_data = ai_result['_ai_analysis_result']

            extra_context.update({
                'ai_processed_data': ai_processed_data,  # 预处理后的AI数据
            })

    return super().changeform_view(request, object_id, form_url, extra_context)
```

#### **左右对比布局模板**
```html
<!-- AI数据纠正界面的标准布局 -->
<div class="comparison-layout">
    <!-- 左侧：AI解析内容 -->
    <div class="ai-results-column">
        <h5><i class="fas fa-robot"></i> AI解析内容</h5>
        <div class="ai-section">
            <h6>产品基本信息</h6>
            <div class="ai-field-item">
                <label>产品名称</label>
                <div class="ai-value">{{ ai_processed_data.产品描述|default:"-" }}</div>
            </div>
        </div>
    </div>

    <!-- 右侧：用户纠正输入 -->
    <div class="correction-inputs-column">
        <h5><i class="fas fa-edit"></i> 用户纠正输入</h5>
        <div class="correction-section">
            <h6>产品基本信息</h6>
            <div class="correction-field-item">
                <label for="product-name">产品名称</label>
                <input type="text"
                       value="{{ ai_processed_data.产品描述|default:'' }}"
                       class="el-input correction-input">
            </div>
        </div>
    </div>
</div>
```

#### **响应式CSS样式**
```css
/* 左右对比布局样式 */
.comparison-layout {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 24px;
    margin-top: 20px;
}

/* 响应式设计 */
@media (max-width: 768px) {
    .comparison-layout {
        grid-template-columns: 1fr;
        gap: 16px;
    }
}
```

### **最终检查清单**
- [ ] 确保继承 `admin/base_site.html`
- [ ] 在Admin类中预处理下划线开头的字段
- [ ] 使用 `ai_processed_data` 访问AI分析结果
- [ ] 实现左右对比布局展示AI数据和用户输入
- [ ] 使用响应式网格布局
- [ ] 验证模板语法正确性（运行 `python manage.py check`）
- [ ] 测试在不同屏幕尺寸下的显示效果

---

**遵循这些官方标准，确保 SimpleUI 的正确使用和最佳性能表现**
