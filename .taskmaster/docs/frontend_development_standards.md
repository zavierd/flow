# 前端界面开发规范

## 📋 文档信息

- **文档版本**: v1.0
- **创建日期**: 2025-07-28
- **适用范围**: AI驱动智能匹配系统前端开发
- **基础框架**: Django Templates + 原生JavaScript + CSS3

## 🎯 核心原则

### **设计一致性原则**
- **严格遵循现有设计风格**：所有新界面必须与现有系统保持视觉一致性
- **统一的色彩体系**：使用系统定义的标准色彩
- **一致的交互模式**：按钮、表单、导航等交互元素保持统一
- **响应式设计**：确保在不同设备上的一致体验

### **用户体验原则**
- **直观易用**：界面布局清晰，操作流程简单
- **即时反馈**：用户操作后提供及时的视觉反馈
- **错误友好**：提供清晰的错误提示和解决建议
- **性能优先**：确保页面加载速度和交互响应速度

## 🎨 视觉设计规范

### **色彩体系**
```css
/* 主色调 */
--primary-color: #2c3e50;      /* 深蓝灰 - 头部背景 */
--secondary-color: #34495e;    /* 中蓝灰 - 导航背景 */
--accent-color: #3498db;       /* 蓝色 - 主要按钮 */

/* 功能色彩 */
--success-color: #27ae60;      /* 绿色 - 成功状态 */
--warning-color: #f39c12;      /* 橙色 - 警告状态 */
--danger-color: #e74c3c;       /* 红色 - 危险状态 */
--info-color: #3498db;         /* 蓝色 - 信息提示 */

/* 中性色彩 */
--text-primary: #333;          /* 主要文本 */
--text-secondary: #666;        /* 次要文本 */
--text-muted: #999;           /* 辅助文本 */
--border-color: #ddd;         /* 边框颜色 */
--background-light: #f5f5f5;  /* 浅色背景 */
--background-white: #ffffff;  /* 白色背景 */
```

### **字体规范**
```css
/* 字体族 */
font-family: 'PingFang SC', 'Microsoft YaHei', 'Helvetica Neue', Arial, sans-serif;

/* 字体大小 */
--font-size-xs: 0.75rem;      /* 12px - 辅助文本 */
--font-size-sm: 0.875rem;     /* 14px - 小号文本 */
--font-size-base: 1rem;       /* 16px - 基础文本 */
--font-size-lg: 1.125rem;     /* 18px - 大号文本 */
--font-size-xl: 1.25rem;      /* 20px - 标题文本 */
--font-size-2xl: 1.5rem;      /* 24px - 大标题 */

/* 字体权重 */
--font-weight-normal: 400;
--font-weight-medium: 500;
--font-weight-semibold: 600;
--font-weight-bold: 700;
```

### **间距规范**
```css
/* 标准间距 */
--spacing-xs: 0.25rem;        /* 4px */
--spacing-sm: 0.5rem;         /* 8px */
--spacing-md: 1rem;           /* 16px */
--spacing-lg: 1.5rem;         /* 24px */
--spacing-xl: 2rem;           /* 32px */
--spacing-2xl: 3rem;          /* 48px */

/* 组件间距 */
--component-padding: 1.5rem;  /* 卡片内边距 */
--section-margin: 2rem;       /* 区块间距 */
```

## 🧩 组件设计规范

### **按钮组件**
```css
/* 基础按钮样式 - 必须继承现有样式 */
.btn {
    display: inline-block;
    padding: 0.75rem 1.5rem;
    background-color: var(--accent-color);
    color: white;
    text-decoration: none;
    border-radius: 4px;
    border: none;
    cursor: pointer;
    font-size: 1rem;
    transition: background-color 0.3s;
}

/* 按钮变体 */
.btn-primary { background-color: var(--accent-color); }
.btn-success { background-color: var(--success-color); }
.btn-warning { background-color: var(--warning-color); }
.btn-danger { background-color: var(--danger-color); }

/* 按钮尺寸 */
.btn-sm { padding: 0.5rem 1rem; font-size: 0.875rem; }
.btn-lg { padding: 1rem 2rem; font-size: 1.125rem; }
```

### **卡片组件**
```css
/* 标准卡片样式 - 必须继承现有样式 */
.card {
    background-color: white;
    border-radius: 8px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
    padding: var(--component-padding);
    margin-bottom: 1rem;
}

.card-header {
    border-bottom: 1px solid #eee;
    padding-bottom: 1rem;
    margin-bottom: 1rem;
}

.card-title {
    font-size: 1.25rem;
    font-weight: 600;
    color: var(--primary-color);
}
```

### **表单组件**
```css
/* 表单组件 - 必须继承现有样式 */
.form-group {
    margin-bottom: 1rem;
}

.form-label {
    display: block;
    margin-bottom: 0.5rem;
    font-weight: 500;
    color: var(--text-primary);
}

.form-control {
    width: 100%;
    padding: 0.75rem;
    border: 1px solid var(--border-color);
    border-radius: 4px;
    font-size: 1rem;
    transition: border-color 0.3s, box-shadow 0.3s;
}

.form-control:focus {
    outline: none;
    border-color: var(--accent-color);
    box-shadow: 0 0 0 2px rgba(52, 152, 219, 0.2);
}
```

## 📱 布局规范

