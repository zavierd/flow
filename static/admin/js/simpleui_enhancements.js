/**
 * SimpleUI 增强功能 JavaScript
 * 基于 Django SimpleUI 官方标准规范
 * 提供 Element-UI 风格的交互体验
 */

(function() {
    'use strict';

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
                min-width: 300px;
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
                <i class="${icons[type]}" style="color: ${colors[type]}; font-size: 16px;"></i>
                <span style="color: var(--el-text-color-primary); font-size: 14px;">${message}</span>
            `;

            document.body.appendChild(messageEl);

            setTimeout(() => {
                messageEl.style.animation = 'slideOutUp 0.3s ease';
                setTimeout(() => {
                    if (messageEl.parentNode) {
                        messageEl.parentNode.removeChild(messageEl);
                    }
                }, 300);
            }, duration);
        },

        success: function(message, duration) {
            this.show(message, 'success', duration);
        },

        error: function(message, duration) {
            this.show(message, 'error', duration);
        },

        warning: function(message, duration) {
            this.show(message, 'warning', duration);
        },

        info: function(message, duration) {
            this.show(message, 'info', duration);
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
                animation: fadeIn 0.3s ease;
            `;

            const dialog = document.createElement('div');
            dialog.className = 'el-dialog';
            dialog.style.cssText = `
                background: #fff;
                border-radius: var(--el-border-radius-base);
                box-shadow: var(--el-box-shadow);
                min-width: 400px;
                max-width: 90vw;
                animation: zoomIn 0.3s ease;
            `;

            const title = options.title || '确认操作';
            const confirmText = options.confirmText || '确认';
            const cancelText = options.cancelText || '取消';

            dialog.innerHTML = `
                <div class="el-dialog__header" style="padding: 20px 20px 10px; border-bottom: 1px solid var(--el-border-color-lighter);">
                    <h3 style="margin: 0; color: var(--el-text-color-primary); font-size: 18px;">
                        <i class="fas fa-question-circle" style="color: var(--el-color-warning); margin-right: 8px;"></i>
                        ${title}
                    </h3>
                </div>
                <div class="el-dialog__body" style="padding: 20px; color: var(--el-text-color-regular); font-size: 14px; line-height: 1.6;">
                    ${message}
                </div>
                <div class="el-dialog__footer" style="padding: 10px 20px 20px; text-align: right;">
                    <button class="el-button cancel-btn" style="margin-right: 10px;">
                        ${cancelText}
                    </button>
                    <button class="el-button el-button--primary confirm-btn">
                        ${confirmText}
                    </button>
                </div>
            `;

            overlay.appendChild(dialog);
            document.body.appendChild(overlay);

            // 绑定事件
            const confirmBtn = dialog.querySelector('.confirm-btn');
            const cancelBtn = dialog.querySelector('.cancel-btn');

            const close = () => {
                overlay.style.animation = 'fadeOut 0.3s ease';
                setTimeout(() => {
                    if (overlay.parentNode) {
                        overlay.parentNode.removeChild(overlay);
                    }
                }, 300);
            };

            confirmBtn.addEventListener('click', () => {
                close();
                if (callback) callback(true);
            });

            cancelBtn.addEventListener('click', () => {
                close();
                if (callback) callback(false);
            });

            overlay.addEventListener('click', (e) => {
                if (e.target === overlay) {
                    close();
                    if (callback) callback(false);
                }
            });
        }
    };

    // SimpleUI 加载指示器
    const SimpleUILoading = {
        show: function(message = '加载中...') {
            const loading = document.createElement('div');
            loading.id = 'simpleui-loading';
            loading.style.cssText = `
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                background: rgba(255, 255, 255, 0.9);
                z-index: 10001;
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                animation: fadeIn 0.3s ease;
            `;

            loading.innerHTML = `
                <div class="el-loading-spinner" style="margin-bottom: 16px;">
                    <i class="fas fa-spinner fa-spin" style="font-size: 32px; color: var(--el-color-primary);"></i>
                </div>
                <div style="color: var(--el-text-color-regular); font-size: 14px;">${message}</div>
            `;

            document.body.appendChild(loading);
        },

        hide: function() {
            const loading = document.getElementById('simpleui-loading');
            if (loading) {
                loading.style.animation = 'fadeOut 0.3s ease';
                setTimeout(() => {
                    if (loading.parentNode) {
                        loading.parentNode.removeChild(loading);
                    }
                }, 300);
            }
        }
    };

    // 添加 CSS 动画
    const style = document.createElement('style');
    style.textContent = `
        @keyframes slideInDown {
            from {
                transform: translateX(-50%) translateY(-100%);
                opacity: 0;
            }
            to {
                transform: translateX(-50%) translateY(0);
                opacity: 1;
            }
        }

        @keyframes slideOutUp {
            from {
                transform: translateX(-50%) translateY(0);
                opacity: 1;
            }
            to {
                transform: translateX(-50%) translateY(-100%);
                opacity: 0;
            }
        }

        @keyframes fadeIn {
            from { opacity: 0; }
            to { opacity: 1; }
        }

        @keyframes fadeOut {
            from { opacity: 1; }
            to { opacity: 0; }
        }

        @keyframes zoomIn {
            from {
                transform: scale(0.8);
                opacity: 0;
            }
            to {
                transform: scale(1);
                opacity: 1;
            }
        }
    `;
    document.head.appendChild(style);

    // 全局暴露 SimpleUI 工具
    window.SimpleUI = {
        Message: SimpleUIMessage,
        Confirm: SimpleUIConfirm,
        Loading: SimpleUILoading
    };

    // 增强现有的 Django Admin 功能
    document.addEventListener('DOMContentLoaded', function() {
        // 增强表单提交
        const forms = document.querySelectorAll('form');
        forms.forEach(form => {
            form.addEventListener('submit', function(e) {
                const submitBtn = form.querySelector('input[type="submit"], button[type="submit"]');
                if (submitBtn && !submitBtn.disabled) {
                    submitBtn.disabled = true;
                    submitBtn.style.opacity = '0.6';
                    
                    // 3秒后重新启用按钮（防止意外禁用）
                    setTimeout(() => {
                        submitBtn.disabled = false;
                        submitBtn.style.opacity = '1';
                    }, 3000);
                }
            });
        });

        // 增强删除确认
        const deleteLinks = document.querySelectorAll('a[href*="delete"]');
        deleteLinks.forEach(link => {
            link.addEventListener('click', function(e) {
                e.preventDefault();
                SimpleUI.Confirm.show(
                    '确定要删除这个项目吗？此操作不可撤销。',
                    (confirmed) => {
                        if (confirmed) {
                            window.location.href = link.href;
                        }
                    },
                    { title: '确认删除' }
                );
            });
        });
    });

})();
