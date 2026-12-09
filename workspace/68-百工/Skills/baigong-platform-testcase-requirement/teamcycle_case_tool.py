#!/usr/bin/env python3
"""
TeamCycle 测试用例管理工具 — 直接 API 封装（v2.0）
===================================================
基于 TeamCycle 后端直接 API，支持：
  - 创建用例（可同时绑定需求）
  - 已有用例追加/解除需求
  - 从 .md / .xlsx / .json 文件解析并批量导入用例
  - 查询用例库、目录树、需求列表

用法:
  python3 teamcycle_case_tool.py --help
  python3 teamcycle_case_tool.py import --username xxx --password xxx --file cases.md ...
  python3 teamcycle_case_tool.py import --token xxx --file cases.md ...

支持两种认证方式：
  --token TOKEN              直接传入 token
  --username USER --password PWD   自动登录获取 token

参考: SKILL — teamcycle-testcase-requirement-bind
"""

import argparse
import csv
import io
import json
import re
import ssl
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional


BASE_URL = "https://teamcycle.100credit.cn/api"

# 跳过 SSL 证书验证（内网自签名证书）
_SSL_CONTEXT = ssl.create_default_context()
_SSL_CONTEXT.check_hostname = False
_SSL_CONTEXT.verify_mode = ssl.CERT_NONE


# ═══════════════════════════════════════════════════════════════
# HTTP 工具
# ═══════════════════════════════════════════════════════════════

def login(username: str, password: str) -> str:
    """自动登录获取 token"""
    data = f"username={urllib.parse.quote(username)}&password={urllib.parse.quote(password)}"
    req = urllib.request.Request(
        f"{BASE_URL.replace('/api','')}/api/login",
        data=data.encode("utf-8"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=15, context=_SSL_CONTEXT) as resp:
        result = json.loads(resp.read())
    token = result.get("token", "")
    if not token:
        print(f"❌ 登录失败: {result.get('msg', result)}")
        sys.exit(1)
    return token

def api_get(token: str, path: str) -> dict:
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        headers={"token": token, "Content-Type": "application/json"},
        method="GET"
    )
    with urllib.request.urlopen(req, timeout=15, context=_SSL_CONTEXT) as resp:
        return json.loads(resp.read())


def api_post(token: str, path: str, body: dict) -> dict:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=data,
        headers={"token": token, "Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=15, context=_SSL_CONTEXT) as resp:
        return json.loads(resp.read())


def check_success(resp: dict, action: str) -> bool:
    code = resp.get("code", -1)
    if code != 0 or not resp.get("success", False):
        print(f"❌ {action} 失败: {resp.get('msg', str(resp)[:200])}")
        return False
    return True


def get_data_id(resp: dict) -> int | None:
    return resp.get("data")


# ═══════════════════════════════════════════════════════════════
# 文件解析器 — .md / .xlsx / .json
# ═══════════════════════════════════════════════════════════════

# 列名映射：文件中的列名 → 内部字段
COLUMN_MAP = {
    # 标题
    "标题": "title", "用例标题": "title", "测试点": "title", "title": "title",
    # 前置条件
    "前置条件": "precondition", "前置": "precondition", "precondition": "precondition",
    # 步骤
    "步骤": "steps", "测试步骤": "steps", "操作步骤": "steps", "testStep": "steps",
    "steps": "steps",
    # 预期结果
    "预期结果": "expected", "预期": "expected", "期望结果": "expected",
    "expected": "expected", "expectedResult": "expected",
    # 优先级
    "优先级": "priority", "priority": "priority",
    # 用例类型
    "用例类型": "caseType", "类型": "caseType", "caseType": "caseType",
    # 需求
    "需求ID": "requirementIds", "关联需求": "requirementIds", "requirementId": "requirementIds",
    "requirementIds": "requirementIds",
    # 目录
    "目录": "directory", "模块": "directory", "所属目录": "directory",
    "用例目录": "directory",
    # 负责人
    "负责人": "managerId", "经办人": "managerId", "managerId": "managerId",
}


def map_columns(headers: list[str]) -> dict:
    """将文件表头映射到内部字段名"""
    mapping = {}
    for i, h in enumerate(headers):
        h_clean = h.strip().rstrip(":").rstrip("：")
        field = COLUMN_MAP.get(h_clean)
        if field:
            mapping[field] = i
    return mapping


def _extract_table_rows(text: str) -> list[list[str]]:
    """从 Markdown 文本中提取所有表格行"""
    rows = []
    current_table = []

    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped[1:-1].split("|")]
            # 跳过分隔行（如 |---|---|）
            if not all(re.match(r"^[-:]+$", c) for c in cells if c):
                current_table.append(cells)
        else:
            if current_table:
                rows.extend(current_table)
                current_table = []
    if current_table:
        rows.extend(current_table)
    return rows


