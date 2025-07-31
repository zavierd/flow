/**
 * 动态菜单集成JavaScript
 * 增强Jazzmin中动态菜单的交互体验
 */

(function($) {
    'use strict';

    // 动态菜单管理器
    const DynamicMenuManager = {
        
        // 初始化
        init: function() {
            this.bindEvents();
            this.markDynamicMenus();
            this.enhanceMenuInteraction();
            this.setupMenuRefresh();
            console.log('动态菜单集成已初始化');
        },

        // 绑定事件
        bindEvents: function() {
            const self = this;
            
            // 菜单项点击事件
            $(document).on('click', '.nav-sidebar .nav-item.dynamic-menu-app .nav-link', function(e) {
                self.handleMenuClick($(this), e);
            });

            // 菜单展开/收起事件
            $(document).on('click', '.nav-sidebar .nav-item.dynamic-menu-app > .nav-link', function(e) {
                if ($(this).siblings('.nav-treeview').length > 0) {
                    e.preventDefault();
                    self.toggleMenu($(this).parent());
                }
            });

            // 监听菜单数据更新事件
            $(document).on('menuDataUpdated', function() {
                self.refreshMenus();
            });
        },

        // 标记动态菜单
        markDynamicMenus: function() {
            // 为动态菜单添加特殊类名和属性
            $('.nav-sidebar .nav-item').each(function() {
                const $item = $(this);
                const $link = $item.find('> .nav-link');
                
                // 检查是否是动态菜单（通过特定的数据属性或类名）
                if ($link.attr('data-dynamic-menu') || $item.hasClass('dynamic-menu')) {
                    $item.addClass('dynamic-menu-app');
                    
                    // 添加菜单计数器
                    const childCount = $item.find('.nav-treeview .nav-item').length;
                    if (childCount > 0) {
                        $link.append(`<span class="menu-counter">${childCount}</span>`);
                    }
                    
                    // 标记外部链接
                    const href = $link.attr('href');
                    if (href && (href.startsWith('http') || href.includes('target="_blank"'))) {
                        $link.addClass('external-link');
                    }
                }
            });
        },

        // 处理菜单点击
        handleMenuClick: function($link, event) {
            const href = $link.attr('href');
            const $item = $link.closest('.nav-item');
            
            // 记录菜单点击统计
            this.trackMenuClick($link);
            
            // 处理外部链接
            if ($link.hasClass('external-link')) {
                event.preventDefault();
                window.open(href, '_blank');
                return;
            }
            
            // 处理普通链接
            if (href && href !== '#' && !$item.find('.nav-treeview').length) {
                // 添加加载状态
                this.showLoadingState($link);
                
                // 延迟移除加载状态
                setTimeout(() => {
                    this.hideLoadingState($link);
                }, 1000);
            }
        },

        // 切换菜单展开/收起
        toggleMenu: function($menuItem) {
            const $treeview = $menuItem.find('.nav-treeview');
            const $icon = $menuItem.find('> .nav-link .right');
            
            if ($menuItem.hasClass('menu-open')) {
                // 收起菜单
                $menuItem.removeClass('menu-open');
                $treeview.slideUp(300);
                $icon.removeClass('fa-angle-down').addClass('fa-angle-left');
            } else {
                // 展开菜单
                $menuItem.addClass('menu-open');
                $treeview.slideDown(300);
                $icon.removeClass('fa-angle-left').addClass('fa-angle-down');
                
                // 收起其他同级菜单
                $menuItem.siblings('.menu-open').each(function() {
                    $(this).removeClass('menu-open');
                    $(this).find('.nav-treeview').slideUp(300);
                    $(this).find('> .nav-link .right').removeClass('fa-angle-down').addClass('fa-angle-left');
                });
            }
        },

        // 增强菜单交互
        enhanceMenuInteraction: function() {
            // 添加菜单项悬停效果
            $('.nav-sidebar .nav-item.dynamic-menu-app .nav-link').hover(
                function() {
                    $(this).addClass('menu-hover');
                },
                function() {
                    $(this).removeClass('menu-hover');
                }
            );

            // 添加键盘导航支持
            $('.nav-sidebar .nav-item.dynamic-menu-app .nav-link').on('keydown', function(e) {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    $(this).click();
                }
            });

            // 添加焦点管理
            $('.nav-sidebar .nav-item.dynamic-menu-app .nav-link').on('focus', function() {
                $(this).addClass('menu-focused');
            }).on('blur', function() {
                $(this).removeClass('menu-focused');
            });
        },

        // 设置菜单刷新
        setupMenuRefresh: function() {
            const self = this;
            
            // 定期检查菜单更新（可选）
            if (window.DYNAMIC_MENU_AUTO_REFRESH) {
                setInterval(function() {
                    self.checkMenuUpdates();
                }, 30000); // 30秒检查一次
            }
        },

        // 检查菜单更新
        checkMenuUpdates: function() {
            // 这里可以添加AJAX调用来检查菜单是否有更新
            // 实际实现时可以调用后端API
            console.log('检查菜单更新...');
        },

        // 刷新菜单
        refreshMenus: function() {
            // 重新加载页面或使用AJAX更新菜单
            console.log('刷新动态菜单...');
            // 实际实现时可以使用AJAX重新获取菜单数据
        },

        // 显示加载状态
        showLoadingState: function($link) {
            const originalText = $link.find('p').text();
            $link.data('original-text', originalText);
            $link.find('p').html('<i class="fas fa-spinner fa-spin"></i> 加载中...');
            $link.addClass('menu-loading');
        },

        // 隐藏加载状态
        hideLoadingState: function($link) {
            const originalText = $link.data('original-text');
            if (originalText) {
                $link.find('p').text(originalText);
            }
            $link.removeClass('menu-loading');
        },

        // 记录菜单点击统计
        trackMenuClick: function($link) {
            const menuName = $link.find('p').text().trim();
            const menuUrl = $link.attr('href');
            
            console.log('菜单点击统计:', {
                name: menuName,
                url: menuUrl,
                timestamp: new Date().toISOString()
            });

            // 发送统计数据到后端（可选）
            if (window.DYNAMIC_MENU_ANALYTICS) {
                $.ajax({
                    url: '/admin/menus/analytics/',
                    method: 'POST',
                    data: {
                        action: 'menu_click',
                        menu_name: menuName,
                        menu_url: menuUrl,
                        csrfmiddlewaretoken: $('[name=csrfmiddlewaretoken]').val()
                    },
                    success: function(response) {
                        console.log('菜单点击统计已发送');
                    },
                    error: function(xhr, status, error) {
                        console.warn('菜单点击统计发送失败:', error);
                    }
                });
            }
        },

        // 工具方法：获取菜单层级
        getMenuLevel: function($menuItem) {
            let level = 0;
            let $parent = $menuItem.parent();
            
            while ($parent.length && !$parent.hasClass('nav-sidebar')) {
                if ($parent.hasClass('nav-treeview')) {
                    level++;
                }
                $parent = $parent.parent();
            }
            
            return level;
        },

        // 工具方法：查找菜单项
        findMenuItem: function(menuId) {
            return $(`.nav-sidebar .nav-item[data-menu-id="${menuId}"]`);
        },

        // 工具方法：高亮当前页面菜单
        highlightCurrentMenu: function() {
            const currentPath = window.location.pathname;
            
            $('.nav-sidebar .nav-item.dynamic-menu-app .nav-link').each(function() {
                const $link = $(this);
                const href = $link.attr('href');
                
                if (href && currentPath.startsWith(href) && href !== '/') {
                    $link.addClass('active');
                    $link.closest('.nav-item').addClass('menu-open');
                    
                    // 展开父菜单
                    let $parent = $link.closest('.nav-treeview').closest('.nav-item');
                    while ($parent.length) {
                        $parent.addClass('menu-open');
                        $parent = $parent.closest('.nav-treeview').closest('.nav-item');
                    }
                }
            });
        }
    };

    // 页面加载完成后初始化
    $(document).ready(function() {
        DynamicMenuManager.init();
        DynamicMenuManager.highlightCurrentMenu();
    });

    // 导出到全局作用域
    window.DynamicMenuManager = DynamicMenuManager;

})(jQuery);
