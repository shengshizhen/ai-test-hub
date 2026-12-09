# 修复技能导入 Bug — 方案

## 修改方案

### 1. 合并上传入口（前端）
- 移除独立的文件夹上传区域
- 修改 ZIP 上传 input 为同时接受 `.zip` 和文件夹选择（`webkitdirectory`）
- 根据选择的是文件还是文件夹，自动判断 mode

### 2. 文件夹上传完整内容（后端）
- 修改 `mode=folder` 为接受文件夹中所有文件
- 按文件路径重建目录结构到 skills_dir
- 保留 ZIP 模式的完整目录复制

### 3. 技能名去除后缀
- 修复 name 提取逻辑，确保 `.skill` 等后缀被去除

## 涉及文件

- `frontend/src/pages/SkillsPage.jsx` — UI 合并 + 上传逻辑
- `backend/app/routers/skills.py` — 文件夹模式接收所有文件