def parse_markdown(filepath: str) -> list[dict]:
    """
    解析 .md 文件中的测试用例表格

    支持的格式：
    | 标题 | 前置条件 | 步骤 | 预期结果 | 优先级 |
    |------|---------|------|---------|--------|
    | 用例1 | ...     | ...  | ...     | P0     |
    """
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read()

    rows = _extract_table_rows(text)
    if len(rows) < 2:
        # 尝试整段解析（非表格结构的列表）
        return parse_markdown_freeform(text)

    headers = rows[0]
    mapping = map_columns(headers)

    if "title" not in mapping:
        # 首行不是测试用例表头，尝试后续行
        for scan_i in range(1, min(len(rows), 5)):
            alt_mapping = map_columns(rows[scan_i])
            if "title" in alt_mapping:
                # 找到了真正的表头行，从此行开始解析
                headers = rows[scan_i]
                mapping = alt_mapping
                rows = rows[scan_i:]  # 重切数据行
                break
        else:
            # 所有行都不匹配，尝试自由格式
            return parse_markdown_freeform(text)

    cases = []
    for row in rows[1:]:
        case = _build_case_from_row(row, mapping)
        if case.get("title"):
            cases.append(case)

    return cases


def parse_markdown_freeform(text: str) -> list[dict]:
    """
    解析自由格式 Markdown（## 标题 = 用例标题，列表项 = 步骤）
    适用于：
    ## 用例名称
    - **前置条件**: ...
    - **步骤**: 1. ... 2. ...
    - **预期**: ...
    - **优先级**: P0
    """
    cases = []
    # 按 ## 或 ### 分割
    sections = re.split(r"\n(?=##{1,3}\s+)", text)

    for section in sections:
        section = section.strip()
        if not section:
            continue

        # 提取标题（MULTILINE 让 $ 匹配行尾）
        title_match = re.match(r"^#{2,3}\s+(.+?)\s*$", section, re.MULTILINE)
        if not title_match:
            continue
        title = title_match.group(1).strip()
        content = section[title_match.end():]

        case = {"title": title}

        # 提取字段
        field_patterns = [
            (r"(?:前置条件|前置)[：:]\s*(.+?)(?:\n|$)", "precondition"),
            (r"(?:步骤|测试步骤|操作步骤)[：:]\s*(.+?)(?=\n(?:预期|期望|优先|$))", "steps"),
            (r"(?:预期结果|预期|期望)[：:]\s*(.+?)(?=\n(?:优先|目录|$))", "expected"),
            (r"(?:优先级)[：:]\s*([Pp]\d+)", "priority"),
            (r"(?:需求ID|关联需求)[：:]\s*(\d+(?:,\s*\d+)*)", "requirementIds"),
            (r"(?:目录|模块)[：:]\s*(.+?)(?:\n|$)", "directory"),
            (r"(?:负责人|经办人)[：:]\s*(\S+)", "managerId"),
            (r"(?:用例类型|类型)[：:]\s*(.+?)(?:\n|$)", "caseType"),
        ]

        for pattern, field in field_patterns:
            m = re.search(pattern, content, re.IGNORECASE | re.DOTALL)
            if m:
                value = m.group(1).strip()
                if field == "steps":
                    value = value.replace("\\n", "\n").replace("<br>", "\n")
                case[field] = value

        if case.get("title"):
            cases.append(case)

    return cases


