# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

Flow 是一个基于 Django 的整木定制产品库管理系统，专注于产品数据管理、品牌管理、属性系统和智能导入功能。系统集成了 AI 驱动的智能分析和数据处理能力。

## 核心架构

### 技术栈
- **后端框架**: Django 5.1.5 + Django REST Framework 3.15.2
- **数据库**: PostgreSQL 12+
- **缓存**: Redis 5.2.1
- **任务队列**: Celery 5.4.0 (支持多队列优先级)
- **AI集成**: DeepSeek API + OpenAI 兼容接口
- **前端UI**: SimpleUI (Django Admin 主题)
- **容器化**: Docker + Docker Compose

### 核心应用模块
- **products**: 核心产品管理模块，包含完整的业务逻辑
- **menus**: 动态菜单管理系统，支持权限控制
- **user_management**: 用户权限管理系统，支持细粒度权限控制

## 关键命令

### 开发环境启动
```bash
# 完整开发环境启动
docker-compose up -d

# 数据库迁移
python manage.py migrate

# 创建管理员
python manage.py createsuperuser

# 启动开发服务器
python manage.py runserver
```

### Celery 任务管理
```bash
# 启动 Celery Worker (处理所有队列)
celery -A product_library worker -l info

# 启动指定队列 Worker
celery -A product_library worker -l info -Q ai_queue,import_queue

# 启动 Beat 调度器
celery -A product_library beat -l info

# 查看任务状态
celery -A product_library inspect active
celery -A product_library inspect stats
```

### 测试和验证
```bash
# 运行所有测试
python manage.py test

# 运行特定应用测试
python manage.py test products.tests

# 运行集成测试
python manage.py test products.tests.test_integration

# 测试 AI 功能
python manage.py test_ai_features

# 测试 AI 导入
python manage.py test_ai_import

# 测试 AI 健康状态
python manage.py test_ai_health
```

### 数据管理
```bash
# 清理产品数据
python manage.py clear_product_data

# 清理数据 (V2)
python manage.py clear_data_v2

# 设置权限
python manage.py setup_permissions

# 创建 Royana 模板
python manage.py create_royana_template

# 同步 SKU 属性
python manage.py sync_sku_attributes
```

### AI 功能管理
```bash
# 管理 AI 分析
python manage.py manage_ai_analysis

# 管理 RAG 知识库
python manage.py manage_rag_knowledge

# 持续学习
python manage.py continuous_learning

# 监控 AI 数据库性能
python manage.py monitor_ai_db_performance

# 演示增强 AI 分析
python manage.py demo_enhanced_ai_analysis
```

### 菜单管理
```bash
# 创建初始菜单
python manage.py create_initial_menus

# 清理菜单缓存
python manage.py clear_menu_cache

# 测试菜单系统
python manage.py test_menu_system

# 菜单工具
python manage.py menu_tools
```

### 部署命令
```bash
# 生产环境部署
bash scripts/deploy.sh

# 健康检查
bash scripts/health-check.sh

# 启动 Celery
bash scripts/start_celery.sh
```

## 核心业务架构

### 产品数据模型架构
系统采用模块化模型设计，主要分为以下几个业务域：

#### 基础数据模型
- **Category**: 无限级分类管理 (MPTT 树状结构)
- **Brand**: 品牌管理，包含 Logo、联系人等
- **Attribute/AttributeValue**: 灵活的属性系统，支持8种属性类型

#### 产品核心模型
- **SPU**: 标准产品单元，定义产品的基本属性和规格
- **SKU**: 库存单元，基于 SPU 的具体变体
- **SKUConfiguration**: SKU 配置管理
- **ProductImage**: 产品图片管理

#### AI 匹配系统模型
- **AsyncImportTask**: 异步导入任务
- **ImportRowData**: 导入行数据
- **ReviewQueue**: 审核队列
- **KnowledgeBase**: 知识库
- **AIAnalysisHistory**: AI 分析历史

#### 定价系统
- **ProductsPricingRule**: 产品定价规则
- **ProductsDimension**: 产品尺寸规格

### 智能 AI 导入系统

#### V3 导入系统架构
核心文件：`products/services/import_system_v3/orchestrator_v3.py`

**核心特性**：
- 智能批量分析策略 (87.5% AI 请求优化率)
- 相似性分析算法 (SequenceMatcher, 0.8阈值)
- 代表产品分析策略
- 批量审核队列管理

**处理流程**：
1. **数据预处理**: `data_transformer.py` - 标准化数据格式
2. **品牌分析**: `brand_analyzer.py` - 品牌特定处理逻辑
3. **AI分析**: `ai_product_analyzer.py` - 智能产品分析
4. **属性处理**: `intelligent_attribute_processor.py` - 智能属性提取
5. **任务调度**: `task_assignment_manager.py` - 任务分配管理

#### 多模板支持
- **Royana传统格式**: 兼容现有导入流程
- **AI数据格式**: 15列标准化格式，专为AI输出优化

### Celery 任务队列架构

