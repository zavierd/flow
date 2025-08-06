/**
 * 增强的审核提交系统
 * 
 * 实现完整的审核提交流程，包括：
 * - 数据验证和纠正
 * - 批处理管理
 * - RAG学习反馈
 * - 进度跟踪和错误处理
 * 
 * 创建日期：2025-01-08
 */

class EnhancedReviewSubmissionSystem {
    constructor(reviewId, csrfToken) {
        this.reviewId = reviewId;
        this.csrfToken = csrfToken;
        this.correctedData = {};
        this.similarProducts = [];
        this.validationResults = {};
        this.submissionInProgress = false;
        
        this.init();
    }
    
    init() {
        console.log('🚀 增强审核提交系统初始化...', {
            reviewId: this.reviewId,
            csrfToken: this.csrfToken ? '已设置' : '未设置'
        });

        try {
            this.bindEvents();
            this.loadSimilarProducts();
            this.updateCorrectionStats();
            console.log('✅ 增强审核提交系统初始化完成');
        } catch (error) {
            console.error('❌ 增强审核提交系统初始化失败:', error);
        }
    }
    
    bindEvents() {
        // 纠正数据变更事件
        document.addEventListener('input', (e) => {
            if (e.target.classList.contains('correction-input')) {
                this.handleCorrectionInput(e.target);
            }
        });
        
        // 验证纠正按钮
        const validateBtn = document.querySelector('[onclick="validateCorrections()"]');
        if (validateBtn) {
            validateBtn.onclick = () => this.validateCorrections();
        }
        
        // 应用纠正按钮
        const applyBtn = document.querySelector('[onclick="applyCorrections()"]');
        if (applyBtn) {
            applyBtn.onclick = () => this.applyCorrections();
        }
        
        // 批处理相关按钮
        const batchBtn = document.querySelector('[onclick="startBatchProcessing()"]');
        if (batchBtn) {
            batchBtn.onclick = () => this.startBatchProcessing();
        }
        
        const previewBtn = document.querySelector('[onclick="previewBatchChanges()"]');
        if (previewBtn) {
            previewBtn.onclick = () => this.previewBatchChanges();
        }
        
        // RAG学习反馈按钮
        const ragBtn = document.querySelector('[onclick="submitLearningFeedback()"]');
        if (ragBtn) {
            ragBtn.onclick = () => this.submitLearningFeedback();
        }
        
        // 最终提交按钮
        this.createFinalSubmitButton();
    }
    
    handleCorrectionInput(input) {
        const fieldName = input.getAttribute('data-field') || input.name;
        const value = input.value.trim();
        
        if (value) {
            this.correctedData[fieldName] = value;
        } else {
            delete this.correctedData[fieldName];
        }
        
        this.updateCorrectionStats();
        this.highlightChangedField(input);
    }
    
    highlightChangedField(input) {
        input.classList.add('field-changed');
        
        // 更新对应的AI值显示
        const fieldName = input.getAttribute('data-field') || input.name;
        const aiValueElement = document.querySelector(`[data-ai-field="${fieldName}"]`);
        if (aiValueElement) {
            aiValueElement.classList.add('ai-value-overridden');
        }
    }
    
    updateCorrectionStats() {
        const correctedCount = Object.keys(this.correctedData).length;
        
        // 更新纠正字段计数
        const correctedElement = document.getElementById('corrected-fields');
        if (correctedElement) {
            correctedElement.textContent = correctedCount;
        }
        
        // 更新状态标签
        const statusElement = document.getElementById('correction-status');
        if (statusElement) {
            if (correctedCount > 0) {
                statusElement.innerHTML = '<i class="fas fa-edit"></i> 已纠正';
                statusElement.className = 'el-tag el-tag--warning';
            } else {
                statusElement.innerHTML = '<i class="fas fa-clock"></i> 待纠正';
                statusElement.className = 'el-tag el-tag--info';
            }
        }
    }
    