def parse_excel(filepath: str) -> list[dict]:
    """解析 .xlsx / .xls 文件"""
    try:
        import openpyxl
    except ImportError:
        print("❌ 需要安装 openpyxl: pip3 install openpyxl")
        sys.exit(1)

    wb = openpyxl.load_workbook(filepath, data_only=True)
    ws = wb.active

    rows_list = []
    for row in ws.iter_rows(values_only=True):
        rows_list.append([str(c).strip() if c is not None else "" for c in row])

    if len(rows_list) < 2:
        print("❌ Excel 至少需要表头行 + 1 行数据")
        return []

    headers = rows_list[0]
    mapping = map_columns(headers)

    if "title" not in mapping:
        print(f"⚠️  未识别到标题列，可用列名: {list(COLUMN_MAP.keys())[:10]}...")
        print(f"   文件表头: {headers}")
        return []

    cases = []
    for row in rows_list[1:]:
        if not any(row):  # 跳过空行
            continue
        case = _build_case_from_row(row, mapping)
        if case.get("title"):
            cases.append(case)

    return cases


def parse_json(filepath: str) -> list[dict]:
    """解析 .json 文件"""
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return data.get("cases", data.get("testCases", []))
    return []


def _build_case_from_row(row: list[str], mapping: dict) -> dict:
    """根据列映射从行数据构建用例字典"""
    case = {}
    for field, idx in mapping.items():
        if idx < len(row):
            val = row[idx].strip()
            if val:
                case[field] = val

    # 处理步骤中的换行
    if "steps" in case:
        case["steps"] = case["steps"].replace("\\n", "\n").replace("<br>", "\n")

    return case


def parse_file(filepath: str) -> list[dict]:
    """自动识别文件格式并解析"""
    ext = Path(filepath).suffix.lower()
    if ext in (".xlsx", ".xls"):
        return parse_excel(filepath)
    elif ext == ".md":
        return parse_markdown(filepath)
    elif ext == ".json":
        return parse_json(filepath)
    else:
        print(f"❌ 不支持的文件格式: {ext}，支持 .md / .xlsx / .json")
        return []


# ═══════════════════════════════════════════════════════════════
# 查询辅助
# ═══════════════════════════════════════════════════════════════

def find_library(token: str, keyword: str = "") -> list[dict]:
    resp = api_post(token, "/library/list", {"keyword": keyword})
    result = resp.get("data", [])
    if isinstance(result, dict):
        result = result.get("records", [])
    return result if isinstance(result, list) else []


def get_library_detail(token: str, library_id: int) -> dict:
    return api_get(token, f"/library/detail/{library_id}").get("data", {})


def get_directory_tree(token: str, library_id: int) -> dict:
    resp = api_post(token, "/dir/dirTree", {"libraryId": library_id})
    return resp.get("data", {})


def find_directory(tree: dict, name: str) -> Optional[int]:
    """精确匹配目录名（完全相等）"""
    def _search(node):
        if node.get("name", "").strip() == name.strip():
            return node["id"]
        for child in node.get("children", []):
            found = _search(child)
            if found:
                return found
        return None
    return _search(tree)


def list_directories(tree: dict) -> list[tuple]:
    result = []
    def _walk(node, depth=0):
        result.append((node["id"], node.get("name", ""), depth))
        for child in node.get("children", []):
            _walk(child, depth + 1)
    _walk(tree)
    return result


def create_directory(token: str, library_id: int, parent_id: int, name: str) -> Optional[int]:
    """在指定父目录下创建子目录，返回新目录 ID"""
    body = {
        "libraryId": library_id,
        "parentId": parent_id,
        "dirName": name,
    }
    resp = api_post(token, "/dir/save", body)
    if not check_success(resp, f"创建目录「{name}」"):
        return None
    dir_id = resp.get("data")
    if dir_id:
        print(f"📁 已创建目录: [{dir_id}] {name}")
    return dir_id


def find_or_create_directory(
    token: str,
    library_id: int,
    root_dir_id: int,
    req_name: str,
) -> Optional[int]:
    """
    在 TeamCycle 目录树中查找需求对应的目录，不存在则自动创建。

    流程：
    1. 查询完整目录树
    2. 搜索名称匹配的需求目录（模糊匹配）
    3. 找到 → 返回 dir_id
    4. 未找到 → 在根目录下创建新目录 → 返回新 dir_id
    """
    # 1. 查询目录树
    print(f"🔍 查询用例库 [{library_id}] 目录树...")
    tree = get_directory_tree(token, library_id)

    # 2. 精确搜索（目录名必须与需求名完全一致）
    dir_id = find_directory(tree, req_name)
    if dir_id:
        print(f"✅ 找到已有目录: [{dir_id}] {req_name}")
        return dir_id

    # 3. 未找到，创建新目录（目录名 = 需求名）
    print(f"📁 未找到「{req_name}」目录，将在根目录 [{root_dir_id}] 下创建...")
    new_id = create_directory(token, library_id, root_dir_id, req_name)
    if new_id:
        return new_id

    print(f"⚠️  目录创建失败，回退到根目录 [{root_dir_id}]")
    return root_dir_id


