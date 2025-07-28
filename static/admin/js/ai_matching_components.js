/**
 * AI匹配系统JavaScript组件库
 * 基于原生JavaScript，保持与现有系统的一致性
 * 创建日期：2025-07-28
 */

// ============================================
// 工具函数
// ============================================
const AIUtils = {
    /**
     * 获取CSRF Token
     */
    getCsrfToken() {
        return document.querySelector('[name=csrfmiddlewaretoken]')?.value ||
               document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
    },

    /**
     * 格式化置信度显示
     */
    formatConfidence(confidence) {
        if (confidence >= 0.8) return { level: 'high', text: '高' };
        if (confidence >= 0.6) return { level: 'medium', text: '中' };
        return { level: 'low', text: '低' };
    },

    /**
     * 格式化时间显示
     */
    formatTime(timestamp) {
        const date = new Date(timestamp);
        return date.toLocaleString('zh-CN', {
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit'
        });
    },

    /**
     * 防抖函数
     */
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
};

// ============================================
// API客户端
// ============================================
class AIApiClient {
    constructor(baseUrl = '/api/ai-matching/') {
        this.baseUrl = baseUrl;
    }

    async request(endpoint, options = {}) {
        const url = `${this.baseUrl}${endpoint}`;
        const defaultOptions = {
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': AIUtils.getCsrfToken()
            }
        };

        try {
            const response = await fetch(url, { ...defaultOptions, ...options });
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }

            const contentType = response.headers.get('content-type');
            if (contentType && contentType.includes('application/json')) {
                return await response.json();
            }
            
            return await response.text();
        } catch (error) {
            console.error('API请求失败:', error);
            throw error;
        }
    }

    // 获取导入任务列表
    async getImportTasks(params = {}) {
        const queryString = new URLSearchParams(params).toString();
        return this.request(`tasks/?${queryString}`);
    }

    // 获取审核队列
    async getReviewQueue(params = {}) {
        const queryString = new URLSearchParams(params).toString();
        return this.request(`review-queue/?${queryString}`);
    }

    // 提交审核结果
    async submitReview(reviewId, data) {
        return this.request(`review-queue/${reviewId}/submit/`, {
            method: 'POST',
            body: JSON.stringify(data)
        });
    }

    // 获取任务进度
    async getTaskProgress(taskId) {
        return this.request(`tasks/${taskId}/progress/`);
    }
}

// ============================================
// 状态指示器组件
// ============================================
class StatusIndicator {
    constructor(element, status) {
        this.element = element;
        this.setStatus(status);
    }

    setStatus(status) {
        this.element.className = `status-indicator status-${status}`;
        this.element.textContent = this.getStatusText(status);
    }

    getStatusText(status) {
        const statusMap = {
            'pending': '等待处理',
            'processing': '处理中',
            'ai-analyzing': 'AI分析中',
            'waiting-review': '等待审核',
            'completed': '已完成',
            'failed': '失败'
        };
        return statusMap[status] || status;
    }
}

// ============================================
// 置信度指示器组件
// ============================================
class ConfidenceIndicator {
    constructor(element, confidence) {
        this.element = element;
        this.setConfidence(confidence);
    }

    setConfidence(confidence) {
        const { level, text } = AIUtils.formatConfidence(confidence);
        const percentage = Math.round(confidence * 100);
        
        this.element.innerHTML = `
            <div class="confidence-bar confidence-${level}">
                <div class="confidence-fill" style="width: ${percentage}%"></div>
            </div>
            <span class="confidence-text">${percentage}% (${text})</span>
        `;
    }
}

// ============================================
// 进度条组件
// ============================================
class ProgressBar {
    constructor(element, options = {}) {
        this.element = element;
        this.options = {
            title: '处理进度',
            showStats: true,
            ...options
        };
        this.init();
    }

    init() {
        this.element.innerHTML = `
            <div class="progress-container">
                <div class="progress-header">
                    <h3 class="progress-title">${this.options.title}</h3>
                    <span class="progress-percentage">0%</span>
                </div>
                <div class="progress-bar-container">
                    <div class="progress-bar" style="width: 0%"></div>
                </div>
                ${this.options.showStats ? '<div class="progress-stats"></div>' : ''}
            </div>
        `;
    }

    updateProgress(data) {
        const percentage = Math.round((data.processed_rows / data.total_rows) * 100) || 0;
        
        // 更新进度条
        const progressBar = this.element.querySelector('.progress-bar');
        const progressPercentage = this.element.querySelector('.progress-percentage');
        
        progressBar.style.width = `${percentage}%`;
        progressPercentage.textContent = `${percentage}%`;

        // 更新统计信息
        if (this.options.showStats) {
            this.updateStats(data);
        }
    }

    updateStats(data) {
        const statsContainer = this.element.querySelector('.progress-stats');
        statsContainer.innerHTML = `
            <div class="progress-stat">
                <span class="progress-stat-value">${data.total_rows || 0}</span>
                <span class="progress-stat-label">总行数</span>
            </div>
            <div class="progress-stat">
                <span class="progress-stat-value">${data.success_rows || 0}</span>
                <span class="progress-stat-label">成功</span>
            </div>
            <div class="progress-stat">
                <span class="progress-stat-value">${data.failed_rows || 0}</span>
                <span class="progress-stat-label">失败</span>
            </div>
            <div class="progress-stat">
                <span class="progress-stat-value">${data.pending_review_rows || 0}</span>
                <span class="progress-stat-label">待审核</span>
            </div>
        `;
    }
}

