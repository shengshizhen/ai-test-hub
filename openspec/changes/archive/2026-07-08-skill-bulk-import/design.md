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
3. 添加文件夹选择器 → 调用 `POST /api/skills/import`（mode=folder）
4. 上传模式改为两步：选择文件 → 点击上传 → 显示结果（不再是"创建"按钮）

## 风险

- 低。新增端点、不修改已有逻辑
- ZIP 解压需要防 Zip Slip 攻击（路径穿越）