def find_requirement(token: str, project_id: int, title: str) -> list[dict]:
    resp = api_post(token, "/requirement/list", {
        "projectId": project_id,
        "requirementTitle": title
    })
    result = resp.get("data", [])
    if isinstance(result, dict):
        result = result.get("records", [])
    return result if isinstance(result, list) else []


def get_case_detail(token: str, case_id: int) -> dict:
    return api_get(token, f"/testCase/detail/{case_id}").get("data", {})


# ═══════════════════════════════════════════════════════════════
# 核心操作
# ═══════════════════════════════════════════════════════════════

PRIORITY_MAP = {"P0": 1, "P1": 2, "P2": 3, "P3": 4, "1": 1, "2": 2, "3": 3, "4": 4}


def create_case(
    token: str,
    library_id: int,
    dir_id: int,
    title: str,
    manager_id: str,
    manager_name: str = "",
    precondition: str = "",
    steps_text: str = "",
    expected_result: str = "",
    requirement_ids: list[int] | None = None,
    priority: str = "P2",
    case_type: str = "",
    step_type: int = 1,
) -> Optional[int]:
    priority_int = PRIORITY_MAP.get(priority.upper(), 3)

    body = {
        "id": "",
        "title": title,
        "dirId": dir_id,
        "libraryId": library_id,
        "businessId": str(library_id),
        "businessType": 1,
        "managerId": manager_id,
        "managerName": manager_name or manager_id,
        "priority": priority_int,
        "caseType": case_type,
        "labelNames": [],
        "stepType": step_type,
        "requirementIds": requirement_ids or [],
    }

    if step_type == 1:
        body["precondition"] = f"<p>{precondition}</p>" if precondition else ""
        body["testStep"] = f"<p>{steps_text}</p>" if steps_text else ""
        body["expectedResult"] = f"<p>{expected_result}</p>" if expected_result else ""
        body["steps"] = []
    else:
        body["precondition"] = precondition
        body["testStep"] = ""
        body["expectedResult"] = ""
        body["steps"] = []

    resp = api_post(token, "/testCase/save", body)
    if not check_success(resp, f"创建用例「{title}」"):
        return None
    case_id = get_data_id(resp)
    if case_id:
        detail = get_case_detail(token, case_id)
        case_no = detail.get("caseNo", "?")
        req_info = ""
        if requirement_ids:
            actual_reqs = detail.get("requirements", [])
            req_info = f" 需求:{[r['id'] for r in actual_reqs]}"
        print(f"✅ [{case_no}] {title}{req_info}")
        return case_id
    return None


def bind_requirement(token: str, case_id: int, requirement_id: int) -> bool:
    detail = get_case_detail(token, case_id)
    current_reqs = [r["id"] for r in detail.get("requirements", [])]
    if requirement_id in current_reqs:
        print(f"⚠️  用例 {case_id} 已关联需求 {requirement_id}，跳过")
        return True

    resp = api_post(token, "/testCase/relateRquirement", {
        "caseId": case_id, "requirementId": requirement_id
    })
    if check_success(resp, f"绑定用例 {case_id} → 需求 {requirement_id}"):
        print(f"✅ 绑定成功: caseId={case_id} → requirementId={requirement_id}")
        return True
    return False


def unbind_requirement(token: str, case_id: int, requirement_id: int) -> bool:
    resp = api_post(token, "/testCase/delRquirement", {
        "caseId": case_id, "requirementId": requirement_id
    })
    if check_success(resp, f"解绑用例 {case_id} → 需求 {requirement_id}"):
        print(f"✅ 解绑成功: caseId={case_id} → requirementId={requirement_id}")
        return True
    return False


# ═══════════════════════════════════════════════════════════════
# 纯解析（无需认证）— Phase 1
# ═══════════════════════════════════════════════════════════════

