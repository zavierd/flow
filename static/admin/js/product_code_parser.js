/**
 * 产品编码解析系统 - 独立JavaScript文件
 * 解决Django模板中JavaScript代码不被包含的问题
 */

// 全局变量
let currentProductCode = null; // 不设置默认值，从页面动态获取

// 从页面中获取产品编码的函数
function getProductCodeFromPage() {
    // 尝试从页面中的多个位置获取产品编码

    // 1. 从产品编码显示区域获取
    const codeDisplayElement = document.querySelector('.code-display .code-value');
    if (codeDisplayElement) {
        const code = codeDisplayElement.textContent.trim();
        if (code && code !== '-') {
            return code;
        }
    }

    // 2. 从原始数据表格中获取
    const codeElements = document.querySelectorAll('code');
    for (let element of codeElements) {
        const text = element.textContent.trim();
        if (text.match(/^N-[A-Z]+\d+-\d{4}-[LR\/]+$/)) {
            return text;
        }
    }

    // 3. 从页面中查找包含产品编码的元素
    const allElements = document.querySelectorAll('*');
    for (let element of allElements) {
        if (element.children.length === 0) { // 只检查叶子节点
            const text = element.textContent.trim();
            if (text.match(/^N-[A-Z]+\d+-\d{4}-[LR\/]+$/)) {
                return text;
            }
        }
    }

    // 4. 如果都没找到，返回null
    return null;
}

// 产品编码解析函数
function parseProductCode(code) {
    if (!code) return null;
    
    console.log('解析产品编码:', code);
    
    // NOVO系列编码规则解析
    const novoPattern = /^N-([A-Z]+)(\d+)-(\d{4})-([LR\/]+)$/;
    const match = code.match(novoPattern);
    
    if (match) {
        const [, cabinetType, width, heightDepth, direction] = match;
        
        // 解析柜体类型
        const cabinetTypes = {
            'U': '底柜',
            'US': '带外抽屉底柜',
            'UC': '带内抽屉底柜',
            'H': '高柜',
            'HK': '电器柜'
        };
        
        // 解析高度和深度
        const height = heightDepth.substring(0, 2);
        const depth = heightDepth.substring(2, 4);
        
        // 解析开门方向
        const directions = {
            'L': '左开',
            'R': '右开',
            'L/R': '可选左右开'
        };
        
        const result = {
            brand: 'NOVO系列',
            cabinetType: cabinetTypes[cabinetType] || cabinetType,
            width: width + 'cm',
            height: height + 'cm',
            depth: depth + 'cm',
            direction: directions[direction] || direction,
            segments: [
                { label: '品牌系列', value: 'N-', description: 'NOVO系列标识' },
                { label: '柜体类型', value: cabinetType, description: cabinetTypes[cabinetType] || cabinetType },
                { label: '宽度', value: width, description: width + 'cm宽' },
                { label: '高度', value: height, description: height + 'cm高' },
                { label: '深度', value: depth, description: depth + 'cm深' },
                { label: '开门方向', value: direction, description: directions[direction] || direction }
            ]
        };
        
        console.log('解析结果:', result);
        return result;
    }
    
    console.warn('无法解析编码:', code);
    return null;
}

// 更新编码解析显示
function updateCodeParsing() {
    console.log('开始更新编码解析显示');

    // 动态获取产品编码
    currentProductCode = getProductCodeFromPage();
    const code = currentProductCode;
    console.log('当前产品编码:', code);

    const segmentsContainer = document.getElementById('code-segments');
    
    if (!segmentsContainer) {
        console.warn('编码分解容器未找到');
        return;
    }

    try {
        const parsed = parseProductCode(code);
        
        if (parsed) {
            // 更新分解段落
            var segmentsHtml = '<div class="code-segments-display">';
            for (var i = 0; i < parsed.segments.length; i++) {
                var segment = parsed.segments[i];
                if (i > 0) {
                    segmentsHtml += '<div class="segment-separator">-</div>';
                }
                segmentsHtml += '<div class="code-segment">' +
                    '<div class="segment-value">' + segment.value + '</div>' +
                    '<div class="segment-label">' + segment.label + '</div>' +
                    '</div>';
            }
            segmentsHtml += '</div>';
            segmentsContainer.innerHTML = segmentsHtml;
            
            // 更新解析结果表格
            const brandEl = document.getElementById('parsed-brand');
            const cabinetEl = document.getElementById('parsed-cabinet-type');
            const widthEl = document.getElementById('parsed-width');
            const heightEl = document.getElementById('parsed-height');
            const depthEl = document.getElementById('parsed-depth');
            const directionEl = document.getElementById('parsed-direction');
            
            if (brandEl) brandEl.textContent = parsed.brand;
            if (cabinetEl) cabinetEl.textContent = parsed.cabinetType;
            if (widthEl) widthEl.textContent = parsed.width;
            if (heightEl) heightEl.textContent = parsed.height;
            if (depthEl) depthEl.textContent = parsed.depth;
            if (directionEl) directionEl.textContent = parsed.direction;

            console.log('编码解析成功完成');

        } else {
            segmentsContainer.innerHTML =
                '<div class="parsing-error">' +
                    '<i class="fas fa-exclamation-triangle" style="color: #E6A23C;"></i>' +
                    '无法解析此编码格式' +
                '</div>';
            console.warn('无法解析编码:', code);
        }
        
    } catch (error) {
        console.error('编码解析出错:', error);
        segmentsContainer.innerHTML =
            '<div class="parsing-error">' +
                '<i class="fas fa-exclamation-triangle" style="color: #E6A23C;"></i>' +
                '解析出错，请重试' +
            '</div>';
    }
}

// 重新解析按钮功能
function reParseCode() {
    console.log('重新解析编码');
    
    const segmentsContainer = document.getElementById('code-segments');
    if (segmentsContainer) {
        segmentsContainer.innerHTML = 
            '<div class="segment-loading">' +
                '<i class="fas fa-spinner fa-spin"></i> 正在重新解析编码结构...' +
            '</div>';
        
        setTimeout(updateCodeParsing, 1500);
    }
}

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    console.log('产品编码解析系统已加载，开始初始化...');

    // 延迟执行，确保DOM完全加载
    setTimeout(function() {
        // 获取当前产品编码
        currentProductCode = getProductCodeFromPage();
        console.log('检测到的产品编码:', currentProductCode);

        // 执行解析
        updateCodeParsing();
        console.log('✅ 产品编码解析系统初始化完成！');
    }, 1000); // 增加延迟时间，确保页面完全加载
});

console.log('产品编码解析器脚本已加载');