    async validateCorrections() {
        try {
            this.showLoading('正在验证纠正数据...');
            
            const response = await fetch(`/admin/products/review/${this.reviewId}/validate_corrections/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken
                },
                body: JSON.stringify({
                    corrected_data: this.correctedData
                })
            });
            
            // 检查HTTP状态码
            if (!response.ok) {
                const errorText = await response.text();
                throw new Error(`HTTP ${response.status}: ${errorText}`);
            }
            
            const result = await response.json();
            this.validationResults = result;
            
            this.hideLoading();
            this.displayValidationResults(result);
            
            return result.success;
            
        } catch (error) {
            this.hideLoading();
            this.showError('验证失败: ' + error.message);
            return false;
        }
    }
    
    displayValidationResults(results) {
        // 更新验证分数
        const scoreElement = document.getElementById('validation-score');
        if (scoreElement) {
            scoreElement.textContent = Math.round(results.validation_score);
        }
        
        // 更新字段验证状态
        Object.entries(results.field_validations || {}).forEach(([field, validation]) => {
            const statusElement = document.getElementById(`${field.toLowerCase()}-status`);
            if (statusElement) {
                if (validation.valid) {
                    statusElement.innerHTML = '<i class="fas fa-check text-success"></i>';
                } else {
                    statusElement.innerHTML = '<i class="fas fa-times text-danger"></i>';
                }
            }
        });
        
        // 显示警告和错误
        if (results.warnings && results.warnings.length > 0) {
            this.showWarning('验证警告: ' + results.warnings.join(', '));
        }
        
        if (results.errors && results.errors.length > 0) {
            this.showError('验证错误: ' + results.errors.join(', '));
        } else if (results.success) {
            this.showSuccess('数据验证通过');
        }
    }
    
    async loadSimilarProducts() {
        try {
            const threshold = document.getElementById('similarity-threshold')?.value || 80;
            
            const response = await fetch(`/admin/products/review/${this.reviewId}/similar_products/?threshold=${threshold/100}`);
            
            // 检查HTTP状态码
            if (!response.ok) {
                const errorText = await response.text();
                throw new Error(`HTTP ${response.status}: ${errorText}`);
            }
            
            const result = await response.json();
            
            if (result.success) {
                this.similarProducts = result.similar_products || [];
                this.updateSimilarProductsDisplay();
                this.updateSimilarCount();
            }
            
        } catch (error) {
            console.error('加载相似产品失败:', error);
        }
    }
    
    updateSimilarProductsDisplay() {
        const listElement = document.getElementById('similar-products-list');
        if (!listElement) return;
        
        listElement.innerHTML = '';
        
        this.similarProducts.forEach(product => {
            const row = this.createSimilarProductRow(product);
            listElement.appendChild(row);
        });
    }
    
    createSimilarProductRow(product) {
        const row = document.createElement('div');
        row.className = 'table-row';
        row.setAttribute('data-product-id', product.review_id);
        
        const similarityClass = product.similarity_score >= 0.9 ? 'high' : 
                               product.similarity_score >= 0.7 ? 'medium' : 'low';
        
        row.innerHTML = `
            <div class="table-cell checkbox-cell">
                <input type="checkbox" class="similar-product-checkbox" 
                       value="${product.review_id}" checked>
            </div>
            <div class="table-cell">
                <code>${product.product_code}</code>
            </div>
            <div class="table-cell">
                <span class="product-desc">${product.product_name}</span>
            </div>
            <div class="table-cell">
                <div class="similarity-score ${similarityClass}">
                    <span class="score-value">${Math.round(product.similarity_score * 100)}%</span>
                    <div class="score-bar">
                        <div class="score-fill" style="width: ${product.similarity_score * 100}%;"></div>
                    </div>
                </div>
            </div>
            <div class="table-cell">
                <span class="status-badge ${product.status}">${this.getStatusText(product.status)}</span>
            </div>
            <div class="table-cell">
                <button class="el-button el-button--text" onclick="previewSimilarProduct(${product.review_id})">
                    <i class="fas fa-eye"></i>
                </button>
            </div>
        `;
        
        return row;
    }
    
    getStatusText(status) {
        const statusMap = {
            'pending': '待认领',
            'assigned': '已认领',
            'in_review': '审核中',
            'completed': '已完成'
        };
        return statusMap[status] || status;
    }
    
    updateSimilarCount() {
        const countElement = document.getElementById('similar-count');
        if (countElement) {
            const count = this.similarProducts.length;
            countElement.innerHTML = `<i class="fas fa-clone"></i> 影响 <strong>${count}</strong> 个相似产品`;
        }
    }
    
    async previewBatchChanges() {
        try {
            const selectedIds = this.getSelectedSimilarProducts();
            if (selectedIds.length === 0) {
                this.showWarning('请先选择要处理的相似产品');
                return;
            }
            
            this.showLoading('正在生成预览...');
            
            const response = await fetch(`/admin/products/review/${this.reviewId}/preview_batch_changes/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken
                },
                body: JSON.stringify({
                    similar_ids: selectedIds,
                    strategy: this.getBatchStrategy()
                })
            });
            
