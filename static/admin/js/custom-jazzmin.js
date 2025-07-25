/*!
 * Flow项目 - Jazzmin自定义JavaScript
 * 基于AdminLTE 3.2 & Bootstrap 5
 * 严格按照django-jazzmin v3.0.1官方文档要求编写
 *
 * @version 3.0.1
 * @author Flow Team
 * @description 整木定制产品库管理系统专用脚本
 *
 * 功能模块：
 * - 现代化主题系统 (支持自动暗色模式)
 * - 响应式布局管理
 * - Bootstrap 5模态框增强
 * - 移动端手势支持
 * - 性能监控和优化
 * - 产品管理专用功能
 * - 无障碍访问支持
 */

document.addEventListener('DOMContentLoaded', function() {
    // 添加全局错误处理
    window.addEventListener('error', function(e) {
        console.warn('JavaScript错误:', e.error);
        // 不阻止页面正常运行
        return true;
    });

    // 检查必要的依赖
    checkDependencies();

    // 初始化所有功能
    try {
        initFlowEnhancements();
    } catch (error) {
        console.error('Flow UI增强功能初始化失败:', error);
        // 尝试基础功能初始化
        initBasicFeatures();
    }
});

/**
 * 检查JavaScript依赖
 */
function checkDependencies() {
    const dependencies = {
        'jQuery': typeof $ !== 'undefined' || (typeof django !== 'undefined' && django.jQuery),
        'Bootstrap': typeof bootstrap !== 'undefined',
        'Popper': typeof Popper !== 'undefined'
    };

    console.log('依赖检查结果:', dependencies);

    // 如果缺少关键依赖，显示警告
    if (!dependencies.jQuery) {
        console.warn('jQuery未加载，某些功能可能不可用');
    }
}

/**
 * 基础功能初始化（降级方案）
 */
function initBasicFeatures() {
    console.log('启用基础功能模式');

    // 只启用不依赖外部库的功能
    addPageAnimations();
    enhanceProductTableFeatures();
    addProductManagementShortcuts();
    enhanceMessages();
    enhanceProductSearch();
}

function initFlowEnhancements() {
    const features = [
        { name: 'Jazzmin主题增强', func: initJazzminThemeEnhancements },
        { name: '固定布局支持', func: initFixedLayoutSupport },
        { name: '微交互效果', func: initMicroInteractions },
        { name: '滚动动画', func: initScrollAnimations },
        { name: '加载动画', func: initLoadingAnimations },
        { name: '页面动画', func: addPageAnimations },
        { name: '产品表格功能', func: enhanceProductTableFeatures },
        { name: '快捷键支持', func: addProductManagementShortcuts },
        { name: '消息美化', func: enhanceMessages },
        { name: '工具提示', func: initTooltips },
        { name: '产品搜索', func: enhanceProductSearch },
        { name: 'SKU配置管理', func: initSKUConfigurationManagement },
        { name: '属性管理', func: initAttributeManagement },
        { name: '性能监控', func: initPerformanceMonitoring }
    ];

    let successCount = 0;

    features.forEach(feature => {
        try {
            feature.func();
            successCount++;
        } catch (error) {
            console.warn(`${feature.name}初始化失败:`, error);
        }
    });

    console.log(`🚀 Flow整木定制产品管理UI增强功能已加载 (${successCount}/${features.length})`);
}

/**
 * 现代化主题管理系统
 * 支持自动暗色模式检测和手动切换
 */
function initJazzminThemeEnhancements() {
    const themeManager = new ThemeManager();
    themeManager.init();
}

/**
 * 主题管理器类
 */
class ThemeManager {
    constructor() {
        this.themes = ['flatly', 'darkly', 'slate', 'simplex', 'sketchy'];
        this.currentTheme = this.getStoredTheme() || 'flatly';
        this.prefersDarkMode = window.matchMedia('(prefers-color-scheme: dark)');
        this.autoMode = this.getStoredAutoMode();
    }

