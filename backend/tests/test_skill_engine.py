"""skill 引擎测试：SKILL.md 解析、目录名校验、内容哈希、发现。

skill 身份 = 目录名（与 OpenClaw 同构）；合法性 = 目录名合规 + description 非空。
"""
import hashlib

from app.services.skill_engine import discover_skills, parse_skill


VALID = """---
name: generate-test-cases
description: 根据需求文档生成结构化测试用例
---

# 生成测试用例

读入需求文档，按以下格式输出测试用例。
"""


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class TestParse:
    def test_parses_valid_skill(self, tmp_path):
        p = tmp_path / "generate-test-cases" / "SKILL.md"
        _write(p, VALID)
        s = parse_skill(p)
        assert s.valid is True
        assert s.name == "generate-test-cases"          # 目录名
        assert "测试用例" in s.description
        assert "生成测试用例" in s.body
        assert s.prompt_version == hashlib.sha256(s.body.encode()).hexdigest()

    def test_uppercase_dirname_invalid(self, tmp_path):
        p = tmp_path / "BadName" / "SKILL.md"
        _write(p, VALID)
        s = parse_skill(p)
        assert s.valid is False
        assert "name" in s.error.lower()

    def test_chinese_dirname_invalid(self, tmp_path):
        p = tmp_path / "生成用例" / "SKILL.md"
        _write(p, VALID)
        s = parse_skill(p)
        assert s.valid is False

    def test_leading_hyphen_dirname_invalid(self, tmp_path):
        p = tmp_path / "-bad" / "SKILL.md"
        _write(p, VALID)
        s = parse_skill(p)
        assert s.valid is False

    def test_missing_description_invalid(self, tmp_path):
        p = tmp_path / "ok-name" / "SKILL.md"
        _write(p, "---\nname: ok-name\n---\nbody\n")
        s = parse_skill(p)
        assert s.valid is False
        assert "description" in s.error.lower()


class TestDiscover:
    def test_finds_valid_and_flags_invalid(self, tmp_path):
        _write(tmp_path / "good-skill" / "SKILL.md", VALID)
        _write(tmp_path / "Bad" / "SKILL.md", VALID)
        skills = discover_skills(tmp_path)
        names = {s.name for s in skills}
        assert "good-skill" in names
        assert len(skills) == 2
        assert sum(1 for s in skills if s.valid) == 1


COMMAND_DISPATCH = """---
description: 回归型示例
command-dispatch: tool
command-tool: http_request
command-template:
  method: GET
  url: "{host}/get"
metadata:
  requires:
    env:
      - OPENAPI_SPEC
    bins:
      - curl
    os:
      - darwin
      - linux
---

# 回归测试
"""

class TestFrontmatterFields:
    def test_parses_command_dispatch_fields(self, tmp_path):
        p = tmp_path / "api-regression" / "SKILL.md"
        _write(p, COMMAND_DISPATCH)
        s = parse_skill(p)
        assert s.valid is True
        assert s.command_dispatch == "tool"
        assert s.command_tool == "http_request"

    def test_parses_nested_requires(self, tmp_path):
        p = tmp_path / "api-regression" / "SKILL.md"
        _write(p, COMMAND_DISPATCH)
        s = parse_skill(p)
        assert s.requires is not None
        assert "OPENAPI_SPEC" in s.requires["env"]
        assert "curl" in s.requires["bins"]
        assert "darwin" in s.requires["os"]

    def test_defaults_when_absent(self, tmp_path):
        p = tmp_path / "plain-skill" / "SKILL.md"
        _write(p, VALID)
        s = parse_skill(p)
        assert s.command_dispatch is None
        assert s.command_tool is None
        assert s.requires is None
        assert s.visible is True  # 默认可见，gating 任务再覆盖计算

    def test_invalid_yaml_frontmatter_still_valid_check(self, tmp_path):
        """非法 YAML 不抛异常；因 description 也解析不出 → valid=False（解析永不崩）。"""
        bad = "---\ndescription: : : [broken\n---\nbody\n"
        p = tmp_path / "ok-name" / "SKILL.md"
        _write(p, bad)
        s = parse_skill(p)  # 不抛异常
        assert s.valid is False  # description 解析不到

    def test_body_still_extracted_after_yaml_parse(self, tmp_path):
        p = tmp_path / "api-regression" / "SKILL.md"
        _write(p, COMMAND_DISPATCH)
        s = parse_skill(p)
        assert "# 回归测试" in s.body

    def test_no_frontmatter_returns_full_text(self, tmp_path):
        p = tmp_path / "plain-skill" / "SKILL.md"
        _write(p, "description: x\n")  # 注意：无 --- 前缀，不算 frontmatter
        # 这里用合法 description + 正常正文，确保不崩
        s = parse_skill(p)
        # 无 --- 前缀：整段当 body，description 字段空 → invalid（与现状一致）
        assert s.valid is False