            // 检查HTTP状态码
            if (!response.ok) {
                const errorText = await response.text();
                throw new Error(`HTTP ${response.status}: ${errorText}`);
            }
            
            const result = await response.json();
            this.hideLoading();
            
            if (result.success) {
                this.displayBatchPreview(result.previews);
            } else {
                this.showError('预览失败: ' + result.error);
            }
            
        } catch (error) {
            this.hideLoading();
            this.showError('预览失败: ' + error.message);
        }
    }
    
    displayBatchPreview(previews) {
        // 创建预览对话框
        const modal = document.createElement('div');
        modal.className = 'batch-preview-modal';
        modal.innerHTML = `
            <div class="modal-overlay">
                <div class="modal-content">
                    <div class="modal-header">
                        <h3>批处理预览</h3>
                        <button class="close-btn" onclick="this.closest('.batch-preview-modal').remove()">
                            <i class="fas fa-times"></i>
                        </button>
                    </div>
                    <div class="modal-body">
                        <div class="preview-list">
                            ${previews.map(preview => this.createPreviewItem(preview)).join('')}
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="el-button" onclick="this.closest('.batch-preview-modal').remove()">
                            取消
                        </button>
                        <button class="el-button el-button--primary" onclick="enhancedReviewSystem.confirmBatchProcessing()">
                            确认执行
                        </button>
                    </div>
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
    }
    
    createPreviewItem(preview) {
        if (preview.error) {
            return `
                <div class="preview-item error">
                    <div class="preview-header">
                        <span class="product-code">审核ID: ${preview.review_id}</span>
                        <span class="error-badge">错误</span>
                    </div>
                    <div class="preview-content">
                        <p class="error-message">${preview.error}</p>
                    </div>
                </div>
            `;
        }
        
        return `
            <div class="preview-item">
                <div class="preview-header">
                    <span class="product-code">${preview.product_code}</span>
                    <span class="changes-count">${preview.changes_count} 个变更</span>
                </div>
                <div class="preview-content">
                    <div class="changes-list">
                        ${Object.entries(preview.proposed_corrections).map(([field, value]) => 
                            `<div class="change-item">
                                <span class="field-name">${field}:</span>
                                <span class="field-value">${value}</span>
                            </div>`
                        ).join('')}
                    </div>
                </div>
            </div>
        `;
    }
    
    getSelectedSimilarProducts() {
        const checkboxes = document.querySelectorAll('.similar-product-checkbox:checked');
        return Array.from(checkboxes).map(cb => parseInt(cb.value));
    }
    
    getBatchStrategy() {
        const strategyRadio = document.querySelector('input[name="batch_strategy"]:checked');
        return strategyRadio ? strategyRadio.value : 'auto';
    }
    
    async startBatchProcessing() {
        const selectedIds = this.getSelectedSimilarProducts();
        if (selectedIds.length === 0) {
            this.showWarning('请先选择要处理的相似产品');
            return;
        }
        
        // 确认对话框
        if (!confirm(`确定要批处理 ${selectedIds.length} 个相似产品吗？`)) {
            return;
        }
        
        this.showBatchProgress();
        
        // 这里会在最终提交时一起处理
        this.showSuccess(`已选择 ${selectedIds.length} 个产品进行批处理`);
    }
    
    showBatchProgress() {
        const progressSection = document.getElementById('batch-progress-section');
        if (progressSection) {
            progressSection.style.display = 'block';
        }
    }
    
    createFinalSubmitButton() {
        // 在页面底部创建最终提交按钮
        const submitContainer = document.createElement('div');
        submitContainer.className = 'final-submit-container';
        submitContainer.innerHTML = `
            <div class="submit-actions">
                <button class="el-button el-button--success el-button--large" 
                        onclick="enhancedReviewSystem.submitCompleteReview()">
                    <i class="fas fa-check-double"></i>
                    完成审核并提交
                </button>
                <div class="submit-options">
                    <label class="checkbox-label">
                        <input type="checkbox" id="store-to-database" checked>
                        存储到产品数据库
                    </label>
                    <label class="checkbox-label">
                        <input type="checkbox" id="enable-batch-processing" checked>
                        启用批处理
                    </label>
                    <label class="checkbox-label">
                        <input type="checkbox" id="enable-rag-feedback" checked>
                        启用RAG学习反馈
                    </label>
                </div>
            </div>
        `;
        
        // 插入到页面合适位置
        const targetContainer = document.querySelector('.main-content-area') || document.body;
        targetContainer.appendChild(submitContainer);
    }
    
    async submitCompleteReview() {
        if (this.submissionInProgress) {
            this.showWarning('提交正在进行中，请稍候...');
            return;
        }
        
        // 验证纠正数据
        const isValid = await this.validateCorrections();
        if (!isValid) {
            this.showError('数据验证失败，请检查并修正错误');
            return;
        }
        
        this.submissionInProgress = true;
        
        try {
            this.showLoading('正在提交审核结果...');
            
            const submitData = {
                corrected_data: this.correctedData,
                batch_config: {
                    enabled: document.getElementById('enable-batch-processing')?.checked || false,
                    strategy: this.getBatchStrategy(),
                    selected_ids: this.getSelectedSimilarProducts(),
                    similarity_threshold: (document.getElementById('similarity-threshold')?.value || 80) / 100,
                    apply_corrections: true,
                    store_to_database: document.getElementById('store-to-database')?.checked || false
                },
                rag_config: {
                    enabled: document.getElementById('enable-rag-feedback')?.checked || false
                },
                store_to_database: document.getElementById('store-to-database')?.checked || false
            };
            
            const response = await fetch(`/admin/products/review/${this.reviewId}/submit_complete/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.csrfToken
                },
                body: JSON.stringify(submitData)
            });
            
            // 检查HTTP状态码
            if (!response.ok) {
                const errorText = await response.text();
                throw new Error(`HTTP ${response.status}: ${errorText}`);
            }
            
            const result = await response.json();
            
            this.hideLoading();
            this.submissionInProgress = false;
            
            if (result.success) {
                this.displaySubmissionResults(result);
            } else {
                this.showError('提交失败: ' + result.error);
            }
            
        } catch (error) {
            this.hideLoading();
            this.submissionInProgress = false;
            this.showError('提交失败: ' + error.message);
        }
    }
    
    displaySubmissionResults(result) {
        const steps = result.steps_completed || [];
        const messages = [];
        
        if (steps.includes('correction_saved')) {
            messages.push('✅ 纠正数据已保存');
        }
        
        if (steps.includes('database_stored')) {
            const storage = result.storage_result;
            messages.push(`✅ 产品数据已存储 (SPU: ${storage.spu_id}, SKU: ${storage.sku_id})`);
        }
        
        if (steps.includes('batch_processed')) {
            const batch = result.batch_result;
            messages.push(`✅ 批处理完成 (成功: ${batch.success_count}, 失败: ${batch.failed_count})`);
        }
        
        if (steps.includes('rag_feedback_submitted')) {
            const rag = result.rag_result;
            messages.push(`✅ RAG学习反馈已提交 (学习价值: ${rag.learning_value})`);
        }
        
        this.showSuccess(`审核提交成功！\n${messages.join('\n')}\n处理时间: ${result.processing_time.toFixed(2)}秒`);
        
        // 3秒后跳转到审核列表
        setTimeout(() => {
            window.location.href = '/admin/products/reviewqueue/';
        }, 3000);
    }
    
    // 工具方法
    showLoading(message) {
        // 实现加载提示
        console.log('Loading:', message);
    }
    
    hideLoading() {
        // 隐藏加载提示
        console.log('Loading hidden');
    }
    
    showSuccess(message) {
        this.showMessage(message, 'success');
    }
    
    showError(message) {
        this.showMessage(message, 'error');
    }
    
    showWarning(message) {
        this.showMessage(message, 'warning');
    }
    
    showMessage(message, type) {
        // 使用SimpleUI的消息提示
        if (window.SimpleUI && window.SimpleUI.Message) {
            window.SimpleUI.Message.show(message, type);
        } else {
            alert(message);
        }
    }
}

// 全局实例
let enhancedReviewSystem = null;

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    // 延迟初始化，确保其他脚本已加载
    setTimeout(function() {
        const reviewId = window.reviewId || null;
        const csrfToken = window.csrfToken || '';

        if (reviewId && csrfToken && !enhancedReviewSystem) {
            console.log('🚀 DOMContentLoaded: 初始化增强审核提交系统...');
            enhancedReviewSystem = new EnhancedReviewSubmissionSystem(reviewId, csrfToken);
            window.enhancedReviewSystem = enhancedReviewSystem; // 确保全局可访问
        } else {
            console.warn('⚠️ DOMContentLoaded: 无法初始化增强审核提交系统', {
                reviewId: reviewId,
                csrfToken: csrfToken ? '已设置' : '未设置',
                alreadyExists: !!enhancedReviewSystem
            });
        }
    }, 100);
});