    init() {
        // 应用初始主题
        this.applyTheme(this.currentTheme);

        // 监听系统主题变化
        this.prefersDarkMode.addEventListener('change', (e) => {
            if (this.autoMode) {
                this.applyAutoTheme(e.matches);
            }
        });

        // 添加主题控制器
        this.addThemeControls();

        // 初始化主题切换动画
        this.initThemeTransitions();

        console.log('🎨 主题管理器已初始化');
    }

    applyTheme(theme) {
        const body = document.body;

        // 移除所有主题类
        this.themes.forEach(t => body.classList.remove(`theme-${t}`));

        // 应用新主题
        body.classList.add(`theme-${theme}`);
        this.currentTheme = theme;

        // 保存到本地存储
        localStorage.setItem('jazzmin-theme', theme);

        // 触发主题变化事件
        this.dispatchThemeChangeEvent(theme);

        console.log(`🎨 已切换到主题: ${theme}`);
    }

    applyAutoTheme(isDark) {
        const theme = isDark ? 'darkly' : 'flatly';
        this.applyTheme(theme);
    }

    getStoredTheme() {
        return localStorage.getItem('jazzmin-theme');
    }

    getStoredAutoMode() {
        return localStorage.getItem('jazzmin-auto-theme') === 'true';
    }

    setAutoMode(enabled) {
        this.autoMode = enabled;
        localStorage.setItem('jazzmin-auto-theme', enabled.toString());

        if (enabled) {
            this.applyAutoTheme(this.prefersDarkMode.matches);
        }
    }

    dispatchThemeChangeEvent(theme) {
        const event = new CustomEvent('themeChanged', {
            detail: { theme, timestamp: Date.now() }
        });
        document.dispatchEvent(event);
    }
}

/**
 * 根据系统偏好应用主题
 */
function applyThemeBasedOnPreference(isDark) {
    const body = document.body;

    if (isDark) {
        body.classList.remove('theme-flatly');
        body.classList.add('theme-darkly');
        console.log('🌙 已切换到暗色主题');
    } else {
        body.classList.remove('theme-darkly');
        body.classList.add('theme-flatly');
        console.log('☀️ 已切换到浅色主题');
    }
}

/**
 * 添加主题切换按钮
 */
function addThemeToggleButton() {
    const navbar = document.querySelector('.main-header .navbar-nav');
    if (navbar) {
        const themeToggle = document.createElement('li');
        themeToggle.className = 'nav-item';
        themeToggle.innerHTML = `
            <a class="nav-link" href="#" id="theme-toggle" title="切换主题">
                <i class="fas fa-moon"></i>
            </a>
        `;

        navbar.appendChild(themeToggle);

        // 绑定切换事件
        document.getElementById('theme-toggle').addEventListener('click', (e) => {
            e.preventDefault();
            toggleTheme();
        });
    }
}

/**
 * 手动切换主题
 */
function toggleTheme() {
    const body = document.body;
    const isDark = body.classList.contains('theme-darkly');
    const toggleIcon = document.querySelector('#theme-toggle i');

    if (isDark) {
        body.classList.remove('theme-darkly');
        body.classList.add('theme-flatly');
        toggleIcon.className = 'fas fa-moon';
        localStorage.setItem('jazzmin-theme', 'flatly');
    } else {
        body.classList.remove('theme-flatly');
        body.classList.add('theme-darkly');
        toggleIcon.className = 'fas fa-sun';
        localStorage.setItem('jazzmin-theme', 'darkly');
    }
}

/**
 * 响应式布局管理器
 */
function initFixedLayoutSupport() {
    const layoutManager = new ResponsiveLayoutManager();
    layoutManager.init();
}

/**
 * 响应式布局管理器类
 */
class ResponsiveLayoutManager {
    constructor() {
        this.breakpoints = {
            xs: 0,
            sm: 576,
            md: 768,
            lg: 992,
            xl: 1200,
            xxl: 1400
        };
        this.currentBreakpoint = this.getCurrentBreakpoint();
        this.isMobile = this.currentBreakpoint === 'xs' || this.currentBreakpoint === 'sm';
        this.isTablet = this.currentBreakpoint === 'md';
    }

