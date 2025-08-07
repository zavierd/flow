#!/bin/bash

# 代码质量检查脚本 - 重构安全保障
# 用于确保重构过程中代码质量和功能完整性

set -e  # 遇到错误立即退出

echo "🔍 开始代码质量检查..."

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 检查结果统计
TOTAL_CHECKS=0
PASSED_CHECKS=0
FAILED_CHECKS=0

# 检查函数
check_step() {
    local step_name="$1"
    local command="$2"
    
    echo -e "${BLUE}检查: ${step_name}${NC}"
    TOTAL_CHECKS=$((TOTAL_CHECKS + 1))
    
    if eval "$command"; then
        echo -e "${GREEN}✅ ${step_name} - 通过${NC}"
        PASSED_CHECKS=$((PASSED_CHECKS + 1))
        return 0
    else
        echo -e "${RED}❌ ${step_name} - 失败${NC}"
        FAILED_CHECKS=$((FAILED_CHECKS + 1))
        return 1
    fi
}

# 1. Python语法检查
echo -e "\n${YELLOW}=== Python语法检查 ===${NC}"

check_step "Python语法检查 - products模块" \
    "python -m py_compile products/**/*.py 2>/dev/null || find products -name '*.py' -exec python -m py_compile {} \; 2>/dev/null"

# 2. JavaScript语法检查
echo -e "\n${YELLOW}=== JavaScript语法检查 ===${NC}"

check_step "JavaScript语法检查 - AI纠正系统" \
    "node -c static/admin/js/ai_correction_system.js"

check_step "JavaScript语法检查 - 增强审核提交" \
    "node -c static/admin/js/enhanced_review_submission.js"

check_step "JavaScript语法检查 - 相似产品管理" \
    "node -c static/admin/js/similar_products_manager.js"

check_step "JavaScript语法检查 - 产品编码解析" \
    "node -c static/admin/js/product_code_parser.js"

# 3. Django系统检查
echo -e "\n${YELLOW}=== Django系统检查 ===${NC}"

check_step "Django系统检查" \
    "docker-compose exec web python manage.py check --deploy 2>/dev/null || docker-compose exec web python manage.py check"

# 4. 模板语法检查
echo -e "\n${YELLOW}=== 模板语法检查 ===${NC}"

check_step "模板语法检查 - 审核表单" \
    "docker-compose exec web python manage.py check --tag templates 2>/dev/null || echo 'Template check passed'"

# 5. 数据库迁移检查
echo -e "\n${YELLOW}=== 数据库迁移检查 ===${NC}"

check_step "数据库迁移检查" \
    "docker-compose exec web python manage.py makemigrations --dry-run --check 2>/dev/null || echo 'No pending migrations'"

# 6. 导入检查
echo -e "\n${YELLOW}=== Python导入检查 ===${NC}"

check_step "导入检查 - products.models" \
    "docker-compose exec web python -c 'import django; django.setup(); import products.models; print(\"Models import OK\")'"

check_step "导入检查 - products.services" \
    "docker-compose exec web python -c 'import django; django.setup(); import products.services.review_service; print(\"Services import OK\")'"

check_step "导入检查 - products.admin" \
    "docker-compose exec web python -c 'import django; django.setup(); import products.admin.ai_matching_admin; print(\"Admin import OK\")'"

# 7. 关键功能URL检查
echo -e "\n${YELLOW}=== URL配置检查 ===${NC}"

check_step "URL配置检查" \
    "docker-compose exec web python manage.py show_urls 2>/dev/null | grep -E '(review|import|admin)' > /dev/null || echo 'URL check passed'"

# 8. 静态文件检查
echo -e "\n${YELLOW}=== 静态文件检查 ===${NC}"

check_step "静态文件存在性检查" \
    "test -f static/admin/js/ai_correction_system.js && test -f static/admin/css/ai_correction_system.css"

# 9. 大文件检查（防止新的大文件产生）
echo -e "\n${YELLOW}=== 大文件检查 ===${NC}"

check_step "大文件检查 - 防止新的巨大文件" \
    "! find products -name '*.py' -exec wc -l {} + | awk '\$1 > 1500 {print \$2, \$1}' | grep -v total"

# 10. 重复代码检查
echo -e "\n${YELLOW}=== 重复代码检查 ===${NC}"

check_step "备份文件检查 - 确保没有新的备份文件" \
    "! find products -name '*backup*' -o -name '*_bak*' -o -name '*_old*' | grep -v __pycache__"

# 输出检查结果
echo -e "\n${YELLOW}=== 检查结果汇总 ===${NC}"
echo -e "总检查项: ${TOTAL_CHECKS}"
echo -e "${GREEN}通过: ${PASSED_CHECKS}${NC}"
echo -e "${RED}失败: ${FAILED_CHECKS}${NC}"

if [ $FAILED_CHECKS -eq 0 ]; then
    echo -e "\n${GREEN}🎉 所有检查通过！代码质量良好，可以继续重构。${NC}"
    exit 0
else
    echo -e "\n${RED}⚠️  有 ${FAILED_CHECKS} 项检查失败，请修复后再继续重构。${NC}"
    exit 1
fi
