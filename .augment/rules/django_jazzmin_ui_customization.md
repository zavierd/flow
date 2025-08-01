# Django Jazzmin UI 定制规范

## **核心设计原则**
- **一致性优先**：保持整体UI风格统一
- **响应式设计**：适配不同设备和屏幕尺寸
- **可访问性**：确保界面对所有用户友好
- **性能优化**：避免过度定制影响加载速度

## **主题配置规范**

### **主题选择标准**
```python
JAZZMIN_UI_TWEAKS = {
    # 推荐主题组合
    "theme": "flatly",           # 日间模式 - 简洁现代
    "dark_mode_theme": "darkly", # 夜间模式 - 护眼舒适
    
    # 备选主题
    # "theme": "lux",            # 高端商务风格
    # "theme": "materia",        # Material Design风格
    # "theme": "simplex",        # 极简风格
}
```

### **颜色系统规范**
```python
# 自定义CSS变量
CUSTOM_CSS_VARIABLES = """
:root {
    /* 主色调 - Flow品牌色 */
    --primary-color: #2c3e50;
    --primary-light: #34495e;
    --primary-dark: #1a252f;
    
    /* 辅助色 */
    --success-color: #27ae60;
    --warning-color: #f39c12;
    --danger-color: #e74c3c;
    --info-color: #3498db;
    
    /* 中性色 */
    --gray-100: #f8f9fa;
    --gray-200: #e9ecef;
    --gray-300: #dee2e6;
    --gray-800: #343a40;
    --gray-900: #212529;
}
"""
```

## **自定义CSS规范**

### **CSS文件组织**
```
static/admin/css/
├── jazzmin_custom.css      # 主要定制样式
├── components/
│   ├── forms.css          # 表单样式
│   ├── tables.css         # 表格样式
│   ├── buttons.css        # 按钮样式
│   └── navigation.css     # 导航样式
└── themes/
    ├── light_theme.css    # 浅色主题定制
    └── dark_theme.css     # 深色主题定制
```

### **组件样式规范**

#### **表单优化**
```css
/* 表单字段间距优化 */
.form-group {
    margin-bottom: 1.5rem;
}

/* 必填字段标识 */
.required label::after {
    content: " *";
    color: var(--danger-color);
    font-weight: bold;
}

/* 表单验证状态 */
.is-invalid {
    border-color: var(--danger-color);
    box-shadow: 0 0 0 0.2rem rgba(231, 76, 60, 0.25);
}

.is-valid {
    border-color: var(--success-color);
    box-shadow: 0 0 0 0.2rem rgba(39, 174, 96, 0.25);
}
```

#### **表格优化**
```css
/* 表格行悬停效果 */
.table tbody tr:hover {
    background-color: var(--gray-100);
    transition: background-color 0.15s ease-in-out;
}

/* 表格头部固定 */
.table-fixed-header {
    position: sticky;
    top: 0;
    background-color: var(--gray-200);
    z-index: 10;
}

/* 状态指示器 */
.status-active {
    color: var(--success-color);
    font-weight: 600;
}

.status-inactive {
    color: var(--danger-color);
    font-weight: 600;
}
```

#### **按钮系统**
```css
/* 主要按钮 */
.btn-primary-custom {
    background-color: var(--primary-color);
    border-color: var(--primary-color);
    color: white;
    transition: all 0.15s ease-in-out;
}

.btn-primary-custom:hover {
    background-color: var(--primary-dark);
    border-color: var(--primary-dark);
    transform: translateY(-1px);
}

/* 图标按钮 */
.btn-icon {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
}

.btn-icon i {
    font-size: 0.875rem;
}
```

### **响应式设计**
```css
/* 移动端优化 */
@media (max-width: 768px) {
    .table-responsive {
        font-size: 0.875rem;
    }
    
    .btn-group-vertical .btn {
        margin-bottom: 0.25rem;
    }
    
    .form-inline .form-group {
        display: block;
        margin-bottom: 1rem;
    }
}

/* 平板端优化 */
@media (min-width: 769px) and (max-width: 1024px) {
    .sidebar-mini .main-sidebar {
        width: 200px;
    }
    
    .content-wrapper {
        margin-left: 200px;
    }
}
```