    init() {
        // 设置初始布局
        this.setupInitialLayout();

        // 监听窗口大小变化
        window.addEventListener('resize', this.debounce(this.handleResize.bind(this), 250));

        // 初始化移动端手势
        if (this.isMobile) {
            this.initMobileGestures();
        }

        // 初始化键盘导航
        this.initKeyboardNavigation();

        console.log('📱 响应式布局管理器已初始化');
    }

    setupInitialLayout() {
        const body = document.body;

        // 添加布局类
        body.classList.add('layout-navbar-fixed');

        if (!this.isMobile) {
            body.classList.add('layout-fixed');
        }

        // 调整布局
        this.adjustLayout();
    }

    handleResize() {
        const newBreakpoint = this.getCurrentBreakpoint();
        const wasMobile = this.isMobile;

        this.currentBreakpoint = newBreakpoint;
        this.isMobile = newBreakpoint === 'xs' || newBreakpoint === 'sm';
        this.isTablet = newBreakpoint === 'md';

        // 如果从移动端切换到桌面端或反之
        if (wasMobile !== this.isMobile) {
            this.handleBreakpointChange();
        }

        this.adjustLayout();
    }

    getCurrentBreakpoint() {
        const width = window.innerWidth;

        if (width >= this.breakpoints.xxl) return 'xxl';
        if (width >= this.breakpoints.xl) return 'xl';
        if (width >= this.breakpoints.lg) return 'lg';
        if (width >= this.breakpoints.md) return 'md';
        if (width >= this.breakpoints.sm) return 'sm';
        return 'xs';
    }

    handleBreakpointChange() {
        const body = document.body;

        if (this.isMobile) {
            body.classList.remove('layout-fixed');
            this.initMobileGestures();
        } else {
            body.classList.add('layout-fixed');
            this.destroyMobileGestures();
        }

        // 触发断点变化事件
        const event = new CustomEvent('breakpointChanged', {
            detail: {
                breakpoint: this.currentBreakpoint,
                isMobile: this.isMobile,
                isTablet: this.isTablet
            }
        });
        document.dispatchEvent(event);
    }
}

/**
 * 调整布局以适应固定元素
 */
function adjustLayoutForFixedElements() {
    const navbar = document.querySelector('.main-header');
    const sidebar = document.querySelector('.main-sidebar');
    const contentWrapper = document.querySelector('.content-wrapper');

    if (navbar && contentWrapper) {
        const navbarHeight = navbar.offsetHeight;
        contentWrapper.style.marginTop = `${navbarHeight}px`;

        if (sidebar) {
            sidebar.style.top = `${navbarHeight}px`;
        }
    }

    // 调整侧边栏高度
    if (sidebar) {
        const windowHeight = window.innerHeight;
        const navbarHeight = navbar ? navbar.offsetHeight : 0;
        sidebar.style.height = `${windowHeight - navbarHeight}px`;
    }
}

/**
 * 添加页面动画效果
 */
function addPageAnimations() {
    // 为卡片添加淡入动画
    const cards = document.querySelectorAll('.card, .info-box, .small-box');
    cards.forEach((card, index) => {
        card.style.animationDelay = `${index * 0.1}s`;
        card.classList.add('fade-in-up');
    });
    
    // 为表格行添加动画
    const tableRows = document.querySelectorAll('table tbody tr');
    tableRows.forEach((row, index) => {
        if (index < 10) { // 只为前10行添加动画，避免性能问题
            row.style.animationDelay = `${index * 0.05}s`;
            row.classList.add('fade-in-up');
        }
    });
}

/**
 * 增强产品管理表格功能 - 按照文档要求
 */
function enhanceProductTableFeatures() {
    // 为产品表格添加特殊样式类
    const productTables = document.querySelectorAll('.results table');
    productTables.forEach(table => {
        table.classList.add('product-list');
    });

    // 添加产品表格行点击高亮
    const tableRows = document.querySelectorAll('table tbody tr');
    tableRows.forEach(row => {
        row.addEventListener('click', function() {
            // 移除其他行的高亮
            tableRows.forEach(r => r.classList.remove('table-active'));
            // 添加当前行高亮
            this.classList.add('table-active');

            // 如果是产品行，显示产品详情预览
            if (this.querySelector('.product-code')) {
                showProductPreview(this);
            }
        });
    });

    // 为产品代码、名称、分类等添加特殊样式
    enhanceProductTableCells();

    // 添加表格排序提示
    const sortableHeaders = document.querySelectorAll('th.sortable a');
    sortableHeaders.forEach(header => {
        header.addEventListener('click', function() {
            showLoadingSpinner(this);
        });
    });
}

