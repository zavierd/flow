-- AI驱动智能匹配系统 - 数据库索引优化脚本
-- 创建日期：2025-07-28
-- 用途：为AI匹配系统创建高性能索引

-- ============================================
-- 异步导入任务表索引优化
-- ============================================

-- 复合索引：状态 + 创建时间（用于任务列表查询）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_async_task_status_created 
ON ai_async_import_tasks(status, created_at DESC);

-- 复合索引：创建人 + 状态（用于用户任务查询）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_async_task_user_status 
ON ai_async_import_tasks(created_by, status);

-- 部分索引：仅索引活跃任务
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_async_task_active_processing 
ON ai_async_import_tasks(created_at DESC) 
WHERE status IN ('pending', 'processing', 'ai_analyzing', 'waiting_review');

-- ============================================
-- 导入行数据表索引优化
-- ============================================

-- 复合索引：任务 + 状态 + 行号（用于任务进度查询）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_row_data_task_status_row 
ON ai_import_row_data(task, status, row_number);

-- 部分索引：仅索引需要审核的行
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_row_data_pending_review 
ON ai_import_row_data(task, created_at) 
WHERE review_required = true AND status = 'waiting_review';

-- 部分索引：仅索引AI分析完成的行
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_row_data_ai_analyzed 
ON ai_import_row_data(task, ai_confidence DESC) 
WHERE status = 'ai_analyzed' AND ai_confidence IS NOT NULL;

-- ============================================
-- 知识库条目表索引优化
-- ============================================

-- 复合索引：知识库 + 置信度 + 使用次数（用于知识检索）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_entry_kb_confidence_usage 
ON ai_knowledge_entry(knowledge_base, confidence_score DESC, usage_count DESC);

-- 复合索引：来源类型 + 人工验证（用于质量筛选）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_entry_source_verified 
ON ai_knowledge_entry(source_type, human_verified, success_rate DESC);

-- 文本搜索索引：输入模式（用于模式匹配）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_entry_input_pattern_gin 
ON ai_knowledge_entry USING gin(to_tsvector('english', input_pattern));

-- 部分索引：仅索引高质量条目
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_entry_high_quality 
ON ai_knowledge_entry(usage_count DESC, success_rate DESC) 
WHERE confidence_score >= 0.8 AND success_rate >= 0.8;

-- ============================================
-- 审核队列表索引优化
-- ============================================

-- 复合索引：队列状态 + 优先级 + 创建时间（用于审核任务分配）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_queue_status_priority_created 
ON ai_review_queue(queue_status, priority DESC, created_at);

-- 复合索引：分配人 + 队列状态（用于审核员工作台）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_queue_assigned_status 
ON ai_review_queue(assigned_to, queue_status, created_at DESC);

-- 部分索引：仅索引待认领的任务
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_queue_pending_assignment 
ON ai_review_queue(priority DESC, created_at) 
WHERE queue_status = 'pending';

-- ============================================
-- AI分析历史表索引优化
-- ============================================

-- 复合索引：输入代码 + 置信度（用于相似分析查询）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_analysis_code_confidence 
ON ai_analysis_history(input_code, confidence DESC);

-- 复合索引：分析类型 + 模型 + 创建时间（用于性能分析）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_analysis_type_model_created 
ON ai_analysis_history(analysis_type, model_used, created_at DESC);

-- 复合索引：用户反馈 + 置信度（用于质量评估）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_analysis_feedback_confidence 
ON ai_analysis_history(user_feedback, confidence DESC) 
WHERE user_feedback IS NOT NULL;

-- 部分索引：仅索引高置信度分析
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_analysis_high_confidence 
ON ai_analysis_history(created_at DESC) 
WHERE confidence >= 0.8;

-- ============================================
-- 代码映射规则表索引优化
-- ============================================

-- 复合索引：原始代码 + 品牌 + 置信度（用于匹配查询）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_mapping_code_brand_confidence 
ON ai_code_mapping_rule(original_code, brand, confidence DESC);

-- 复合索引：品牌 + 分类 + 成功率（用于规则筛选）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_mapping_brand_category_success 
ON ai_code_mapping_rule(brand, category, success_rate DESC);

-- 部分索引：仅索引高质量规则
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_mapping_high_quality 
ON ai_code_mapping_rule(usage_count DESC, success_rate DESC) 
WHERE confidence >= 0.8 AND success_rate >= 0.8;

-- 文本搜索索引：原始代码模式匹配
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_mapping_original_code_pattern 
ON ai_code_mapping_rule(original_code text_pattern_ops);

-- ============================================
-- 学习反馈表索引优化
-- ============================================

-- 复合索引：映射规则 + 反馈类型（用于反馈分析）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_feedback_rule_type 
ON ai_learning_feedback(mapping_rule, feedback_type, created_at DESC);

-- 复合索引：用户 + 处理状态（用于用户反馈管理）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_feedback_user_processed 
ON ai_learning_feedback(user, processed, created_at DESC);

-- 部分索引：仅索引未处理的反馈
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_feedback_unprocessed 
ON ai_learning_feedback(created_at DESC) 
WHERE processed = false;

-- ============================================
-- 模型性能指标表索引优化
-- ============================================

-- 复合索引：模型版本 + 测试日期（用于性能趋势分析）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_perf_model_date 
ON ai_model_performance(model_version, test_date DESC);

-- 复合索引：知识库版本 + 准确率（用于版本比较）
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_perf_kb_accuracy 
ON ai_model_performance(knowledge_base_version, accuracy DESC);

-- ============================================
-- 性能优化建议
-- ============================================

-- 1. 定期更新表统计信息
-- ANALYZE ai_async_import_tasks;
-- ANALYZE ai_import_row_data;
-- ANALYZE ai_knowledge_entry;
-- ANALYZE ai_review_queue;
-- ANALYZE ai_analysis_history;
-- ANALYZE ai_code_mapping_rule;

-- 2. 定期清理历史数据
-- DELETE FROM ai_analysis_history WHERE created_at < NOW() - INTERVAL '1 year';
-- DELETE FROM ai_learning_feedback WHERE processed = true AND created_at < NOW() - INTERVAL '6 months';

-- 3. 监控索引使用情况
-- SELECT schemaname, tablename, indexname, idx_scan, idx_tup_read, idx_tup_fetch 
-- FROM pg_stat_user_indexes 
-- WHERE schemaname = 'public' AND tablename LIKE 'ai_%'
-- ORDER BY idx_scan DESC;

-- 4. 监控表大小
-- SELECT 
--     schemaname,
--     tablename,
--     pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
-- FROM pg_tables 
-- WHERE schemaname = 'public' AND tablename LIKE 'ai_%'
-- ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;
