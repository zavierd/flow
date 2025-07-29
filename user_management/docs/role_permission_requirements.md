# Flow 整木定制产品库 - 角色权限需求文档

## 文档概述

本文档详细定义了Flow整木定制产品库管理系统中各个角色的权限需求，基于现有权限体系分析和业务需求调研。

## 现有权限体系分析

### 当前状况
- **总权限数**: 164个权限点
- **现有角色**: 3个用户组（产品专员、销售设计师、产品管理员）
- **用户统计**: 18个用户，5个超级用户
- **权限分布**: 主要集中在products模块，新增menus模块

### 权限分布统计
- **产品模块**: 92个权限（23个模型 × 4个基础权限）
- **菜单模块**: 8个权限（2个模型 × 4个基础权限）
- **系统模块**: 64个权限（Django内置 + Celery）

## 角色定义与权限需求

### 1. 销售设计师 (Sales Designer)

**角色描述**: 负责产品展示、客户沟通、方案设计等销售支持工作

**当前权限**: 7个权限（仅查看权限）

**业务需求**:
- 查看所有产品信息用于客户展示
- 查看产品图片和规格参数
- 查看价格信息用于报价
- 查看库存状态
- 导出产品信息用于制作方案

**建议权限配置**:
```
基础查看权限:
- products.view_* (所有产品相关查看权限)
- menus.view_menu (查看菜单)

扩展权限:
- products.export_product_data (导出产品数据)
- products.view_pricing (查看价格信息)
- products.view_inventory (查看库存信息)
```

**权限级别**: 只读 + 导出

### 2. 产品专员 (Product Specialist)

**角色描述**: 负责产品信息维护、SKU管理、产品上架等日常产品管理工作

**当前权限**: 11个权限（部分增改权限）

**业务需求**:
- 维护SKU信息和产品图片
- 管理产品属性和规格
- 处理产品导入任务
- 维护产品分类和品牌信息
- 审核产品信息

**建议权限配置**:
```
产品管理权限:
- products.add_sku, products.change_sku, products.view_sku
- products.add_productimage, products.change_productimage, products.view_productimage
- products.add_attributevalue, products.change_attributevalue, products.view_attributevalue
- products.view_* (所有查看权限)

导入管理权限:
- products.add_importtask, products.change_importtask, products.view_importtask
- products.view_importerror, products.change_importerror
- products.add_importrowdata, products.change_importrowdata, products.view_importrowdata

审核权限:
- products.add_reviewqueue, products.change_reviewqueue, products.view_reviewqueue
```

**权限级别**: 读写（限定模块）

### 3. 产品管理员 (Product Manager)

**角色描述**: 负责产品体系规划、分类管理、属性定义等高级产品管理工作

**当前权限**: 24个权限（核心产品管理权限）

**业务需求**:
- 管理产品分类体系
- 定义产品属性和规格
- 管理SPU和产品模板
- 制定价格规则
- 管理导入模板

**建议权限配置**:
```
完整产品管理权限:
- products.* (除删除外的所有产品权限)
- 特殊删除权限需要审批流程

模板和规则管理:
- products.add_importtemplate, products.change_importtemplate
- products.add_productspricingrule, products.change_productspricingrule
- products.add_spudimensiontemplate, products.change_spudimensiontemplate

知识库管理:
- products.add_knowledgebase, products.change_knowledgebase
- products.add_knowledgeentry, products.change_knowledgeentry
```

**权限级别**: 高级管理（除删除）

### 4. 系统管理员 (System Administrator) - 新增角色

**角色描述**: 负责系统配置、用户管理、权限分配、系统监控等系统级管理工作

**业务需求**:
- 管理用户账户和权限
- 配置系统参数
- 监控系统运行状态
- 管理菜单和界面配置
- 处理系统级任务

**建议权限配置**:
```
用户管理权限:
- auth.* (用户和组管理的所有权限)
- user_management.* (用户管理模块的所有权限)

菜单管理权限:
- menus.* (菜单管理的所有权限)

系统管理权限:
- admin.* (管理日志权限)
- django_celery_beat.* (任务调度权限)
- django_celery_results.* (任务结果权限)

监控权限:
- products.view_modelperformancemetrics
- products.view_aianalysishistory
```

**权限级别**: 系统级管理

### 5. 数据分析师 (Data Analyst) - 新增角色

**角色描述**: 负责数据分析、报表生成、业务洞察等数据相关工作

**业务需求**:
- 查看所有业务数据
- 生成各类报表
- 分析产品性能
- 监控业务指标

**建议权限配置**:
```
数据查看权限:
- products.view_* (所有产品数据查看权限)
- products.view_modelperformancemetrics
- products.view_aianalysishistory
- products.view_learningfeedback

报表权限:
- products.export_* (所有导出权限)
- products.generate_reports (生成报表权限)
```

**权限级别**: 只读 + 分析

## 权限继承体系设计

### 继承关系
```
系统管理员 (最高权限)
├── 产品管理员 (产品管理权限)
│   ├── 产品专员 (产品维护权限)
│   └── 数据分析师 (数据查看权限)
└── 销售设计师 (基础查看权限)
```

### 权限模板
1. **基础权限模板**: 所有角色的基础权限
2. **查看权限模板**: 只读角色的权限集合
3. **管理权限模板**: 管理角色的权限集合
4. **系统权限模板**: 系统管理员的权限集合

## 新增权限需求

### 业务权限
- `products.export_product_data`: 导出产品数据
- `products.view_pricing`: 查看价格信息
- `products.view_inventory`: 查看库存信息
- `products.generate_reports`: 生成报表
- `products.approve_changes`: 审批变更

### 系统权限
- `user_management.manage_roles`: 管理角色
- `user_management.assign_permissions`: 分配权限
- `user_management.view_audit_logs`: 查看审计日志

## 实施建议

### 阶段一: 角色重构
1. 创建新的角色模型
2. 实现权限继承机制
3. 迁移现有用户组

### 阶段二: 权限细化
1. 添加新的业务权限
2. 实现细粒度权限控制
3. 完善权限验证逻辑

### 阶段三: 管理界面
1. 开发角色管理界面
2. 实现权限分配可视化
3. 添加审计日志功能

## 测试验证

### 测试场景
1. 不同角色登录系统验证权限
2. 权限继承关系验证
3. 权限变更影响验证
4. 安全性测试

### 验收标准
1. 所有角色权限符合业务需求
2. 权限继承关系正确
3. 无权限泄露或越权访问
4. 管理界面易用性良好
