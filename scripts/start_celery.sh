#!/bin/bash

# AI匹配系统Celery启动脚本
# 创建日期：2025-07-28

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 项目根目录
PROJECT_ROOT="/Users/zavier/Desktop/Flow"
cd "$PROJECT_ROOT"

# 日志目录
LOG_DIR="$PROJECT_ROOT/logs/celery"
mkdir -p "$LOG_DIR"

# 环境变量
export DB_HOST=localhost
export DJANGO_SETTINGS_MODULE=product_library.settings

echo -e "${BLUE}🚀 启动AI匹配系统Celery服务${NC}"
echo "项目目录: $PROJECT_ROOT"
echo "日志目录: $LOG_DIR"
echo ""

# 检查Redis连接
echo -e "${YELLOW}📡 检查Redis连接...${NC}"
if ! redis-cli -h flow_redis -p 6379 ping > /dev/null 2>&1; then
    if ! redis-cli -h localhost -p 6379 ping > /dev/null 2>&1; then
        echo -e "${RED}❌ Redis连接失败，请确保Redis服务正在运行${NC}"
        exit 1
    else
        echo -e "${GREEN}✅ Redis连接成功 (localhost)${NC}"
        export CELERY_BROKER_URL="redis://localhost:6379/1"
        export CELERY_RESULT_BACKEND="redis://localhost:6379/2"
    fi
else
    echo -e "${GREEN}✅ Redis连接成功 (flow_redis)${NC}"
fi

# 检查数据库连接
echo -e "${YELLOW}🗄️  检查数据库连接...${NC}"
if python3 manage.py check --database default > /dev/null 2>&1; then
    echo -e "${GREEN}✅ 数据库连接成功${NC}"
else
    echo -e "${RED}❌ 数据库连接失败${NC}"
    exit 1
fi

# 启动函数
start_worker() {
    local queue_name=$1
    local concurrency=${2:-2}
    local log_level=${3:-info}
    
    echo -e "${BLUE}🔧 启动 $queue_name 队列Worker (并发数: $concurrency)${NC}"
    
    celery -A product_library worker \
        --loglevel=$log_level \
        --concurrency=$concurrency \
        --queues=$queue_name \
        --hostname="$queue_name@%h" \
        --logfile="$LOG_DIR/worker_$queue_name.log" \
        --pidfile="$LOG_DIR/worker_$queue_name.pid" \
        --detach
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ $queue_name Worker启动成功${NC}"
    else
        echo -e "${RED}❌ $queue_name Worker启动失败${NC}"
        return 1
    fi
}

start_beat() {
    echo -e "${BLUE}⏰ 启动Celery Beat调度器${NC}"
    
    celery -A product_library beat \
        --loglevel=info \
        --scheduler=django_celery_beat.schedulers:DatabaseScheduler \
        --logfile="$LOG_DIR/beat.log" \
        --pidfile="$LOG_DIR/beat.pid" \
        --detach
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Celery Beat启动成功${NC}"
    else
        echo -e "${RED}❌ Celery Beat启动失败${NC}"
        return 1
    fi
}

