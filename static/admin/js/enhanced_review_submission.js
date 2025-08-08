class EnhancedReviewSubmissionSystem {
    constructor(reviewId, csrfToken) {
        this.reviewId = reviewId;
        this.csrfToken = csrfToken;
        this.similarProducts = [];
        this.init();
    }
    
    init() {
        console.log("Enhanced Review Submission System initializing...");
        this.loadSimilarProducts();
    }
    
    async loadSimilarProducts(threshold = 80) {
        try {
            console.log("🔄 开始加载相似产品...", this.reviewId, "阈值:", threshold);
            const response = await fetch(`/admin/products/reviewqueue/${this.reviewId}/similar_products/?threshold=${threshold}`);
            console.log("📡 API响应状态:", response.status, response.ok);

            if (response.ok) {
                const result = await response.json();
                console.log("📊 API返回数据:", result);

                if (result.success) {
                    this.similarProducts = result.similar_products || [];
                    // 存储到全局变量供其他函数使用
                    window.currentSimilarProducts = this.similarProducts;
                    console.log("✅ 相似产品加载成功:", this.similarProducts.length, "个产品");

                    // 渲染相似产品表格
                    this.renderSimilarProductsTable(this.similarProducts, threshold);

                    this.updateSimilarCount();

                    // 触发相似产品显示更新
                    if (typeof window.updateSimilarProductsDisplay === 'function') {
                        window.updateSimilarProductsDisplay(this.similarProducts, threshold);
                    }
                } else {
                    console.warn("⚠️ API返回失败:", result);
                }
            } else {
                console.error("❌ API请求失败:", response.status, response.statusText);
            }
        } catch (error) {
            console.error("❌ 加载相似产品失败:", error);
        }
    }

    // 新增：带阈值的加载方法
    async loadSimilarProductsWithThreshold(threshold) {
        console.log("🎯 使用新阈值重新加载相似产品:", threshold);
        await this.loadSimilarProducts(threshold);
    }

    // 新增：更新阈值时重新渲染表格
    updateThreshold(threshold) {
        console.log("🎯 更新阈值并重新渲染表格:", threshold);
        if (this.similarProducts && this.similarProducts.length > 0) {
            this.renderSimilarProductsTable(this.similarProducts, threshold);
        }
    }
    
    renderSimilarProductsTable(products, threshold) {
        console.log("🎨 渲染相似产品表格...", products.length, "个产品");

        const tableBody = document.getElementById("similar-products-list");
        if (!tableBody) {
            console.warn("⚠️ 未找到相似产品表格容器");
            return;
        }

        if (!products || products.length === 0) {
            tableBody.innerHTML = `
                <div class="no-products-message" style="text-align: center; padding: 40px; color: #909399;">
                    <i class="fas fa-info-circle" style="font-size: 24px; margin-bottom: 10px;"></i>
                    <div>未找到相似产品</div>
                </div>
            `;
            return;
        }

        // 过滤符合阈值的产品
        const filteredProducts = products.filter(product =>
            (product.similarity_score || product.similarity || 0) * 100 >= threshold
        );

        // 生成表格行HTML
        const rowsHtml = filteredProducts.map(product => {
            const similarityPercentage = ((product.similarity_score || product.similarity || 0) * 100).toFixed(1);
            const isDefaultSelected = (product.similarity_score || product.similarity || 0) >= 0.8;

            return `
                <div class="table-row" data-review-id="${product.review_id || product.id}">
                    <div class="table-cell checkbox-cell">
                        <input type="checkbox"
                               class="similar-product-checkbox"
                               value="${product.review_id || product.id}"
                               ${isDefaultSelected ? 'checked' : ''}>
                    </div>
                    <div class="table-cell">${product.product_code || product.code || '-'}</div>
                    <div class="table-cell">${(product.description || product.product_name || '').substring(0, 50)}${(product.description || product.product_name || '').length > 50 ? '...' : ''}</div>
                    <div class="table-cell">
                        <span class="similarity-score">${similarityPercentage}%</span>
                    </div>
                    <div class="table-cell">
                        <span class="status-info">
                            <div>行号: ${product.row_number || '-'}</div>
                            <div>状态: ${product.status_display || '等待审核'}</div>
                        </span>
                    </div>
                    <div class="table-cell">
                        <button type="button" class="preview-btn" onclick="previewSimilarProduct('${product.review_id || product.id}')">
                            <i class="fas fa-eye"></i> 预览
                        </button>
                    </div>
                </div>
            `;
        }).join('');

        tableBody.innerHTML = rowsHtml;

        // 绑定复选框事件
        this.bindCheckboxEvents();

        console.log("✅ 相似产品表格渲染完成:", filteredProducts.length, "个产品");
    }

    bindCheckboxEvents() {
        const checkboxes = document.querySelectorAll('.similar-product-checkbox');
        checkboxes.forEach(checkbox => {
            checkbox.addEventListener('change', (e) => {
                this.updateSelectedCount();
                console.log("复选框状态变更:", e.target.value, e.target.checked);
            });
        });
    }

    updateSelectedCount() {
        const checkedBoxes = document.querySelectorAll('.similar-product-checkbox:checked');
        const totalBoxes = document.querySelectorAll('.similar-product-checkbox');

        // 更新选择计数显示
        const countDisplays = [
            document.querySelector('.selection-info'),
            document.querySelector('#selection-summary'),
            document.querySelector('.selected-count')
        ];

        countDisplays.forEach(display => {
            if (display) {
                display.textContent = `已选择 ${checkedBoxes.length} / ${totalBoxes.length} 个产品`;
            }
        });
    }

    updateSimilarCount() {
        console.log("🔢 更新相似产品数量...", this.similarProducts.length);
        const countElement = document.getElementById("similar-count");
        console.log("🎯 找到计数元素:", countElement ? "是" : "否");

        if (countElement) {
            const count = this.similarProducts.length;
            countElement.innerHTML = `Affects <strong>${count}</strong> similar products`;
            console.log("✅ 相似产品数量已更新:", count);
        } else {
            console.warn("⚠️ 未找到 similar-count 元素");
        }
    }

    // 🔧 新增：完整审核提交方法 - 修复对象序列化问题
    submitCompleteReview() {
        console.log('🚀 EnhancedReviewSubmissionSystem.submitCompleteReview 被调用');

        // 显示确认对话框
        if (confirm('确定要提交审核结果吗？提交后将无法修改。')) {
            this.performCompleteSubmit();
        }
    }

    // 🔧 执行完整提交
    performCompleteSubmit() {
        console.log('📝 执行增强审核提交流程');

        // 收集所有纠正数据 - 使用修复后的逻辑
        const correctionData = this.collectCorrectionDataFixed();

        // 获取批处理策略和选中的相似产品
        const batchStrategyElement = document.querySelector('input[name="batch_strategy"]:checked');
        const batchStrategy = batchStrategyElement ? batchStrategyElement.value : 'auto';

        const selectedProducts = Array.from(document.querySelectorAll('.similar-product-checkbox:checked'))
            .map(cb => cb.value);

        console.log('提交增强审核数据:', {
            corrections: correctionData,
            batchStrategy: batchStrategy,
            selectedProducts: selectedProducts,
            selectedCount: selectedProducts.length
        });

        // 发送POST请求
        fetch(window.location.href, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
                'X-CSRFToken': this.csrfToken
            },
            body: (() => {
                const formData = new URLSearchParams();
                formData.append('action', 'submit_review');
                formData.append('batch_strategy', batchStrategy);

                // 添加选中的产品ID数组
                selectedProducts.forEach(productId => {
                    formData.append('selected_products', productId);
                });

                // 🔧 修复：添加纠正数据 - 现在应该直接是字符串
                Object.entries(correctionData).forEach(([key, value]) => {
                    const finalValue = String(value || '');
                    console.log(`🔧 处理字段 ${key}: ${typeof value} -> "${finalValue}"`);
                    formData.append(key, finalValue);
                });

                return formData;
            })()
        })
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            return response.json();
        })
        .then(data => {
            console.log('✅ 增强审核提交成功:', data);
            if (data.success) {
                alert('审核提交成功！');
                window.location.href = '/admin/products/reviewqueue/';
            } else {
                alert('提交失败: ' + (data.error || '未知错误'));
            }
        })
        .catch(error => {
            console.error('❌ 增强审核提交失败:', error);
            alert('提交失败，请重试');
        });
    }

    // 🔧 修复后的数据收集方法
    collectCorrectionDataFixed() {
        console.log('🔍 开始收集纠正数据（修复版本）...');

        // 使用全局的collectCorrectionData函数（如果存在）
        if (typeof collectCorrectionData === 'function') {
            console.log('✅ 使用全局collectCorrectionData函数');
            return collectCorrectionData();
        }

        // 降级到手动收集
        console.log('⚠️ 降级到手动数据收集');
        const corrections = {};

        // 字段映射：HTML字段名 -> 中文字段名
        const fieldMapping = {
            'product-name': '产品名称',
            'product-code': '产品编码',
            'product-series': '产品系列',
            'type-code': '类型代码',
            'door-direction': '开门方向',
            'config-code': '配置代码',
            'remarks': '备注',
            'product-width': '宽度',
            'product-height': '高度',
            'product-depth': '深度'
        };

        // 收集所有输入字段的值
        document.querySelectorAll('.correction-input').forEach(input => {
            const htmlFieldName = input.name || input.id;
            const chineseFieldName = fieldMapping[htmlFieldName] || htmlFieldName;
            const currentValue = input.value || '';
            const aiValue = input.getAttribute('data-ai-value') || '';

            // 🔧 关键修复：只存储字符串值，不存储对象
            corrections[chineseFieldName] = currentValue;

            console.log(`收集字段 ${chineseFieldName}: "${currentValue}"`);
        });

        return corrections;
    }
}

let enhancedReviewSystem = null;

document.addEventListener("DOMContentLoaded", function() {
    setTimeout(function() {
        const reviewId = window.reviewId || null;
        const csrfToken = window.csrfToken || "";
        
        if (reviewId && csrfToken && !enhancedReviewSystem) {
            console.log("Initializing Enhanced Review Submission System...");
            enhancedReviewSystem = new EnhancedReviewSubmissionSystem(reviewId, csrfToken);
            window.enhancedReviewSystem = enhancedReviewSystem;
        }
    }, 100);
});
