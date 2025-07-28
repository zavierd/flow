#!/bin/bash

# AI驱动智能匹配系统健康检查脚本
# 创建日期：2025-07-28

set -euo pipefail

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 配置变量
HEALTH_CHECK_TIMEOUT=10
MAX_RETRIES=3
RETRY_DELAY=2

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1" >&2
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1" >&2
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1" >&2
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1" >&2
}

# 检查HTTP服务
check_http_service() {
    local url="$1"
    local service_name="$2"
    local expected_status="${3:-200}"
    
    log_info "检查 $service_name 服务: $url"
    
    local retry_count=0
    while [[ $retry_count -lt $MAX_RETRIES ]]; do
        if curl -f -s -m "$HEALTH_CHECK_TIMEOUT" "$url" > /dev/null 2>&1; then
            local status_code=$(curl -s -o /dev/null -w "%{http_code}" -m "$HEALTH_CHECK_TIMEOUT" "$url")
            if [[ "$status_code" == "$expected_status" ]]; then
                log_success "$service_name 服务健康"
                return 0
            else
                log_warning "$service_name 返回状态码: $status_code (期望: $expected_status)"
            fi
        else
            log_warning "$service_name 服务无响应 (尝试 $((retry_count + 1))/$MAX_RETRIES)"
        fi
        
        ((retry_count++))
        if [[ $retry_count -lt $MAX_RETRIES ]]; then
            sleep "$RETRY_DELAY"
        fi
    done
    
    log_error "$service_name 服务不健康"
    return 1
}

# 检查数据库连接
check_database() {
    log_info "检查数据库连接"
    
    if command -v python3 &> /dev/null; then
        # 使用Django管理命令检查数据库
        if python3 manage.py check --database default > /dev/null 2>&1; then
            log_success "数据库连接正常"
            return 0
        fi
    fi
    
    # 备用检查：使用psql
    if command -v psql &> /dev/null && [[ -n "${DATABASE_URL:-}" ]]; then
        if psql "$DATABASE_URL" -c "SELECT 1;" > /dev/null 2>&1; then
            log_success "数据库连接正常"
            return 0
        fi
    fi
    
    # 备用检查：使用netcat检查端口
    local db_host="${DB_HOST:-localhost}"
    local db_port="${DB_PORT:-5432}"
    
    if nc -z "$db_host" "$db_port" 2>/dev/null; then
        log_success "数据库端口可达"
        return 0
    fi
    
    log_error "数据库连接失败"
    return 1
}

# 检查Redis连接
check_redis() {
    log_info "检查Redis连接"
    
    local redis_host="${REDIS_HOST:-localhost}"
    local redis_port="${REDIS_PORT:-6379}"
    
    # 使用redis-cli检查
    if command -v redis-cli &> /dev/null; then
        if redis-cli -h "$redis_host" -p "$redis_port" ping > /dev/null 2>&1; then
            log_success "Redis连接正常"
            return 0
        fi
    fi
    
    # 备用检查：使用netcat检查端口
    if nc -z "$redis_host" "$redis_port" 2>/dev/null; then
        log_success "Redis端口可达"
        return 0
    fi
    
    log_error "Redis连接失败"
    return 1
}

# 检查Celery Worker
check_celery_worker() {
    log_info "检查Celery Worker"
    
    if command -v celery &> /dev/null; then
        # 检查Celery状态
        if celery -A product_library inspect ping > /dev/null 2>&1; then
            log_success "Celery Worker正常"
            return 0
        fi
    fi
    
    log_error "Celery Worker不可用"
    return 1
}

# 检查磁盘空间
check_disk_space() {
    log_info "检查磁盘空间"
    
    local threshold=90  # 90%阈值
    local usage=$(df / | awk 'NR==2 {print $5}' | sed 's/%//')
    
    if [[ "$usage" -lt "$threshold" ]]; then
        log_success "磁盘空间充足 (使用率: ${usage}%)"
        return 0
    else
        log_error "磁盘空间不足 (使用率: ${usage}%)"
        return 1
    fi
}

# 检查内存使用
check_memory() {
    log_info "检查内存使用"
    
    if command -v free &> /dev/null; then
        local mem_usage=$(free | awk 'NR==2{printf "%.0f", $3*100/$2}')
        local threshold=90  # 90%阈值
        
        if [[ "$mem_usage" -lt "$threshold" ]]; then
            log_success "内存使用正常 (使用率: ${mem_usage}%)"
            return 0
        else
            log_warning "内存使用较高 (使用率: ${mem_usage}%)"
            return 1
        fi
    fi
    
    log_warning "无法检查内存使用情况"
    return 0
}