start_flower() {
    echo -e "${BLUE}🌸 启动Flower监控界面${NC}"
    
    # 检查是否安装了flower
    if ! python3 -c "import flower" > /dev/null 2>&1; then
        echo -e "${YELLOW}⚠️  Flower未安装，跳过启动${NC}"
        return 0
    fi
    
    celery -A product_library flower \
        --port=5555 \
        --logfile="$LOG_DIR/flower.log" \
        --pidfile="$LOG_DIR/flower.pid" \
        --detach
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ Flower启动成功 (http://localhost:5555)${NC}"
    else
        echo -e "${RED}❌ Flower启动失败${NC}"
        return 1
    fi
}

# 停止所有Celery进程
stop_all() {
    echo -e "${YELLOW}🛑 停止所有Celery进程...${NC}"
    
    # 停止所有worker
    for pidfile in "$LOG_DIR"/worker_*.pid; do
        if [ -f "$pidfile" ]; then
            pid=$(cat "$pidfile")
            if kill -0 "$pid" 2>/dev/null; then
                echo "停止Worker进程: $pid"
                kill -TERM "$pid"
                sleep 2
                if kill -0 "$pid" 2>/dev/null; then
                    kill -KILL "$pid"
                fi
            fi
            rm -f "$pidfile"
        fi
    done
    
    # 停止beat
    if [ -f "$LOG_DIR/beat.pid" ]; then
        pid=$(cat "$LOG_DIR/beat.pid")
        if kill -0 "$pid" 2>/dev/null; then
            echo "停止Beat进程: $pid"
            kill -TERM "$pid"
        fi
        rm -f "$LOG_DIR/beat.pid"
    fi
    
    # 停止flower
    if [ -f "$LOG_DIR/flower.pid" ]; then
        pid=$(cat "$LOG_DIR/flower.pid")
        if kill -0 "$pid" 2>/dev/null; then
            echo "停止Flower进程: $pid"
            kill -TERM "$pid"
        fi
        rm -f "$LOG_DIR/flower.pid"
    fi
    
    echo -e "${GREEN}✅ 所有进程已停止${NC}"
}

# 显示状态
show_status() {
    echo -e "${BLUE}📊 Celery服务状态${NC}"
    echo ""
    
    # 检查worker状态
    for pidfile in "$LOG_DIR"/worker_*.pid; do
        if [ -f "$pidfile" ]; then
            queue_name=$(basename "$pidfile" .pid | sed 's/worker_//')
            pid=$(cat "$pidfile")
            if kill -0 "$pid" 2>/dev/null; then
                echo -e "${GREEN}✅ $queue_name Worker (PID: $pid) - 运行中${NC}"
            else
                echo -e "${RED}❌ $queue_name Worker - 已停止${NC}"
                rm -f "$pidfile"
            fi
        fi
    done
    
    # 检查beat状态
    if [ -f "$LOG_DIR/beat.pid" ]; then
        pid=$(cat "$LOG_DIR/beat.pid")
        if kill -0 "$pid" 2>/dev/null; then
            echo -e "${GREEN}✅ Celery Beat (PID: $pid) - 运行中${NC}"
        else
            echo -e "${RED}❌ Celery Beat - 已停止${NC}"
            rm -f "$LOG_DIR/beat.pid"
        fi
    else
        echo -e "${RED}❌ Celery Beat - 未启动${NC}"
    fi
    
    # 检查flower状态
    if [ -f "$LOG_DIR/flower.pid" ]; then
        pid=$(cat "$LOG_DIR/flower.pid")
        if kill -0 "$pid" 2>/dev/null; then
            echo -e "${GREEN}✅ Flower (PID: $pid) - 运行中 (http://localhost:5555)${NC}"
        else
            echo -e "${RED}❌ Flower - 已停止${NC}"
            rm -f "$LOG_DIR/flower.pid"
        fi
    else
        echo -e "${RED}❌ Flower - 未启动${NC}"
    fi
}

# 主逻辑
case "${1:-start}" in
    start)
        echo -e "${GREEN}🚀 启动AI匹配系统Celery服务${NC}"
        
        # 启动专用队列的Worker
        start_worker "import_queue" 4 "info"      # 导入队列，高并发
        start_worker "ai_queue" 2 "info"          # AI分析队列，中等并发
        start_worker "learning_queue" 1 "info"    # 学习队列，低并发
        start_worker "monitoring_queue" 1 "info"  # 监控队列，低并发
        start_worker "default" 2 "info"           # 默认队列
        
        # 启动Beat调度器
        start_beat
        
        # 启动Flower监控（可选）
        start_flower
        
        echo ""
        echo -e "${GREEN}🎉 所有Celery服务启动完成！${NC}"
        echo ""
        show_status
        ;;
        
    stop)
        stop_all
        ;;
        
    restart)
        stop_all
        sleep 3
        $0 start
        ;;
        
    status)
        show_status
        ;;
        
    logs)
        queue=${2:-all}
        if [ "$queue" = "all" ]; then
            echo -e "${BLUE}📋 显示所有日志${NC}"
            tail -f "$LOG_DIR"/*.log
        else
            echo -e "${BLUE}📋 显示 $queue 日志${NC}"
            tail -f "$LOG_DIR/worker_$queue.log"
        fi
        ;;
        
    test)
        echo -e "${BLUE}🧪 测试Celery任务${NC}"
        python3 -c "
from product_library.celery import debug_task, health_check
print('发送测试任务...')
result = debug_task.delay()
print(f'任务ID: {result.id}')
print('发送健康检查任务...')
health_result = health_check.delay()
print(f'健康检查结果: {health_result.get(timeout=10)}')
"
        ;;
        
    *)
        echo "用法: $0 {start|stop|restart|status|logs [queue]|test}"
        echo ""
        echo "命令说明:"
        echo "  start   - 启动所有Celery服务"
        echo "  stop    - 停止所有Celery服务"
        echo "  restart - 重启所有Celery服务"
        echo "  status  - 显示服务状态"
        echo "  logs    - 显示日志 (可指定队列名)"
        echo "  test    - 测试Celery任务"
        echo ""
        echo "队列列表:"
        echo "  import_queue     - 导入任务队列"
        echo "  ai_queue         - AI分析队列"
        echo "  learning_queue   - 学习任务队列"
        echo "  monitoring_queue - 监控任务队列"
        echo "  default          - 默认队列"
        exit 1
        ;;
esac
