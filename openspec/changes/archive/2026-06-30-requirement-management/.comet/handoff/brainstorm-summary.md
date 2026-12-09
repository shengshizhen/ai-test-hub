# Brainstorm Summary

- Change: requirement-management
- Date: 2026-06-30
- Status: 已定稿（用户确认设计方案）

## 确认的技术方案

### 1. Requirement ID 方案
- int PK 自增主键 + display_id 字段，格式 `"RZ-{pk:05d}"`（如 RZ-00001）
- display_id 在 INSERT 时通过 `lastrowid` 同步生成并返回，无需二次刷新

### 2. 统计看板行为
- stats 端点始终返回全量统计，不受筛选条件影响
- 列表按筛选条件过滤，统计卡片保持全量计数（与 spec demo 一致）

### 3. Project Stats 指标
- 4 个指标：项目总数、进行中数、用例数、缺陷待处理数
- 用例数 = 需求总数（即该项目的 requirements 计数聚合）
- 缺陷待处理数 = 0（预留字段，#2 canvas-pipeline 接入后由流水线失败结果推算）

### 4. Project Progress 字段
- 存储字段 + 默认值 0 + PATCH 可手动更新
- 本次不改自动计算（需求管理无法推算项目整体进度，那是 #2 的职责）
- 前端项目列表进度条显示当前值（初始为 0），#2 接入后切换为流水线自动推算

### 5. Display ID 生成时机
- INSERT 提交后 → 读 `lastrowid` → 拼接 `RZ-{pk:05d}` → 同步返回
- CREATE 响应中即可获得 display_id，前端无需额外刷新

### 6. 前端状态管理
- RequirementsPage 通过 URL param `:pid` 获取项目 ID
- 调用 `GET /api/projects/{pid}` 获取项目信息（名称/颜色用于页面标题和主题色）
- 不依赖 ProjectContext（解耦，页面可独立访问）

### 7. 错误处理与前端提示
- 400：title 为空 → "请输入需求标题"；priority/status 值不在枚举范围 → "优先级/状态值无效"
- 403：非项目成员访问 → "无权限访问该项目"
- 404：requirement 不存在 → "需求不存在或已被删除"
- 422：字段类型错误 → 明确指出哪个字段格式不正确
- **前端要求**：每个错误提示必须具体、可操作，禁止模糊描述（如"操作失败"、"服务器错误"）

## 关键取舍与风险

- Requirement 不与 User 表外键关联（manager 为自由文本）：简化实现但无法做用户级权限控制。风险低，spec 未要求，且 manager 可能是非平台用户
- priority/status 存储中文枚举：与 spec 一致，但切换多语言需迁移。风险低，当前无 i18n 需求
- progress 默认 0 且不自动计算：字段存在但语义暂不准确。风险低，#2 接入后切换为真实计算即可

## 测试策略

- 后端：pytest 覆盖 CRUD 6 端点 + stats + 抗枚举 403 + Project stats + project_id CASCADE 删除
- 前端：暂不自动化测试（当前项目前端测试体系尚未建立），通过手动验收场景覆盖

## Spec Patch

无。当前 delta spec 不需要回写变更。
