---
comet_change: skill-bulk-import
role: technical-design
canonical_spec: openspec
---

# 技能批量导入 — Design Doc

## 概述

为技能管理模块新增 ZIP 压缩包和文件夹上传功能，支持批量导入技能到 `workspace/skills/` 目录。

## API 设计

### `POST /api/skills/import`

**Request:** `multipart/form-data`

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `file` | File | 是 | ZIP 文件或文件夹中所有文件的压缩包 |
| `mode` | String | 是 | `zip` 或 `folder` |

**ZIP 模式响应 (200):**
```json
{
  "succeeded": [
    {"name": "api-test", "description": "接口测试工具"}
  ],
  "skipped": [
    {"name": "not-a-skill", "reason": "未找到 SKILL.md"}
  ]
}
```

**Folder 模式响应 (200):**
```json
{
  "name": "my-skill",
  "description": "...",
  "valid": true
}
```

**Folder 模式失败响应 (400):**
```json
{
  "detail": "所选文件夹不是有效的技能（未找到 SKILL.md）"
}
```

## 后端实现

### ZIP 处理流程

```
POST /api/skills/import (mode=zip)
  │
  ├─ 1. 接收文件，校验扩展名为 .zip
  ├─ 2. 解压到临时目录（zipfile 模块 + 防 Zip Slip）
  ├─ 3. 遍历临时目录的一级子文件夹
  │     └─ 对每个子文件夹:
  │           ├─ 检查 SKILL.md 是否存在
  │           ├─ 调用 parse_skill() 校验合法性
  │           ├─ 检查技能名是否已存在
  │           ├─ 有效+不冲突 → shutil.copytree 到 skills_dir/<name>/
  │           └─ 无效或冲突 → 记录到 skipped 列表
  ├─ 4. 清理临时目录
  └─ 5. 返回结果
```

### 文件夹处理流程

```
POST /api/skills/import (mode=folder)
  │
  ├─ 1. 接收上传的文件列表
  ├─ 2. 重建文件夹结构到临时目录
  ├─ 3. 检查 SKILL.md → parse_skill() 校验
  ├─ 4. 有效 → copytree 到 skills_dir/<name>/
  └─ 5. 返回结果
```

**注意：** 浏览器 `<input webkitdirectory>` 会枚举文件夹内所有文件分别上传，需按文件路径重建目录结构。

### 安全措施

- **防 Zip Slip：** 解压时校验 `os.path.normpath(zip_path)` 是否在目标目录内
- **文件名校验：** 技能名必须匹配 `NAME_RE`（`^[a-z0-9]+(?:-[a-z0-9]+)*$`）
- **已有冲突：** 技能目录已存在时跳过，不覆盖

## 前端实现

### SkillsPage.jsx 改动

1. **移除第 151-154 行的"暂未开放"提示**
2. **ZIP 上传流程改造：**
   - 选择 ZIP → 显示预览 → 点击"上传" → 调 `POST /api/skills/import`（mode=zip）
   - 展示结果：成功列表（绿色）+ 跳过列表（黄色/灰色） + 原因
3. **文件夹上传改造：**
   - 添加 `<input webkitdirectory>` 选择器
   - 点击"上传" → 调 `POST /api/skills/import`（mode=folder）
   - 成功显示技能名，失败显示错误信息
4. **API 客户端新增方法：**
   ```js
   importSkills: (mode, file) => { /* POST /api/skills/import, multipart */ }
   ```

## 测试策略

- `test_skills_api.py`：ZIP 上传成功场景、含无效技能场景、冲突场景
- `test_skills_api.py`：文件夹上传成功/失败场景
- 手动测试：浏览器中实际选 ZIP 和文件夹上传