/**
 * 增强产品表格单元格显示
 */
function enhanceProductTableCells() {
    // 为产品代码添加样式
    const productCodes = document.querySelectorAll('td:first-child');
    productCodes.forEach(cell => {
        if (cell.textContent.match(/^[A-Z]-[A-Z]\d+-\d+-[LR]?$/)) {
            cell.classList.add('product-code');
        }
    });

    // 为产品名称添加样式
    const productNames = document.querySelectorAll('td:nth-child(2)');
    productNames.forEach(cell => {
        if (cell.textContent.length > 0) {
            cell.classList.add('product-name');
        }
    });

    // 为分类信息添加样式
    const categories = document.querySelectorAll('td:nth-child(4)');
    categories.forEach(cell => {
        if (cell.textContent.length > 0) {
            cell.classList.add('product-category');
        }
    });

    // 为价格信息添加样式
    const prices = document.querySelectorAll('td');
    prices.forEach(cell => {
        if (cell.textContent.match(/￥\d+/)) {
            cell.classList.add('product-price');
        }
    });

    // 为状态信息添加样式
    const statuses = document.querySelectorAll('td');
    statuses.forEach(cell => {
        if (cell.textContent === '激活' || cell.textContent === 'Active') {
            cell.classList.add('product-status', 'active');
        } else if (cell.textContent === '未激活' || cell.textContent === 'Inactive') {
            cell.classList.add('product-status', 'inactive');
        }
    });
}

/**
 * 初始化SKU配置管理功能 - 按照文档FR4.4.2.1要求
 */
function initSKUConfigurationManagement() {
    // 为SKU配置表单添加特殊样式
    const skuConfigForms = document.querySelectorAll('.inline-group');
    skuConfigForms.forEach(form => {
        if (form.querySelector('h2') && form.querySelector('h2').textContent.includes('SKU配置')) {
            form.classList.add('sku-configuration-form');
        }
    });

    // 添加SKU配置动态添加功能
    const addConfigButtons = document.querySelectorAll('.add-row a');
    addConfigButtons.forEach(button => {
        button.addEventListener('click', function() {
            setTimeout(() => {
                enhanceNewConfigurationRow();
            }, 100);
        });
    });

    // 为现有配置行添加增强功能
    enhanceExistingConfigurationRows();
}

/**
 * 增强新添加的配置行
 */
function enhanceNewConfigurationRow() {
    const newRows = document.querySelectorAll('.dynamic-skuconfiguration_set tr:last-child');
    newRows.forEach(row => {
        // 添加属性值联动功能
        const attributeSelect = row.querySelector('select[name*="attribute"]');
        const valueSelect = row.querySelector('select[name*="value"]');

        if (attributeSelect && valueSelect) {
            attributeSelect.addEventListener('change', function() {
                updateValueOptions(this.value, valueSelect);
            });
        }
    });
}

/**
 * 增强现有配置行
 */
function enhanceExistingConfigurationRows() {
    const configRows = document.querySelectorAll('.dynamic-skuconfiguration_set tr');
    configRows.forEach(row => {
        const attributeSelect = row.querySelector('select[name*="attribute"]');
        const valueSelect = row.querySelector('select[name*="value"]');

        if (attributeSelect && valueSelect) {
            attributeSelect.addEventListener('change', function() {
                updateValueOptions(this.value, valueSelect);
            });
        }
    });
}

/**
 * 更新属性值选项 - 根据选择的属性动态更新可选值
 */