import os as _os
import platform as _platform
from unittest.mock import patch

REQUIRES_ENV = """---
description: 需要 OPENAPI_SPEC 环境变量
metadata:
  requires:
    env:
      - OPENAPI_SPEC
---

# body
"""

REQUIRES_BINS = """---
description: 需要 curl 可执行
metadata:
  requires:
    bins:
      - curl
---

# body
"""

REQUIRES_OS_LINUX = """---
description: 仅 linux
metadata:
  requires:
    os:
      - linux
---

# body
"""


class TestGating:
    def test_env_satisfied_visible(self, tmp_path, monkeypatch):
        monkeypatch.setenv("OPENAPI_SPEC", "/tmp/spec.json")
        p = tmp_path / "needs-env" / "SKILL.md"
        _write(p, REQUIRES_ENV)
        skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "needs-env")
        assert s.valid is True
        assert s.visible is True

    def test_env_missing_hidden(self, tmp_path, monkeypatch):
        monkeypatch.delenv("OPENAPI_SPEC", raising=False)
        p = tmp_path / "needs-env" / "SKILL.md"
        _write(p, REQUIRES_ENV)
        skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "needs-env")
        assert s.valid is True       # skill 本身合法
        assert s.visible is False    # 但环境不满足 → 隐藏

    def test_bins_missing_hidden(self, tmp_path, monkeypatch):
        # 模拟 PATH 中无 curl
        with patch("app.services.skill_engine.shutil.which", return_value=None):
            p = tmp_path / "needs-curl" / "SKILL.md"
            _write(p, REQUIRES_BINS)
            skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "needs-curl")
        assert s.valid is True
        assert s.visible is False

    def test_bins_present_visible(self, tmp_path, monkeypatch):
        with patch("app.services.skill_engine.shutil.which", return_value="/usr/bin/curl"):
            p = tmp_path / "needs-curl" / "SKILL.md"
            _write(p, REQUIRES_BINS)
            skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "needs-curl")
        assert s.visible is True

    def test_os_mismatch_hidden(self, tmp_path, monkeypatch):
        with patch("app.services.skill_engine.platform.system", return_value="Linux"):
            p = tmp_path / "darwin-only" / "SKILL.md"
            # requires.os = [darwin]，但 platform.system() 返回 Linux
            darwin = REQUIRES_OS_LINUX.replace("- linux", "- darwin")
            _write(p, darwin)
            skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "darwin-only")
        assert s.visible is False

    def test_os_match_visible_case_insensitive(self, tmp_path, monkeypatch):
        with patch("app.services.skill_engine.platform.system", return_value="Linux"):
            p = tmp_path / "cross-os" / "SKILL.md"
            _write(p, REQUIRES_OS_LINUX.replace("- linux", "- LINUX"))  # 声明大写
            skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "cross-os")
        assert s.visible is True  # 大小写不敏感归一后匹配（Linux ↔ LINUX）

    def test_no_requires_unconditionally_visible(self, tmp_path):
        p = tmp_path / "plain-skill" / "SKILL.md"
        _write(p, VALID)
        skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "plain-skill")
        assert s.visible is True

    def test_visible_independent_of_valid(self, tmp_path, monkeypatch):
        """bad-name（invalid）但无 requires 的 skill：valid=False 但 visible=True，互不污染。"""
        p = tmp_path / "BadName" / "SKILL.md"
        _write(p, VALID)
        skills = discover_skills(tmp_path)
        s = next(x for x in skills if x.name == "BadName")
        assert s.valid is False
        assert s.visible is True  # gating 不影响 valid，valid 不影响 visible