# 检查CPU负载
check_cpu_load() {
    log_info "检查CPU负载"
    
    if command -v uptime &> /dev/null; then
        local load_avg=$(uptime | awk -F'load average:' '{print $2}' | awk '{print $1}' | sed 's/,//')
        local cpu_count=$(nproc 2>/dev/null || echo "1")
        local load_threshold=$(echo "$cpu_count * 2" | bc 2>/dev/null || echo "2")
        
        if (( $(echo "$load_avg < $load_threshold" | bc -l 2>/dev/null || echo "1") )); then
            log_success "CPU负载正常 (负载: $load_avg, CPU数: $cpu_count)"
            return 0
        else
            log_warning "CPU负载较高 (负载: $load_avg, CPU数: $cpu_count)"
            return 1
        fi
    fi
    
    log_warning "无法检查CPU负载"
    return 0
}

# 检查日志文件
check_log_files() {
    log_info "检查日志文件"
    
    local log_dir="${LOG_DIR:-/app/logs}"
    local max_size_mb=100  # 100MB阈值
    
    if [[ -d "$log_dir" ]]; then
        local large_logs=$(find "$log_dir" -name "*.log" -size +${max_size_mb}M 2>/dev/null || true)
        
        if [[ -z "$large_logs" ]]; then
            log_success "日志文件大小正常"
            return 0
        else
            log_warning "发现大型日志文件:"
            echo "$large_logs" | while read -r log_file; do
                local size=$(du -h "$log_file" | cut -f1)
                log_warning "  $log_file ($size)"
            done
            return 1
        fi
    else
        log_warning "日志目录不存在: $log_dir"
        return 0
    fi
}

# 检查AI服务
check_ai_services() {
    log_info "检查AI服务"
    
    # 检查API密钥是否配置
    if [[ -z "${OPENAI_API_KEY:-}" && -z "${DEEPSEEK_API_KEY:-}" ]]; then
        log_error "AI服务API密钥未配置"
        return 1
    fi
    
    # 简单的AI服务可用性检查
    if command -v python3 &> /dev/null; then
        if python3 -c "
import os
import sys
sys.path.append('/app')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'product_library.settings')
import django
django.setup()
from products.services.ai_analysis_manager import AIAnalysisManager
manager = AIAnalysisManager()
status = manager.get_service_status()
print('AI服务状态检查完成')
" > /dev/null 2>&1; then
            log_success "AI服务配置正常"
            return 0
        fi
    fi
    
    log_warning "AI服务状态未知"
    return 0
}

# 综合健康检查
comprehensive_health_check() {
    log_info "开始综合健康检查..."
    
    local checks=(
        "check_http_service http://localhost:8000/health/ Django应用"
        "check_database"
        "check_redis"
        "check_celery_worker"
        "check_disk_space"
        "check_memory"
        "check_cpu_load"
        "check_log_files"
        "check_ai_services"
    )
    
    local passed=0
    local total=${#checks[@]}
    
    for check in "${checks[@]}"; do
        if eval "$check"; then
            ((passed++))
        fi
        echo
    done
    
    # 计算健康分数
    local health_score=$(( (passed * 100) / total ))
    
    echo "=== 健康检查结果 ==="
    echo "通过检查: $passed/$total"
    echo "健康分数: $health_score%"
    
    if [[ $health_score -ge 80 ]]; then
        log_success "系统整体健康状况良好"
        return 0
    elif [[ $health_score -ge 60 ]]; then
        log_warning "系统健康状况一般，建议关注"
        return 1
    else
        log_error "系统健康状况不佳，需要立即处理"
        return 2
    fi
}

# 快速健康检查（用于Docker健康检查）
quick_health_check() {
    # 只检查关键服务
    if check_http_service "http://localhost:8000/health/" "Django应用" > /dev/null 2>&1; then
        exit 0
    else
        exit 1
    fi
}

# 主函数
main() {
    case "${1:-comprehensive}" in
        "quick")
            quick_health_check
            ;;
        "comprehensive")
            comprehensive_health_check
            ;;
        "web")
            check_http_service "http://localhost:8000/health/" "Django应用"
            ;;
        "database")
            check_database
            ;;
        "redis")
            check_redis
            ;;
        "celery")
            check_celery_worker
            ;;
        "system")
            check_disk_space && check_memory && check_cpu_load
            ;;
        "ai")
            check_ai_services
            ;;
        *)
            echo "用法: $0 [quick|comprehensive|web|database|redis|celery|system|ai]"
            echo "  quick         - 快速健康检查（用于Docker）"
            echo "  comprehensive - 综合健康检查（默认）"
            echo "  web          - 检查Web服务"
            echo "  database     - 检查数据库"
            echo "  redis        - 检查Redis"
            echo "  celery       - 检查Celery"
            echo "  system       - 检查系统资源"
            echo "  ai           - 检查AI服务"
            exit 1
            ;;
    esac
}

# 执行主函数
main "$@"
