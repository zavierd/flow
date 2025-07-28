# AI驱动智能匹配系统 - 数据库设计文档

## 📋 文档信息

- **文档版本**: v1.0
- **创建日期**: 2025-07-28
- **设计者**: 产品开发团队
- **数据库类型**: PostgreSQL 16
- **ORM框架**: Django 5.0.6

## 🎯 设计目标

### **核心目标**
1. **高性能**: 支持10万+行数据的并发处理
2. **可扩展**: 支持知识库的持续增长和学习
3. **数据完整性**: 确保AI分析和人工审核的数据一致性
4. **可追溯性**: 完整记录所有决策和学习过程

### **技术要求**
- 支持复杂查询和聚合操作
- 优化向量检索性能
- 支持实时数据更新
- 提供完整的审计日志

## 🏗️ 数据库架构

### **架构概览**
```
┌─────────────────────────────────────────────────────────────┐
│                    AI智能匹配系统数据库                      │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐ │
│  │   任务管理层    │  │   知识库层      │  │   审核管理层    │ │
│  │                 │  │                 │  │                 │ │
│  │ AsyncImportTask │  │ KnowledgeBase   │  │ ReviewQueue     │ │
│  │ ImportRowData   │  │ KnowledgeEntry  │  │ LearningFeedback│ │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘ │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐ │
│  │   分析历史层    │  │   规则管理层    │  │   性能监控层    │ │
│  │                 │  │                 │  │                 │ │
│  │ AIAnalysisHistory│  │ CodeMappingRule │  │ModelPerformance │ │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## 📊 核心数据表设计

### **1. AsyncImportTask - 异步导入任务表**

**用途**: 管理异步导入任务的生命周期和状态

```sql
CREATE TABLE ai_async_import_tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(200) NOT NULL,
    import_type VARCHAR(20) DEFAULT 'ai_data',
    status VARCHAR(20) DEFAULT 'pending',
    
    -- 统计字段
    total_rows INTEGER DEFAULT 0,
    processed_rows INTEGER DEFAULT 0,
    success_rows INTEGER DEFAULT 0,
    failed_rows INTEGER DEFAULT 0,
    ai_analysis_rows INTEGER DEFAULT 0,
    pending_review_rows INTEGER DEFAULT 0,
    approved_rows INTEGER DEFAULT 0,
    rejected_rows INTEGER DEFAULT 0,
    
    -- 时间字段
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    
    -- JSON字段
    import_config JSONB DEFAULT '{}',
    error_summary JSONB DEFAULT '{}',
    ai_analysis_summary JSONB DEFAULT '{}',
    
    -- 关联字段
    created_by INTEGER REFERENCES auth_user(id),
    is_active BOOLEAN DEFAULT TRUE
);
```

**关键特性**:
- UUID主键，支持分布式系统
- 完整的状态跟踪和统计信息
- JSONB字段存储灵活配置
- 时间戳记录任务生命周期

### **2. ImportRowData - 导入行数据表**

**用途**: 存储每行数据的处理状态和结果

```sql
CREATE TABLE ai_import_row_data (
    id BIGSERIAL PRIMARY KEY,
    task UUID REFERENCES ai_async_import_tasks(id),
    row_number INTEGER NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    
    -- 数据字段
    raw_data JSONB NOT NULL,
    match_result JSONB,
    match_confidence FLOAT,
    ai_analysis JSONB,
    ai_confidence FLOAT,
    ai_reasoning TEXT,
    
    -- 审核字段
    review_required BOOLEAN DEFAULT FALSE,
    reviewer INTEGER REFERENCES auth_user(id),
    review_result JSONB,
    review_comments TEXT,
    reviewed_at TIMESTAMP,
    
    -- 结果字段
    final_data JSONB,
    imported_product_id INTEGER,
    error_message TEXT,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE,
    
    UNIQUE(task, row_number)
);
```

**关键特性**:
- 完整的数据处理流水线记录
- 支持AI分析和人工审核
- 灵活的JSONB数据存储
- 唯一约束确保数据完整性

### **3. KnowledgeBase - 知识库管理表**

**用途**: 管理RAG系统的知识库

```sql
CREATE TABLE ai_knowledge_base (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    version VARCHAR(20) DEFAULT '1.0',
    description TEXT,
    
    -- 统计信息
    total_entries INTEGER DEFAULT 0,
    quality_score FLOAT DEFAULT 0.0,
    
    -- RAG配置
    embedding_model VARCHAR(100) DEFAULT 'text-embedding-ada-002',
    chunk_size INTEGER DEFAULT 512,
    overlap_size INTEGER DEFAULT 50,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE
);
```

### **4. KnowledgeEntry - 知识条目表**

**用途**: 存储具体的知识内容和向量嵌入

```sql
CREATE TABLE ai_knowledge_entry (
    id BIGSERIAL PRIMARY KEY,
    knowledge_base INTEGER REFERENCES ai_knowledge_base(id),
    
    -- 来源信息
    source_type VARCHAR(50) NOT NULL,
    source_id VARCHAR(100),
    
    -- 知识内容
    input_pattern TEXT NOT NULL,
    output_mapping JSONB NOT NULL,
    context_data JSONB DEFAULT '{}',
    semantic_tags JSONB DEFAULT '[]',
    category_hierarchy JSONB DEFAULT '[]',
    
    -- 质量指标
    confidence_score FLOAT DEFAULT 0.0,
    usage_count INTEGER DEFAULT 0,
    success_rate FLOAT DEFAULT 1.0,
    human_verified BOOLEAN DEFAULT FALSE,
    
    -- 向量嵌入
    embedding_vector JSONB,
    embedding_model VARCHAR(100),
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE
);
```

**关键特性**:
- 支持多种知识来源
- 向量嵌入支持语义检索
- 质量指标支持持续优化
- 人工验证机制

### **5. ReviewQueue - 审核队列表**

**用途**: 管理需要人工审核的任务

```sql
CREATE TABLE ai_review_queue (
    id BIGSERIAL PRIMARY KEY,
    row_data INTEGER REFERENCES ai_import_row_data(id) UNIQUE,
    priority VARCHAR(10) DEFAULT 'normal',
    queue_status VARCHAR(20) DEFAULT 'pending',
    
    assigned_to INTEGER REFERENCES auth_user(id),
    assigned_at TIMESTAMP,
    
    -- AI分析摘要
    ai_summary JSONB NOT NULL,
    suggested_action VARCHAR(50),
    estimated_time INTEGER DEFAULT 5,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE
);
```

### **6. AIAnalysisHistory - AI分析历史表**

**用途**: 记录AI分析的详细历史和反馈

```sql
CREATE TABLE ai_analysis_history (
    id BIGSERIAL PRIMARY KEY,
    
    -- 输入信息
    input_code VARCHAR(100) NOT NULL,
    input_description TEXT,
    context_data JSONB DEFAULT '{}',
    
    -- 分析配置
    analysis_type VARCHAR(50) DEFAULT 'code_matching',
    model_used VARCHAR(100) NOT NULL,
    prompt_template TEXT NOT NULL,
    
    -- 分析结果
    ai_response JSONB NOT NULL,
    confidence FLOAT NOT NULL,
    processing_time FLOAT NOT NULL,
    tokens_used INTEGER DEFAULT 0,
    cost DECIMAL(10,4) DEFAULT 0,
    
    -- 反馈信息
    user_feedback VARCHAR(20),
    feedback_comments TEXT,
    feedback_by INTEGER REFERENCES auth_user(id),
    feedback_at TIMESTAMP,
    
    -- 关联信息
    related_row INTEGER REFERENCES ai_import_row_data(id),
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE
);
```

### **7. CodeMappingRule - 代码映射规则表**

**用途**: 存储产品代码的映射规则

```sql
CREATE TABLE ai_code_mapping_rule (
    id BIGSERIAL PRIMARY KEY,
    
    original_code VARCHAR(100) NOT NULL,
    standardized_code VARCHAR(100) NOT NULL,
    brand VARCHAR(50) NOT NULL,
    category VARCHAR(100) NOT NULL,
    
    confidence FLOAT NOT NULL,
    source VARCHAR(20) DEFAULT 'system',
    usage_count INTEGER DEFAULT 0,
    success_rate FLOAT DEFAULT 1.0,
    
    -- 扩展信息
    pattern_info JSONB DEFAULT '{}',
    validation_rules JSONB DEFAULT '{}',
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE,
    
    UNIQUE(original_code, brand)
);
```

## 🔍 索引设计策略

### **高频查询索引**
```sql
-- 任务状态查询
CREATE INDEX idx_async_task_status_created ON ai_async_import_tasks(status, created_at DESC);