## **JavaScript增强规范**

### **JS文件组织**
```
static/admin/js/
├── jazzmin_custom.js       # 主要交互逻辑
├── components/
│   ├── forms.js           # 表单交互
│   ├── tables.js          # 表格功能
│   ├── modals.js          # 模态框
│   └── notifications.js   # 通知系统
└── utils/
    ├── api.js             # API调用工具
    ├── validation.js      # 验证工具
    └── helpers.js         # 辅助函数
```

### **交互增强**

#### **表单自动保存**
```javascript
// 表单自动保存功能
class AutoSave {
    constructor(formSelector, interval = 30000) {
        this.form = document.querySelector(formSelector);
        this.interval = interval;
        this.init();
    }
    
    init() {
        if (!this.form) return;
        
        // 监听表单变化
        this.form.addEventListener('input', this.debounce(this.save.bind(this), 2000));
        
        // 定期保存
        setInterval(this.save.bind(this), this.interval);
    }
    
    async save() {
        const formData = new FormData(this.form);
        try {
            await fetch(this.form.action, {
                method: 'POST',
                body: formData,
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            this.showNotification('自动保存成功', 'success');
        } catch (error) {
            this.showNotification('自动保存失败', 'error');
        }
    }
    
    debounce(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    }
}
```

#### **智能搜索**
```javascript
// 智能搜索功能
class SmartSearch {
    constructor(searchInputSelector) {
        this.searchInput = document.querySelector(searchInputSelector);
        this.init();
    }
    
    init() {
        if (!this.searchInput) return;
        
        this.searchInput.addEventListener('input', 
            this.debounce(this.search.bind(this), 300)
        );
    }
    
    async search() {
        const query = this.searchInput.value.trim();
        if (query.length < 2) return;
        
        try {
            const response = await fetch(`/admin/search/?q=${encodeURIComponent(query)}`);
            const results = await response.json();
            this.displayResults(results);
        } catch (error) {
            console.error('搜索失败:', error);
        }
    }
    
    displayResults(results) {
        // 显示搜索结果的逻辑
        const resultsContainer = document.querySelector('.search-results');
        if (!resultsContainer) return;
        
        resultsContainer.innerHTML = results.map(result => `
            <div class="search-result-item">
                <a href="${result.url}">${result.title}</a>
                <small class="text-muted">${result.description}</small>
            </div>
        `).join('');
    }
}
```

## **图标系统规范**

### **图标使用标准**
```python
# 统一的图标映射
ICON_MAPPING = {
    # 核心功能
    'create': 'fas fa-plus',
    'edit': 'fas fa-edit', 
    'delete': 'fas fa-trash',
    'view': 'fas fa-eye',
    'search': 'fas fa-search',
    
    # 状态图标
    'active': 'fas fa-check-circle text-success',
    'inactive': 'fas fa-times-circle text-danger',
    'pending': 'fas fa-clock text-warning',
    
    # 业务图标
    'product': 'fas fa-cube',
    'category': 'fas fa-sitemap',
    'brand': 'fas fa-tag',
    'import': 'fas fa-upload',
    'export': 'fas fa-download',
    
    # 系统图标
    'settings': 'fas fa-cog',
    'user': 'fas fa-user',
    'dashboard': 'fas fa-tachometer-alt',
}
```

### **图标使用规范**
```html
<!-- 标准图标使用 -->
<i class="fas fa-cube text-primary"></i> 产品

<!-- 状态图标 -->
<span class="status-indicator">
    <i class="fas fa-check-circle text-success"></i>
    激活
</span>

<!-- 操作按钮图标 -->
<button class="btn btn-sm btn-outline-primary">
    <i class="fas fa-edit"></i> 编辑
</button>
```

## **通知系统规范**

