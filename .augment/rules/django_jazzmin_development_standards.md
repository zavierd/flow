# Django Jazzmin 开发规范总览

## **规范体系结构**

本规范体系包含以下几个核心文档：

1. **[django_jazzmin_admin_standards.md](./django_jazzmin_admin_standards.md)** - Admin管理界面开发规范
2. **[django_jazzmin_ui_customization.md](./django_jazzmin_ui_customization.md)** - UI定制和主题规范
3. **[flow_product_module_standards.md](./flow_product_module_standards.md)** - Flow产品模块开发规范
4. **[django_jazzmin_performance_optimization.md](./django_jazzmin_performance_optimization.md)** - 性能优化规范
5. **[django_jazzmin_integration_guide.md](./django_jazzmin_integration_guide.md)** - 集成开发指南

## **核心开发原则**

### **1. KISS原则优先**
- **简单胜过复杂**：优先选择简单、直观的解决方案
- **可读性第一**：代码应该像文档一样易读
- **避免过度设计**：不要为了未来可能的需求而增加复杂性

### **2. 模块化设计**
- **单一职责**：每个模块只负责一个业务领域
- **松耦合高内聚**：模块间通过明确接口交互
- **可测试性**：所有业务逻辑都可以独立测试

### **3. 用户体验优先**
- **直观操作**：管理界面操作应该符合用户直觉
- **响应式设计**：适配不同设备和屏幕尺寸
- **性能优化**：确保界面响应速度

## **技术栈规范**

### **核心技术**
```python
# 必需依赖
Django >= 5.0.6
django-jazzmin >= 2.6.0
django-mptt >= 0.14.0
django-rest-framework >= 3.14.0

# 数据库
PostgreSQL >= 13.0

# 缓存
Redis >= 6.0

# 任务队列
Celery >= 5.2.0
django-celery-beat >= 2.4.0
django-celery-results >= 2.4.0
```

### **项目结构标准**
```
Flow/
├── product_library/          # Django项目配置
│   ├── settings.py          # 主配置文件
│   ├── urls.py              # 主URL配置
│   └── wsgi.py              # WSGI配置
├── products/                # 产品模块
│   ├── admin/               # Admin配置
│   │   ├── __init__.py     # 统一注册
│   │   ├── base.py         # 基础Admin类
│   │   ├── mixins.py       # 可复用混入
│   │   ├── spu_admin.py    # SPU管理
│   │   ├── sku_admin.py    # SKU管理
│   │   └── filters.py      # 自定义过滤器
│   ├── models/              # 数据模型
│   │   ├── __init__.py
│   │   ├── base.py         # 基础模型
│   │   ├── spu_models.py   # SPU模型
│   │   ├── sku_models.py   # SKU模型
│   │   └── category_models.py # 分类模型
│   ├── services/            # 业务服务层
│   │   ├── import_service.py
│   │   ├── ai_analysis_service.py
│   │   └── pricing_service.py
│   ├── tasks/               # 异步任务
│   │   ├── import_tasks.py
│   │   └── ai_tasks.py
│   └── views/               # 视图层
├── static/                  # 静态文件
│   ├── admin/
│   │   ├── css/
│   │   └── js/
│   └── images/
├── templates/               # 模板文件
│   ├── admin/
│   │   ├── base_site.html
│   │   └── tools/
│   └── base.html
└── .augment/rules/          # 开发规范文档
```

## **开发工作流程**

### **1. 需求分析阶段**
- 明确业务需求和用户场景
- 确定涉及的数据模型和业务逻辑
- 评估性能和安全要求
- 制定开发计划和时间表

### **2. 设计阶段**
- 设计数据模型结构
- 规划Admin界面布局
- 确定API接口设计
- 制定测试策略

### **3. 开发阶段**
```bash
# 1. 创建功能分支
git checkout -b feature/new-feature

# 2. 开发数据模型
# 编辑 models/ 目录下的文件

# 3. 创建和运行迁移
python manage.py makemigrations
python manage.py migrate

# 4. 开发Admin配置
# 编辑 admin/ 目录下的文件

# 5. 编写测试
# 在 tests/ 目录下创建测试文件

# 6. 运行测试
python manage.py test

# 7. 提交代码
git add .
git commit -m "feat: 添加新功能"
```

### **4. 测试阶段**
- 单元测试：测试模型和业务逻辑
- 集成测试：测试Admin界面和API
- 性能测试：测试查询性能和响应时间
- 用户验收测试：确保满足业务需求

