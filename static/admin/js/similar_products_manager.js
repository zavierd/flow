/**
 * 相似产品管理器
 * 处理相似产品的显示、选择和批量处理逻辑
 */
class SimilarProductsManager {
    constructor() {
        this.selectedProductIds = new Set();
        this.allProducts = [];
        this.reviewId = this.extractReviewId();
        
        this.initializeElements();
        this.bindEvents();
        this.loadSimilarProducts();
    }
    
    extractReviewId() {
        const currentUrl = window.location.href;
        const reviewIdMatch = currentUrl.match(/\/(\d+)\/change\//);
        return reviewIdMatch ? reviewIdMatch[1] : null;
    }
    
    initializeElements() {
        this.elements = {
            section: document.getElementById('similar-products-section'),
            loading: document.getElementById('similar-products-loading'),
            container: document.getElementById('similar-products-container'),
            error: document.getElementById('similar-products-error'),
            list: document.getElementById('similar-products-list'),
            selectAll: document.getElementById('select-all-similar'),
            deselectAll: document.getElementById('deselect-all-similar'),
            selectHighSimilarity: document.getElementById('select-high-similarity'),
            selectionSummary: document.getElementById('selection-summary')
        };
    }
    
    bindEvents() {
        if (this.elements.selectAll) {
            this.elements.selectAll.addEventListener('click', () => this.selectAll());
        }
        
        if (this.elements.deselectAll) {
            this.elements.deselectAll.addEventListener('click', () => this.deselectAll());
        }
        
        if (this.elements.selectHighSimilarity) {
            this.elements.selectHighSimilarity.addEventListener('click', () => this.selectHighSimilarity());
        }
    }
    
    async loadSimilarProducts() {
        if (!this.reviewId) {
            console.error('无法获取审核ID');
            this.showError('无法获取审核ID');
            return;
        }
        
        this.showLoading();
        
        try {
            const response = await fetch(`/admin/products/reviewqueue/${this.reviewId}/similar_products/`, {
                method: 'GET',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            });
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const data = await response.json();
            
            if (data.success) {
                this.allProducts = data.similar_products;
                this.renderSimilarProducts(data);
                this.initializeDefaultSelections();
                this.showContainer();
            } else {
                this.showError(data.error || '加载相似产品失败');
            }
            
        } catch (error) {
            console.error('加载相似产品失败:', error);
            this.showError('网络错误，请稍后重试');
        }
    }
    
    renderSimilarProducts(data) {
        if (!data.similar_products || data.similar_products.length === 0) {
            this.elements.list.innerHTML = '<p class="no-similar-products">未找到相似产品</p>';
            return;
        }
        
        const productsHtml = data.similar_products.map(product => this.createProductItemHtml(product)).join('');
        this.elements.list.innerHTML = productsHtml;
        
        // 绑定复选框事件
        this.bindProductCheckboxes();
    }
    
    createProductItemHtml(product) {
        const similarityPercentage = (product.similarity_score * 100).toFixed(1);
        const isHighSimilarity = product.similarity_score >= 0.8;
        const defaultChecked = product.default_selected ? 'checked' : '';
        
        return `
            <div class="similar-product-item ${isHighSimilarity ? 'high-similarity' : ''}" data-product-id="${product.review_id}">
                <div class="similar-product-header">
                    <input type="checkbox" 
                           class="similarity-checkbox" 
                           data-review-id="${product.review_id}"
                           ${defaultChecked}>
                    <span class="product-code">${product.product_code}</span>
                    <span class="similarity-score ${isHighSimilarity ? 'high' : ''}">${similarityPercentage}%</span>
                </div>
                <div class="product-description">${product.description}</div>
                <div class="product-details">
                    <span>行号: ${product.row_number}</span>
                    <span>状态: ${product.status_display}</span>
                </div>
            </div>
        `;
    }
    
    bindProductCheckboxes() {
        const checkboxes = this.elements.list.querySelectorAll('.similarity-checkbox');
        checkboxes.forEach(checkbox => {
            checkbox.addEventListener('change', (e) => {
                const reviewId = parseInt(e.target.dataset.reviewId);
                const productItem = e.target.closest('.similar-product-item');
                
                if (e.target.checked) {
                    this.selectedProductIds.add(reviewId);
                    productItem.classList.add('selected');
                } else {
                    this.selectedProductIds.delete(reviewId);
                    productItem.classList.remove('selected');
                }
                
                this.updateSelectionSummary();
            });
        });
    }
    
    initializeDefaultSelections() {
        // 初始化默认选中的产品
        const defaultSelectedCheckboxes = this.elements.list.querySelectorAll('.similarity-checkbox:checked');
        defaultSelectedCheckboxes.forEach(checkbox => {
            const reviewId = parseInt(checkbox.dataset.reviewId);
            this.selectedProductIds.add(reviewId);
            checkbox.closest('.similar-product-item').classList.add('selected');
        });
        
        this.updateSelectionSummary();
    }
    
    selectAll() {
        const checkboxes = this.elements.list.querySelectorAll('.similarity-checkbox');
        checkboxes.forEach(checkbox => {
            checkbox.checked = true;
            const reviewId = parseInt(checkbox.dataset.reviewId);
            this.selectedProductIds.add(reviewId);
            checkbox.closest('.similar-product-item').classList.add('selected');
        });
        this.updateSelectionSummary();
    }
    
    deselectAll() {
        const checkboxes = this.elements.list.querySelectorAll('.similarity-checkbox');
        checkboxes.forEach(checkbox => {
            checkbox.checked = false;
            const reviewId = parseInt(checkbox.dataset.reviewId);
            this.selectedProductIds.delete(reviewId);
            checkbox.closest('.similar-product-item').classList.remove('selected');
        });
        this.updateSelectionSummary();
    }
    
    selectHighSimilarity() {
        const checkboxes = this.elements.list.querySelectorAll('.similarity-checkbox');
        checkboxes.forEach(checkbox => {
            const productItem = checkbox.closest('.similar-product-item');
            const isHighSimilarity = productItem.classList.contains('high-similarity');
            const reviewId = parseInt(checkbox.dataset.reviewId);
            
            if (isHighSimilarity) {
                checkbox.checked = true;
                this.selectedProductIds.add(reviewId);
                productItem.classList.add('selected');
            } else {
                checkbox.checked = false;
                this.selectedProductIds.delete(reviewId);
                productItem.classList.remove('selected');
            }
        });
        this.updateSelectionSummary();
    }
    
    updateSelectionSummary() {
        const totalProducts = this.allProducts.length;
        const selectedCount = this.selectedProductIds.size;
        
        if (this.elements.selectionSummary) {
            this.elements.selectionSummary.textContent = `已选择 ${selectedCount} / ${totalProducts} 个产品`;
        }
    }
    
    getSelectedProductIds() {
        return Array.from(this.selectedProductIds);
    }
    
    showLoading() {
        this.elements.loading.style.display = 'block';
        this.elements.container.style.display = 'none';
        this.elements.error.style.display = 'none';
    }
    
    showContainer() {
        this.elements.loading.style.display = 'none';
        this.elements.container.style.display = 'block';
        this.elements.error.style.display = 'none';
    }
    
    showError(message) {
        this.elements.loading.style.display = 'none';
        this.elements.container.style.display = 'none';
        this.elements.error.style.display = 'block';
        
        const errorP = this.elements.error.querySelector('p');
        if (errorP) {
            errorP.textContent = message;
        }
    }
    
    getCSRFToken() {
        return document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
    }
}

// 全局实例，供其他脚本使用
let similarProductsManager = null;

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    // 检查是否在审核页面
    if (document.getElementById('similar-products-section')) {
        similarProductsManager = new SimilarProductsManager();
        
        // 将实例暴露到全局作用域供其他脚本使用
        window.similarProductsManager = similarProductsManager;
    }
});