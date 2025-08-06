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
    
    async loadSimilarProducts() {
        try {
            console.log("🔄 开始加载相似产品...", this.reviewId);
            const response = await fetch(`/admin/products/reviewqueue/${this.reviewId}/similar_products/`);
            console.log("📡 API响应状态:", response.status, response.ok);

            if (response.ok) {
                const result = await response.json();
                console.log("📊 API返回数据:", result);

                if (result.success) {
                    this.similarProducts = result.similar_products || [];
                    console.log("✅ 相似产品加载成功:", this.similarProducts.length, "个产品");
                    this.updateSimilarCount();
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