### **5. 部署阶段**
- 代码审查和合并
- 生产环境部署
- 监控和日志检查
- 用户培训和文档更新

## **代码质量标准**

### **代码风格**
```python
# 使用Black格式化代码
black --line-length 88 .

# 使用isort整理导入
isort .

# 使用flake8检查代码质量
flake8 --max-line-length 88 --extend-ignore E203,W503 .
```

### **文档标准**
```python
class SPU(BaseModel):
    """标准产品单元
    
    SPU代表一个产品的抽象定义，包含产品的基本信息
    和可配置属性。每个SPU可以生成多个SKU。
    
    Attributes:
        name: 产品名称
        code: 产品编码，全局唯一
        category: 所属分类
        brand: 所属品牌
    """
    
    def generate_sku_combinations(self):
        """生成所有可能的SKU组合
        
        根据SPU的可配置属性生成所有可能的SKU组合。
        
        Returns:
            List[Dict]: SKU组合列表，每个字典包含属性值组合
            
        Raises:
            ValidationError: 当属性配置无效时抛出
        """
        pass
```

### **测试覆盖率**
- 模型测试覆盖率 >= 90%
- 视图测试覆盖率 >= 80%
- 服务层测试覆盖率 >= 85%
- 整体测试覆盖率 >= 80%

## **性能基准**

### **响应时间要求**
- Admin列表页面：< 500ms
- Admin详情页面：< 300ms
- API接口响应：< 200ms
- 数据导入处理：< 10s/1000条记录

### **数据库查询优化**
- 单页面数据库查询次数：< 20次
- 避免N+1查询问题
- 合理使用索引和缓存
- 大数据集使用分页

### **缓存策略**
- 静态数据缓存时间：1小时
- 动态数据缓存时间：5分钟
- 用户会话缓存：30分钟
- 查询结果缓存：根据数据更新频率调整

## **安全规范**

### **权限控制**
```python
# 基于权限的访问控制
class SPUAdmin(BaseModelAdmin):
    def has_view_permission(self, request, obj=None):
        return request.user.has_perm('products.view_spu')
    
    def has_change_permission(self, request, obj=None):
        return request.user.has_perm('products.change_spu')
    
    def has_delete_permission(self, request, obj=None):
        return request.user.has_perm('products.delete_spu')
```

### **数据验证**
```python
# 模型层数据验证
class SPU(BaseModel):
    def clean(self):
        if self.base_price <= 0:
            raise ValidationError('基础价格必须大于0')
        
        if SPU.objects.filter(code=self.code).exclude(pk=self.pk).exists():
            raise ValidationError('产品编码已存在')
```

### **输入过滤**
- 所有用户输入都要进行验证和过滤
- 使用Django的内置安全机制
- 防止SQL注入和XSS攻击
- 文件上传安全检查

## **监控和日志**

### **日志配置**
```python
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': 'logs/django.log',
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'products': {
            'handlers': ['file'],
            'level': 'INFO',
            'propagate': True,
        },
    },
}
```

### **性能监控**
- 数据库查询时间监控
- API响应时间监控
- 内存使用情况监控
- 错误率和异常监控

## **部署和运维**

### **环境配置**
```python
# 开发环境
DEBUG = True
ALLOWED_HOSTS = ['localhost', '127.0.0.1']

# 生产环境
DEBUG = False
ALLOWED_HOSTS = ['your-domain.com']
SECURE_SSL_REDIRECT = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
```

### **数据备份**
- 数据库每日自动备份
- 媒体文件定期备份
- 配置文件版本控制
- 备份恢复测试

## **团队协作规范**

### **Git工作流**
```bash
# 主分支保护
main - 生产环境代码
develop - 开发环境代码

# 功能分支命名
feature/功能名称
bugfix/问题描述
hotfix/紧急修复

# 提交信息格式
feat: 添加新功能
fix: 修复问题
docs: 更新文档
style: 代码格式调整
refactor: 代码重构
test: 添加测试
chore: 构建过程或辅助工具的变动
```

### **代码审查**
- 所有代码必须经过审查才能合并
- 审查重点：功能正确性、代码质量、性能影响
- 使用Pull Request进行代码审查
- 审查通过后才能部署到生产环境

---

**记住：规范是为了提高开发效率和代码质量，而不是束缚创新**
