#!/bin/bash

# AI驱动智能匹配系统部署脚本
# 创建日期：2025-07-28

set -euo pipefail

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 配置变量
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
COMPOSE_FILE="docker-compose.production.yml"
ENV_FILE=".env.production"
BACKUP_DIR="backups"
DEPLOY_LOG="deploy.log"

# 检查必需的文件
check_prerequisites() {
    log_info "检查部署前提条件..."
    
    # 检查Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker未安装，请先安装Docker"
        exit 1
    fi
    
    # 检查Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose未安装，请先安装Docker Compose"
        exit 1
    fi
    
    # 检查环境文件
    if [[ ! -f "$PROJECT_ROOT/$ENV_FILE" ]]; then
        log_error "环境配置文件 $ENV_FILE 不存在"
        log_info "请复制 .env.example 到 $ENV_FILE 并配置相应的环境变量"
        exit 1
    fi
    
    # 检查Docker Compose文件
    if [[ ! -f "$PROJECT_ROOT/$COMPOSE_FILE" ]]; then
        log_error "Docker Compose文件 $COMPOSE_FILE 不存在"
        exit 1
    fi
    
    log_success "前提条件检查通过"
}

# 创建备份
create_backup() {
    log_info "创建数据备份..."
    
    local backup_timestamp=$(date +"%Y%m%d_%H%M%S")
    local backup_path="$PROJECT_ROOT/$BACKUP_DIR/backup_$backup_timestamp"
    
    mkdir -p "$backup_path"
    
    # 备份数据库
    if docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" ps db | grep -q "Up"; then
        log_info "备份PostgreSQL数据库..."
        docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" exec -T db pg_dump -U flow_user flow_db > "$backup_path/database.sql"
        
        if [[ $? -eq 0 ]]; then
            log_success "数据库备份完成: $backup_path/database.sql"
        else
            log_warning "数据库备份失败，继续部署..."
        fi
    else
        log_warning "数据库容器未运行，跳过数据库备份"
    fi
    
    # 备份媒体文件
    if [[ -d "$PROJECT_ROOT/media" ]]; then
        log_info "备份媒体文件..."
        cp -r "$PROJECT_ROOT/media" "$backup_path/"
        log_success "媒体文件备份完成"
    fi
    
    # 备份配置文件
    log_info "备份配置文件..."
    cp "$PROJECT_ROOT/$ENV_FILE" "$backup_path/"
    cp "$PROJECT_ROOT/$COMPOSE_FILE" "$backup_path/"
    
    log_success "备份创建完成: $backup_path"
    echo "$backup_path" > "$PROJECT_ROOT/.last_backup"
}

# 构建镜像
build_images() {
    log_info "构建Docker镜像..."
    
    cd "$PROJECT_ROOT"
    
    # 设置构建参数
    local build_date=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    local vcs_ref=$(git rev-parse --short HEAD 2>/dev/null || echo "unknown")
    local version=$(git describe --tags --always 2>/dev/null || echo "latest")
    
    # 构建镜像
    docker-compose -f "$COMPOSE_FILE" build \
        --build-arg BUILD_DATE="$build_date" \
        --build-arg VCS_REF="$vcs_ref" \
        --build-arg VERSION="$version" \
        --no-cache
    
    if [[ $? -eq 0 ]]; then
        log_success "Docker镜像构建完成"
    else
        log_error "Docker镜像构建失败"
        exit 1
    fi
}

# 运行数据库迁移
run_migrations() {
    log_info "运行数据库迁移..."
    
    cd "$PROJECT_ROOT"
    
    # 等待数据库启动
    docker-compose -f "$COMPOSE_FILE" up -d db redis
    sleep 10
    
    # 运行迁移
    docker-compose -f "$COMPOSE_FILE" run --rm web python manage.py migrate
    
    if [[ $? -eq 0 ]]; then
        log_success "数据库迁移完成"
    else
        log_error "数据库迁移失败"
        exit 1
    fi
}

# 收集静态文件
collect_static() {
    log_info "收集静态文件..."
    
    cd "$PROJECT_ROOT"
    
    docker-compose -f "$COMPOSE_FILE" run --rm web python manage.py collectstatic --noinput --clear
    
    if [[ $? -eq 0 ]]; then
        log_success "静态文件收集完成"
    else
        log_error "静态文件收集失败"
        exit 1
    fi
}

# 启动服务
start_services() {
    log_info "启动服务..."
    
    cd "$PROJECT_ROOT"
    
    # 启动所有服务
    docker-compose -f "$COMPOSE_FILE" up -d
    
    if [[ $? -eq 0 ]]; then
        log_success "服务启动完成"
    else
        log_error "服务启动失败"
        exit 1
    fi
    
    # 等待服务就绪
    log_info "等待服务就绪..."
    sleep 30
    
    # 检查服务状态
    check_services_health
}