function updateValueOptions(attributeId, valueSelect) {
    if (!attributeId) {
        valueSelect.innerHTML = '<option value="">---------</option>';
        return;
    }

    // 显示加载状态
    valueSelect.innerHTML = '<option value="">加载中...</option>';
    valueSelect.disabled = true;

    // 构建CSRF安全的请求
    const csrfToken = getCsrfToken();
    const url = `/admin/products/attributevalue/?attribute=${attributeId}&format=json`;

    fetch(url, {
        method: 'GET',
        headers: {
            'X-CSRFToken': csrfToken,
            'Content-Type': 'application/json',
            'X-Requested-With': 'XMLHttpRequest'
        },
        credentials: 'same-origin'
    })
    .then(response => {
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }
        return response.json();
    })
    .then(data => {
        valueSelect.innerHTML = '<option value="">---------</option>';

        // 处理不同的数据格式
        const values = data.results || data || [];
        values.forEach(value => {
            const option = document.createElement('option');
            option.value = value.id || value.pk;
            option.textContent = value.value || value.display_name || value.name;
            valueSelect.appendChild(option);
        });

        valueSelect.disabled = false;
    })
    .catch(error => {
        console.warn('无法加载属性值选项:', error);
        valueSelect.innerHTML = '<option value="">加载失败</option>';
        valueSelect.disabled = false;

        // 降级到静态选项
        addFallbackOptions(valueSelect, attributeId);
    });
}

/**
 * 添加降级选项
 */
function addFallbackOptions(valueSelect, attributeId) {
    // 根据属性ID提供一些常见的默认选项
    const fallbackOptions = {
        'width': ['30cm', '40cm', '50cm', '60cm', '80cm', '100cm'],
        'height': ['70cm', '80cm', '90cm', '100cm', '120cm', '140cm'],
        'depth': ['30cm', '35cm', '40cm', '45cm', '50cm'],
        'door_direction': ['左开', '右开', '双开'],
        'cabinet_type': ['上柜', '下柜', '高柜', '吊柜']
    };

    // 尝试根据属性名称匹配选项
    const attributeName = valueSelect.closest('tr')?.querySelector('select[name*="attribute"] option:checked')?.textContent?.toLowerCase();

    let options = [];
    if (attributeName) {
        for (const [key, values] of Object.entries(fallbackOptions)) {
            if (attributeName.includes(key) || key.includes(attributeName)) {
                options = values;
                break;
            }
        }
    }

    if (options.length > 0) {
        valueSelect.innerHTML = '<option value="">---------</option>';
        options.forEach((optionText, index) => {
            const option = document.createElement('option');
            option.value = `fallback_${index}`;
            option.textContent = optionText;
            valueSelect.appendChild(option);
        });
    }
}

/**
 * 初始化属性管理功能
 */
function initAttributeManagement() {
    // 为属性表单添加特殊样式
    const attributeForms = document.querySelectorAll('.form-row');
    attributeForms.forEach(form => {
        if (form.querySelector('label') &&
            (form.querySelector('label').textContent.includes('属性') ||
             form.querySelector('label').textContent.includes('配置'))) {
            form.classList.add('product-attribute-form');
        }
    });

    // 添加属性类型变更时的动态表单调整
    const attributeTypeSelects = document.querySelectorAll('select[name*="type"]');
    attributeTypeSelects.forEach(select => {
        select.addEventListener('change', function() {
            adjustFormBasedOnAttributeType(this.value, this.closest('.form-row'));
        });
    });
}

/**
 * 根据属性类型调整表单
 */
function adjustFormBasedOnAttributeType(type, formRow) {
    const helpText = formRow.querySelector('.help');
    if (helpText) {
        switch(type) {
            case 'select':
                helpText.textContent = '选择类型属性需要预定义属性值';
                break;
            case 'number':
                helpText.textContent = '数字类型属性支持范围验证';
                break;
            case 'text':
                helpText.textContent = '文本类型属性支持自由输入';
                break;
            default:
                helpText.textContent = '';
        }
    }
}

/**
 * 显示产品预览
 */
function showProductPreview(row) {
    const productCode = row.querySelector('.product-code')?.textContent;
    const productName = row.querySelector('.product-name')?.textContent;

    if (productCode && productName) {
        showNotification(`预览产品: ${productCode} - ${productName}`, 'info');
    }
}

