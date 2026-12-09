# 技能 ZIP / 文件夹上传导入 — 任务清单

- [x] **需求确认**: proposal/design/tasks 创建并确认

### 后端

- [x] **T1: 实现 `POST /api/skills/import` 端点** — ZIP 解压 + 文件夹上传处理，集成 `parse_skill()` 校验，防 Zip Slip
- [x] **T2: 单元测试** — ZIP 上传成功/跳过/冲突/无效场景

### 前端

- [x] **T3: 修改 SkillsPage.jsx** — 移除"暂未开放"提示，ZIP 上传调用后端 API，展示详细结果（成功/跳过/失败）
- [x] **T4: 添加文件夹上传功能** — 文件夹选择器，上传时调用 `mode=folder`

### 验证

- [x] **T5: 集成验证** — 手动测试 ZIP 和文件夹上传场景
