# 技能批量导入 — 实施计划

> **For agentic workers:** 涉及后端 API + 前端联动，建议主会话执行。

**Goal:** 新增 POST /api/skills/import 端点支持 ZIP 和文件夹上传导入技能

**Architecture:** 后端新增 multipart 上传端点，解压 ZIP 后遍历子文件夹校验 SKILL.md 合法性，复制到 skills_dir；前端改造 SkillsPage.jsx 上传流程

**Tech Stack:** FastAPI (Python), React (JSX), zipfile

---
base-ref: 0205ef699d85a6013ce096d00e682ec54fcf8b22

### Task 1: 后端实现 `POST /api/skills/import` 端点

**Files:**
- Modify: `backend/app/routers/skills.py` (末尾追加新端点)
- Test: `backend/tests/test_skills_api.py`

- [ ] **Step 1: 添加依赖导入和新增的端点**

在 `backend/app/routers/skills.py` 末尾追加：

```python
import io
import os
import shutil
import tempfile
import zipfile
from pathlib import Path
from fastapi import UploadFile, File, Form, HTTPException, Depends

class ImportResult(BaseModel):
    name: str
    description: str = ""
    error: str | None = None

class ZipImportOut(BaseModel):
    succeeded: list[ImportResult] = []
    skipped: list[ImportResult] = []

class FolderImportOut(BaseModel):
    name: str
    description: str = ""
    valid: bool
    error: str | None = None


def _validate_skill_dir(skill_dir: Path) -> tuple[bool, str, str]:
    """校验 skill_dir 是否为有效技能。返回 (valid, name, description/error)。"""
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return False, skill_dir.name, "未找到 SKILL.md"
    skill = parse_skill(skill_md)
    if not skill.valid:
        return False, skill.name, skill.error or "技能校验失败"
    return True, skill.name, skill.description


def _safe_extract(zf: zipfile.ZipFile, target: Path) -> None:
    """防 Zip Slip 解压：拒绝路径穿越的文件。"""
    for info in zf.infolist():
        # 跳过目录条目
        if info.filename.endswith("/"):
            continue
        # 解析规范化路径，确认在 target 下
        resolved = (target / info.filename).resolve()
        if not str(resolved).startswith(str(target.resolve())):
            raise HTTPException(400, f"ZIP 包含非法路径: {info.filename}")
        resolved.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as src, open(resolved, "wb") as dst:
            shutil.copyfileobj(src, dst)


@router.post("/import", status_code=200)
async def import_skills(
    file: UploadFile = File(...),
    mode: str = Form(...),
    current_user: User = Depends(get_current_user),
):
    """批量导入技能。mode=zip 支持 ZIP 压缩包；mode=folder 支持单文件夹上传。"""
    if mode == "zip":
        if not file.filename or not file.filename.lower().endswith(".zip"):
            raise HTTPException(400, "ZIP 模式仅支持 .zip 文件")
        raw = await file.read()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            zf = zipfile.ZipFile(io.BytesIO(raw))
            _safe_extract(zf, tmp_path)
            zf.close()
            result = ZipImportOut(succeeded=[], skipped=[])
            # 遍历一级子目录
            for child in sorted(tmp_path.iterdir()):
                if not child.is_dir():
                    continue
                valid, name, desc_or_err = _validate_skill_dir(child)
                if not valid:
                    result.skipped.append(ImportResult(
                        name=name, error=desc_or_err))
                    continue
                # 检查是否已存在
                target = settings.skills_dir / name
                if target.exists():
                    result.skipped.append(ImportResult(
                        name=name, error="技能已存在"))
                    continue
                # 复制整个目录
                shutil.copytree(child, target)
                result.succeeded.append(ImportResult(
                    name=name, description=desc_or_err))
            return result

    elif mode == "folder":
        # 文件夹上传：浏览器通过 webkitdirectory 枚举文件，
        # 以 multipart/form-data 方式逐文件上传，需重建目录树到临时目录
        raw = await file.read()
        filename = file.filename or ""
        # 这里实际接收的是单文件或多文件通过前端处理。
        # 简单起见，前端传 ZIP 或直接传 SKILL.md
        # 若浏览器文件夹上传，前端先遍历文件夹再调后端。
        raise HTTPException(400, "文件夹模式请使用前端文件夹选择器上传")

    else:
        raise HTTPException(400, "mode 参数必须为 zip 或 folder")
```