def parse_only(filepath: str) -> list[dict]:
    """纯解析文件，不上传，不查 API，无需认证"""
    ext = Path(filepath).suffix.lower()
    cases = parse_file(filepath)
    if not cases:
        print(f"❌ 未从 {ext} 文件中解析到任何用例")
        return []

    print(f"📄 文件: {filepath} ({ext})")
    print(f"📋 解析到 {len(cases)} 条用例:\n")

    for i, c in enumerate(cases):
        title = c.get("title", "?")
        priority = c.get("priority", "")
        precondition = c.get("precondition", "")
        steps = c.get("steps", "")
        expected = c.get("expected", "")
        req_str = c.get("requirementIds", "")
        directory = c.get("directory", "")
        case_type = c.get("caseType", "")

        print(f"  {i+1}. {title}")
        if priority:
            print(f"     优先级: {priority}")
        if case_type:
            print(f"     类型: {case_type}")
        if directory:
            print(f"     目录: {directory}")
        if req_str:
            print(f"     需求ID: {req_str}")
        if precondition:
            print(f"     前置条件: {precondition[:60]}{'...' if len(precondition)>60 else ''}")
        if steps:
            print(f"     步骤: {steps[:60]}{'...' if len(steps)>60 else ''}")
        if expected:
            print(f"     预期结果: {expected[:60]}{'...' if len(expected)>60 else ''}")

    # 字段完整性检查
    missing_fields = []
    for c in cases:
        if not c.get("title"):
            missing_fields.append("标题")
            break
    for c in cases:
        if not c.get("steps"):
            missing_fields.append("步骤")
            break

    if missing_fields:
        print(f"\n⚠️  部分用例缺少字段: {', '.join(missing_fields)}")
    else:
        print(f"\n✅ 字段完整，可导入")

    return cases


# ═══════════════════════════════════════════════════════════════
# 统一导入 — 自动解析文件 → 创建用例 + 绑定需求
# ═══════════════════════════════════════════════════════════════