# 检查服务健康状态
check_services_health() {
    log_info "检查服务健康状态..."
    
    cd "$PROJECT_ROOT"
    
    local services=("web" "celery_worker" "celery_beat" "db" "redis" "nginx")
    local failed_services=()
    
    for service in "${services[@]}"; do
        if docker-compose -f "$COMPOSE_FILE" ps "$service" | grep -q "Up"; then
            log_success "$service 服务运行正常"
        else
            log_error "$service 服务运行异常"
            failed_services+=("$service")
        fi
    done
    
    if [[ ${#failed_services[@]} -eq 0 ]]; then
        log_success "所有服务运行正常"
    else
        log_error "以下服务运行异常: ${failed_services[*]}"
        return 1
    fi
    
    # 检查Web服务响应
    log_info "检查Web服务响应..."
    local max_attempts=10
    local attempt=1
    
    while [[ $attempt -le $max_attempts ]]; do
        if curl -f -s http://localhost/health/ > /dev/null; then
            log_success "Web服务响应正常"
            return 0
        else
            log_info "等待Web服务响应... ($attempt/$max_attempts)"
            sleep 5
            ((attempt++))
        fi
    done
    
    log_error "Web服务响应超时"
    return 1
}

# 运行系统测试
run_system_tests() {
    log_info "运行系统测试..."
    
    cd "$PROJECT_ROOT"
    
    # 运行集成测试
    docker-compose -f "$COMPOSE_FILE" run --rm web python manage.py test products.tests.test_integration --verbosity=2
    
    if [[ $? -eq 0 ]]; then
        log_success "系统测试通过"
    else
        log_error "系统测试失败"
        return 1
    fi
}

# 清理旧镜像
cleanup_old_images() {
    log_info "清理旧的Docker镜像..."
    
    # 删除未使用的镜像
    docker image prune -f
    
    # 删除悬空镜像
    docker images -f "dangling=true" -q | xargs -r docker rmi
    
    log_success "镜像清理完成"
}

# 显示部署信息
show_deployment_info() {
    log_success "部署完成！"
    echo
    echo "=== 部署信息 ==="
    echo "部署时间: $(date)"
    echo "项目路径: $PROJECT_ROOT"
    echo "Compose文件: $COMPOSE_FILE"
    echo "环境文件: $ENV_FILE"
    echo
    echo "=== 服务访问地址 ==="
    echo "Web应用: http://localhost"
    echo "管理后台: http://localhost/admin/"
    echo "Flower监控: http://localhost:5555"
    echo "Grafana仪表板: http://localhost:3000"
    echo "Prometheus: http://localhost:9090"
    echo
    echo "=== 常用命令 ==="
    echo "查看服务状态: docker-compose -f $COMPOSE_FILE ps"
    echo "查看日志: docker-compose -f $COMPOSE_FILE logs -f [service_name]"
    echo "停止服务: docker-compose -f $COMPOSE_FILE down"
    echo "重启服务: docker-compose -f $COMPOSE_FILE restart [service_name]"
    echo
}

# 回滚函数
rollback() {
    log_warning "开始回滚..."
    
    if [[ -f "$PROJECT_ROOT/.last_backup" ]]; then
        local backup_path=$(cat "$PROJECT_ROOT/.last_backup")
        
        if [[ -d "$backup_path" ]]; then
            log_info "从备份恢复: $backup_path"
            
            # 停止服务
            docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" down
            
            # 恢复数据库
            if [[ -f "$backup_path/database.sql" ]]; then
                log_info "恢复数据库..."
                docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" up -d db
                sleep 10
                docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" exec -T db psql -U flow_user -d flow_db < "$backup_path/database.sql"
            fi
            
            # 恢复媒体文件
            if [[ -d "$backup_path/media" ]]; then
                log_info "恢复媒体文件..."
                rm -rf "$PROJECT_ROOT/media"
                cp -r "$backup_path/media" "$PROJECT_ROOT/"
            fi
            
            # 重启服务
            docker-compose -f "$PROJECT_ROOT/$COMPOSE_FILE" up -d
            
            log_success "回滚完成"
        else
            log_error "备份目录不存在: $backup_path"
        fi
    else
        log_error "没有找到备份信息"
    fi
}

# 主函数
main() {
    local start_time=$(date +%s)
    
    log_info "开始部署AI驱动智能匹配系统..."
    
    # 解析命令行参数
    local skip_backup=false
    local skip_tests=false
    local force_rebuild=false
    
    while [[ $# -gt 0 ]]; do
        case $1 in
            --skip-backup)
                skip_backup=true
                shift
                ;;
            --skip-tests)
                skip_tests=true
                shift
                ;;
            --force-rebuild)
                force_rebuild=true
                shift
                ;;
            --rollback)
                rollback
                exit 0
                ;;
            -h|--help)
                echo "用法: $0 [选项]"
                echo "选项:"
                echo "  --skip-backup    跳过备份步骤"
                echo "  --skip-tests     跳过系统测试"
                echo "  --force-rebuild  强制重新构建镜像"
                echo "  --rollback       回滚到上一个备份"
                echo "  -h, --help       显示帮助信息"
                exit 0
                ;;
            *)
                log_error "未知选项: $1"
                exit 1
                ;;
        esac
    done
    
    # 执行部署步骤
    check_prerequisites
    
    if [[ "$skip_backup" != true ]]; then
        create_backup
    fi
    
    if [[ "$force_rebuild" == true ]]; then
        build_images
    fi
    
    run_migrations
    collect_static
    start_services
    
    if [[ "$skip_tests" != true ]]; then
        if ! run_system_tests; then
            log_error "系统测试失败，是否继续部署？(y/N)"
            read -r response
            if [[ "$response" != "y" && "$response" != "Y" ]]; then
                log_info "部署已取消"
                exit 1
            fi
        fi
    fi
    
    cleanup_old_images
    
    local end_time=$(date +%s)
    local duration=$((end_time - start_time))
    
    show_deployment_info
    log_success "部署耗时: ${duration}秒"
}

# 错误处理
trap 'log_error "部署过程中发生错误，请检查日志"; exit 1' ERR

# 执行主函数
main "$@" 2>&1 | tee "$PROJECT_ROOT/$DEPLOY_LOG"
