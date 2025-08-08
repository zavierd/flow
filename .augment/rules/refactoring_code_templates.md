# 重构代码模板库

## 核心模板

### 统一服务类模板
```python
class Unified{ServiceName}Service:
    """统一{功能名称}服务 - 整合重复函数"""

    SERVICE_TYPES = {
        'basic': {'requires_auth': False, 'output': 'redirect'},
        'enhanced': {'requires_auth': True, 'output': 'json'}
    }

    def process(self, request, service_type='basic'):
        """统一处理入口"""
        config = self.SERVICE_TYPES[service_type]

        # 1. 权限检查
        if config['requires_auth'] and not self._check_permissions(request):
            return self._handle_permission_error()

        # 2. 数据验证
        validated_data = self._validate_data(request)
        if not validated_data['is_valid']:
            return self._handle_validation_error(validated_data['errors'])

        # 3. 核心处理
        result = self._process_core_logic(validated_data['data'])

        # 4. 返回结果
        return self._format_response(result, config['output'])

    def _check_permissions(self, request):
        """权限检查 - 根据实际需求实现"""
        pass

    def _validate_data(self, request):
        """数据验证 - 根据实际需求实现"""
        pass

    def _process_core_logic(self, data):
        """核心处理逻辑 - 根据实际需求实现"""
        pass

    def _format_response(self, result, output_type):
        """格式化响应 - 根据实际需求实现"""
        pass
```

### 包装器函数模板
```python
def new_function_name(request):
    """重构后的函数 - 使用统一服务"""
    service = Unified{ServiceName}Service()
    return service.process(request, 'basic')

def original_function_name(request):
    """保持向后兼容"""
    return new_function_name(request)
```

## 重构流程

### 1. 分析阶段
- 使用 `codebase-retrieval` 查找重复代码
- 分析函数相似度和依赖关系
- 确定重构范围和优先级

### 2. 设计阶段
- 采用包装器模式保持接口不变
- 设计统一服务类整合重复逻辑
- 保留原实现作为备份

### 3. 实施阶段
- 一个函数一个函数地重构
- 每步都要测试验证
- 保持向后兼容

### 4. 验证阶段
- 运行完整测试套件
- 检查URL路由和前端集成

## 使用指南

### 快速开始
1. 复制统一服务模板，替换 `{ServiceName}` 为实际名称
2. 实现核心方法（权限检查、数据验证、核心逻辑、响应格式化）
3. 创建包装器函数保持向后兼容
4. 编写测试验证功能
5. 逐步迁移现有函数

### 最佳实践
- **渐进式**: 一次重构一个函数
- **测试驱动**: 先写测试再重构
- **向后兼容**: 保持原有接口不变
- **备份机制**: 保留原实现用于回滚

---

**使用这些模板可以大大简化重构工作，确保重构的一致性和质量！**