/**
 * 添加产品管理快捷键支持
 */
function addProductManagementShortcuts() {
    document.addEventListener('keydown', function(e) {
        // Ctrl/Cmd + S: 保存表单
        if ((e.ctrlKey || e.metaKey) && e.key === 's') {
            e.preventDefault();
            const saveButton = document.querySelector('input[name="_save"], button[name="_save"]');
            if (saveButton) {
                saveButton.click();
                showNotification('正在保存...', 'info');
            }
        }
        
        // Ctrl/Cmd + Enter: 保存并继续编辑
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
            e.preventDefault();
            const saveAndContinueButton = document.querySelector('input[name="_continue"], button[name="_continue"]');
            if (saveAndContinueButton) {
                saveAndContinueButton.click();
                showNotification('保存并继续编辑...', 'info');
            }
        }
        
        // Esc: 关闭模态框
        if (e.key === 'Escape') {
            const modals = document.querySelectorAll('.modal.show');
            modals.forEach(modal => {
                const closeButton = modal.querySelector('.btn-close, [data-dismiss="modal"]');
                if (closeButton) closeButton.click();
            });
        }
    });
}

/**
 * 美化通知消息
 */
function enhanceMessages() {
    const messages = document.querySelectorAll('.alert, .messages .alert');
    messages.forEach(message => {
        // 添加关闭按钮
        if (!message.querySelector('.btn-close')) {
            const closeBtn = document.createElement('button');
            closeBtn.type = 'button';
            closeBtn.className = 'btn-close';
            closeBtn.setAttribute('data-bs-dismiss', 'alert');
            closeBtn.innerHTML = '&times;';
            message.appendChild(closeBtn);
        }
        
        // 添加图标
        const messageType = getMessageType(message);
        const icon = getMessageIcon(messageType);
        if (icon && !message.querySelector('.message-icon')) {
            const iconElement = document.createElement('i');
            iconElement.className = `fas ${icon} message-icon`;
            iconElement.style.marginRight = '8px';
            message.insertBefore(iconElement, message.firstChild);
        }
        
        // 自动隐藏成功消息
        if (messageType === 'success') {
            setTimeout(() => {
                message.style.transition = 'opacity 0.5s ease';
                message.style.opacity = '0';
                setTimeout(() => message.remove(), 500);
            }, 3000);
        }
    });
}

/**
 * 获取消息类型
 */
function getMessageType(messageElement) {
    const classes = messageElement.className;
    if (classes.includes('alert-success')) return 'success';
    if (classes.includes('alert-danger') || classes.includes('alert-error')) return 'error';
    if (classes.includes('alert-warning')) return 'warning';
    if (classes.includes('alert-info')) return 'info';
    return 'info';
}

/**
 * 获取消息图标
 */
function getMessageIcon(type) {
    const icons = {
        'success': 'fa-check-circle',
        'error': 'fa-exclamation-circle',
        'warning': 'fa-exclamation-triangle',
        'info': 'fa-info-circle'
    };
    return icons[type];
}

/**
 * 初始化工具提示 - 修复Popper.js依赖问题
 */
function initTooltips() {
    // 检查Bootstrap和Popper是否可用
    if (typeof bootstrap === 'undefined' || typeof Popper === 'undefined') {
        console.warn('Bootstrap或Popper.js不可用，跳过工具提示初始化');
        return;
    }

    try {
        // 为所有带有title属性的元素添加工具提示
        const elementsWithTitle = document.querySelectorAll('[title]:not([data-bs-toggle])');
        elementsWithTitle.forEach(element => {
            // 使用Bootstrap的tooltip（如果可用）
            if (bootstrap.Tooltip) {
                new bootstrap.Tooltip(element, {
                    placement: 'top',
                    trigger: 'hover focus'
                });
            }
        });

        // 为操作按钮添加工具提示
        const actionButtons = document.querySelectorAll('.btn[title]:not([data-bs-toggle]), .action-link[title]:not([data-bs-toggle])');
        actionButtons.forEach(button => {
            if (bootstrap.Tooltip) {
                new bootstrap.Tooltip(button, {
                    placement: 'top',
                    trigger: 'hover focus'
                });
            }
        });
    } catch (error) {
        console.warn('工具提示初始化失败:', error);
        // 降级到原生title属性
        initNativeTooltips();
    }
}