### **消息类型标准**
```javascript
// 统一的通知系统
class NotificationSystem {
    static show(message, type = 'info', duration = 5000) {
        const notification = document.createElement('div');
        notification.className = `alert alert-${type} alert-dismissible fade show notification-custom`;
        notification.innerHTML = `
            <i class="${this.getIcon(type)}"></i>
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        document.querySelector('.notifications-container').appendChild(notification);
        
        // 自动消失
        setTimeout(() => {
            notification.remove();
        }, duration);
    }
    
    static getIcon(type) {
        const icons = {
            'success': 'fas fa-check-circle',
            'error': 'fas fa-exclamation-circle',
            'warning': 'fas fa-exclamation-triangle',
            'info': 'fas fa-info-circle'
        };
        return icons[type] || icons.info;
    }
}
```

### **通知样式**
```css
.notification-custom {
    position: fixed;
    top: 20px;
    right: 20px;
    z-index: 9999;
    min-width: 300px;
    max-width: 500px;
    animation: slideInRight 0.3s ease-out;
}

@keyframes slideInRight {
    from {
        transform: translateX(100%);
        opacity: 0;
    }
    to {
        transform: translateX(0);
        opacity: 1;
    }
}
```

## **性能优化规范**

### **CSS优化**
```css
/* 使用CSS变量减少重复 */
:root {
    --transition-fast: 0.15s ease-in-out;
    --transition-normal: 0.3s ease-in-out;
    --border-radius: 0.375rem;
    --box-shadow: 0 0.125rem 0.25rem rgba(0, 0, 0, 0.075);
}

/* 避免重排重绘 */
.optimized-animation {
    transform: translateZ(0); /* 启用硬件加速 */
    will-change: transform;   /* 提示浏览器优化 */
}

/* 使用contain属性 */
.isolated-component {
    contain: layout style paint;
}
```

### **JavaScript优化**
```javascript
// 使用事件委托
document.addEventListener('click', function(e) {
    if (e.target.matches('.btn-action')) {
        handleAction(e.target);
    }
});

// 懒加载组件
const lazyLoadComponent = (selector, callback) => {
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                callback(entry.target);
                observer.unobserve(entry.target);
            }
        });
    });
    
    document.querySelectorAll(selector).forEach(el => {
        observer.observe(el);
    });
};
```

## **可访问性规范**

### **ARIA标签**
```html
<!-- 表单标签 -->
<label for="product-name" class="form-label">
    产品名称 <span class="required">*</span>
</label>
<input type="text" id="product-name" class="form-control" 
       aria-required="true" aria-describedby="product-name-help">
<small id="product-name-help" class="form-text text-muted">
    请输入产品的完整名称
</small>

<!-- 按钮状态 -->
<button class="btn btn-primary" aria-pressed="false" 
        aria-label="激活产品">
    <i class="fas fa-play" aria-hidden="true"></i>
    激活
</button>
```

### **键盘导航**
```css
/* 焦点样式 */
.form-control:focus,
.btn:focus {
    outline: 2px solid var(--primary-color);
    outline-offset: 2px;
}

/* 跳过链接 */
.skip-link {
    position: absolute;
    top: -40px;
    left: 6px;
    background: var(--primary-color);
    color: white;
    padding: 8px;
    text-decoration: none;
    z-index: 10000;
}

.skip-link:focus {
    top: 6px;
}
```

## **测试规范**

### **UI测试**
```javascript
// 组件测试示例
describe('NotificationSystem', () => {
    test('should display success notification', () => {
        NotificationSystem.show('操作成功', 'success');
        
        const notification = document.querySelector('.alert-success');
        expect(notification).toBeInTheDocument();
        expect(notification).toHaveTextContent('操作成功');
    });
    
    test('should auto-dismiss after duration', async () => {
        NotificationSystem.show('测试消息', 'info', 1000);
        
        await new Promise(resolve => setTimeout(resolve, 1100));
        
        const notification = document.querySelector('.alert-info');
        expect(notification).not.toBeInTheDocument();
    });
});
```

---

**记住：优秀的UI定制应该增强用户体验，而不是炫技**