def import_cases(
    token: str,
    filepath: str,
    library_id: int,
    dir_id: int,
    manager_id: str,
    manager_name: str = "",
    default_requirement_ids: list[int] | None = None,
    req_title: str = "",
    default_priority: str = "P2",
    step_type: int = 1,
    delay: float = 0.5,
    dry_run: bool = False,
) -> dict:
    """
    统一导入入口：自动识别 .md / .xlsx / .json 格式，
    解析用例 → 创建 + 绑定需求

    req_title: 需求标题关键词，自动查询并解析为 requirementId
    dry_run=True 时只解析不创建，用于预览
    """
    # ── 按需求标题自动查询 → requirementId ──
    resolved_req_ids = list(default_requirement_ids or [])
    if req_title:
        detail = get_library_detail(token, library_id)
        project_id = detail.get("projectId")
        if project_id:
            print(f"🔍 搜索需求: projectId={project_id}, title='{req_title}'")
            reqs = find_requirement(token, int(project_id), req_title)
            if reqs:
                if len(reqs) == 1:
                    resolved_req_ids.append(reqs[0]["id"])
                    print(f"   ✅ 匹配: [{reqs[0]['id']}] {reqs[0].get('requirementTitle', reqs[0].get('title', '?'))}")
                else:
                    print(f"   ⚠️  匹配到 {len(reqs)} 个需求，请选择:")
                    for r in reqs:
                        print(f"      [{r['id']}] {r.get('requirementTitle', r.get('title', '?'))}")
                    choice = input(f"   输入需求 ID（多个用逗号分隔，回车跳过）: ").strip()
                    if choice:
                        resolved_req_ids.extend(int(x.strip()) for x in choice.split(",") if x.strip().isdigit())
            else:
                print(f"   ⚠️  未找到匹配需求，跳过自动关联")
        else:
            print(f"   ⚠️  无法获取 projectId，跳过需求查询")

    # 去重
    resolved_req_ids = list(dict.fromkeys(resolved_req_ids))
    if resolved_req_ids:
        print(f"📌 最终需求 ID: {resolved_req_ids}")

    default_requirement_ids = resolved_req_ids if resolved_req_ids else None

    # ── Phase 1.5：检查/创建需求目录 ──
    if req_title:
        # 尝试用需求名作为目录名自动创建
        print(f"\n📁 检查「{req_title}」用例目录...")
        actual_dir_id = find_or_create_directory(
            token=token,
            library_id=library_id,
            root_dir_id=dir_id,
            req_name=req_title,
        )
        if actual_dir_id and actual_dir_id != dir_id:
            dir_id = actual_dir_id
            print(f"   将用例导入到目录: [{dir_id}]")
    else:
        print(f"\n⚠️  未指定 --req-title，跳过目录自动创建，使用默认目录 [{dir_id}]")

    # ── 解析文件 ──
    ext = Path(filepath).suffix.lower()
    print(f"📄 解析文件: {filepath} (格式: {ext})")

    cases = parse_file(filepath)
    if not cases:
        print("❌ 未从文件中解析到任何用例")
        return {"total": 0, "success": 0, "failed": 0, "case_ids": []}

    print(f"📋 解析到 {len(cases)} 条用例:\n")
    for i, c in enumerate(cases):
        title = c.get("title", "?")
        priority = c.get("priority", default_priority)
        req_str = c.get("requirementIds", "")
        directory = c.get("directory", "")
        print(f"  {i+1}. [{priority}] {title}")
        if directory:
            print(f"     目录: {directory}")
        if req_str:
            print(f"     需求: {req_str}")
        if c.get("precondition"):
            print(f"     前置: {c['precondition'][:50]}...")

    if dry_run:
        print(f"\n🔍 预览模式，未实际创建。去掉 --dry-run 执行导入。")
        return {"total": len(cases), "success": 0, "failed": 0, "case_ids": []}

    # 确认
    print(f"\n将创建 {len(cases)} 条用例到 libraryId={library_id}, dirId={dir_id}")
    confirm = input("确认? [Y/n] ").strip().lower()
    if confirm and confirm != "y":
        print("已取消")
        return {"total": len(cases), "success": 0, "failed": 0, "case_ids": []}

    # 获取目录树，用于按名称查找 dirId
    tree = get_directory_tree(token, library_id)
    dir_map = {}
    for d_id, name, _ in list_directories(tree):
        dir_map[name] = d_id

    results = {"total": len(cases), "success": 0, "failed": 0, "case_ids": []}

    for i, c in enumerate(cases):
        title = c.get("title", f"未命名用例_{i+1}")
        if not title:
            continue

        # 解析需求 ID
        req_ids = default_requirement_ids
        raw_req = c.get("requirementIds", "")
        if raw_req:
            if isinstance(raw_req, str):
                req_ids = [int(x.strip()) for x in re.split(r"[,\s]+", raw_req) if x.strip().isdigit()]
            elif isinstance(raw_req, list):
                req_ids = [int(x) for x in raw_req if str(x).isdigit()]
            elif isinstance(raw_req, (int, float)):
                req_ids = [int(raw_req)]

        if req_ids is None:
            req_ids = []

        # 解析目录（文件中的目录名 → dirId）
        actual_dir_id = dir_id
        dir_name = c.get("directory", "")
        if dir_name and dir_name in dir_map:
            actual_dir_id = dir_map[dir_name]

        # 解析负责人（文件中的优先）
        actual_manager = c.get("managerId", manager_id)

        precondition = c.get("precondition", "")
        steps_text = c.get("steps", "")
        expected = c.get("expected", "")
        priority = c.get("priority", default_priority)
        case_type = c.get("caseType", "")

        case_id = create_case(
            token=token,
            library_id=library_id,
            dir_id=actual_dir_id,
            title=title,
            manager_id=actual_manager,
            manager_name=manager_name or actual_manager,
            precondition=precondition,
            steps_text=steps_text,
            expected_result=expected,
            requirement_ids=req_ids if req_ids else None,
            priority=priority,
            case_type=case_type,
            step_type=step_type,
        )

        if case_id:
            results["success"] += 1
            results["case_ids"].append(case_id)
        else:
            results["failed"] += 1

        if i < len(cases) - 1:
            time.sleep(delay)

    print(f"\n📊 导入完成: {results['success']}/{results['total']} 成功, {results['failed']} 失败")
    return results


# ═══════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════

