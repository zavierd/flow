/**
 * 审核提交功能 - 独立JavaScript文件
 * 按照Django Admin标准规范实现
 */

// 提交最终审核结果 - 按照Django Admin标准实现
function submitFinalReview() {
    console.log('🚀 submitFinalReview 被调用');
    
    // 获取review ID - 从页面元素中动态获取
    const reviewIdElement = document.querySelector('[data-review-id]');
    const reviewId = reviewIdElement ? reviewIdElement.getAttribute('data-review-id') : null;
    
    if (!reviewId) {
        alert('无法获取审核ID');
        return;
    }
    
    // 获取CSRF token
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
    if (!csrfToken) {
        alert('无法获取CSRF token');
        return;
    }
    
    // 收集纠正数据 - 使用中文字段名
    const correctedData = {};
    
    // 手动收集可见的字段值
    const productNameInput = document.querySelector('input[placeholder*="产品名称"], input[name*="name"]');
    if (productNameInput && productNameInput.value) {
        correctedData['产品名称'] = productNameInput.value;
        console.log(`收集产品名称: ${productNameInput.value}`);
    }
    
    const productCodeInput = document.querySelector('input[placeholder*="产品编码"], input[name*="code"]');
    if (productCodeInput && productCodeInput.value) {
        correctedData['产品编码'] = productCodeInput.value;
        console.log(`收集产品编码: ${productCodeInput.value}`);
    }
    
    const seriesInput = document.querySelector('input[placeholder*="产品系列"], input[name*="series"]');
    if (seriesInput && seriesInput.value) {
        correctedData['产品系列'] = seriesInput.value;
        console.log(`收集产品系列: ${seriesInput.value}`);
    }
    
    const typeCodeInput = document.querySelector('input[placeholder*="类型代码"], input[name*="type"]');
    if (typeCodeInput && typeCodeInput.value) {
        correctedData['类型代码'] = typeCodeInput.value;
        console.log(`收集类型代码: ${typeCodeInput.value}`);
    }
    
    const remarksInput = document.querySelector('input[placeholder*="备注"], textarea[placeholder*="备注"]');
    if (remarksInput && remarksInput.value) {
        correctedData['备注'] = remarksInput.value;
        console.log(`收集备注: ${remarksInput.value}`);
    }
    
    // 收集尺寸信息
    const widthInput = document.querySelector('input[type="number"][placeholder*="宽度"], input[type="number"][name*="width"]');
    if (widthInput && widthInput.value) {
        correctedData['宽度'] = widthInput.value;
        console.log(`收集宽度: ${widthInput.value}`);
    }
    
    const heightInput = document.querySelector('input[type="number"][placeholder*="高度"], input[type="number"][name*="height"]');
    if (heightInput && heightInput.value) {
        correctedData['高度'] = heightInput.value;
        console.log(`收集高度: ${heightInput.value}`);
    }
    
    const depthInput = document.querySelector('input[type="number"][placeholder*="深度"], input[type="number"][name*="depth"]');
    if (depthInput && depthInput.value) {
        correctedData['深度'] = depthInput.value;
        console.log(`收集深度: ${depthInput.value}`);
    }
    
    // 收集开门方向
    const doorSelect = document.querySelector('select[name*="door"], select option:checked');
    if (doorSelect && doorSelect.value && doorSelect.value !== '请选择开门方向') {
        correctedData['开门方向'] = doorSelect.value;
        console.log(`收集开门方向: ${doorSelect.value}`);
    }
    
    console.log('最终收集到的纠正数据:', correctedData);
    
    // 确认提交
    if (confirm('确定要提交审核结果吗？')) {
        // 使用修复后的数据格式 - 直接发送中文字段名
        const formData = new URLSearchParams();
        formData.append('action', 'submit_review');
        formData.append('batch_strategy', 'auto');
        
        // 添加纠正数据 - 使用中文字段名
        for (const [key, value] of Object.entries(correctedData)) {
            formData.append(key, value);
        }
        
        console.log('发送的表单数据:', Object.fromEntries(formData));
        
        // 提交数据
        fetch(window.location.href, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
                'X-CSRFToken': csrfToken
            },
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            console.log('服务器响应:', data);
            if (data.success) {
                let message = '审核提交成功！';
                if (data.storage_result) {
                    message += `\n产品创建结果:`;
                    message += `\nSPU ID: ${data.spu_id || 'N/A'}`;
                    message += `\nSKU ID: ${data.sku_id || 'N/A'}`;
                    message += `\nSPU创建: ${data.spu_created ? '成功' : '已存在'}`;
                    message += `\nSKU创建: ${data.sku_created ? '成功' : '已存在'}`;
                }
                alert(message);
                window.location.href = '/admin/products/reviewqueue/';
            } else {
                alert('提交失败: ' + (data.error || '未知错误'));
            }
        })
        .catch(error => {
            console.error('提交错误:', error);
            alert('提交失败，请重试');
        });
    }
}

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    console.log('✅ 审核提交功能已加载');
});

console.log('✅ review_submission.js 文件已加载');