### **页面结构**
```html
<!-- 标准页面结构 - 必须遵循 -->
<!DOCTYPE html>
<html lang="zh-hans">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}页面标题 | 整木定制产品库管理系统{% endblock %}</title>
    <link rel="stylesheet" href="{% static 'css/base.css' %}">
    {% block extra_css %}{% endblock %}
</head>
<body>
    <!-- 头部 - 保持一致 -->
    <header class="header">
        <div class="container">
            <h1>整木定制产品库管理系统</h1>
        </div>
    </header>

    <!-- 导航 - 保持一致 -->
    <nav class="nav">
        <div class="container">
            <ul>
                <li><a href="/">首页</a></li>
                <li><a href="/admin/">管理后台</a></li>
                <li><a href="/api/">API 文档</a></li>
            </ul>
        </div>
    </nav>

    <!-- 主要内容 -->
    <main class="container">
        <div class="main-content">
            {% block content %}{% endblock %}
        </div>
    </main>

    <!-- 页脚 - 保持一致 -->
    <footer class="footer">
        <div class="container">
            <p>&copy; 2025 整木定制产品库管理系统</p>
        </div>
    </footer>

    {% block extra_js %}{% endblock %}
</body>
</html>
```

### **响应式设计**
```css
/* 响应式断点 */
@media (max-width: 768px) {
    .container { padding: 0 15px; }
    .nav ul { flex-direction: column; gap: 0.5rem; }
    .btn { width: 100%; margin-bottom: 0.5rem; }
}

@media (max-width: 480px) {
    .header h1 { font-size: 1.5rem; }
    .card { padding: 1rem; }
}
```

## 🔧 JavaScript开发规范

### **代码组织**
```javascript
// 模块化组织 - 每个功能独立文件
// static/admin/js/import_enhanced/

// 1. 主控制器
class EnhancedImportController {
    constructor() {
        this.initializeComponents();
        this.bindEvents();
    }
    
    initializeComponents() {
        this.fileUploader = new FileUploader();
        this.progressMonitor = new ProgressMonitor();
        this.dataPreview = new DataPreview();
    }
}

// 2. 组件类
class FileUploader {
    constructor(options = {}) {
        this.options = Object.assign({
            maxFileSize: 10 * 1024 * 1024, // 10MB
            allowedTypes: ['text/csv', 'application/json']
        }, options);
    }
}
```

### **事件处理规范**
```javascript
// 使用现代事件处理方式
document.addEventListener('DOMContentLoaded', function() {
    // 初始化应用
    const app = new EnhancedImportController();
});

// 避免内联事件处理
// ❌ 不要这样做
// <button onclick="handleClick()">

// ✅ 推荐做法
button.addEventListener('click', handleClick);
```

### **AJAX请求规范**
```javascript
// 统一的API请求处理
class ApiClient {
    static async request(url, options = {}) {
        const defaultOptions = {
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.getCsrfToken()
            }
        };
        
        try {
            const response = await fetch(url, {...defaultOptions, ...options});
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            return await response.json();
        } catch (error) {
            console.error('API请求失败:', error);
            throw error;
        }
    }
    
    static getCsrfToken() {
        return document.querySelector('[name=csrfmiddlewaretoken]')?.value;
    }
}
```

## 🎭 交互设计规范

### **加载状态**
```css
/* 加载动画 */
.loading {
    display: inline-block;
    width: 20px;
    height: 20px;
    border: 3px solid #f3f3f3;
    border-top: 3px solid var(--accent-color);
    border-radius: 50%;
    animation: spin 1s linear infinite;
}

@keyframes spin {
    0% { transform: rotate(0deg); }
    100% { transform: rotate(360deg); }
}
```

### **消息提示**
```css
/* 消息提示样式 */
.alert {
    padding: 1rem;
    border-radius: 4px;
    margin-bottom: 1rem;
    border-left: 4px solid;
}

.alert-success {
    background-color: #d4edda;
    border-color: var(--success-color);
    color: #155724;
}

.alert-warning {
    background-color: #fff3cd;
    border-color: var(--warning-color);
    color: #856404;
}

.alert-danger {
    background-color: #f8d7da;
    border-color: var(--danger-color);
    color: #721c24;
}
```

## 📋 开发检查清单

### **开发前检查**
- [ ] 查看现有相关页面的设计风格
- [ ] 确认使用的组件和样式类
- [ ] 检查响应式设计要求
- [ ] 确认交互流程和状态管理

### **开发中检查**
- [ ] 使用现有的CSS类和变量
- [ ] 保持与现有页面的视觉一致性
- [ ] 实现响应式设计
- [ ] 添加适当的加载状态和错误处理

### **开发后检查**
- [ ] 在不同设备上测试界面
- [ ] 验证与现有系统的风格一致性
- [ ] 检查交互功能的完整性
- [ ] 确认无障碍访问性

## 🚫 禁止事项

### **样式禁止**
- ❌ 不得使用内联样式（除非特殊情况）
- ❌ 不得引入与现有风格冲突的第三方UI库
- ❌ 不得随意修改现有的基础样式文件
- ❌ 不得使用过时的CSS属性和方法

### **JavaScript禁止**
- ❌ 不得使用jQuery（除非现有代码已使用）
- ❌ 不得在HTML中写内联JavaScript
- ❌ 不得忽略错误处理和边界情况
- ❌ 不得使用过时的JavaScript语法

## 📚 参考资源

### **现有样式文件**
- `static/css/base.css` - 基础样式
- `templates/base.html` - 基础模板
- `templates/admin/base_site.html` - Admin基础模板

### **现有页面参考**
- 导入页面：`templates/import/import_v3_page.html`
- Admin页面：Django Admin默认样式
- 基础页面：`templates/base.html`

---

**重要提醒**：所有前端开发必须严格遵循此规范，确保系统界面的一致性和用户体验的连贯性。