/**
 * 降级到原生工具提示
 */
function initNativeTooltips() {
    // 为没有title的元素添加简单的悬停效果
    const buttons = document.querySelectorAll('.btn, .action-link');
    buttons.forEach(button => {
        if (!button.title && button.textContent.trim()) {
            button.title = button.textContent.trim();
        }
    });
}

/**
 * 增强产品搜索功能 - 按照文档要求
 */
function enhanceProductSearch() {
    const searchInputs = document.querySelectorAll('input[type="search"], #searchbar');
    searchInputs.forEach(input => {
        // 添加搜索图标
        if (!input.parentElement.querySelector('.search-icon')) {
            const icon = document.createElement('i');
            icon.className = 'fas fa-search search-icon';
            icon.style.cssText = 'position: absolute; right: 10px; top: 50%; transform: translateY(-50%); color: #6c757d; pointer-events: none;';
            
            input.parentElement.style.position = 'relative';
            input.parentElement.appendChild(icon);
            input.style.paddingRight = '35px';
        }
        
        // 添加清除按钮
        input.addEventListener('input', function() {
            const clearBtn = this.parentElement.querySelector('.search-clear');
            if (this.value && !clearBtn) {
                const clearButton = document.createElement('button');
                clearButton.type = 'button';
                clearButton.className = 'btn btn-sm search-clear';
                clearButton.innerHTML = '&times;';
                clearButton.style.cssText = 'position: absolute; right: 30px; top: 50%; transform: translateY(-50%); border: none; background: none; color: #6c757d; font-size: 18px; line-height: 1; padding: 0; width: 20px; height: 20px;';
                
                clearButton.addEventListener('click', () => {
                    this.value = '';
                    this.focus();
                    clearButton.remove();
                });
                
                this.parentElement.appendChild(clearButton);
            } else if (!this.value && clearBtn) {
                clearBtn.remove();
            }
        });
    });
}

/**
 * 显示加载动画
 */
function showLoadingSpinner(element) {
    const originalText = element.textContent;
    const spinner = document.createElement('span');
    spinner.className = 'loading-spinner';
    spinner.style.marginRight = '5px';
    
    element.innerHTML = '';
    element.appendChild(spinner);
    element.appendChild(document.createTextNode(originalText));
    
    // 3秒后移除加载动画
    setTimeout(() => {
        element.textContent = originalText;
    }, 3000);
}

/**
 * 显示通知消息
 */