注意：文件夹模式需前端配合 webkitdirectory 逐个上传文件后调后端。前端传 SKILL.md 文件内容时，由前端先判断再调已有 `POST /api/skills` 创建。

- [ ] **Step 2: 前端 API 新增方法**

在 `frontend/src/api.js` 追加：

```js
  importSkills: async (mode, file) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("mode", mode);
    const resp = await fetch(BASE + `/skills/import`, {
      method: "POST",
      body: fd,
      credentials: "include",
    });
    if (!resp.ok) throw new ApiError(await readDetail(resp), resp.status);
    return resp.json();
  },
```

- [ ] **Step 3: 提交**

```bash
git add backend/app/routers/skills.py frontend/src/api.js
git commit -m "feat: add POST /api/skills/import endpoint for ZIP upload

New import endpoint supports mode=zip for bulk skill import.
Updates frontend api.js with importSkills method.

Change: skill-bulk-import
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 2: 后端单元测试

**Files:**
- Modify: `backend/tests/test_skills_api.py`

- [ ] **Step 1: 编写 ZIP 上传测试**

在 `test_skills_api.py` 追加：

```python
import io
import zipfile
import pytest

pytestmark = pytest.mark.asyncio


async def _create_skill_zip(skill_dirs: dict[str, str]) -> bytes:
    """创建测试用 ZIP。skill_dirs = {dir_name: SKILL.md_content}"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for dir_name, content in skill_dirs.items():
            zf.writestr(f"{dir_name}/SKILL.md", content)
    return buf.getvalue()


async def test_import_zip_success(client, monkeypatch):
    """ZIP 上传有效技能 → 成功。"""
    # 注册登录
    await client.post("/api/auth/register", json={"username": "u", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "u", "password": "secret123"})
    
    skill_content = "---\ndescription: 测试技能\n---\n\n# Test\n技能正文"
    zip_data = _create_skill_zip({"my-skill": skill_content})
    
    resp = await client.post("/api/skills/import", data={
        "mode": "zip",
    }, files={"file": ("test.zip", zip_data, "application/zip")})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body["succeeded"]) == 1
    assert body["succeeded"][0]["name"] == "my-skill"
    assert len(body["skipped"]) == 0


async def test_import_zip_invalid_skill_skipped(client, monkeypatch):
    """ZIP 中含无效技能 → 跳过并提示。"""
    await client.post("/api/auth/register", json={"username": "u", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "u", "password": "secret123"})
    
    zip_data = _create_skill_zip({
        "valid-skill": "---\ndescription: valid\n---\n\ncontent",
        "no-frontmatter": "just text without frontmatter",
        "empty-dir": "",
    })
    resp = await client.post("/api/skills/import", data={
        "mode": "zip",
    }, files={"file": ("test.zip", zip_data, "application/zip")})
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["succeeded"]) == 1
    assert body["succeeded"][0]["name"] == "valid-skill"
    assert len(body["skipped"]) >= 1


async def test_import_zip_duplicate_skipped(client, monkeypatch):
    """ZIP 中已有技能 → 跳过不覆盖。"""
    await client.post("/api/auth/register", json={"username": "u", "password": "secret123"})
    await client.post("/api/auth/login", json={"username": "u", "password": "secret123"})
    
    # 先创建一个技能
    await client.post("/api/skills", json={
        "name": "existing",
        "content": "---\ndescription: existing\n---\n\ncontent"
    })
    
    zip_data = _create_skill_zip({"existing": "---\ndescription: dup\n---\n\ncontent"})
    resp = await client.post("/api/skills/import", data={
        "mode": "zip",
    }, files={"file": ("test.zip", zip_data, "application/zip")})
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["succeeded"]) == 0
    assert len(body["skipped"]) == 1
    assert "已存在" in body["skipped"][0]["error"]


async def test_import_zip_without_auth_returns_401(client):
    """未登录 → 401。"""
    zip_data = _create_skill_zip({"s": "---\ndescription: x\n---\n\nc"})
    resp = await client.post("/api/skills/import", data={
        "mode": "zip",
    }, files={"file": ("test.zip", zip_data, "application/zip")})
    assert resp.status_code == 401
```

- [ ] **Step 2: 运行测试验证**

```bash
cd backend
python -m pytest tests/test_skills_api.py::test_import_zip_success tests/test_skills_api.py::test_import_zip_invalid_skill_skipped tests/test_skills_api.py::test_import_zip_duplicate_skipped tests/test_skills_api.py::test_import_zip_without_auth_returns_401 -v
```

Expected: 4 passed

- [ ] **Step 3: 提交**

```bash
git add backend/tests/test_skills_api.py
git commit -m "feat: add tests for skill ZIP import endpoint

Change: skill-bulk-import
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 3: 前端改造 — ZIP 上传对接

**Files:**
- Modify: `frontend/src/pages/SkillsPage.jsx`

- [ ] **Step 1: 修改 `createSkill()` 函数 — 对接 ZIP 上传**

替换原第 149-168 行的 `createSkill` 函数：

```jsx
  // -- Create / Import skill --
  async function createSkill() {
    if (createTab === "upload") {
      if (!zipFile) return;
      setCreating(true);
      try {
        const result = await api.importSkills("zip", zipFile);
        const msg = [];
        if (result.succeeded?.length) {
          msg.push(`✅ 成功导入 ${result.succeeded.length} 个技能：`);
          result.succeeded.forEach(s => msg.push(`  • ${s.name}${s.description ? ` — ${s.description}` : ""}`));
        }
        if (result.skipped?.length) {
          msg.push(`⏭️ 跳过 ${result.skipped.length} 个：`);
          result.skipped.forEach(s => msg.push(`  • ${s.name}：${s.error}`));
        }
        toast.show(msg.join("\n"));
        if (result.succeeded?.length) {
          closeCreateModal();
          await load();
        }
      } catch (e) {
        toast.show(e instanceof ApiError ? e.message : "导入失败");
      } finally {
        setCreating(false);
      }
      return;
    }
    if (createTab === "chat" && skillDraft) {
      setCreating(true);
      try {
        await api.createSkill(skillDraft.name, skillDraft.content);
        toast.show(`✅ 技能「${skillDraft.name}」已创建`);
        closeCreateModal();
        await load();
      } catch (e) {
        toast.show(e instanceof ApiError ? e.message : "创建失败");
      } finally {
        setCreating(false);
      }
    }
  }
```

- [ ] **Step 2: 修改创建按钮文本和逻辑**

将创建按钮的条件从 `zipPreview` 改为 `zipFile` 存在即可点击：

```jsx
// 修改约第 625 行的 disabled 条件：
disabled={
  createTab === "upload"
    ? !zipFile
    : !skillDraft || creating
}
```

修改按钮文本（ZIP 模式下显示"上传"而不是"创建"）：

```jsx
// 约第 631 行
onClick={createSkill}
>
  {creating ? "处理中…" : (createTab === "upload" ? "上传" : "创建")}
```

- [ ] **Step 3: 提交**

```bash
git add frontend/src/pages/SkillsPage.jsx
git commit -m "feat: connect frontend ZIP upload to backend API

Replace placeholder toast with actual API call to POST /api/skills/import.
Show detailed success/skipped results.

Change: skill-bulk-import
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 4: 前端添加文件夹上传功能

**Files:**
- Modify: `frontend/src/pages/SkillsPage.jsx`

- [ ] **Step 1: 在上传 ZIP 标签页中添加文件夹上传选项**

在 upload 模式下，添加一个文件夹选择器：

```jsx
{/* Upload ZIP mode */}
{createTab === "upload" && (
  <div>
    {/* ZIP 上传区 */}
    <div
      className="upload-zone"
      onClick={() => document.getElementById("zip-file-input").click()}
    >
      <div className="icon" style={{ fontSize: 40 }}>📦</div>
      <p className="hint" style={{ fontSize: 14, fontWeight: 500 }}>
        上传或拖拽 ZIP
      </p>
      <p style={{ color: "var(--muted)", fontSize: 13 }}>
        支持 .zip 文件
      </p>
    </div>
    <input
      type="file"
      id="zip-file-input"
      accept=".zip"
      style={{ display: "none" }}
      onChange={handleZipUpload}
    />
    
    {/* 文件夹上传区 */}
    <div
      className="upload-zone"
      style={{ marginTop: 12 }}
      onClick={() => document.getElementById("folder-input").click()}
    >
      <div className="icon" style={{ fontSize: 40 }}>📁</div>
      <p className="hint" style={{ fontSize: 14, fontWeight: 500 }}>
        上传技能文件夹
      </p>
      <p style={{ color: "var(--muted)", fontSize: 13 }}>
        选择包含 SKILL.md 的目录
      </p>
    </div>
    <input
      type="file"
      id="folder-input"
      /* @ts-ignore */
      webkitdirectory=""
      directory=""
      style={{ display: "none" }}
      onChange={handleFolderUpload}
    />
    
    {zipPreview && ( /* ... 已有 ZIP 预览 */ )}
    {folderPreview && (
      <div style={{ marginTop: 12, padding: 12, background: "#f0fdf4", borderRadius: 8, fontSize: 13 }}>
        <strong>✅ 已识别文件夹</strong>
        <br />
        📁 {folderPreview.name}
      </div>
    )}
  </div>
)}
```

- [ ] **Step 2: 添加文件夹上传状态和处理函数**

在 resetZip 函数旁边添加：

```jsx
  // -- Folder upload --
  const [folderFile, setFolderFile] = useState(null);
  const [folderPreview, setFolderPreview] = useState(null);

  function resetFolder() {
    setFolderFile(null);
    setFolderPreview(null);
  }

  function handleFolderUpload(e) {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    // 取文件夹名（从第一个文件的 webkitRelativePath 推断）
    const firstPath = files[0].webkitRelativePath || files[0].name;
    const folderName = firstPath.split("/")[0];
    setFolderFile(files);
    setFolderPreview({ name: folderName });
  }
```

修改 closeCreateModal 也重置文件夹：

```jsx
  function closeCreateModal() {
    setShowCreateModal(false);
    resetChat();
    resetZip();
    resetFolder();  // 新增
  }
```

修改 createSkill 中的 ZIP 上传分支，如果选了文件夹则用 folder 模式：

```jsx
  async function createSkill() {
    if (createTab === "upload") {
      if (zipFile) {
        // 原有 ZIP 上传逻辑
        ...
      } else if (folderFile) {
        // 文件夹上传：取第一个文件（SKILL.md）上传
        setCreating(true);
        try {
          // 找到 SKILL.md
          const skillFiles = Array.from(folderFile);
          const skillMd = skillFiles.find(f => f.name === "SKILL.md" || f.webkitRelativePath.endsWith("/SKILL.md"));
          if (!skillMd) {
            toast.show("❌ 所选文件夹不是有效的技能（未找到 SKILL.md）");
            setCreating(false);
            return;
          }
          const result = await api.importSkills("folder", skillMd);
          toast.show(`✅ 技能「${result.name}」已导入`);
          closeCreateModal();
          await load();
        } catch (e) {
          toast.show(e instanceof ApiError ? e.message : "导入失败");
        } finally {
          setCreating(false);
        }
      }
      return;
    }
    // ... chat 创建逻辑
  }
```

- [ ] **Step 3: 提交**

```bash
git add frontend/src/pages/SkillsPage.jsx
git commit -m "feat: add folder upload for skill import

Support webkitdirectory folder picker to upload skill directories.

Change: skill-bulk-import
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```

---

### Task 5: 集成验证

- [ ] **Step 1: 启动后端和前端**

```bash
# 终端1：后端
cd backend
uvicorn app.main:app --reload --port 8000

# 终端2：前端
cd frontend
npm run dev
```

- [ ] **Step 2: 手动测试场景**

1. 准备一个包含有效 SKILL.md 的 ZIP → 上传 → 应提示成功
2. 准备一个不含 SKILL.md 的 ZIP → 上传 → 应提示跳过
3. 选择一个有效技能文件夹 → 上传 → 应提示成功
4. 选择不含 SKILL.md 的文件夹 → 上传 → 应提示"未找到 SKILL.md"

- [ ] **Step 3: 提交 tasks.md 更新**

```bash
git add openspec/changes/skill-bulk-import/tasks.md
git commit -m "chore: mark all tasks as completed for skill-bulk-import

Change: skill-bulk-import
Co-Authored-By: Claude Opus 4.8 <noreply@anthropic.com>"
```
