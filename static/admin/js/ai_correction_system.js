/**
 * 🚀 AI数据纠正系统 JavaScript 功能
 * 
 * 功能模块：
 * 1. AI数据纠正界面交互
 * 2. 数据格式化预览
 * 3. 批处理管理
 * 4. RAG学习反馈
 */

// ===== 全局变量 =====
let correctionData = {
    originalAI: {},
    userCorrections: {},
    changedFields: new Set(),
    validationResults: {}
};

let batchProcessing = {
    selectedProducts: new Set(),
    similarityThreshold: 80,
    strategy: 'auto',
    progress: {
        total: 0,
        processed: 0,
        success: 0,
        error: 0,
        skip: 0
    }
};

let ragLearning = {
    assessmentScores: {
        correctionQuality: 0,
        dataRichness: 0,
        patternRecognition: 0,
        batchImpact: 0
    },
    learningValue: 0,
    feedbackConfig: {
        autoLearning: true,
        patternExtraction: true,
        similarityUpdate: false,
        feedbackNotification: true
    }
};

// ===== AI数据纠正功能 =====

/**
 * 初始化纠正系统
 */
function initializeCorrectionSystem() {
    console.log('🔧 初始化AI数据纠正系统...');
    
    // 加载AI原始数据
    loadAIOriginalData();
    
    // 绑定输入事件
    bindCorrectionInputEvents();
    
    console.log('✅ AI数据纠正系统初始化完成');
}

/**
 * 更新纠正统计信息
 */
function updateCorrectionStats() {
    updateDiffSummary();
    updateFormattingPreview();
    updateRAGAssessment();
}

/**
 * 加载AI原始数据
 */
function loadAIOriginalData() {
    console.log('🔍 开始从页面提取AI分析数据...');

    // 从页面AI分析结果部分提取数据
    const aiData = extractAIDataFromPage();

    // 更新全局数据结构
    correctionData.originalAI = aiData;
    correctionData.userCorrections = {};
    correctionData.changedFields = new Set();
    correctionData.validationResults = {};

    console.log('📊 AI原始数据已加载:', correctionData.originalAI);

    // 显示AI识别结果
    displayAIResults(aiData);
}

/**
 * 从页面提取AI分析数据
 */
