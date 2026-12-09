# Comet Design Handoff

- Change: skill-bulk-import
- Phase: design
- Mode: compact
- Context hash: 69724b7354e179c45e7ed99fcbdc3a525e6307fe2cd8082cb8a6a95b4876ae1c

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/skill-bulk-import/proposal.md

- Source: openspec/changes/skill-bulk-import/proposal.md
- Lines: 1-30
- SHA256: c7235c9b0afa50745cb5a8238b9c06ec33a230ae6b6dd7c5e37130c93e9d3d86

```md
# 技能 ZIP / 文件夹上传导入

## 问题背景

技能管理模块的"上传 ZIP"标签页虽然已有 UI，但点击创建时提示"ZIP 导入暂未开放，请使用「对话创建」"，功能未实现。用户需要一种批量/快速导入技能的方式，支持 ZIP 压缩包和文件夹上传。

## 目标

- 支持 ZIP 压缩包上传：解压后识别其中每个子文件夹，校验是否为有效技能（含 SKILL.md + 有效 frontmatter + description），上传有效技能，跳过无效的并给出提示
- 支持文件夹上传：通过浏览器文件夹选择器选择技能目录，校验后上传
- 上传成功/失败均有 toast 提示

## 范围

- **后端**：新增 ZIP 上传 API 端点，处理解压、校验、落盘；适配文件夹上传
- **前端**：SkillsPage.jsx — 移除"暂未开放"提示，对接后端 API 实现真正上传逻辑；文件夹选择器

## 非目标

- 不改动"对话创建"已有功能
- 不改动技能运行时逻辑（skill_engine.py、agent core 等）
- 不涉及数据库变更
- 不涉及模型配置

## 验收场景

1. 选择包含多个技能文件夹的 ZIP → 有效技能全部上传成功，无效的被跳过并提示原因
2. 直接选择一个技能文件夹 → 校验通过后上传成功
3. 选择不含 SKILL.md 的文件夹 → 提示"不是有效的技能"
4. 选择一个已存在技能的 ZIP → 冲突技能跳过不覆盖，提示已存在
```

## openspec/changes/skill-bulk-import/design.md

- Source: openspec/changes/skill-bulk-import/design.md
- Lines: 1-87
- SHA256: 13a30e94942328481a709a89c54b216c0490855c5730522e6e230097dc51a168

[TRUNCATED]

```md
# 技能 ZIP / 文件夹上传导入 — 设计

## 架构影响

- 后端新增一个批量导入端点 `POST /api/skills/import`
- 前端修改 SkillsPage.jsx 中 ZIP 上传逻辑和创建流程

## 数据流

```
                    ┌─────────────────────────┐
                    │  POST /api/skills/import  │
                    │  Content-Type: multipart  │
                    └────────┬────────────────┘
                             │
              ┌──────────────┴──────────────┐
              │                              │
         ZIP 模式                      文件夹模式
              │                              │
    解压到临时目录                   直接读取文件
              │                              │
    遍历子文件夹, 查找 SKILL.md    ──────────┘
              │
     ┌────────┴────────┐
     │  parse_skill()  │ ← 已有函数：校验 SKILL.md 合法性
     └────────┬────────┘
              │
     ┌────────┴────────┐
     │  skills_dir/    │ ← 复制有效技能
     └─────────────────┘
```

## API 设计

### `POST /api/skills/import`

接收 `multipart/form-data`，字段：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `file` | File | 是 | .zip 文件，或单文件上传（文件夹上传时是 SKILL.md） |
| `mode` | String | 是 | `zip` 或 `folder` |

**zip 模式响应：**
```json
{
  "total": 5,
  "succeeded": [
    { "name": "api-test", "description": "..." },
    { "name": "ui-test", "description": "..." }
  ],
  "skipped": [
    { "path": "not-a-skill/", "reason": "未找到 SKILL.md" },
    { "name": "duplicate-skill", "reason": "技能已存在" }
  ],
  "failed": []
}
```

**folder 模式响应：**
```json
{
  "name": "my-skill",
  "description": "...",
  "valid": true,
  "error": null
}
```

## 校验逻辑

对每个找到的 SKILL.md 执行 `parse_skill()`：
- `valid=true` + 技能目录不存在 → 复制到 `skills_dir/<name>/`
- `valid=true` + 技能目录已存在 → 跳过，标记为"已存在"
- `valid=false` → 跳过，标记错误原因

## 前端改动

1. 移除 `createSkill()` 中的"暂未开放"提示
2. ZIP 上传 → 调用 `POST /api/skills/import`（mode=zip），展示详细结果
```

Full source: openspec/changes/skill-bulk-import/design.md

## openspec/changes/skill-bulk-import/tasks.md

- Source: openspec/changes/skill-bulk-import/tasks.md
- Lines: 1-17
- SHA256: 2b5b53ca5b628e8fde89c2b7e15cd4b8fa5c0ad6554c568c20bf1688c6a3b0d3

```md
# 技能 ZIP / 文件夹上传导入 — 任务清单

- [x] **需求确认**: proposal/design/tasks 创建并确认

### 后端

- [ ] **T1: 实现 `POST /api/skills/import` 端点** — ZIP 解压 + 文件夹上传处理，集成 `parse_skill()` 校验，防 Zip Slip
- [ ] **T2: 单元测试** — ZIP 上传成功/跳过/冲突/无效场景

### 前端

- [ ] **T3: 修改 SkillsPage.jsx** — 移除"暂未开放"提示，ZIP 上传调用后端 API，展示详细结果（成功/跳过/失败）
- [ ] **T4: 添加文件夹上传功能** — 文件夹选择器，上传时调用 `mode=folder`

### 验证

- [ ] **T5: 集成验证** — 手动测试 ZIP 和文件夹上传场景
```

