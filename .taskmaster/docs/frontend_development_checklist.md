# 前端开发检查清单

## 📋 开发前检查 (Pre-Development)

### **设计风格调研**
- [ ] 查看现有相关页面的设计风格和布局
- [ ] 确认使用的CSS类名和组件样式
- [ ] 了解现有的交互模式和用户体验流程
- [ ] 检查响应式设计的断点和适配方案

### **技术栈确认**
- [ ] 确认使用Django Templates作为模板引擎
- [ ] 确认使用原生JavaScript，避免引入新的框架
- [ ] 确认继承现有的CSS基础样式
- [ ] 确认使用现有的字体和色彩体系

### **资源准备**
- [ ] 查看 `static/css/base.css` 基础样式文件
- [ ] 查看 `static/admin/css/ai_matching_components.css` 组件样式
- [ ] 查看 `static/admin/js/ai_matching_components.js` JavaScript组件
- [ ] 查看 `templates/base.html` 基础模板结构

## 🔧 开发中检查 (During Development)

### **样式规范**
- [ ] 使用现有的CSS变量（--ai-primary, --ai-accent等）
- [ ] 继承现有的组件类（.btn, .card, .form-control等）
- [ ] 避免使用内联样式（style属性）
- [ ] 保持与现有系统的视觉一致性

### **HTML结构**
- [ ] 使用语义化的HTML标签
- [ ] 保持与现有页面相同的结构层次
- [ ] 添加适当的ARIA标签提升无障碍性
- [ ] 确保表单元素有正确的label关联

### **JavaScript开发**
- [ ] 使用现代JavaScript语法（ES6+）
- [ ] 避免在HTML中写内联JavaScript
- [ ] 使用 `AIComponents` 命名空间下的标准组件
- [ ] 实现适当的错误处理和边界情况

### **响应式设计**
- [ ] 在桌面端（>1200px）测试界面
- [ ] 在平板端（768px-1200px）测试界面
- [ ] 在手机端（<768px）测试界面
- [ ] 确保所有交互元素在触屏设备上可用

## ✅ 开发后检查 (Post-Development)

### **功能测试**
- [ ] 所有按钮和链接功能正常
- [ ] 表单提交和验证工作正常
- [ ] AJAX请求和响应处理正确
- [ ] WebSocket连接和消息处理正常

### **兼容性测试**
- [ ] Chrome浏览器测试通过
- [ ] Firefox浏览器测试通过
- [ ] Safari浏览器测试通过
- [ ] Edge浏览器测试通过

### **性能测试**
- [ ] 页面加载时间 < 2秒
- [ ] 交互响应时间 < 200ms
- [ ] 图片和资源已优化
- [ ] 无不必要的网络请求

### **视觉一致性检查**
- [ ] 与现有系统的色彩保持一致
- [ ] 字体大小和行高符合规范
- [ ] 间距和布局与现有页面协调
- [ ] 动画效果与系统风格匹配

### **代码质量检查**
- [ ] HTML通过W3C验证
- [ ] CSS代码结构清晰，无冗余
- [ ] JavaScript代码无语法错误
- [ ] 代码注释完整，便于维护

## 🚫 常见问题检查

### **样式问题**
- [ ] 没有使用!important强制覆盖样式
- [ ] 没有硬编码颜色值，使用CSS变量
- [ ] 没有使用过时的CSS属性
- [ ] 没有忽略浏览器兼容性

### **JavaScript问题**
- [ ] 没有使用过时的JavaScript语法
- [ ] 没有忽略异步操作的错误处理
- [ ] 没有造成内存泄漏
- [ ] 没有阻塞主线程的长时间操作

### **用户体验问题**
- [ ] 没有缺少加载状态指示
- [ ] 没有缺少错误提示信息
- [ ] 没有忽略键盘导航支持
- [ ] 没有忽略屏幕阅读器支持

## 📊 性能指标要求

### **加载性能**
- 首屏加载时间：< 2秒
- 完整页面加载：< 3秒
- 资源压缩率：> 70%
- 图片优化：WebP格式优先

### **交互性能**
- 点击响应时间：< 100ms
- 表单提交响应：< 500ms
- 动画帧率：> 60fps
- 滚动流畅度：无卡顿

### **兼容性要求**
- 现代浏览器支持：100%
- 移动设备适配：完全支持
- 屏幕分辨率：1920x1080 到 375x667
- 网络环境：3G网络下可用

## 🔍 代码审查要点

### **HTML审查**
- [ ] 语义化标签使用正确
- [ ] 无障碍属性完整
- [ ] 表单元素关联正确
- [ ] 页面结构层次清晰

### **CSS审查**
- [ ] 选择器优先级合理
- [ ] 响应式断点设置正确
- [ ] 动画性能优化
- [ ] 浏览器前缀完整

### **JavaScript审查**
- [ ] 变量命名规范
- [ ] 函数职责单一
- [ ] 错误处理完善
- [ ] 内存管理良好

## 📚 参考文档

### **规范文档**
- [前端开发规范](.taskmaster/docs/frontend_development_standards.md)
- [AI匹配系统PRD](.taskmaster/docs/ai_intelligent_matching_system_prd.md)

### **代码资源**
- 组件样式：`static/admin/css/ai_matching_components.css`
- JavaScript组件：`static/admin/js/ai_matching_components.js`
- 演示页面：`templates/import_enhanced/ai_matching_demo.html`

### **现有页面参考**
- 基础模板：`templates/base.html`
- 导入页面：`templates/import/import_v3_page.html`
- Admin界面：Django Admin默认样式

---

**重要提醒**：每个前端开发任务完成后，必须通过此检查清单的所有项目，确保代码质量和用户体验符合系统标准。