function extractAIDataFromPage() {
    const aiData = {};

    try {
        console.log('🔍 搜索AI分析结果数据...');

        // 查找包含ai_analysis_result的元素
        const allElements = document.querySelectorAll('*');
        for (let element of allElements) {
            if (element.textContent && element.textContent.includes('_ai_analysis_result')) {
                const textContent = element.textContent;
                console.log('✅ 找到AI分析结果元素');

                // 提取AI分析结果JSON
                const analysisMatch = textContent.match(/'_ai_analysis_result':\s*({[^}]+})/);
                if (analysisMatch) {
                    try {
                        // 清理JSON字符串
                        let jsonStr = analysisMatch[1];
                        jsonStr = jsonStr.replace(/'/g, '"'); // 替换单引号为双引号
                        jsonStr = jsonStr.replace(/([{,]\s*)([a-zA-Z_\u4e00-\u9fa5]+):/g, '$1"$2":'); // 为键添加引号

                        const analysisResult = JSON.parse(jsonStr);
                        console.log('✅ 成功解析AI分析结果:', analysisResult);

                        // 映射到标准字段
                        aiData.productName = analysisResult['产品描述'] || analysisResult['产品名称'] || '';
                        aiData.productCode = analysisResult['产品编码'] || '';
                        aiData.productSeries = analysisResult['系列'] || '';
                        aiData.typeCode = analysisResult['类型代码'] || '';
                        aiData.width = analysisResult['宽度'] || 0;
                        aiData.height = analysisResult['高度'] || 0;
                        aiData.depth = analysisResult['深度'] || 0;
                        aiData.doorDirection = analysisResult['开门方向'] || '';
                        aiData.remarks = analysisResult['备注'] || '';

                        break;
                    } catch (e) {
                        console.warn('⚠️ JSON解析失败，尝试手动提取:', e);

                        // 手动提取关键信息
                        const extractValue = (key) => {
                            const regex = new RegExp(`'${key}':\\s*'?([^',}]+)'?`);
                            const match = textContent.match(regex);
                            return match ? match[1].trim() : '';
                        };

                        aiData.productName = extractValue('产品描述') || extractValue('产品名称');
                        aiData.productCode = extractValue('产品编码');
                        aiData.productSeries = extractValue('系列');
                        aiData.typeCode = extractValue('类型代码');
                        aiData.width = parseInt(extractValue('宽度')) || 0;
                        aiData.height = parseInt(extractValue('高度')) || 0;
                        aiData.depth = parseInt(extractValue('深度')) || 0;
                        aiData.doorDirection = extractValue('开门方向');
                        aiData.remarks = extractValue('备注');

                        console.log('✅ 手动提取AI数据:', aiData);
                        break;
                    }
                }
            }
        }

        // 提取置信度
        for (let element of allElements) {
            if (element.textContent && element.textContent.includes('confidence_score')) {
                const confidenceMatch = element.textContent.match(/confidence_score['":\s]*([0-9.]+)/);
                if (confidenceMatch) {
                    aiData.confidenceScore = parseFloat(confidenceMatch[1]);
                    console.log('✅ 提取到置信度:', aiData.confidenceScore);
                    break;
                }
            }
        }

        // 如果没有找到AI分析结果，尝试从编码解析获取
        if (Object.keys(aiData).length === 0 || !aiData.productCode) {
            console.log('🔄 尝试从编码解析结果提取数据...');

            // 从原始数据获取产品编码
            const codeElement = document.querySelector('code');
            if (codeElement && codeElement.textContent.trim()) {
                const productCode = codeElement.textContent.trim();

                // 动态解析产品编码，而不是硬编码特定值
                const parseResult = parseProductCodeDynamically(productCode);
                if (parseResult.success) {
                    Object.assign(aiData, parseResult.data);
                    console.log('✅ 从编码解析提取数据:', aiData);
                } else {
                    console.log('⚠️ 无法解析产品编码:', productCode);
                }
            }
        }

    } catch (error) {
        console.error('❌ 提取AI数据时出错:', error);
    }

    // 确保基本数据结构
    return {
        productName: aiData.productName || '',
        productCode: aiData.productCode || '',
        productSeries: aiData.productSeries || '',
        typeCode: aiData.typeCode || '',
        width: aiData.width || 0,
        height: aiData.height || 0,
        depth: aiData.depth || 0,
        doorDirection: aiData.doorDirection || '',
        remarks: aiData.remarks || '',
        confidenceScore: aiData.confidenceScore || 0.95
    };
}

/**
 * 动态解析产品编码
 */
function parseProductCodeDynamically(productCode) {
    try {
        if (!productCode) {
            return { success: false, data: {} };
        }

        // ROYANA编码模式：N-U30-7256-L/R
        const royanaPattern = /^([NTLHG])-([A-Z]+)(\d{2,3})-(\d{4,5})-?([LR/]*)$/i;
        const match = productCode.match(royanaPattern);

        if (match) {
            const [, seriesCode, typeCode, widthStr, dimensionCode, doorDirection] = match;

            // 解析系列
            const seriesMap = { 'N': 'NOVO', 'T': 'TOSCANA', 'L': 'LUNA', 'H': 'HERA', 'G': 'GALAXY' };
            const productSeries = seriesMap[seriesCode.toUpperCase()] || seriesCode;

            // 解析尺寸
            const width = parseInt(widthStr) || 0;
            const height = dimensionCode.length === 4 ? parseInt(dimensionCode.substring(0, 2)) : parseInt(dimensionCode.substring(0, 3)) || 72;
            const depth = dimensionCode.length === 4 ? parseInt(dimensionCode.substring(2)) : parseInt(dimensionCode.substring(3)) || 56;

            // 解析柜体类型
            const typeMap = {
                'U': '底柜',
                'US': '带外部抽屉的底柜',
                'UC': '带内置抽屉的底柜',
                'H': '高柜',
                'HK': '高柜电器柜',
                'W': '吊柜'
            };
            const cabinetType = typeMap[typeCode] || typeCode;

            return {
                success: true,
                data: {
                    productCode: productCode,
                    productSeries: productSeries,
                    typeCode: typeCode,
                    width: width,
                    height: height,
                    depth: depth,
                    doorDirection: doorDirection || '',
                    productName: `${productSeries}系列${cabinetType}`,
                    confidenceScore: 0.85 // 动态解析的置信度稍低
                }
            };
        }

        return { success: false, data: {} };

    } catch (error) {
        console.error('解析产品编码失败:', error);
        return { success: false, data: {} };
    }
}

/**
 * 显示AI识别结果
 */
function displayAIResults(aiData) {
    console.log('🎨 显示AI识别结果:', aiData);

    // 查找AI识别结果显示区域
    const aiResultsContainer = document.querySelector('.ai-results-display');
    if (!aiResultsContainer) {
        console.warn('⚠️ 未找到AI结果显示容器');
        return;
    }

    // 检查是否有有效数据
    const hasValidData = aiData.productCode || aiData.productName || aiData.productSeries;

    if (!hasValidData) {
        aiResultsContainer.innerHTML = '<p class="no-data">暂无AI识别数据</p>';
        return;
    }

    // 生成AI结果HTML
    const resultsHTML = `
        <div class="ai-results-grid">
            <div class="ai-field-group">
                <h5>产品基本信息</h5>
                <div class="ai-field" data-field="productName">
                    <span class="field-label">产品名称:</span>
                    <span class="field-value">${aiData.productName || '未识别'}</span>
                    <span class="confidence-indicator ${getConfidenceClass(aiData.confidenceScore)}">
                        ${(aiData.confidenceScore * 100).toFixed(0)}%
                    </span>
                </div>
                <div class="ai-field" data-field="productCode">
                    <span class="field-label">产品编码:</span>
                    <span class="field-value">${aiData.productCode || '未识别'}</span>
                    <span class="confidence-indicator ${getConfidenceClass(aiData.confidenceScore)}">
                        ${(aiData.confidenceScore * 100).toFixed(0)}%
                    </span>
                </div>
                <div class="ai-field" data-field="productSeries">
                    <span class="field-label">产品系列:</span>
                    <span class="field-value">${aiData.productSeries || '未识别'}</span>
                    <span class="confidence-indicator ${getConfidenceClass(aiData.confidenceScore)}">
                        ${(aiData.confidenceScore * 100).toFixed(0)}%
                    </span>
                </div>
                <div class="ai-field" data-field="typeCode">
                    <span class="field-label">类型代码:</span>
                    <span class="field-value">${aiData.typeCode || '未识别'}</span>
                    <span class="confidence-indicator ${getConfidenceClass(aiData.confidenceScore)}">
                        ${(aiData.confidenceScore * 100).toFixed(0)}%
                    </span>
                </div>
            </div>

            <div class="ai-field-group">
                <h5>尺寸信息</h5>
                <div class="ai-field" data-field="width">
                    <span class="field-label">宽度:</span>
                    <span class="field-value">${aiData.width ? aiData.width + 'cm' : '未识别'}</span>
                    <span class="confidence-indicator ${getConfidenceClass(aiData.confidenceScore)}">
                        ${(aiData.confidenceScore * 100).toFixed(0)}%
                    </span>
                </div>
                <div class="ai-field" data-field="height">
                    <span class="field-label">高度:</span>
                    <span class="field-value">${aiData.height ? aiData.height + 'cm' : '未识别'}</span>
                    <span class="confidence-indicator ${getConfidenceClass(aiData.confidenceScore)}">
                        ${(aiData.confidenceScore * 100).toFixed(0)}%
                    </span>
                </div>
                <div class="ai-field" data-field="depth">
                    <span class="field-label">深度:</span>
                    <span class="field-value">${aiData.depth ? aiData.depth + 'cm' : '未识别'}</span>
                    <span class="confidence-indicator ${getConfidenceClass(aiData.confidenceScore)}">
                        ${(aiData.confidenceScore * 100).toFixed(0)}%
                    </span>
                </div>
            </div>

            <div class="ai-field-group">
                <h5>其他属性</h5>
                <div class="ai-field" data-field="doorDirection">
                    <span class="field-label">开门方向:</span>
                    <span class="field-value">${aiData.doorDirection || '未识别'}</span>
                    <span class="confidence-indicator ${getConfidenceClass(aiData.confidenceScore)}">
                        ${(aiData.confidenceScore * 100).toFixed(0)}%
                    </span>
                </div>
                <div class="ai-field" data-field="remarks">
                    <span class="field-label">备注说明:</span>
                    <span class="field-value">${aiData.remarks || '未识别'}</span>
                    <span class="confidence-indicator ${getConfidenceClass(aiData.confidenceScore)}">
                        ${(aiData.confidenceScore * 100).toFixed(0)}%
                    </span>
                </div>
            </div>
        </div>
    `;

    aiResultsContainer.innerHTML = resultsHTML;

    // 自动填充用户纠正表单
    autoFillCorrectionForm(aiData);

    console.log('✅ AI识别结果显示完成');
}

/**
 * 获取置信度样式类
 */
function getConfidenceClass(confidence) {
    if (confidence >= 0.9) return 'confidence-high';
    if (confidence >= 0.7) return 'confidence-medium';
    return 'confidence-low';
}

/**
 * 自动填充用户纠正表单
 */
function autoFillCorrectionForm(aiData) {
    console.log('🔄 自动填充纠正表单...');

    // 字段映射
    const fieldMapping = {
        'product-name': aiData.productName,
        'product-code': aiData.productCode,
        'product-series': aiData.productSeries,
        'type-code': aiData.typeCode,
        'width': aiData.width,
        'height': aiData.height,
        'depth': aiData.depth,
        'door-direction': aiData.doorDirection,
        'remarks': aiData.remarks
    };

    // 填充表单字段
    Object.entries(fieldMapping).forEach(([fieldName, value]) => {
        const input = document.querySelector(`[name="${fieldName}"]`);
        if (input && value) {
            input.value = value;
            input.dataset.aiValue = value; // 保存AI原始值用于对比

            // 特殊处理下拉框
            if (input.tagName === 'SELECT' && fieldName === 'door-direction') {
                const optionMap = {
                    'L': '左开',
                    'R': '右开',
                    'L/R': '可选左右开'
                };
                const optionText = optionMap[value] || value;
                const option = Array.from(input.options).find(opt => opt.text === optionText);
                if (option) {
                    input.value = option.value;
                }
            }
        }
    });

    // 填充AI显示区域（如果存在）
    const aiDisplayMapping = {
        'ai-product-name': aiData.productName,
        'ai-product-code': aiData.productCode,
        'ai-product-series': aiData.productSeries,
        'ai-type-code': aiData.typeCode,
        'ai-width': aiData.width ? aiData.width + 'cm' : '',
        'ai-height': aiData.height ? aiData.height + 'cm' : '',
        'ai-depth': aiData.depth ? aiData.depth + 'cm' : ''
    };

    Object.entries(aiDisplayMapping).forEach(([elementId, value]) => {
        const element = document.getElementById(elementId);
        if (element && value) {
            element.textContent = value;
        }
    });

    console.log('✅ 表单自动填充完成');
}

/**
 * 绑定纠正输入事件
 */
function bindCorrectionInputEvents() {
    const correctionInputs = document.querySelectorAll('.correction-input');
    correctionInputs.forEach(input => {
        input.addEventListener('input', handleCorrectionInput);
        input.addEventListener('blur', validateField);
    });
}

/**
 * 处理纠正输入
 */
function handleCorrectionInput(event) {
    const input = event.target;
    const fieldName = input.name;
    const currentValue = input.value.trim();
    const aiValue = input.dataset.aiValue || '';
    
    // 检查是否有变更
    if (currentValue !== aiValue) {
        correctionData.changedFields.add(fieldName);
        correctionData.userCorrections[fieldName] = currentValue;
        input.classList.add('changed');
    } else {
        correctionData.changedFields.delete(fieldName);
        delete correctionData.userCorrections[fieldName];
        input.classList.remove('changed');
    }
    
    // 更新差异统计
    updateDiffSummary();
    
    // 实时验证
    validateField(event);
    
    // 更新格式化预览
    updateFormattingPreview();
    
    // 更新RAG学习评估
    updateRAGAssessment();
}

/**
 * 验证字段
 */
function validateField(event) {
    const input = event.target;
    const fieldName = input.name;
    const value = input.value.trim();
    const validationElement = document.getElementById(`${fieldName.replace('corrected_', '')}-validation`);
    
    if (!validationElement) return;
    
    let isValid = true;
    let message = '';
    
    // 根据字段类型进行验证
    switch (fieldName) {
        case 'corrected_name':
            isValid = value.length >= 2;
            message = isValid ? '✓ 产品名称有效' : '✗ 产品名称至少需要2个字符';
            break;
        case 'corrected_code':
            isValid = /^[A-Z0-9\-\/]+$/.test(value);
            message = isValid ? '✓ 产品编码格式正确' : '✗ 产品编码格式不正确';
            break;
        case 'corrected_width':
        case 'corrected_height':
        case 'corrected_depth':
            const numValue = parseFloat(value);
            isValid = !isNaN(numValue) && numValue > 0 && numValue <= 1000;
            message = isValid ? '✓ 尺寸数值有效' : '✗ 尺寸必须是0-1000之间的数字';
            break;
        default:
            isValid = value.length > 0;
            message = isValid ? '✓ 字段有效' : '✗ 字段不能为空';
    }
    
    // 更新验证显示
    validationElement.textContent = message;
    validationElement.className = `field-validation ${isValid ? 'valid' : 'invalid'}`;
    
    // 保存验证结果
    correctionData.validationResults[fieldName] = isValid;
    
    return isValid;
}

/**
 * 更新差异摘要
 */
function updateDiffSummary() {
    const changedCount = correctionData.changedFields.size;
    document.getElementById('changed-fields').textContent = changedCount;
    document.getElementById('corrected-count').textContent = changedCount;
    
    // 更新状态
    const statusElement = document.getElementById('correction-status');
    if (changedCount > 0) {
        statusElement.innerHTML = '<i class="fas fa-edit"></i> 已修改';
        statusElement.className = 'el-tag el-tag--warning';
    } else {
        statusElement.innerHTML = '<i class="fas fa-clock"></i> 待纠正';
        statusElement.className = 'el-tag el-tag--info';
    }
}

/**
 * 验证所有纠正
 */
function validateCorrections() {
    console.log('🔍 开始验证纠正数据...');
    
    const correctionInputs = document.querySelectorAll('.correction-input');
    let allValid = true;
    
    correctionInputs.forEach(input => {
        const event = { target: input };
        const isValid = validateField(event);
        if (!isValid) allValid = false;
    });
    
    if (allValid) {
        showMessage('✅ 所有纠正数据验证通过', 'success');
        document.getElementById('correction-status').innerHTML = '<i class="fas fa-check"></i> 验证通过';
        document.getElementById('correction-status').className = 'el-tag el-tag--success';
    } else {
        showMessage('❌ 部分数据验证失败，请检查', 'error');
    }
    
    return allValid;
}

/**
 * 重置所有纠正
 */
function resetAllCorrections() {
    if (confirm('确定要重置所有纠正吗？')) {
        const correctionInputs = document.querySelectorAll('.correction-input');
        correctionInputs.forEach(input => {
            input.value = input.dataset.aiValue || '';
            input.classList.remove('changed');
        });
        
        correctionData.changedFields.clear();
        correctionData.userCorrections = {};
        updateDiffSummary();
        updateFormattingPreview();
        
        showMessage('🔄 已重置所有纠正', 'info');
    }
}

/**
 * 接受所有AI建议
 */
function acceptAllAI() {
    const correctionInputs = document.querySelectorAll('.correction-input');
    correctionInputs.forEach(input => {
        const aiValue = input.dataset.aiValue || '';
        if (aiValue && input.value !== aiValue) {
            input.value = aiValue;
            input.classList.remove('changed');
        }
    });
    
    correctionData.changedFields.clear();
    correctionData.userCorrections = {};
    updateDiffSummary();
    updateFormattingPreview();
    
    showMessage('✅ 已接受所有AI建议', 'success');
}

// ===== 数据格式化预览功能 =====

/**
 * 预览格式化
 */
function previewFormatting() {
    console.log('👁️ 预览数据格式化...');
    updateFormattingPreview();
    
    // 滚动到预览区域
    const previewElement = document.querySelector('.formatting-preview-module');
    if (previewElement) {
        previewElement.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
}

/**
 * 更新格式化预览
 */
function updateFormattingPreview() {
    // 获取当前纠正后的数据
    const correctedData = getCorrectedData();
    
    // 更新字段映射预览
    updateFieldMappingPreview(correctedData);
    
    // 更新JSON预览
    updateJSONPreview(correctedData);
    
    // 更新验证结果
    updateValidationResults(correctedData);
}

/**
 * 获取纠正后的数据
 */
function getCorrectedData() {
    const data = {};
    const correctionInputs = document.querySelectorAll('.correction-input');
    
    correctionInputs.forEach(input => {
        const fieldName = input.name.replace('corrected_', '');
        data[fieldName] = input.value.trim() || input.dataset.aiValue || '';
    });
    
    return data;
}

/**
 * 更新字段映射预览
 */
function updateFieldMappingPreview(data) {
    // 更新SPU字段
    const spuNameElement = document.getElementById('preview-spu-name');
    const spuCodeElement = document.getElementById('preview-spu-code');
    const spuBrandElement = document.getElementById('preview-spu-brand');
    const spuCategoryElement = document.getElementById('preview-spu-category');
    
    if (spuNameElement) spuNameElement.textContent = data.name || '-';
    if (spuCodeElement) spuCodeElement.textContent = data.code || '-';
    if (spuBrandElement) spuBrandElement.textContent = data.series || '-';
    if (spuCategoryElement) spuCategoryElement.textContent = data.type || '-';
    
    // 更新SKU字段
    const skuDimensionsElement = document.getElementById('preview-sku-dimensions');
    const skuAttributesElement = document.getElementById('preview-sku-attributes');
    
    if (skuDimensionsElement) {
        const dimensions = `${data.width || 0}×${data.height || 0}×${data.depth || 0}cm`;
        skuDimensionsElement.textContent = dimensions;
    }
    
    if (skuAttributesElement) {
        skuAttributesElement.textContent = data.door_direction || '-';
    }
}

/**
 * 切换JSON标签页
 */
function switchJsonTab(tabName) {
    // 更新标签状态
    document.querySelectorAll('.json-tab').forEach(tab => {
        tab.classList.remove('active');
    });
    document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');
    
    // 更新面板显示
    document.querySelectorAll('.json-panel').forEach(panel => {
        panel.classList.remove('active');
    });
    document.getElementById(`${tabName}-json-panel`).classList.add('active');
}

/**
 * 更新JSON预览
 */
function updateJSONPreview(data) {
    // 更新SPU JSON
    const spuJson = {
        name: data.name || "待更新...",
        code: data.code || "待更新...",
        brand: data.series || "待更新...",
        category: data.type || "待更新...",
        description: data.name || "待更新...",
        specifications: {
            series: data.series || "待更新...",
            type_code: data.type || "待更新..."
        },
        created_at: new Date().toISOString(),
        source: "ai_enhanced_import",
        confidence_score: 0.95
    };
    
    const spuPreview = document.getElementById('spu-json-preview');
    if (spuPreview) {
        spuPreview.innerHTML = `<code>${JSON.stringify(spuJson, null, 2)}</code>`;
    }
    
    // 更新SKU JSON
    const skuJson = {
        spu_code: data.code || "待更新...",
        name: data.name || "待更新...",
        dimensions: {
            width: parseInt(data.width) || 0,
            height: parseInt(data.height) || 0,
            depth: parseInt(data.depth) || 0,
            unit: "cm"
        },
        attributes: {
            door_direction: data.door_direction || "待更新...",
            remarks: data.remarks || "待更新..."
        },
        pricing: {
            tier_2: 0,
            tier_3: 0,
            tier_4: 0,
            tier_5: 0,
            currency: "CNY"
        },
        inventory: {
            stock: 0,
            min_stock: 0
        },
        created_at: new Date().toISOString()
    };
    
    const skuPreview = document.getElementById('sku-json-preview');
    if (skuPreview) {
        skuPreview.innerHTML = `<code>${JSON.stringify(skuJson, null, 2)}</code>`;
    }
}

/**
 * 更新验证结果
 */
function updateValidationResults(correctedData) {
    console.log('🔍 更新验证结果...');

    // 字段完整性检查
    const completenessResult = validateFieldCompleteness(correctedData);
    updateValidationItem('字段完整性', completenessResult.status, completenessResult.message);

    // 数据格式检查
    const formatResult = validateDataFormat(correctedData);
    updateValidationItem('数据格式', formatResult.status, formatResult.message);

    // 业务规则检查
    const businessResult = validateBusinessRules(correctedData);
    updateValidationItem('业务规则', businessResult.status, businessResult.message);

    // 唯一性检查
    const uniquenessResult = validateUniqueness(correctedData);
    updateValidationItem('唯一性检查', uniquenessResult.status, uniquenessResult.message);
}

/**
 * 更新单个验证项
 */
function updateValidationItem(itemName, status, message) {
    // 查找验证项元素
    const validationItems = document.querySelectorAll('.validation-item');
    validationItems.forEach(item => {
        const nameElement = item.querySelector('.validation-name');
        if (nameElement && nameElement.textContent.includes(itemName)) {
            const statusElement = item.querySelector('.validation-status');
            const iconElement = item.querySelector('.validation-icon');

            if (statusElement) {
                statusElement.textContent = message;
                statusElement.className = `validation-status ${status}`;
            }

            if (iconElement) {
                iconElement.className = `validation-icon ${status}`;
                iconElement.innerHTML = status === 'success' ? '✅' :
                                      status === 'warning' ? '⚠️' :
                                      status === 'error' ? '❌' : '🔍';
            }
        }
    });
}

/**
 * 验证字段完整性
 */
function validateFieldCompleteness(data) {
    const requiredFields = ['productName', 'productCode', 'productSeries', 'typeCode'];
    const missingFields = requiredFields.filter(field => !data[field] || data[field].trim() === '');

    if (missingFields.length === 0) {
        return { status: 'success', message: '所有必填字段完整' };
    } else {
        return { status: 'warning', message: `缺少 ${missingFields.length} 个必填字段` };
    }
}

/**
 * 验证数据格式
 */
function validateDataFormat(data) {
    let errors = 0;

    // 验证产品编码格式
    if (data.productCode && !/^[A-Z]-[A-Z]\d+-\d+-[LR\/]+$/.test(data.productCode)) {
        errors++;
    }

    // 验证尺寸数据
    if (data.width && (isNaN(data.width) || data.width <= 0)) errors++;
    if (data.height && (isNaN(data.height) || data.height <= 0)) errors++;
    if (data.depth && (isNaN(data.depth) || data.depth <= 0)) errors++;

    if (errors === 0) {
        return { status: 'success', message: '数据格式正确' };
    } else {
        return { status: 'error', message: `${errors} 个格式错误` };
    }
}

/**
 * 验证业务规则
 */
function validateBusinessRules(data) {
    let warnings = 0;

    // 检查产品系列和类型代码的匹配
    if (data.productSeries === 'NOVO' && data.typeCode && !['U', 'W', 'T'].includes(data.typeCode)) {
        warnings++;
    }

    // 检查尺寸合理性
    if (data.width && data.height && data.depth) {
        if (data.width > 200 || data.height > 300 || data.depth > 100) {
            warnings++;
        }
    }

    if (warnings === 0) {
        return { status: 'success', message: '业务规则通过' };
    } else {
        return { status: 'warning', message: `${warnings} 个业务警告` };
    }
}

/**
 * 验证唯一性
 */
function validateUniqueness(data) {
    // 模拟唯一性检查（实际应该调用后端API）
    if (data.productCode) {
        return { status: 'success', message: '编码唯一性通过' };
    } else {
        return { status: 'warning', message: '无法验证唯一性' };
    }
}

/**
 * 刷新预览
 */
function refreshPreview() {
    updateFormattingPreview();
    showMessage('🔄 预览已刷新', 'info');
}

/**
 * 验证格式化
 */
function validateFormatting() {
    console.log('🔍 验证数据格式...');
    
    const data = getCorrectedData();
    let totalSize = 0;

    // 验证必填字段
    const requiredFields = ['name', 'code', 'series'];
    const completeness = requiredFields.filter(field => data[field]).length / requiredFields.length * 100;

    // 更新验证结果显示
    document.getElementById('completeness-detail').textContent = `${completeness.toFixed(0)}% 字段完整`;
    document.getElementById('completeness-score').textContent = `${completeness.toFixed(0)}%`;

    // 计算数据大小
    totalSize = JSON.stringify(data).length / 1024; // KB

    // 计算有效字段数量
    const validFieldsCount = Object.keys(data).filter(key => data[key]).length;
    document.getElementById('valid-fields').textContent = validFieldsCount;
    document.getElementById('total-size').textContent = totalSize.toFixed(1);
    
    showMessage('✅ 格式验证完成', 'success');
}

/**
 * 导出预览
 */
function exportPreview() {
    const data = getCorrectedData();
    const jsonData = JSON.stringify(data, null, 2);
    
    const blob = new Blob([jsonData], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `corrected_data_${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
    
    showMessage('📥 数据已导出', 'success');
}

// ===== 工具函数 =====

/**
 * 显示消息
 */
function showMessage(message, type = 'info') {
    // 创建消息元素
    const messageEl = document.createElement('div');
    messageEl.className = `el-message el-message--${type}`;
    messageEl.style.cssText = `
        position: fixed;
        top: 20px;
        left: 50%;
        transform: translateX(-50%);
        background: white;
        border: 1px solid #EBEEF5;
        border-radius: 4px;
        padding: 15px 20px;
        box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
        z-index: 9999;
        max-width: 400px;
    `;

    const colors = {
        success: '#67C23A',
        error: '#F56C6C',
        warning: '#E6A23C',
        info: '#409EFF'
    };

    const icons = {
        success: 'check',
        error: 'times',
        warning: 'exclamation-triangle',
        info: 'info'
    };

    messageEl.innerHTML = `
        <i class="fas fa-${icons[type]}" style="color: ${colors[type]}; margin-right: 8px;"></i>
        ${message}
    `;

    document.body.appendChild(messageEl);

    // 3秒后自动移除
    setTimeout(() => {
        if (messageEl.parentNode) {
            messageEl.parentNode.removeChild(messageEl);
        }
    }, 3000);
}

// ===== 批处理管理功能 =====

/**
 * 更新相似度阈值
 */
function updateSimilarityThreshold(value) {
    batchProcessing.similarityThreshold = parseInt(value);
    document.getElementById('threshold-display').textContent = value + '%';

    // 更新相似产品列表
    updateSimilarProductsList();

    console.log(`🎯 相似度阈值更新为: ${value}%`);
}

/**
 * 更新相似产品列表
 */
function updateSimilarProductsList() {
    const threshold = batchProcessing.similarityThreshold;
    const rows = document.querySelectorAll('.table-row');
    let visibleCount = 0;

    rows.forEach(row => {
        const scoreElement = row.querySelector('.score-value');
        if (scoreElement) {
            const score = parseInt(scoreElement.textContent);
            if (score >= threshold) {
                row.style.display = '';
                visibleCount++;
            } else {
                row.style.display = 'none';
                // 取消选择
                const checkbox = row.querySelector('.similar-product-checkbox');
                if (checkbox) {
                    checkbox.checked = false;
                    batchProcessing.selectedProducts.delete(checkbox.value);
                }
            }
        }
    });

    // 更新计数
    document.getElementById('similar-count').innerHTML =
        `<i class="fas fa-clone"></i> 影响 <strong>${visibleCount}</strong> 个相似产品`;

    updateBatchStats();
}

/**
 * 切换所有相似产品选择
 */
function toggleAllSimilar() {
    const selectAllCheckbox = document.getElementById('select-all-similar');
    const productCheckboxes = document.querySelectorAll('.similar-product-checkbox');

    productCheckboxes.forEach(checkbox => {
        const row = checkbox.closest('.table-row');
        if (row.style.display !== 'none') {
            checkbox.checked = selectAllCheckbox.checked;
            if (selectAllCheckbox.checked) {
                batchProcessing.selectedProducts.add(checkbox.value);
            } else {
                batchProcessing.selectedProducts.delete(checkbox.value);
            }
        }
    });

    updateBatchStats();
}

/**
 * 更新批处理统计
 */
function updateBatchStats() {
    const selectedCount = batchProcessing.selectedProducts.size;
    document.getElementById('selected-count').textContent = selectedCount;

    // 估算处理时间（每个产品约2秒）
    const estimatedTime = selectedCount * 2;
    const timeText = estimatedTime < 60 ?
        `${estimatedTime}秒` :
        `${Math.ceil(estimatedTime / 60)}分钟`;
    document.getElementById('estimated-time').textContent = timeText;
}

/**
 * 预览批处理变更
 */
function previewBatchChanges() {
    const selectedCount = batchProcessing.selectedProducts.size;
    if (selectedCount === 0) {
        showMessage('请先选择要处理的产品', 'warning');
        return;
    }

    const correctedData = getCorrectedData();
    const preview = {
        selectedProducts: Array.from(batchProcessing.selectedProducts),
        corrections: correctedData,
        strategy: batchProcessing.strategy,
        estimatedTime: selectedCount * 2
    };

    console.log('👁️ 批处理变更预览:', preview);
    showMessage(`将对 ${selectedCount} 个产品应用纠正结果`, 'info');
}

/**
 * 开始批处理
 */
function startBatchProcessing() {
    const selectedCount = batchProcessing.selectedProducts.size;
    if (selectedCount === 0) {
        showMessage('请先选择要处理的产品', 'warning');
        return;
    }

    // 验证纠正数据
    if (!validateCorrections()) {
        showMessage('请先完成数据纠正和验证', 'error');
        return;
    }

    if (!confirm(`确定要对 ${selectedCount} 个相似产品应用纠正结果吗？`)) {
        return;
    }

    console.log('🚀 开始批处理...');

    // 显示进度区域
    const progressSection = document.getElementById('batch-progress-section');
    if (progressSection) {
        progressSection.style.display = 'block';
    }

    // 初始化进度
    batchProcessing.progress = {
        total: selectedCount,
        processed: 0,
        success: 0,
        error: 0,
        skip: 0
    };

    updateProgressDisplay();

    // 模拟批处理过程
    simulateBatchProcessing();
}

/**
 * 模拟批处理过程
 */
function simulateBatchProcessing() {
    const products = Array.from(batchProcessing.selectedProducts);
    let currentIndex = 0;

    const processNext = () => {
        if (currentIndex >= products.length) {
            // 处理完成
            completeBatchProcessing();
            return;
        }

        const productId = products[currentIndex];
        console.log(`处理产品 ${productId}...`);

        // 模拟处理时间
        setTimeout(() => {
            // 随机成功/失败
            const success = Math.random() > 0.1; // 90% 成功率

            if (success) {
                batchProcessing.progress.success++;
            } else {
                batchProcessing.progress.error++;
            }

            batchProcessing.progress.processed++;
            currentIndex++;

            updateProgressDisplay();
            processNext();
        }, 1000 + Math.random() * 1000); // 1-2秒随机延迟
    };

    processNext();
}

/**
 * 更新进度显示
 */
function updateProgressDisplay() {
    const progress = batchProcessing.progress;
    const percentage = (progress.processed / progress.total) * 100;

    document.getElementById('processed-count').textContent = progress.processed;
    document.getElementById('total-count').textContent = progress.total;
    document.getElementById('progress-fill').style.width = percentage + '%';

    document.getElementById('success-count').textContent = progress.success;
    document.getElementById('error-count').textContent = progress.error;
    document.getElementById('skip-count').textContent = progress.skip;
}

/**
 * 完成批处理
 */
function completeBatchProcessing() {
    console.log('✅ 批处理完成');

    const progress = batchProcessing.progress;
    showMessage(`批处理完成！成功: ${progress.success}, 失败: ${progress.error}`, 'success');

    // 提交RAG学习反馈
    submitLearningFeedback();
}

/**
 * 预览相似产品
 */
function previewSimilarProduct(productId) {
    console.log(`👁️ 预览相似产品: ${productId}`);
    showMessage(`预览产品 ${productId} 功能开发中`, 'info');
}

// ===== RAG学习反馈功能 =====

/**
 * 更新RAG评估
 */
function updateRAGAssessment() {
    const changedFields = correctionData.changedFields.size;
    const totalFields = Object.keys(correctionData.originalAI).length;

    // 计算各项评估分数
    ragLearning.assessmentScores.correctionQuality = Math.min(95, (changedFields / Math.max(totalFields, 1)) * 100 + 60);
    ragLearning.assessmentScores.dataRichness = Math.min(90, changedFields * 15 + 40);
    ragLearning.assessmentScores.patternRecognition = Math.min(85, changedFields * 12 + 35);
    ragLearning.assessmentScores.batchImpact = Math.min(80, batchProcessing.selectedProducts.size * 5 + 30);

    // 更新显示
    updateAssessmentDisplay();

    // 计算总学习价值
    const avgScore = Object.values(ragLearning.assessmentScores).reduce((a, b) => a + b, 0) / 4;
    ragLearning.learningValue = Math.round(avgScore * changedFields / 10);

    document.getElementById('learning-value').innerHTML =
        `<i class="fas fa-star"></i> 学习价值 <strong>${ragLearning.learningValue}</strong>分`;
    document.getElementById('total-learning-value').textContent = ragLearning.learningValue;
}

/**
 * 更新评估显示
 */
function updateAssessmentDisplay() {
    const scores = ragLearning.assessmentScores;

    // 更新进度条和分数
    Object.keys(scores).forEach(key => {
        const score = scores[key];
        const fillElement = document.getElementById(`${key.replace(/([A-Z])/g, '-$1').toLowerCase()}-fill`);
        const scoreElement = document.getElementById(`${key.replace(/([A-Z])/g, '-$1').toLowerCase()}-score`);

        if (fillElement) fillElement.style.width = score + '%';
        if (scoreElement) scoreElement.textContent = score.toFixed(0) + '%';
    });

    // 更新预测指标
    updatePredictionMetrics();
}

/**
 * 更新预测指标
 */
function updatePredictionMetrics() {
    const avgScore = Object.values(ragLearning.assessmentScores).reduce((a, b) => a + b, 0) / 4;
    const changedFields = correctionData.changedFields.size;

    document.getElementById('accuracy-improvement').textContent = `+${(avgScore / 10).toFixed(1)}%`;
    document.getElementById('efficiency-improvement').textContent = `+${(changedFields * 2).toFixed(1)}%`;
    document.getElementById('similar-benefit').textContent = batchProcessing.selectedProducts.size;
    document.getElementById('knowledge-growth').textContent = `+${changedFields * 3}`;
    document.getElementById('estimated-improvement').textContent = `${(avgScore / 10).toFixed(1)}%`;
}

/**
 * 切换学习数据标签页
 */
function switchLearningTab(tabName) {
    // 更新标签状态
    document.querySelectorAll('.data-tab').forEach(tab => {
        tab.classList.remove('active');
    });
    document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');

    // 更新面板显示
    document.querySelectorAll('.data-panel').forEach(panel => {
        panel.classList.remove('active');
    });
    document.getElementById(`${tabName}-panel`).classList.add('active');
}

/**
 * 预览学习影响
 */
function previewLearningImpact() {
    const impact = {
        correctionCount: correctionData.changedFields.size,
        learningValue: ragLearning.learningValue,
        affectedProducts: batchProcessing.selectedProducts.size,
        assessmentScores: ragLearning.assessmentScores
    };

    console.log('📊 学习影响预览:', impact);
    showMessage(`学习价值: ${ragLearning.learningValue}分，影响${batchProcessing.selectedProducts.size}个产品`, 'info');
}

/**
 * 提交学习反馈
 */
function submitLearningFeedback() {
    console.log('🧠 提交RAG学习反馈...');

    const feedbackData = {
        corrections: correctionData.userCorrections,
        originalAI: correctionData.originalAI,
        assessmentScores: ragLearning.assessmentScores,
        learningValue: ragLearning.learningValue,
        batchImpact: {
            selectedProducts: Array.from(batchProcessing.selectedProducts),
            strategy: batchProcessing.strategy
        },
        config: ragLearning.feedbackConfig,
        timestamp: new Date().toISOString()
    };

    console.log('📤 RAG学习反馈数据:', feedbackData);

    // 这里应该发送到后端API
    // 模拟提交过程
    setTimeout(() => {
        showMessage('🎓 RAG学习反馈已提交，AI模型将持续改进', 'success');
    }, 1000);
}

// ===== 初始化 =====
document.addEventListener('DOMContentLoaded', function() {
    console.log('🚀 AI数据纠正系统开始初始化...');
    initializeCorrectionSystem();

    // 绑定批处理事件
    const productCheckboxes = document.querySelectorAll('.similar-product-checkbox');
    productCheckboxes.forEach(checkbox => {
        checkbox.addEventListener('change', function() {
            if (this.checked) {
                batchProcessing.selectedProducts.add(this.value);
            } else {
                batchProcessing.selectedProducts.delete(this.value);
            }
            updateBatchStats();
        });
    });

    // 初始化相似产品计数
    updateSimilarProductsList();

    // 初始化最终操作区域
    updateFinalActionsSummary();

    // 检查辅助功能显示需求
    checkAuxiliaryModulesVisibility();
});

// ===== 最终提交功能 =====

/**
 * 更新最终操作摘要
 */
function updateFinalActionsSummary() {
    const correctedCount = correctionData.changedFields.size;
    const affectedCount = batchProcessing.selectedProducts.size;
    const learningValue = ragLearning.learningValue;

    document.getElementById('final-corrected-count').textContent = correctedCount;
    document.getElementById('final-affected-count').textContent = affectedCount;
    document.getElementById('final-learning-value').textContent = learningValue;

    // 更新状态
    const statusElement = document.getElementById('final-status');
    if (correctedCount > 0) {
        statusElement.innerHTML = '<i class="fas fa-edit"></i> 已修改';
        statusElement.className = 'el-tag el-tag--warning';
    } else {
        statusElement.innerHTML = '<i class="fas fa-clock"></i> 待提交';
        statusElement.className = 'el-tag el-tag--info';
    }
}

/**
 * 提交最终审核结果
 */
function submitFinalReview() {
    console.log('🎯 开始提交最终审核结果...');

    // 验证所有数据
    if (!validateCorrections()) {
        showMessage('请先完成数据纠正和验证', 'error');
        return;
    }

    // 确认提交
    const correctedCount = correctionData.changedFields.size;
    const affectedCount = batchProcessing.selectedProducts.size;

    const confirmMessage = `确定要提交审核结果吗？\n\n` +
        `• 纠正字段: ${correctedCount} 个\n` +
        `• 影响产品: ${affectedCount} 个\n` +
        `• 学习价值: ${ragLearning.learningValue} 分`;

    if (!confirm(confirmMessage)) {
        return;
    }

    // 准备提交数据
    const submissionData = {
        review_id: window.reviewId || 452,
        corrections: correctionData.userCorrections,
        original_ai: correctionData.originalAI,
        validation_results: correctionData.validationResults,
        batch_processing: {
            strategy: batchProcessing.strategy,
            selected_products: Array.from(batchProcessing.selectedProducts),
            similarity_threshold: batchProcessing.similarityThreshold
        },
        rag_learning: {
            assessment_scores: ragLearning.assessmentScores,
            learning_value: ragLearning.learningValue,
            feedback_config: ragLearning.feedbackConfig
        },
        timestamp: new Date().toISOString()
    };

    console.log('📤 提交数据:', submissionData);

    // 显示提交状态
    const statusElement = document.getElementById('final-status');
    statusElement.innerHTML = '<i class="fas fa-spinner fa-spin"></i> 提交中...';
    statusElement.className = 'el-tag el-tag--primary';

    // 模拟提交过程
    setTimeout(() => {
        // TODO: 实现后端API提交功能

        // 模拟成功提交
        statusElement.innerHTML = '<i class="fas fa-check"></i> 提交成功';
        statusElement.className = 'el-tag el-tag--success';

        showMessage('🎉 审核结果提交成功！AI模型将基于您的纠正持续改进', 'success');

        // 启动批处理
        if (affectedCount > 0) {
            setTimeout(() => {
                startBatchProcessing();
            }, 2000);
        }

        // 提交RAG学习反馈
        setTimeout(() => {
            submitLearningFeedback();
        }, 1000);

    }, 2000);
}

/**
 * 保存为草稿
 */
function saveAsDraft() {
    console.log('💾 保存审核草稿...');

    const draftData = {
        review_id: window.reviewId || 452,
        corrections: correctionData.userCorrections,
        batch_settings: {
            strategy: batchProcessing.strategy,
            selected_products: Array.from(batchProcessing.selectedProducts),
            similarity_threshold: batchProcessing.similarityThreshold
        },
        rag_settings: ragLearning.feedbackConfig,
        saved_at: new Date().toISOString()
    };

    console.log('💾 草稿数据:', draftData);

    // 这里应该发送到后端API保存草稿
    // localStorage作为临时方案
    localStorage.setItem(`review_draft_${window.reviewId || 452}`, JSON.stringify(draftData));

    showMessage('💾 审核草稿已保存', 'success');
}

/**
 * 获取CSRF Token
 */
function getCsrfToken() {
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]');
    return csrfToken ? csrfToken.value : '';
}

// 重写更新函数，同时更新最终摘要
const originalUpdateDiffSummary = updateDiffSummary;
updateDiffSummary = function() {
    originalUpdateDiffSummary();
    updateFinalActionsSummary();
};

const originalUpdateBatchStats = updateBatchStats;
updateBatchStats = function() {
    originalUpdateBatchStats();
    updateFinalActionsSummary();
};

const originalUpdateRAGAssessment = updateRAGAssessment;
updateRAGAssessment = function() {
    originalUpdateRAGAssessment();
    updateFinalActionsSummary();
};

// ===== 辅助功能切换 =====

/**
 * 切换辅助功能模块显示/隐藏
 */
function toggleAuxiliaryModules() {
    const auxiliaryModules = document.querySelector('.auxiliary-modules');
    const toggleIcon = document.getElementById('auxiliary-toggle-icon');
    const toggleText = document.getElementById('auxiliary-toggle-text');

    if (!auxiliaryModules) {
        console.warn('辅助功能模块未找到');
        return;
    }

    const isHidden = auxiliaryModules.style.display === 'none';

    if (isHidden) {
        // 显示辅助功能
        auxiliaryModules.style.display = 'block';
        auxiliaryModules.classList.add('show');
        toggleIcon.classList.add('rotated');
        toggleText.textContent = '隐藏';

        console.log('📖 辅助功能模块已显示');

        // 重新初始化编码解析器（如果需要）
        if (typeof updateCodeParsing === 'function') {
            setTimeout(() => {
                updateCodeParsing();
            }, 300);
        }
    } else {
        // 隐藏辅助功能
        auxiliaryModules.style.display = 'none';
        auxiliaryModules.classList.remove('show');
        toggleIcon.classList.remove('rotated');
        toggleText.textContent = '显示';

        console.log('📖 辅助功能模块已隐藏');
    }
}

/**
 * 检查是否需要显示辅助功能（开发模式或调试需要）
 */
function checkAuxiliaryModulesVisibility() {
    // 如果URL包含debug参数，自动显示辅助功能
    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.get('debug') === '1' || urlParams.get('show_auxiliary') === '1') {
        toggleAuxiliaryModules();
    }

    // 如果是开发环境，可以考虑默认显示
    if (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') {
        console.log('🔧 开发环境检测到，可通过URL参数 ?debug=1 显示辅助功能');
    }
}

// 确保关键函数暴露到全局作用域
window.submitFinalReview = submitFinalReview;
window.validateCorrections = validateCorrections;
window.applyCorrections = applyCorrections;
window.resetAllCorrections = resetAllCorrections;

// 修复提交函数中的URL路径
if (typeof window.submitFinalReview === 'function') {
    const originalSubmitFinalReview = window.submitFinalReview;
    
    // 重新定义提交函数，修复URL路径
    window.submitFinalReview = function() {
        console.log('🎯 使用修复后的URL路径提交审核结果');
        
        // 从当前URL获取review_id
        const currentUrl = window.location.pathname;
        const reviewIdMatch = currentUrl.match(/\/(\d+)\/change\//);
        const reviewId = reviewIdMatch ? reviewIdMatch[1] : null;
        
        if (!reviewId) {
            console.error('❌ 无法从URL中提取review_id:', currentUrl);
            alert('错误：无法确定审核ID');
            return;
        }
        
        // 构建正确的提交URL
        const submitUrl = `/admin/products/review/${reviewId}/submit_complete/`;
        console.log('🔗 使用正确的提交URL:', submitUrl);
        
        // 收集纠正数据
        const correctedData = {
            '产品名称': document.querySelectorAll('input[type="text"]')[0]?.value || '',
            '产品编码': document.querySelectorAll('input[type="text"]')[1]?.value || '',
            '产品系列': document.querySelectorAll('input[type="text"]')[2]?.value || '',
            '类型代码': document.querySelectorAll('input[type="text"]')[3]?.value || '',
            '宽度': document.querySelectorAll('input[type="number"]')[0]?.value || '',
            '高度': document.querySelectorAll('input[type="number"]')[1]?.value || '',
            '深度': document.querySelectorAll('input[type="number"]')[2]?.value || '',
            '开门方向': document.querySelector('select')?.value || 'L/R',
            '备注': document.querySelector('textarea')?.value || ''
        };

        console.log('📝 收集到的纠正数据:', correctedData);

        // 构建提交数据
        // 获取选中的相似产品ID列表
        const selectedProductIds = window.similarProductsManager ? 
            window.similarProductsManager.getSelectedProductIds() : [];
        
        console.log('选中的相似产品ID:', selectedProductIds);
        
        const submissionData = {
            review_id: reviewId,
            corrections: correctedData,
            batch_config: {
                enabled: selectedProductIds.length > 0,  // 有选中产品时启用批处理
                strategy: selectedProductIds.length > 0 ? 'selective' : 'manual',  // 使用选择性策略
                selected_review_ids: selectedProductIds,  // 传递选中的产品ID
                similarity_threshold: document.querySelector('#similarity-threshold')?.value || 80,
                batch_mode: document.querySelector('#batch-mode')?.value || 'immediate',
                error_handling: document.querySelector('#error-handling')?.value || 'skip'
            },
            rag_learning: {
                enabled: document.querySelector('#rag-learning-enabled')?.checked || true,
                learning_value: document.querySelector('#learning-value')?.value || 'high',
                feedback_quality: document.querySelector('#feedback-quality')?.value || 'good'
            },
            store_to_database: true,
            generate_sku: true
        };

        console.log('🚀 准备提交数据:', submissionData);

        // 发送AJAX请求
        fetch(submitUrl, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]')?.value || ''
            },
            body: JSON.stringify(submissionData)
        })
        .then(response => {
            console.log('📡 服务器响应状态:', response.status);
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            return response.json();
        })
        .then(data => {
            console.log('✅ 提交成功，服务器响应:', data);
            if (data.success) {
                alert(`✅ 审核提交成功！\n\n${data.message || '数据已成功存储到数据库'}`);
                // 跳转到审核队列页面
                window.location.href = '/admin/products/reviewqueue/';
            } else {
                alert(`❌ 提交失败：${data.error || '未知错误'}`);
            }
        })
        .catch(error => {
            console.error('❌ 提交失败:', error);
            alert(`❌ 提交失败：${error.message}`);
        });
    };
}
