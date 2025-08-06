# Docker 容器管理说明

## 🚀 当前配置

### 自动启动服务
- **flow_web** (Django应用): `restart: always` - 系统重启后自动启动

### 手动启动服务  
- **flow_db** (PostgreSQL): `restart: "no"` - 需要手动启动
- **flow_redis** (Redis): `restart: "no"` - 需要手动启动  
- **flow_nginx** (Nginx): `restart: "no"` - 需要手动启动

## 📋 使用方法

### 1. 启动所有服务（推荐）
```bash
# 启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps
```

### 2. 只启动必要服务
```bash
# 启动数据库和缓存（flow应用的依赖）
docker-compose up -d db redis

# flow_web会自动启动（因为设置了restart: always）
# 如果没有自动启动，手动启动：
docker-compose up -d web
```

### 3. 启动特定服务
```bash
# 只启动数据库
docker-compose up -d db

# 只启动Redis
docker-compose up -d redis

# 启动Nginx（可选）
docker-compose up -d nginx
```

### 4. 停止服务
```bash
# 停止所有服务
docker-compose down

# 停止特定服务
docker-compose stop nginx
docker-compose stop web
```

## ⚠️ 重要提醒

### 依赖关系
- **flow_web** 依赖 **db** 和 **redis**
- 如果db或redis没有运行，flow应用会启动失败
- 建议至少保持 `db` 和 `redis` 运行

### 推荐启动顺序
1. 先启动依赖服务：`docker-compose up -d db redis`
2. 等待服务健康检查通过
3. 启动flow应用：`docker-compose up -d web`
4. 可选启动nginx：`docker-compose up -d nginx`

## 🔧 配置调整建议

如果你希望所有核心服务都自动启动，可以修改以下服务的restart策略：

```yaml
# 在docker-compose.yml中修改
db:
  restart: always    # 数据库自动启动

redis:  
  restart: always    # 缓存自动启动

web:
  restart: always    # 应用自动启动（已设置）

nginx:
  restart: "no"      # 反向代理保持手动启动
```

## 📊 服务监控

### 查看日志
```bash
# 查看所有服务日志
docker-compose logs -f

# 查看特定服务日志
docker-compose logs -f web
docker-compose logs -f db
```

### 检查服务状态
```bash
# 查看运行状态
docker-compose ps

# 查看资源使用
docker stats
```

## 🔄 系统重启后的行为

- **flow_web**: 会自动启动
- **其他服务**: 需要手动启动

如果希望完整的flow系统在重启后自动运行，建议运行：
```bash
docker-compose up -d db redis
```

然后flow_web会自动启动并连接到这些服务。