// ============================================
// 审核卡片组件
// ============================================
class ReviewCard {
    constructor(element, data) {
        this.element = element;
        this.data = data;
        this.render();
        this.bindEvents();
    }

    render() {
        const { level } = AIUtils.formatConfidence(this.data.ai_confidence || 0);
        
        this.element.innerHTML = `
            <div class="review-card fade-in-up">
                <div class="review-card-header">
                    <h4 class="review-card-title">第${this.data.row_number}行数据</h4>
                    <span class="review-card-priority">${this.data.priority || 'normal'}</span>
                </div>
                <div class="review-card-body">
                    <div class="review-data-section">
                        <h5 class="review-data-title">原始数据</h5>
                        <div class="review-data-grid">
                            ${this.renderDataItems(this.data.raw_data)}
                        </div>
                    </div>
                    <div class="review-data-section">
                        <h5 class="review-data-title">AI分析结果</h5>
                        <div class="ai-analysis-panel">
                            <div class="ai-analysis-body">
                                <div class="confidence-indicator confidence-${level}">
                                    <div class="confidence-bar">
                                        <div class="confidence-fill" style="width: ${(this.data.ai_confidence || 0) * 100}%"></div>
                                    </div>
                                    <span class="confidence-text">${Math.round((this.data.ai_confidence || 0) * 100)}%</span>
                                </div>
                                <div class="ai-suggestion">
                                    ${JSON.stringify(this.data.ai_analysis?.suggested_mapping || {}, null, 2)}
                                </div>
                                ${this.data.ai_reasoning ? `<div class="ai-reasoning">${this.data.ai_reasoning}</div>` : ''}
                            </div>
                        </div>
                    </div>
                </div>
                <div class="review-card-actions">
                    <button class="btn btn-success" data-action="approve">通过</button>
                    <button class="btn btn-warning" data-action="modify">修改</button>
                    <button class="btn btn-danger" data-action="reject">拒绝</button>
                </div>
            </div>
        `;
    }

    renderDataItems(data) {
        return Object.entries(data || {}).map(([key, value]) => `
            <div class="review-data-item">
                <span class="review-data-label">${key}</span>
                <span class="review-data-value">${value || '-'}</span>
            </div>
        `).join('');
    }

    bindEvents() {
        const buttons = this.element.querySelectorAll('[data-action]');
        buttons.forEach(button => {
            button.addEventListener('click', (e) => {
                const action = e.target.dataset.action;
                this.handleAction(action);
            });
        });
    }

    handleAction(action) {
        // 触发自定义事件
        const event = new CustomEvent('reviewAction', {
            detail: {
                action,
                data: this.data
            }
        });
        this.element.dispatchEvent(event);
    }
}

// ============================================
// WebSocket连接管理器
// ============================================
class AIWebSocketManager {
    constructor(url) {
        this.url = url;
        this.ws = null;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 5;
        this.reconnectInterval = 1000;
        this.listeners = new Map();
    }

    connect() {
        try {
            this.ws = new WebSocket(this.url);
            
            this.ws.onopen = () => {
                console.log('WebSocket连接已建立');
                this.reconnectAttempts = 0;
                this.emit('connected');
            };

            this.ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this.emit('message', data);
                } catch (error) {
                    console.error('WebSocket消息解析失败:', error);
                }
            };

            this.ws.onclose = () => {
                console.log('WebSocket连接已关闭');
                this.emit('disconnected');
                this.attemptReconnect();
            };

            this.ws.onerror = (error) => {
                console.error('WebSocket错误:', error);
                this.emit('error', error);
            };

        } catch (error) {
            console.error('WebSocket连接失败:', error);
            this.attemptReconnect();
        }
    }

    attemptReconnect() {
        if (this.reconnectAttempts < this.maxReconnectAttempts) {
            this.reconnectAttempts++;
            console.log(`尝试重连 (${this.reconnectAttempts}/${this.maxReconnectAttempts})`);
            
            setTimeout(() => {
                this.connect();
            }, this.reconnectInterval * this.reconnectAttempts);
        }
    }

    send(data) {
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify(data));
        }
    }

    on(event, callback) {
        if (!this.listeners.has(event)) {
            this.listeners.set(event, []);
        }
        this.listeners.get(event).push(callback);
    }

    emit(event, data) {
        const callbacks = this.listeners.get(event) || [];
        callbacks.forEach(callback => callback(data));
    }

    disconnect() {
        if (this.ws) {
            this.ws.close();
        }
    }
}

// ============================================
// 全局导出
// ============================================
window.AIComponents = {
    Utils: AIUtils,
    ApiClient: AIApiClient,
    StatusIndicator,
    ConfidenceIndicator,
    ProgressBar,
    ReviewCard,
    WebSocketManager: AIWebSocketManager
};
