/**
 * Flow项目 - Jazzmin自定义JavaScript
 * 增强用户交互体验
 */

document.addEventListener('DOMContentLoaded', function() {
    // 初始化所有功能
    initFlowEnhancements();
});

function initFlowEnhancements() {
    // 添加页面加载动画
    addPageAnimations();
    
    // 增强表格功能
    enhanceTableFeatures();
    
    // 添加快捷键支持
    addKeyboardShortcuts();
    
    // 美化通知消息
    enhanceMessages();
    
    // 添加工具提示
    initTooltips();
    
    // 增强搜索功能
    enhanceSearch();
    
    console.log('🚀 Flow UI增强功能已加载');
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
 * 增强表格功能
 */
function enhanceTableFeatures() {
    // 添加表格行点击高亮
    const tableRows = document.querySelectorAll('table tbody tr');
    tableRows.forEach(row => {
        row.addEventListener('click', function() {
            // 移除其他行的高亮
            tableRows.forEach(r => r.classList.remove('table-active'));
            // 添加当前行高亮
            this.classList.add('table-active');
        });
    });
    
    // 添加表格排序提示
    const sortableHeaders = document.querySelectorAll('th.sortable a');
    sortableHeaders.forEach(header => {
        header.addEventListener('click', function() {
            showLoadingSpinner(this);
        });
    });
}

/**
 * 添加键盘快捷键支持
 */
function addKeyboardShortcuts() {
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
 * 初始化工具提示
 */
function initTooltips() {
    // 为所有带有title属性的元素添加工具提示
    const elementsWithTitle = document.querySelectorAll('[title]');
    elementsWithTitle.forEach(element => {
        // 使用Bootstrap的tooltip（如果可用）
        if (typeof bootstrap !== 'undefined' && bootstrap.Tooltip) {
            new bootstrap.Tooltip(element);
        }
    });
    
    // 为操作按钮添加工具提示
    const actionButtons = document.querySelectorAll('.btn[title], .action-link[title]');
    actionButtons.forEach(button => {
        if (!button.getAttribute('data-bs-toggle')) {
            button.setAttribute('data-bs-toggle', 'tooltip');
            button.setAttribute('data-bs-placement', 'top');
        }
    });
}

/**
 * 增强搜索功能
 */
function enhanceSearch() {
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