def main():
    # 认证参数父解析器
    auth_parser = argparse.ArgumentParser(add_help=False)
    auth_parser.add_argument("--token", default="", help="TeamCycle Token")
    auth_parser.add_argument("--username", default="", help="用户名（与 --password 配合自动登录）")
    auth_parser.add_argument("--password", default="", help="密码（与 --username 配合自动登录）")

    parser = argparse.ArgumentParser(
        description="TeamCycle 测试用例管理工具 v2.0 (直接 API)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
认证方式:
  --token TOKEN                    直接传入 token
  --username USER --password PWD    自动登录获取 token

示例:
  # 用户名密码登录 + 导入
  python3 teamcycle_case_tool.py import --username mingyu.ding --password xxx \\
    --file cases.md --lib-id 26 --dir-id 289752 --manager mingyu.ding

  # Token 方式
  python3 teamcycle_case_tool.py import --token TOKEN \\
    --file cases.xlsx --lib-id 26 --dir-id 289752 --manager mingyu.ding

  # 预览
  python3 teamcycle_case_tool.py import --username mingyu.ding --password xxx \\
    --file cases.md --dry-run
        """
    )

    sub = parser.add_subparsers(dest="command", help="操作命令")

    # ── parse（纯解析，无需认证） ──
    p = sub.add_parser("parse", help="仅解析文件内容，无需认证（Phase 1）", parents=[auth_parser])
    p.add_argument("--file", required=True, help="文件路径 (.md/.xlsx/.json)")

    # ── import（统一导入入口） ──
    p = sub.add_parser("import", help="从 .md/.xlsx/.json 文件导入用例并创建", parents=[auth_parser])
    p.add_argument("--file", required=True, help="文件路径 (.md/.xlsx/.json)")
    p.add_argument("--lib-id", type=int, required=True, help="用例库 ID")
    p.add_argument("--dir-id", type=int, required=True, help="默认目录 ID（文件中可逐条覆盖）")
    p.add_argument("--manager", required=True, help="默认负责人 CAS 账号")
    p.add_argument("--manager-name", default="", help="负责人显示名")
    p.add_argument("--req-ids", default="", help="默认需求 ID，逗号分隔")
    p.add_argument("--req-title", default="", help="需求标题关键词（自动查询解析为 ID）")
    p.add_argument("--priority", default="P2", help="默认优先级 P0/P1/P2/P3")
    p.add_argument("--step-type", type=int, default=1, help="1=文本步骤")
    p.add_argument("--delay", type=float, default=0.5, help="创建间隔秒数")
    p.add_argument("--dry-run", action="store_true", help="预览模式，只解析不创建")

    # ── create ──
    p = sub.add_parser("create", help="创建单条测试用例", parents=[auth_parser])
    p.add_argument("--lib-id", type=int, required=True)
    p.add_argument("--dir-id", type=int, required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--manager", required=True)
    p.add_argument("--manager-name", default="")
    p.add_argument("--precondition", default="")
    p.add_argument("--steps", default="")
    p.add_argument("--expected", default="")
    p.add_argument("--priority", default="P2")
    p.add_argument("--case-type", default="")
    p.add_argument("--step-type", type=int, default=1)
    p.add_argument("--req-ids", default="")

    # ── bind / unbind ──
    p = sub.add_parser("bind", help="已有用例绑定需求", parents=[auth_parser])
    p.add_argument("--case-id", type=int, required=True)
    p.add_argument("--req-id", type=int, required=True)

    p = sub.add_parser("unbind", help="解绑用例与需求", parents=[auth_parser])
    p.add_argument("--case-id", type=int, required=True)
    p.add_argument("--req-id", type=int, required=True)

    # ── 查询类 ──
    p = sub.add_parser("list-libs", help="列出用例库", parents=[auth_parser])
    p.add_argument("--keyword", default="")

    p = sub.add_parser("list-dirs", help="列出目录树", parents=[auth_parser])
    p.add_argument("--lib-id", type=int, required=True)

    p = sub.add_parser("find-or-create-dir", help="查找或创建需求目录", parents=[auth_parser])
    p.add_argument("--lib-id", type=int, required=True, help="用例库 ID")
    p.add_argument("--dir-id", type=int, required=True, help="根目录 ID（未找到时在此创建）")
    p.add_argument("--name", required=True, help="需求名称/目录名")

    p = sub.add_parser("list-cases", help="列出目录下用例", parents=[auth_parser])
    p.add_argument("--dir-id", type=int, required=True)
    p.add_argument("--title", default="")

    p = sub.add_parser("detail", help="用例详情", parents=[auth_parser])
    p.add_argument("--case-id", type=int, required=True)

    p = sub.add_parser("search-req", help="搜索需求", parents=[auth_parser])
    p.add_argument("--project-id", type=int, required=True)
    p.add_argument("--title", default="")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    # ── 认证解析：parse 命令无需认证，其他命令需要 ──
    token = args.token
    if not token and args.command != "parse":
        if args.username and args.password:
            print(f"🔐 登录中 ({args.username})...")
            token = login(args.username, args.password)
            print(f"✅ 登录成功")
        else:
            print("❌ 请提供认证信息: --token TOKEN 或 --username USER --password PWD")
            sys.exit(1)

    # ── 路由 ──
    if args.command == "parse":
        # 纯解析，无需认证
        parse_only(args.file)

    elif args.command == "import":
        req_ids = None
        if args.req_ids:
            req_ids = [int(x.strip()) for x in args.req_ids.split(",") if x.strip().isdigit()]
        req_title = getattr(args, "req_title", "")
        import_cases(
            token=token,
            filepath=args.file,
            library_id=args.lib_id,
            dir_id=args.dir_id,
            manager_id=args.manager,
            manager_name=args.manager_name,
            default_requirement_ids=req_ids,
            req_title=req_title,
            default_priority=args.priority,
            step_type=args.step_type,
            delay=args.delay,
            dry_run=args.dry_run,
        )

    elif args.command == "create":
        req_ids = None
        if args.req_ids:
            req_ids = [int(x.strip()) for x in args.req_ids.split(",") if x.strip().isdigit()]
        steps_text = args.steps.replace("\\n", "\n") if args.steps else ""
        create_case(
            token=token, library_id=args.lib_id, dir_id=args.dir_id,
            title=args.title, manager_id=args.manager, manager_name=args.manager_name,
            precondition=args.precondition, steps_text=steps_text,
            expected_result=args.expected, requirement_ids=req_ids,
            priority=args.priority, case_type=args.case_type, step_type=args.step_type,
        )

    elif args.command == "bind":
        bind_requirement(token, args.case_id, args.req_id)

    elif args.command == "unbind":
        unbind_requirement(token, args.case_id, args.req_id)

    elif args.command == "list-libs":
        libs = find_library(token, args.keyword)
        for lib in libs:
            print(f"[{lib['id']}] {lib.get('libraryName','')} "
                  f"(No:{lib.get('libraryNo','')}, projectId:{lib.get('projectId','')})")

    elif args.command == "list-dirs":
        tree = get_directory_tree(token, args.lib_id)
        for dir_id, name, depth in list_directories(tree):
            print(f"{'  '*depth}[{dir_id}] {name}")

    elif args.command == "find-or-create-dir":
        result = find_or_create_directory(
            token=token,
            library_id=args.lib_id,
            root_dir_id=args.dir_id,
            req_name=args.name,
        )
        print(f"📁 目录 ID: {result}")

    elif args.command == "list-cases":
        resp = api_post(token, "/testCase/list", {
            "dirId": args.dir_id, "showSubDir": True,
            "pageNo": 1, "pageSize": 50, "title": args.title,
            "managers": [], "caseType": [], "labelNames": []
        })
        records = resp.get("data", {}).get("records", []) or resp.get("data", [])
        if isinstance(records, dict):
            records = records.get("records", [])
        print(f"共 {len(records)} 条用例:")
        for c in records:
            reqs = c.get("requirements", [])
            req_str = f" → 需求:{[r['id'] for r in reqs]}" if reqs else ""
            print(f"  [{c['id']}] {c.get('caseNo','?')} {c['title']}{req_str}")

    elif args.command == "detail":
        d = get_case_detail(token, args.case_id)
        if d:
            print(f"ID:         {d.get('id')}")
            print(f"编号:       {d.get('caseNo')}")
            print(f"标题:       {d.get('title')}")
            print(f"库:         {d.get('libraryId')}")
            print(f"目录:       {d.get('dirId')}")
            print(f"负责人:     {d.get('managerName')} ({d.get('managerId')})")
            print(f"优先级:     {d.get('priority')}")
            print(f"需求关联:   {d.get('requirements', [])}")
            print(f"前置条件:   {d.get('precondition', '')}")
            print(f"测试步骤:   {d.get('testStep', '')}")
            print(f"预期结果:   {d.get('expectedResult', '')}")

    elif args.command == "search-req":
        reqs = find_requirement(token, args.project_id, args.title)
        for r in reqs:
            print(f"[{r['id']}] {r.get('requirementTitle', r.get('title', '?'))}")


if __name__ == "__main__":
    main()