#### 队列优先级配置
```python
# AI分析任务队列 (最高优先级)
'products.tasks.ai_tasks.*': {'queue': 'ai_queue', 'priority': 9}

# 导入任务队列
'products.tasks.import_tasks.*': {'queue': 'import_queue', 'priority': 8}

# 学习任务队列
'products.tasks.learning_tasks.*': {'queue': 'learning_queue', 'priority': 5}

# 监控任务队列
'products.tasks.monitoring_tasks.*': {'queue': 'monitoring_queue', 'priority': 3}
```

#### 关键任务类型
- **AI分析任务**: `ai_tasks.py` - AI驱动的产品分析
- **导入任务**: `import_tasks.py` - 数据导入处理
- **学习任务**: `learning_tasks.py` - 持续学习和优化
- **监控任务**: `monitoring_tasks.py` - 系统性能监控

### 动态菜单系统

#### SimpleUI 集成
- **动态菜单配置**: `menus/simpleui_integration.py`
- **权限中间件**: `menus/middleware.py` - 菜单权限控制
- **缓存机制**: 支持菜单缓存提升性能

#### 菜单权限管理
- **角色基础访问控制**
- **动态菜单生成**
- **缓存优化机制**

### AI 增强功能配置

#### 启用的 AI 功能
```python
AI_FEATURES = {
    'ai_quality_detection': True,        # 数据质量检测
    'ai_data_completion': True,          # 数据补全
    'ai_deepseek_integration': True,     # DeepSeek API集成
    'ai_smart_attributes': True,         # 智能属性提取
    'ai_rule_learning': True,            # 规则学习系统
}
```

#### DeepSeek API 配置
```python
DEEPSEEK_CONFIG = {
    'api_key': os.getenv('DEEPSEEK_API_KEY'),
    'base_url': 'https://api.deepseek.com/v1',
    'model': 'deepseek-chat',
    'max_tokens': 1000,
    'temperature': 0.1,
    'timeout': 30,
}
```

## 开发规范

### 模块化架构
- **文件大小限制**: 单个文件不超过500行
- **单一职责原则**: 每个模块专注一个业务域
- **代码复用**: 使用基础类和混入类避免重复

### 代码组织
```
products/
├── models/              # 模块化数据模型
│   ├── base.py          # 抽象基类
│   ├── mixins.py        # 功能混入
│   ├── category_models.py
│   └── ...
├── admin/               # Admin模块化
│   ├── base.py          # 基础Admin类
│   ├── mixins.py        # 功能混入
│   └── ...
└── services/            # 业务服务层
    ├── import_system_v3/ # V3导入系统
    └── ai_enhanced/     # AI增强服务
```

### 数据库设计原则
- **统一命名规范**: 使用 `products_` 前缀
- **合理索引设计**: 优化查询性能
- **数据完整性**: 使用外键约束和验证

### 性能优化
- **查询优化**: 使用 `select_related` 和 `prefetch_related`
- **缓存策略**: Redis 缓存频繁访问的数据
- **异步处理**: 使用 Celery 处理耗时任务

## 关键配置文件

### 环境变量配置
- `.env` - 开发环境配置
- `.env.production` - 生产环境配置

### 重要配置项
- **数据库配置**: PostgreSQL 连接设置
- **Redis配置**: 缓存和 Celery Broker
- **AI API配置**: DeepSeek API 密钥和参数
- **Celery配置**: 任务队列和调度器设置

## 测试策略

### 测试文件位置
- **集成测试**: `products/tests/test_integration.py`
- **功能测试**: `products/tests/test_*.py`
- **性能测试**: `products/tests/test_performance.py`

### 测试覆盖范围
- **AI功能测试**: AI分析和导入功能
- **数据导入测试**: 各种导入格式和场景
- **权限测试**: 用户权限和菜单访问控制
- **性能测试**: 系统响应时间和资源使用

## 部署说明

### Docker 容器化
- **开发环境**: `docker-compose.yml`
- **生产环境**: `docker-compose.production.yml`

### 部署脚本
- **主部署脚本**: `scripts/deploy.sh`
- **健康检查**: `scripts/health-check.sh`
- **服务管理**: `scripts/start_celery.sh`

### 监控和日志
- **应用日志**: Django logging 配置
- **Celery监控**: Flower (http://localhost:5555)
- **性能监控**: 实时指标收集

## 注意事项

### 开发环境
- 使用 `DEBUG=True` 进行开发
- 开发环境禁用缓存以避免调试问题
- 使用数据库存储会话而非缓存

### 生产环境
- 设置 `DEBUG=False` 并配置安全选项
- 使用缓存存储会话提升性能
- 配置适当的日志级别和轮转策略

### AI 功能
- DeepSeek API 需要有效的 API 密钥
- AI 功能可以通过配置开关控制
- 注意监控 API 使用成本和性能

## Task Master AI Instructions
**Import Task Master's development workflow commands and guidelines, treat as if import is in the main CLAUDE.md file.**
@./.taskmaster/CLAUDE.md