-- 行数据状态查询
CREATE INDEX idx_row_data_task_status ON ai_import_row_data(task, status);

-- 知识库检索
CREATE INDEX idx_entry_kb_confidence ON ai_knowledge_entry(knowledge_base, confidence_score DESC);

-- 审核队列
CREATE INDEX idx_queue_priority_created ON ai_review_queue(priority DESC, created_at);
```

### **复合索引优化**
```sql
-- 代码匹配查询
CREATE INDEX idx_mapping_code_brand ON ai_code_mapping_rule(original_code, brand, confidence DESC);

-- AI分析历史查询
CREATE INDEX idx_analysis_code_confidence ON ai_analysis_history(input_code, confidence DESC);
```

### **部分索引优化**
```sql
-- 仅索引活跃任务
CREATE INDEX idx_async_task_active ON ai_async_import_tasks(created_at DESC) 
WHERE status IN ('pending', 'processing', 'ai_analyzing');

-- 仅索引待审核项
CREATE INDEX idx_queue_pending ON ai_review_queue(priority DESC, created_at) 
WHERE queue_status = 'pending';
```

## 📈 性能优化策略

### **查询优化**
1. **使用EXPLAIN ANALYZE**分析查询计划
2. **避免N+1查询**，使用JOIN或预加载
3. **合理使用LIMIT和OFFSET**进行分页
4. **使用连接池**减少连接开销

### **存储优化**
1. **JSONB字段**使用GIN索引支持复杂查询
2. **定期VACUUM**和ANALYZE维护表统计信息
3. **分区表**处理大量历史数据
4. **压缩存储**节省空间

### **监控指标**
- 查询响应时间 < 100ms
- 索引命中率 > 95%
- 连接池使用率 < 80%
- 磁盘I/O延迟 < 10ms

## 🔒 数据安全设计

### **访问控制**
- 基于角色的权限控制（RBAC）
- 行级安全策略（RLS）
- 敏感数据字段加密

### **审计日志**
- 完整的操作日志记录
- 数据变更历史追踪
- 用户行为审计

### **备份策略**
- 每日全量备份
- 实时增量备份
- 异地容灾备份

---

**下一步**: 执行数据库迁移并进行性能测试
