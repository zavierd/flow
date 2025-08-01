# SKU动态配置系统开发规范

## **核心设计原则**

### **动态加载架构**
- **SPU驱动配置**：SKU的属性配置完全基于选择的SPU
- **AJAX实时更新**：SPU选择变化时实时加载对应的属性配置界面
- **前后端分离**：前端负责界面交互，后端提供API数据
- **缓存优化**：属性配置数据使用Redis缓存，提升响应速度

### **用户体验原则**
- **即时反馈**：所有操作都有即时的视觉反馈
- **智能验证**：前端和后端双重验证，确保数据完整性
- **错误友好**：详细的错误信息和修复建议
- **操作简化**：最少的点击次数完成配置

## **技术实现规范**

### **后端API设计**
```python
# ✅ DO: 标准的SKU属性配置API
@staff_member_required
def sku_attributes_api(request, spu_id):
    """获取SPU的可配置属性列表"""
    try:
        spu = SPU.objects.get(id=spu_id)
        attributes = spu.attributes.filter(is_active=True).order_by('spuattribute__order')
        
        # 使用缓存优化性能
        cache_key = f'spu_attributes_{spu_id}'
        cached_data = cache.get(cache_key)
        if cached_data:
            return JsonResponse(cached_data)
            
        # 构建属性配置数据
        config_data = []
        for attr in attributes:
            attr_data = {
                'id': attr.id,
                'name': attr.name,
                'code': attr.code,
                'type': attr.type,
                'is_required': attr.spuattribute_set.get(spu=spu).is_required,
                'default_value': attr.spuattribute_set.get(spu=spu).default_value,
                'values': list(attr.values.filter(is_active=True).values('id', 'value', 'display_name'))
            }
            config_data.append(attr_data)
        
        # 缓存5分钟
        cache.set(cache_key, {'attributes': config_data}, 300)
        return JsonResponse({'attributes': config_data})
        
    except SPU.DoesNotExist:
        return JsonResponse({'error': 'SPU不存在'}, status=404)
```

### **前端JavaScript规范**
```javascript
// ✅ DO: 模块化的动态配置管理
class SKUDynamicConfig {
    constructor() {
        this.currentSPU = null;
        this.attributeData = {};
        this.init();
    }
    
    init() {
        this.bindEvents();
        this.loadCurrentConfig();
    }
    
    bindEvents() {
        // SPU选择变化事件
        $('#id_spu').on('change', (e) => {
            this.handleSPUChange(e.target.value);
        });
        
        // 属性值变化事件
        $(document).on('change', '.attribute-input', (e) => {
            this.handleAttributeChange(e);
        });
    }
    
    async handleSPUChange(spuId) {
        if (!spuId) {
            this.clearAttributeConfig();
            return;
        }
        
        this.showLoading();
        try {
            const response = await fetch(`/admin/products/sku/api/spu/${spuId}/attributes/`);
            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }
            
            this.renderAttributeConfig(data.attributes);
            this.currentSPU = spuId;
            
        } catch (error) {
            this.showError('加载属性配置失败：' + error.message);
        } finally {
            this.hideLoading();
        }
    }
    
    renderAttributeConfig(attributes) {
        const container = $('#dynamic-attributes-container');
        container.empty();
        
        attributes.forEach(attr => {
            const fieldHtml = this.generateAttributeField(attr);
            container.append(fieldHtml);
        });
        
        this.initializeAttributeWidgets();
    }
    
    generateAttributeField(attr) {
        const isRequired = attr.is_required ? 'required' : '';
        const requiredMark = attr.is_required ? '<span class="required">*</span>' : '';
        
        let inputHtml = '';
        switch (attr.type) {
            case 'text':
                inputHtml = `<input type="text" name="attr_${attr.code}" 
                           class="attribute-input" ${isRequired} 
                           value="${attr.default_value || ''}" 
                           placeholder="请输入${attr.name}">`;
                break;
            case 'select':
                inputHtml = `<select name="attr_${attr.code}" 
                           class="attribute-input" ${isRequired}>
                           <option value="">请选择${attr.name}</option>`;
                attr.values.forEach(value => {
                    const selected = value.value === attr.default_value ? 'selected' : '';
                    inputHtml += `<option value="${value.value}" ${selected}>${value.display_name}</option>`;
                });
                inputHtml += '</select>';
                break;
            case 'color':
                inputHtml = `<input type="color" name="attr_${attr.code}" 
                           class="attribute-input color-picker" ${isRequired} 
                           value="${attr.default_value || '#ffffff'}">`;
                break;
            // 更多类型...
        }
        
        return `
            <div class="attribute-field" data-attr-id="${attr.id}">
                <label class="attribute-label">
                    ${attr.name} ${requiredMark}
                    <span class="attribute-code">[${attr.code}]</span>
                </label>
                ${inputHtml}
                <div class="attribute-help">
                    类型: ${attr.type} | 编码: ${attr.code}
                </div>
            </div>
        `;
    }
}

// 初始化
$(document).ready(() => {
    new SKUDynamicConfig();
});
```

