/**
 * Flow项目 - Jazzmin自定义JavaScript
 * 严格按照Python + Django.md文档要求编写
 * 专注于整木定制产品管理功能增强
 */

document.addEventListener('DOMContentLoaded', function() {
    // 初始化所有功能
    initFlowEnhancements();
});

function initFlowEnhancements() {
    // 添加页面加载动画
    addPageAnimations();

    // 增强产品管理表格功能
    enhanceProductTableFeatures();

    // 添加产品管理快捷键支持
    addProductManagementShortcuts();

    // 美化通知消息
    enhanceMessages();

    // 添加工具提示
    initTooltips();

    // 增强产品搜索功能
    enhanceProductSearch();

    // 初始化SKU配置管理
    initSKUConfigurationManagement();

    // 初始化属性管理功能
    initAttributeManagement();

    console.log('🚀 Flow整木定制产品管理UI增强功能已加载');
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

    // 这里应该通过AJAX获取属性值，暂时使用模拟数据
    fetch(`/admin/products/attributevalue/?attribute=${attributeId}`)
        .then(response => response.json())
        .then(data => {
            valueSelect.innerHTML = '<option value="">---------</option>';
            data.results.forEach(value => {
                const option = document.createElement('option');
                option.value = value.id;
                option.textContent = value.value;
                valueSelect.appendChild(option);
            });
        })
        .catch(error => {
            console.warn('无法加载属性值选项:', error);
        });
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
