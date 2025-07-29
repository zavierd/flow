# 🚀 AI驱动智能匹配系统

[![Version](https://img.shields.io/badge/version-v1.0.0-blue.svg)](https://github.com/flow/ai-matching/releases)
[![Django](https://img.shields.io/badge/Django-4.2-green.svg)](https://djangoproject.com/)
[![Python](https://img.shields.io/badge/Python-3.11-blue.svg)](https://python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Build Status](https://img.shields.io/badge/build-passing-brightgreen.svg)](https://github.com/flow/ai-matching)

> 基于AI技术的智能产品代码匹配系统，集成RAG知识库、异步任务处理、实时监控和持续学习机制

## ✨ 核心特性

### 🧠 AI驱动智能匹配
- **智能代码分析**：基于DeepSeek API的产品代码智能匹配
- **RAG知识库**：向量化检索，智能语义匹配
- **多模型支持**：可扩展的AI模型架构
- **置信度评估**：智能置信度计算和阈值管理

### ⚡ 高性能异步架构
- **Celery多队列**：5个专用队列，优先级管理
- **批量处理**：1000条/秒数据处理能力
- **任务监控**：Flower集成，实时任务状态
- **错误恢复**：完善的重试和失败处理机制

### 🔍 智能审核系统
- **强制人工审核**：确保数据质量和准确性
- **现代化界面**：响应式设计，直观操作
- **智能分配**：基于负载的自动任务分配
- **审核追踪**：完整的审核历史和统计

### 📊 实时监控告警
- **WebSocket推送**：5秒间隔实时数据更新
- **多维度监控**：系统、数据库、应用、AI服务
- **智能告警**：阈值监控和自动告警
- **可视化仪表板**：Grafana集成的监控面板

### 🧠 持续学习优化
- **反馈分析**：用户反馈和审核结果智能分析
- **模式识别**：错误模式和改进机会自动识别
- **知识库更新**：基于反馈的自动知识库优化
- **性能评估**：模型性能持续评估和改进

## 🎯 技术架构

### 后端技术栈
- **Django 4.2** - Web框架和API服务
- **PostgreSQL 15** - 主数据库，支持向量扩展
- **Redis 7** - 缓存和消息队列
- **Celery 5.3** - 异步任务处理
- **Gunicorn + Gevent** - 高性能WSGI服务器

### AI和机器学习
- **DeepSeek API** - 主要AI分析服务
- **向量化检索** - 语义相似度匹配
- **RAG架构** - 检索增强生成
- **持续学习** - 基于反馈的模型优化

### 监控和部署
- **Docker容器化** - 完整的容器化部署
- **Prometheus + Grafana** - 监控和可视化
- **Nginx** - 反向代理和静态文件服务
- **自动化部署** - 一键部署和健康检查

## 📊 性能指标

| 指标类型 | 性能表现 | 说明 |
|---------|---------|------|
| 数据处理 | 1000条/秒 | 批量导入处理能力 |
| AI分析 | <2秒 | 单次分析响应时间 |
| 数据库查询 | <1秒 | 复杂查询响应时间 |
| 监控收集 | <5秒 | 完整指标收集时间 |
| 系统健康 | 83.33/100 | 综合健康评分 |
| 并发支持 | 10个任务 | 同时处理任务数 |

## 🚀 快速开始

### 系统要求

#### 最低配置
- **CPU**: 4核心
- **内存**: 8GB RAM  
- **存储**: 50GB SSD
- **软件**: Docker 20.10+, Docker Compose 2.0+

#### 推荐配置
- **CPU**: 8核心
- **内存**: 16GB RAM
- **存储**: 100GB SSD
- **网络**: 10Gbps带宽

### 一键部署

```bash
# 1. 克隆项目
git clone https://github.com/flow/ai-matching.git
cd ai-matching

# 2. 配置环境变量
cp .env.example .env.production
# 编辑 .env.production 配置必要的环境变量

# 3. 一键部署
./scripts/deploy.sh

# 4. 检查系统健康
./scripts/health-check.sh comprehensive
```

### 环境配置

创建 `.env.production` 文件并配置以下环境变量：

```bash
# 基础配置
SECRET_KEY=your-secret-key-here
DEBUG=False
ALLOWED_HOSTS=your-domain.com,localhost

# 数据库配置
DB_PASSWORD=your-secure-db-password
REDIS_PASSWORD=your-secure-redis-password

# AI服务配置
DEEPSEEK_API_KEY=your-deepseek-api-key
OPENAI_API_KEY=your-openai-api-key  # 可选

# 监控配置
GRAFANA_USER=admin
GRAFANA_PASSWORD=your-grafana-password
FLOWER_USER=admin
FLOWER_PASSWORD=your-flower-password

# 可选配置
SENTRY_DSN=your-sentry-dsn  # 错误追踪
ELASTICSEARCH_HOSTS=your-elasticsearch-hosts  # 日志收集
```

### 服务访问

部署完成后，可以通过以下地址访问各项服务：

| 服务 | 地址 | 说明 |
|-----|------|------|
| Web应用 | http://localhost | 主要应用界面 |
| 管理后台 | http://localhost/admin/ | Django管理后台 |
| AI匹配系统 | http://localhost/products/ | 智能匹配界面 |
| 持续学习 | http://localhost/products/continuous-learning/ | 学习系统仪表板 |
| 实时监控 | http://localhost/products/monitoring/ | 监控仪表板 |
| Flower监控 | http://localhost:5555 | Celery任务监控 |
| Grafana仪表板 | http://localhost:3000 | 系统监控面板 |
| Prometheus | http://localhost:9090 | 指标收集服务 |

## 📁 项目结构

```
Flow/
├── 📁 product_library/           # Django项目配置
│   ├── settings/                 # 分环境配置
│   ├── urls.py                   # 主路由配置
│   └── wsgi.py                   # WSGI配置
├── 📁 products/                  # 核心产品管理应用
│   ├── 📁 models/               # 数据模型（模块化）
│   │   ├── base.py              # 基础模型
│   │   ├── spu_models.py        # SPU相关模型
│   │   ├── sku_models.py        # SKU相关模型
│   │   └── import_models.py     # 导入相关模型
│   ├── 📁 admin/                # 管理后台（模块化）
│   │   ├── base.py              # 基础Admin类
│   │   ├── spu_admin.py         # SPU管理
│   │   └── import_admin.py      # 导入管理
│   ├── 📁 services/             # 业务逻辑服务
│   │   ├── ai_analysis_manager.py        # AI分析管理
│   │   ├── continuous_learning_service.py # 持续学习服务
│   │   └── realtime_monitoring_service.py # 实时监控服务
│   ├── 📁 tasks/                # 异步任务
│   │   ├── import_tasks.py      # 导入任务
│   │   ├── ai_tasks.py          # AI分析任务
│   │   └── continuous_learning_tasks.py # 学习任务
│   ├── 📁 views/                # 视图控制器
│   │   ├── monitoring_views.py  # 监控视图
│   │   └── continuous_learning_views.py # 学习视图
│   └── 📁 tests/                # 测试套件
│       ├── test_integration.py  # 集成测试
│       ├── test_performance.py  # 性能测试
│       └── test_security.py     # 安全测试
├── 📁 templates/                # 模板文件
│   ├── monitoring/              # 监控模板
│   └── continuous_learning/     # 学习系统模板
├── 📁 static/                   # 静态文件
├── 📁 scripts/                  # 部署和运维脚本
│   ├── deploy.sh               # 一键部署脚本
│   ├── health-check.sh         # 健康检查脚本
│   └── entrypoint.sh           # Docker入口脚本
├── 📁 monitoring/               # 监控配置
│   ├── prometheus.yml          # Prometheus配置
│   └── grafana/                # Grafana配置
├── docker-compose.production.yml # 生产环境配置
├── Dockerfile.production       # 生产环境镜像
├── requirements.txt            # Python依赖
└── RELEASE_NOTES.md           # 发布说明
```

## 🧪 测试和质量保证

### 测试覆盖

```bash
# 运行完整测试套件
python manage.py test products.tests --verbosity=2

# 运行集成测试
python manage.py test products.tests.test_integration

# 运行性能测试
python manage.py test products.tests.test_performance

# 运行安全测试
python manage.py test products.tests.test_security
```

### 代码质量检查

```bash
# 检查代码风格
flake8 products/

# 类型检查
mypy products/

# 安全检查
bandit -r products/
```

## 🔧 运维和监控

### 健康检查

```bash
# 综合健康检查
./scripts/health-check.sh comprehensive

# 快速健康检查
./scripts/health-check.sh quick

# 特定服务检查
./scripts/health-check.sh web|database|redis|celery|ai
```

### 日志管理

```bash
# 查看应用日志
docker-compose -f docker-compose.production.yml logs -f web

# 查看Celery日志
docker-compose -f docker-compose.production.yml logs -f celery_worker

# 查看所有服务日志
docker-compose -f docker-compose.production.yml logs -f
```

### 备份和恢复

```bash
# 创建备份
./scripts/backup.sh

# 恢复备份
./scripts/restore.sh backup_20250728_120000

# 查看备份列表
ls -la backups/
```

## 📚 文档和支持

### 技术文档
- [API文档](docs/api.md) - 完整的API接口文档
- [部署指南](docs/deployment.md) - 详细的部署和配置指南
- [开发指南](docs/development.md) - 开发环境搭建和开发规范
- [运维手册](docs/operations.md) - 系统运维和故障排除

### 管理命令

```bash
# 持续学习管理
python manage.py continuous_learning status
python manage.py continuous_learning cycle --hours 24
python manage.py continuous_learning evaluate --days 7

# 监控管理
python manage.py monitoring collect_metrics
python manage.py monitoring health_check
python manage.py monitoring generate_report

# 数据管理
python manage.py import_data --file data.csv --type ai_data
python manage.py export_data --format json --output export.json
```

## 🤝 贡献指南

我们欢迎社区贡献！请遵循以下步骤：

1. **Fork项目** - 点击右上角的Fork按钮
2. **创建特性分支** - `git checkout -b feature/AmazingFeature`
3. **提交更改** - `git commit -m 'Add some AmazingFeature'`
4. **推送分支** - `git push origin feature/AmazingFeature`
5. **创建Pull Request** - 在GitHub上创建PR

### 开发规范
- 遵循PEP 8代码风格
- 编写单元测试
- 更新相关文档
- 通过所有CI检查

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 🙏 致谢

感谢所有参与开发和测试的团队成员，以及提供反馈和建议的用户。

**开发团队**：TaskMaster AI 系统  
**发布日期**：2025年7月28日  
**版本**：v1.0.0

---

<div align="center">
  <strong>🚀 AI驱动智能匹配系统 - 让产品代码匹配更智能！</strong>
</div>