## **数据验证规范**

### **前端验证**
- **实时验证**：用户输入时即时验证格式和必填项
- **类型检查**：根据属性类型进行相应的格式验证
- **依赖验证**：检查属性间的依赖关系

### **后端验证**
```python
# ✅ DO: 完整的SKU属性验证
def validate_sku_attributes(sku, attribute_data):
    """验证SKU属性配置的完整性和正确性"""
    errors = []
    
    # 获取SPU的必填属性
    required_attrs = sku.spu.spuattribute_set.filter(
        is_required=True
    ).values_list('attribute__code', flat=True)
    
    # 检查必填属性
    for attr_code in required_attrs:
        if attr_code not in attribute_data or not attribute_data[attr_code]:
            errors.append(f'必填属性 {attr_code} 不能为空')
    
    # 验证属性值格式
    for attr_code, value in attribute_data.items():
        try:
            attribute = Attribute.objects.get(code=attr_code)
            if not validate_attribute_value(attribute, value):
                errors.append(f'属性 {attr_code} 的值格式不正确')
        except Attribute.DoesNotExist:
            errors.append(f'属性 {attr_code} 不存在')
    
    return errors

def validate_attribute_value(attribute, value):
    """验证单个属性值的格式"""
    if attribute.type == 'number':
        try:
            float(value)
            return True
        except ValueError:
            return False
    elif attribute.type == 'color':
        import re
        return re.match(r'^#[0-9A-Fa-f]{6}$', value) is not None
    elif attribute.type == 'select':
        return attribute.values.filter(value=value, is_active=True).exists()
    
    return True  # 文本类型默认通过
```

## **性能优化规范**

### **缓存策略**
- **属性配置缓存**：SPU属性配置缓存5分钟
- **属性值缓存**：属性值列表缓存10分钟
- **用户配置缓存**：用户的配置偏好缓存1小时

### **查询优化**
```python
# ✅ DO: 优化的属性查询
def get_spu_attributes_optimized(spu_id):
    """优化的SPU属性查询"""
    return SPU.objects.select_related('category').prefetch_related(
        'spuattribute_set__attribute__values'
    ).get(id=spu_id)
```

### **前端优化**
- **防抖处理**：用户输入防抖300ms
- **懒加载**：属性值列表按需加载
- **批量更新**：多个属性变化时批量提交

## **错误处理规范**

### **用户友好的错误信息**
```javascript
// ✅ DO: 分类错误处理
const ErrorHandler = {
    network: (error) => {
        this.showError('网络连接失败，请检查网络后重试');
    },
    
    validation: (errors) => {
        errors.forEach(error => {
            this.highlightField(error.field);
            this.showFieldError(error.field, error.message);
        });
    },
    
    server: (error) => {
        this.showError(`服务器错误：${error.message}`);
    }
};
```

### **错误恢复机制**
- **自动重试**：网络错误时自动重试3次
- **本地缓存**：保存用户输入，避免数据丢失
- **回滚机制**：配置失败时回滚到上一个有效状态

## **测试规范**

### **单元测试**
```python
# ✅ DO: SKU动态配置测试
class SKUDynamicConfigTest(TestCase):
    def setUp(self):
        self.spu = SPU.objects.create(name='测试SPU')
        self.attribute = Attribute.objects.create(
            name='颜色', code='COLOR', type='select'
        )
        SPUAttribute.objects.create(
            spu=self.spu, attribute=self.attribute, is_required=True
        )
    
    def test_spu_attributes_api(self):
        """测试SPU属性API"""
        response = self.client.get(f'/admin/products/sku/api/spu/{self.spu.id}/attributes/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('attributes', data)
        self.assertEqual(len(data['attributes']), 1)
    
    def test_attribute_validation(self):
        """测试属性验证"""
        sku = SKU.objects.create(spu=self.spu, name='测试SKU')
        errors = validate_sku_attributes(sku, {})
        self.assertIn('必填属性 COLOR 不能为空', errors)
```

### **集成测试**
- **完整流程测试**：从SPU选择到SKU保存的完整流程
- **并发测试**：多用户同时配置SKU的并发场景
- **性能测试**：大量属性配置的性能表现

---

遵循这些规范可以确保SKU动态配置系统的稳定性、用户体验和可维护性。所有相关开发都应参考这些最佳实践。
