/* 角色管理Admin自定义JavaScript */

(function($) {
    'use strict';

    // 页面加载完成后初始化
    $(document).ready(function() {
        initRoleAdmin();
    });

    function initRoleAdmin() {
        // 初始化权限矩阵
        initPermissionMatrix();
        
        // 初始化角色继承树
        initInheritanceTree();
        
        // 初始化用户角色分配
        initUserRoleAssignment();
        
        // 初始化批量操作
        initBulkOperations();
        
        // 初始化搜索和过滤
        initSearchAndFilter();
    }

    // 权限矩阵功能
    function initPermissionMatrix() {
        // 权限切换
        $(document).on('click', '.permission-checkbox', function() {
            const $this = $(this);
            const roleId = $this.data('role-id');
            const permissionId = $this.data('permission-id');
            const hasPermission = $this.hasClass('has-permission');
            
            togglePermission(roleId, permissionId, !hasPermission, $this);
        });
        
        // 矩阵过滤
        $('#matrixSearch').on('input', function() {
            filterMatrix($(this).val());
        });
        
        // 角色过滤
        $('#roleFilter').on('change', function() {
            filterMatrixByRole($(this).val());
        });
        
        // 权限组过滤
        $('#permissionGroupFilter').on('change', function() {
            filterMatrixByGroup($(this).val());
        });
    }

    function togglePermission(roleId, permissionId, grant, $element) {
        const action = grant ? 'add' : 'remove';
        
        // 显示加载状态
        $element.addClass('loading');
        
        $.ajax({
            url: '/admin/user_management/role/bulk-assign/',
            method: 'POST',
            data: JSON.stringify({
                role_ids: [roleId],
                permission_ids: [permissionId],
                action: action
            }),
            contentType: 'application/json',
            headers: {
                'X-CSRFToken': $('[name=csrfmiddlewaretoken]').val()
            },
            success: function(response) {
                if (response.success) {
                    // 更新UI状态
                    updatePermissionStatus($element, grant);
                    showNotification(response.message, 'success');
                } else {
                    showNotification(response.message, 'error');
                }
            },
            error: function() {
                showNotification('操作失败，请重试', 'error');
            },
            complete: function() {
                $element.removeClass('loading');
            }
        });
    }

    function updatePermissionStatus($element, hasPermission) {
        $element.removeClass('has-permission inherited-permission no-permission');
        
        if (hasPermission) {
            $element.addClass('has-permission');
            $element.find('i').removeClass('fa-times').addClass('fa-check');
        } else {
            $element.addClass('no-permission');
            $element.find('i').removeClass('fa-check').addClass('fa-times');
        }
    }

    function filterMatrix(searchTerm) {
        const $rows = $('.permission-row');
        
        if (!searchTerm) {
            $rows.show();
            return;
        }
        
        $rows.each(function() {
            const $row = $(this);
            const permissionName = $row.find('.permission-name').text().toLowerCase();
            const permissionCode = $row.find('.permission-codename').text().toLowerCase();
            
            if (permissionName.includes(searchTerm.toLowerCase()) || 
                permissionCode.includes(searchTerm.toLowerCase())) {
                $row.show();
            } else {
                $row.hide();
            }
        });
    }

    function filterMatrixByRole(roleId) {
        const $columns = $('.role-header, .matrix-cell');
        
        if (!roleId) {
            $columns.show();
            return;
        }
        
        $columns.each(function() {
            const $col = $(this);
            if ($col.data('role-id') == roleId || $col.hasClass('permission-header')) {
                $col.show();
            } else {
                $col.hide();
            }
        });
    }

    // 角色继承树功能
    function initInheritanceTree() {
        // 树节点展开/折叠
        $(document).on('click', '.tree-node-toggle', function() {
            const $node = $(this).closest('.tree-node');
            const $children = $node.find('> .tree-children');
            
            if ($children.is(':visible')) {
                $children.slideUp();
                $(this).removeClass('fa-minus').addClass('fa-plus');
            } else {
                $children.slideDown();
                $(this).removeClass('fa-plus').addClass('fa-minus');
            }
        });
        
        // 权限同步
        $(document).on('click', '.sync-permissions', function() {
            const roleId = $(this).data('role-id');
            syncRolePermissions(roleId);
        });
    }

    function syncRolePermissions(roleId) {
        $.ajax({
            url: '/admin/user_management/role/sync-permissions/',
            method: 'POST',
            data: {
                role_id: roleId,
                csrfmiddlewaretoken: $('[name=csrfmiddlewaretoken]').val()
            },
            success: function(response) {
                if (response.success) {
                    showNotification(response.message, 'success');
                    // 刷新页面或更新UI
                    setTimeout(() => location.reload(), 1000);
                } else {
                    showNotification(response.message, 'error');
                }
            },
            error: function() {
                showNotification('同步失败，请重试', 'error');
            }
        });
    }

    // 用户角色分配功能
    function initUserRoleAssignment() {
        // 用户角色切换
        $(document).on('click', '.user-role-toggle', function() {
            const $this = $(this);
            const userId = $this.data('user-id');
            const roleId = $this.data('role-id');
            const hasRole = $this.hasClass('has-role');
            
            toggleUserRole(userId, roleId, !hasRole, $this);
        });
        
        // 批量用户角色分配
        $(document).on('click', '.bulk-assign-users', function() {
            showBulkUserAssignModal();
        });
    }

    function toggleUserRole(userId, roleId, assign, $element) {
        const action = assign ? 'assign' : 'remove';
        
        $.ajax({
            url: '/admin/user_management/role/user-assignment/',
            method: 'POST',
            data: {
                user_id: userId,
                role_id: roleId,
                action: action,
                csrfmiddlewaretoken: $('[name=csrfmiddlewaretoken]').val()
            },
            success: function(response) {
                if (response.success) {
                    updateUserRoleStatus($element, assign);
                    showNotification(response.message, 'success');
                } else {
                    showNotification(response.message, 'error');
                }
            },
            error: function() {
                showNotification('操作失败，请重试', 'error');
            }
        });
    }

    function updateUserRoleStatus($element, hasRole) {
        $element.removeClass('has-role no-role');
        
        if (hasRole) {
            $element.addClass('has-role');
            $element.find('i').removeClass('fa-times').addClass('fa-check');
        } else {
            $element.addClass('no-role');
            $element.find('i').removeClass('fa-check').addClass('fa-times');
        }
    }

    // 批量操作功能
    function initBulkOperations() {
        // 全选/取消全选
        $(document).on('change', '.select-all', function() {
            const checked = $(this).is(':checked');
            $('.item-select').prop('checked', checked);
            updateBulkActionButtons();
        });
        
        // 单项选择
        $(document).on('change', '.item-select', function() {
            updateBulkActionButtons();
        });
        
        // 批量权限分配
        $(document).on('click', '.bulk-assign-permissions', function() {
            showBulkPermissionAssignModal();
        });
        
        // 批量角色操作
        $(document).on('click', '.bulk-role-action', function() {
            const action = $(this).data('action');
            executeBulkRoleAction(action);
        });
    }

    function updateBulkActionButtons() {
        const selectedCount = $('.item-select:checked').length;
        const $bulkActions = $('.bulk-actions');
        
        if (selectedCount > 0) {
            $bulkActions.show();
            $bulkActions.find('.selected-count').text(selectedCount);
        } else {
            $bulkActions.hide();
        }
    }

    function showBulkPermissionAssignModal() {
        const selectedRoles = $('.item-select:checked').map(function() {
            return $(this).val();
        }).get();
        
        if (selectedRoles.length === 0) {
            showNotification('请先选择角色', 'warning');
            return;
        }
        
        // 显示批量分配模态框
        $('#bulkAssignModal').modal('show');
        $('#bulkAssignModal').data('selected-roles', selectedRoles);
    }

    function executeBulkRoleAction(action) {
        const selectedRoles = $('.item-select:checked').map(function() {
            return $(this).val();
        }).get();
        
        if (selectedRoles.length === 0) {
            showNotification('请先选择角色', 'warning');
            return;
        }
        
        if (!confirm(`确定要对 ${selectedRoles.length} 个角色执行"${action}"操作吗？`)) {
            return;
        }
        
        // 执行批量操作
        $.ajax({
            url: `/admin/user_management/role/bulk-${action}/`,
            method: 'POST',
            data: {
                role_ids: selectedRoles,
                csrfmiddlewaretoken: $('[name=csrfmiddlewaretoken]').val()
            },
            success: function(response) {
                if (response.success) {
                    showNotification(response.message, 'success');
                    setTimeout(() => location.reload(), 1000);
                } else {
                    showNotification(response.message, 'error');
                }
            },
            error: function() {
                showNotification('操作失败，请重试', 'error');
            }
        });
    }

    // 搜索和过滤功能
    function initSearchAndFilter() {
        // 实时搜索
        let searchTimeout;
        $(document).on('input', '.search-input', function() {
            const $this = $(this);
            const searchTerm = $this.val();
            
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => {
                performSearch(searchTerm, $this.data('target'));
            }, 300);
        });
        
        // 高级过滤
        $(document).on('change', '.filter-select', function() {
            applyFilters();
        });
        
        // 清除过滤
        $(document).on('click', '.clear-filters', function() {
            clearAllFilters();
        });
    }

    function performSearch(searchTerm, target) {
        const $items = $(`.${target}-item`);
        
        if (!searchTerm) {
            $items.show();
            return;
        }
        
        $items.each(function() {
            const $item = $(this);
            const text = $item.text().toLowerCase();
            
            if (text.includes(searchTerm.toLowerCase())) {
                $item.show();
            } else {
                $item.hide();
            }
        });
    }

    function applyFilters() {
        // 获取所有过滤条件
        const filters = {};
        $('.filter-select').each(function() {
            const $this = $(this);
            const filterName = $this.data('filter');
            const filterValue = $this.val();
            
            if (filterValue) {
                filters[filterName] = filterValue;
            }
        });
        
        // 应用过滤
        $('.filterable-item').each(function() {
            const $item = $(this);
            let show = true;
            
            for (const [filterName, filterValue] of Object.entries(filters)) {
                const itemValue = $item.data(filterName);
                if (itemValue != filterValue) {
                    show = false;
                    break;
                }
            }
            
            if (show) {
                $item.show();
            } else {
                $item.hide();
            }
        });
    }

    function clearAllFilters() {
        $('.filter-select').val('');
        $('.search-input').val('');
        $('.filterable-item').show();
    }

    // 通知功能
    function showNotification(message, type) {
        const notification = $(`
            <div class="notification notification-${type}">
                <i class="fas ${getNotificationIcon(type)}"></i>
                <span>${message}</span>
                <button type="button" class="close-notification">
                    <i class="fas fa-times"></i>
                </button>
            </div>
        `);
        
        $('body').append(notification);
        
        // 自动消失
        setTimeout(() => {
            notification.fadeOut(() => notification.remove());
        }, 5000);
        
        // 手动关闭
        notification.find('.close-notification').on('click', () => {
            notification.fadeOut(() => notification.remove());
        });
    }

    function getNotificationIcon(type) {
        const icons = {
            success: 'fa-check-circle',
            error: 'fa-exclamation-circle',
            warning: 'fa-exclamation-triangle',
            info: 'fa-info-circle'
        };
        return icons[type] || icons.info;
    }

    // 导出功能
    window.exportPermissionMatrix = function() {
        const data = collectMatrixData();
        downloadAsCSV(data, 'permission_matrix.csv');
    };

    window.exportRoleStructure = function() {
        const data = collectRoleStructureData();
        downloadAsJSON(data, 'role_structure.json');
    };

    function collectMatrixData() {
        const data = [];
        const headers = ['权限'];
        
        // 收集表头
        $('.role-header').each(function() {
            headers.push($(this).text().trim());
        });
        data.push(headers);
        
        // 收集数据行
        $('.permission-row').each(function() {
            const row = [];
            const $row = $(this);
            
            row.push($row.find('.permission-name').text().trim());
            
            $row.find('.permission-checkbox').each(function() {
                const $checkbox = $(this);
                if ($checkbox.hasClass('has-permission')) {
                    row.push('直接权限');
                } else if ($checkbox.hasClass('inherited-permission')) {
                    row.push('继承权限');
                } else {
                    row.push('无权限');
                }
            });
            
            data.push(row);
        });
        
        return data;
    }

    function downloadAsCSV(data, filename) {
        const csv = data.map(row => row.join(',')).join('\n');
        const blob = new Blob([csv], { type: 'text/csv' });
        const url = window.URL.createObjectURL(blob);
        
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        
        window.URL.revokeObjectURL(url);
    }

    function downloadAsJSON(data, filename) {
        const json = JSON.stringify(data, null, 2);
        const blob = new Blob([json], { type: 'application/json' });
        const url = window.URL.createObjectURL(blob);
        
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        
        window.URL.revokeObjectURL(url);
    }

})(django.jQuery || jQuery);
