/* 菜单管理Admin自定义JavaScript */

(function($) {
    'use strict';

    // 页面加载完成后初始化
    $(document).ready(function() {
        initMenuAdmin();
    });

    function initMenuAdmin() {
        // 初始化图标选择器
        initIconPicker();
        
        // 初始化URL验证
        initUrlValidation();
        
        // 初始化权限配置
        initPermissionConfig();
        
        // 初始化批量操作
        initBulkActions();
        
        // 初始化菜单预览
        initMenuPreview();
    }

    // 图标选择器
    function initIconPicker() {
        const iconField = $('#id_icon');
        if (iconField.length) {
            // 创建图标预览
            const iconPreview = $('<span class="icon-preview"></span>');
            iconField.after(iconPreview);
            
            // 更新图标预览
            function updateIconPreview() {
                const iconClass = iconField.val();
                if (iconClass) {
                    iconPreview.html('<i class="' + iconClass + '"></i>');
                } else {
                    iconPreview.html('');
                }
            }
            
            // 绑定事件
            iconField.on('input change', updateIconPreview);
            updateIconPreview(); // 初始化
            
            // 添加常用图标快捷选择
            const commonIcons = [
                'fas fa-home', 'fas fa-user', 'fas fa-users', 'fas fa-cog',
                'fas fa-box', 'fas fa-cube', 'fas fa-cubes', 'fas fa-tag',
                'fas fa-sitemap', 'fas fa-list', 'fas fa-bars', 'fas fa-chart-bar',
                'fas fa-upload', 'fas fa-download', 'fas fa-file', 'fas fa-folder'
            ];
            
            const iconSelector = $('<div class="icon-selector"></div>');
            commonIcons.forEach(function(icon) {
                const iconBtn = $('<button type="button" class="icon-btn" title="' + icon + '">' +
                    '<i class="' + icon + '"></i></button>');
                iconBtn.on('click', function() {
                    iconField.val(icon);
                    updateIconPreview();
                });
                iconSelector.append(iconBtn);
            });
            
            iconPreview.after(iconSelector);
        }
    }

    // URL验证
    function initUrlValidation() {
        const urlField = $('#id_url');
        const isExternalField = $('#id_is_external');
        
        if (urlField.length && isExternalField.length) {
            function validateUrl() {
                const url = urlField.val();
                const isExternal = isExternalField.is(':checked');
                
                if (url) {
                    if (isExternal) {
                        // 外部链接验证
                        if (!url.match(/^https?:\/\//)) {
                            showFieldError(urlField, '外部链接必须以 http:// 或 https:// 开头');
                        } else {
                            clearFieldError(urlField);
                        }
                    } else {
                        // 内部链接验证
                        if (!url.startsWith('/')) {
                            showFieldError(urlField, '内部链接必须以 / 开头');
                        } else {
                            clearFieldError(urlField);
                        }
                    }
                }
            }
            
            urlField.on('blur', validateUrl);
            isExternalField.on('change', validateUrl);
        }
    }

    // 权限配置
    function initPermissionConfig() {
        const permissionsField = $('#id_permissions');
        const groupsField = $('#id_groups');
        
        if (permissionsField.length || groupsField.length) {
            // 添加权限配置提示
            const helpText = $('<div class="permission-help">' +
                '<p><strong>权限配置说明：</strong></p>' +
                '<ul>' +
                '<li>如果不配置任何权限，所有用户都可以访问该菜单</li>' +
                '<li>配置权限后，只有拥有相应权限的用户才能访问</li>' +
                '<li>用户组权限和具体权限可以同时配置</li>' +
                '</ul></div>');
            
            if (permissionsField.length) {
                permissionsField.closest('.form-row').after(helpText);
            } else if (groupsField.length) {
                groupsField.closest('.form-row').after(helpText);
            }
        }
    }

    // 批量操作
    function initBulkActions() {
        // 批量更新排序
        $('.bulk-update-order').on('click', function() {
            const selectedItems = $('.action-select:checked');
            if (selectedItems.length === 0) {
                alert('请先选择要操作的菜单');
                return;
            }
            
            const menuOrders = [];
            selectedItems.each(function(index) {
                const row = $(this).closest('tr');
                const menuId = $(this).val();
                const newOrder = (index + 1) * 10;
                menuOrders.push({id: menuId, order: newOrder});
            });
            
            // 发送AJAX请求
            $.ajax({
                url: 'bulk-update-order/',
                method: 'POST',
                data: JSON.stringify({menu_orders: menuOrders}),
                contentType: 'application/json',
                headers: {
                    'X-CSRFToken': $('[name=csrfmiddlewaretoken]').val()
                },
                success: function(response) {
                    if (response.success) {
                        alert(response.message);
                        location.reload();
                    } else {
                        alert('操作失败: ' + response.message);
                    }
                },
                error: function() {
                    alert('操作失败，请重试');
                }
            });
        });
    }

    // 菜单预览
    function initMenuPreview() {
        // 添加预览按钮
        if ($('.model-menu').length) {
            const previewBtn = $('<a href="preview/" class="btn btn-info btn-sm">' +
                '<i class="fas fa-eye"></i> 菜单预览</a>');
            $('.object-tools').prepend(previewBtn);
            
            const checkBtn = $('<a href="check-permissions/" class="btn btn-warning btn-sm">' +
                '<i class="fas fa-shield-alt"></i> 权限检查</a>');
            $('.object-tools').prepend(checkBtn);
        }
    }

    // 工具函数
    function showFieldError(field, message) {
        clearFieldError(field);
        const errorDiv = $('<div class="field-error">' + message + '</div>');
        field.after(errorDiv);
        field.addClass('error');
    }

    function clearFieldError(field) {
        field.removeClass('error');
        field.siblings('.field-error').remove();
    }

    // 菜单排序拖拽功能增强
    function enhanceDragAndDrop() {
        if (typeof django !== 'undefined' && django.jQuery) {
            django.jQuery(document).ready(function($) {
                // 增强拖拽排序功能
                $('.djn-tree-list').on('djn-tree-moved', function(event, data) {
                    // 自动保存排序
                    const menuId = data.item.data('id');
                    const newPosition = data.position;
                    
                    $.ajax({
                        url: 'bulk-update-order/',
                        method: 'POST',
                        data: JSON.stringify({
                            menu_orders: [{id: menuId, order: newPosition}]
                        }),
                        contentType: 'application/json',
                        headers: {
                            'X-CSRFToken': $('[name=csrfmiddlewaretoken]').val()
                        },
                        success: function(response) {
                            if (response.success) {
                                // 显示成功提示
                                showNotification('排序已保存', 'success');
                            }
                        }
                    });
                });
            });
        }
    }

    // 通知函数
    function showNotification(message, type) {
        const notification = $('<div class="notification notification-' + type + '">' +
            message + '</div>');
        $('body').append(notification);
        
        setTimeout(function() {
            notification.fadeOut(function() {
                notification.remove();
            });
        }, 3000);
    }

    // 导出功能
    window.exportMenuStructure = function(format) {
        format = format || 'json';
        window.open('export/?format=' + format, '_blank');
    };

    // 刷新预览
    window.refreshMenuPreview = function() {
        location.reload();
    };

    // 初始化拖拽增强
    enhanceDragAndDrop();

})(django.jQuery || jQuery);

// CSS样式
const menuAdminStyles = `
<style>
.icon-preview {
    display: inline-block;
    margin-left: 10px;
    font-size: 16px;
    color: #007bff;
}

.icon-selector {
    margin-top: 10px;
    padding: 10px;
    border: 1px solid #ddd;
    border-radius: 4px;
    background-color: #f9f9f9;
}

.icon-btn {
    display: inline-block;
    margin: 2px;
    padding: 5px 8px;
    border: 1px solid #ddd;
    background-color: white;
    cursor: pointer;
    border-radius: 3px;
}

.icon-btn:hover {
    background-color: #007bff;
    color: white;
}

.field-error {
    color: #dc3545;
    font-size: 12px;
    margin-top: 5px;
}

.field input.error {
    border-color: #dc3545;
}

.permission-help {
    background-color: #e3f2fd;
    padding: 10px;
    border-radius: 4px;
    margin: 10px 0;
    font-size: 13px;
}

.notification {
    position: fixed;
    top: 20px;
    right: 20px;
    padding: 10px 15px;
    border-radius: 4px;
    color: white;
    z-index: 9999;
}

.notification-success {
    background-color: #28a745;
}

.notification-error {
    background-color: #dc3545;
}
</style>
`;

// 注入样式
document.head.insertAdjacentHTML('beforeend', menuAdminStyles);
