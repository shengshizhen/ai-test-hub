---
name: workspace-git-sync
description: 自动扫描 workspace 目录变更并提交到 Git 仓库，排除 skills/ 和 temp/ 目录
license: MIT
metadata:
  author: custom
  version: "1.3"
---

自动扫描 workspace 目录的变更，批量提交并推送到 Git 远程仓库。

**使用场景：** 日常更新 PRD、需求文档、测试用例等 workspace 文件后一键同步。
**限制：** 仅操作 workspace/ 目录，不干扰仓库其他目录。

**重要：以下所有步骤全部使用 `bash` 工具执行，不要使用 `read` 或 `write` 工具。**

## 参数

| 参数 | 类型 | 默认 | 说明 |
|------|------|------|------|
| `--push` | boolean | `true` | 是否自动 git push |
| `--message` | string | `auto` | 自定义提交信息；不传则自动生成 |
| `--dry-run` | boolean | `false` | 仅显示变更不执行提交/推送 |

## 步骤

每一步都用 `bash` 工具执行，cwd = 项目根目录。

### Step 0：加载凭证

用 `bash` 执行，不要用 `read`：

```bash
CRED_URL=$(grep '^WORKSPACE_GIT_URL=' .env 2>/dev/null | head -1 | sed 's/^WORKSPACE_GIT_URL=//' | tr -d ' \n\r"')
if [ -n "$CRED_URL" ]; then
  CURRENT=$(git remote get-url origin 2>/dev/null || echo "")
  if [ "$CURRENT" != "$CRED_URL" ]; then
    git remote set-url origin "$CRED_URL"
    echo "凭证已加载"
  else
    echo "凭证已就绪"
  fi
else
  echo "未设置 WORKSPACE_GIT_URL，使用现有 remote URL"
fi
```

### Step 1：扫描变更

```bash
RAW=$(git status --short -- workspace/ 2>/dev/null || true)
CHANGES=""
while IFS= read -r line; do
  skip=false
  echo "$line" | grep -q 'workspace/skills/' && skip=true
  echo "$line" | grep -q 'workspace/temp/' && skip=true
  if [ "$skip" = false ] && [ -n "$line" ]; then
    CHANGES="$CHANGES$line"$'\n'
  fi
done <<< "$RAW"
```

如果 `$CHANGES` 为空，输出 "workspace 无变更" 并退出。

### Step 2：统计并预览

```bash
ADDED=$(echo "$CHANGES" | grep -c '^??' || true)
MODIFIED=$(echo "$CHANGES" | grep -c '^ M\|^M' || true)
DELETED=$(echo "$CHANGES" | grep -c '^ D' || true)
echo "新增: $ADDED  修改: $MODIFIED  删除: $DELETED"
echo "$CHANGES"
```

如果 `--dry-run` 为 true，输出 "预览模式，未执行操作" 并退出。

### Step 3：提交

```bash
echo "$CHANGES" | grep -E '^[? M]' | awk '{print $2}' | xargs git add 2>/dev/null || true
echo "$CHANGES" | grep '^ D' | awk '{print $2}' | xargs git rm 2>/dev/null || true
```

提交信息：有 `--message` 直接使用，否则自动生成 "feat(workspace): 同步 workspace 文件\n\nFiles:\n  ..."

```bash
git commit -m "$COMMIT_MSG"
```

### Step 4：推送

`--push=true` 时 `git push`，否则仅提示。

## 注意事项

- 所有操作都用 `bash` 工具，不要用 `read`/`write`/`edit` 工具
- `.env` 文件在项目根目录（`workspace/..`），`read` 工具读不到，必须用 `bash` 的 `grep` 读
- 技能目录 `skills/workspace-git-sync/` 下没有 `README.md` 或 `.env` 文件，不需要读