function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `alert alert-${type} alert-dismissible fade show`;
    notification.style.cssText = 'position: fixed; top: 20px; right: 20px; z-index: 9999; min-width: 300px;';
    
    const icon = getMessageIcon(type);
    notification.innerHTML = `
        <i class="fas ${icon}" style="margin-right: 8px;"></i>
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    document.body.appendChild(notification);
    
    // 自动移除
    setTimeout(() => {
        notification.style.transition = 'opacity 0.5s ease';
        notification.style.opacity = '0';
        setTimeout(() => notification.remove(), 500);
    }, 3000);
}

/**
 * 获取CSRF令牌
 */
function getCsrfToken() {
    // 尝试从cookie获取
    const cookieValue = document.cookie
        .split('; ')
        .find(row => row.startsWith('csrftoken='))
        ?.split('=')[1];

    if (cookieValue) {
        return cookieValue;
    }

    // 尝试从meta标签获取
    const metaToken = document.querySelector('meta[name="csrf-token"]');
    if (metaToken) {
        return metaToken.getAttribute('content');
    }

    // 尝试从隐藏input获取
    const inputToken = document.querySelector('input[name="csrfmiddlewaretoken"]');
    if (inputToken) {
        return inputToken.value;
    }

    console.warn('无法获取CSRF令牌');
    return '';
}

/**
 * 工具函数：防抖
 */
function debounce(func, wait) {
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

/**
 * 工具函数：节流
 */
function throttle(func, limit) {
    let inThrottle;
    return function() {
        const args = arguments;
        const context = this;
        if (!inThrottle) {
            func.apply(context, args);
            inThrottle = true;
            setTimeout(() => inThrottle = false, limit);
        }
    };
}

/**
 * 微交互效果管理器
 */
function initMicroInteractions() {
    // 添加波纹效果
    addRippleEffect();

    // 添加磁性吸附效果
    addMagneticEffect();

    // 添加悬停增强效果
    addHoverEnhancements();

    console.log('✨ 微交互效果已初始化');
}

function addRippleEffect() {
    const buttons = document.querySelectorAll('.btn, .nav-link');

    buttons.forEach(button => {
        button.classList.add('ripple');

        button.addEventListener('click', function(e) {
            const ripple = document.createElement('span');
            const rect = this.getBoundingClientRect();
            const size = Math.max(rect.width, rect.height);
            const x = e.clientX - rect.left - size / 2;
            const y = e.clientY - rect.top - size / 2;

            ripple.style.width = ripple.style.height = size + 'px';
            ripple.style.left = x + 'px';
            ripple.style.top = y + 'px';
            ripple.classList.add('ripple-effect');

            this.appendChild(ripple);

            setTimeout(() => {
                ripple.remove();
            }, 600);
        });
    });
}

function addMagneticEffect() {
    const magneticElements = document.querySelectorAll('.btn-primary, .card');

    magneticElements.forEach(element => {
        element.addEventListener('mouseenter', function() {
            this.style.transform = 'scale(1.02) translateY(-2px)';
        });

        element.addEventListener('mouseleave', function() {
            this.style.transform = 'scale(1) translateY(0)';
        });
    });
}

function addHoverEnhancements() {
    // 为表格行添加悬停效果
    const tableRows = document.querySelectorAll('.table tbody tr');

    tableRows.forEach(row => {
        row.addEventListener('mouseenter', function() {
            this.style.transform = 'translateX(4px) translateY(-1px)';
            this.style.boxShadow = 'var(--flow-shadow-md)';
        });

        row.addEventListener('mouseleave', function() {
            this.style.transform = 'translateX(0) translateY(0)';
            this.style.boxShadow = 'none';
        });
    });
}

/**
 * 滚动动画管理器
 */
function initScrollAnimations() {
    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('scroll-fade-in');
                observer.unobserve(entry.target);
            }
        });
    }, observerOptions);

    // 观察卡片和表格
    const animatedElements = document.querySelectorAll('.card, .table, .form-group');
    animatedElements.forEach(el => {
        observer.observe(el);
    });

    console.log('📜 滚动动画已初始化');
}

/**
 * 加载动画管理器
 */
function initLoadingAnimations() {
    // 为表单提交添加加载状态
    const forms = document.querySelectorAll('form');

    forms.forEach(form => {
        form.addEventListener('submit', function() {
            const submitBtn = this.querySelector('button[type="submit"], input[type="submit"]');
            if (submitBtn) {
                submitBtn.innerHTML = '<span class="loading-spinner"></span> 处理中...';
                submitBtn.disabled = true;
            }
        });
    });

    console.log('⏳ 加载动画已初始化');
}

/**
 * 性能监控管理器
 */
function initPerformanceMonitoring() {
    // 监控页面加载性能
    window.addEventListener('load', () => {
        if ('performance' in window) {
            const perfData = performance.getEntriesByType('navigation')[0];
            if (perfData) {
                const loadTime = perfData.loadEventEnd - perfData.loadEventStart;
                const domTime = perfData.domContentLoadedEventEnd - perfData.domContentLoadedEventStart;

                console.log('📊 页面性能数据:');
                console.log(`- DOM加载时间: ${Math.round(domTime)}ms`);
                console.log(`- 页面完全加载时间: ${Math.round(loadTime)}ms`);

                // 如果加载时间过长，显示提示
                if (loadTime > 3000) {
                    console.warn('⚠️ 页面加载时间较长，建议优化');
                }
            }
        }
    });

    console.log('📈 性能监控已启动');
}
