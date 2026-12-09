"""prompt 构造层测试：formatSkillInvocation、渐进披露目录、版本指纹比对。"""
from app.agent.tools.skill_prompt import (
    build_skills_directory,
    detect_version_changes,
    format_skill_invocation,
    parse_skill_command,
)
from app.services.skill_engine import ParsedSkill


def _skill(name="generate-test-cases", body="# 生成测试用例\n读文档输出用例。", valid=True):
    s = ParsedSkill(name=name, description=f"desc-{name}", body=body,
                    source_path=f"workspace/skills/{name}/SKILL.md",
                    prompt_version="a" * 64, valid=valid)
    return s


class TestFormatInvocation:
    def test_wraps_body_in_skill_xml(self):
        s = _skill()
        out = format_skill_invocation(s)
        assert out.startswith("<skill ")
        assert out.rstrip().endswith("</skill>")
        assert 'name="generate-test-cases"' in out

    def test_includes_relative_reference_hint(self):
        s = _skill()
        out = format_skill_invocation(s)
        assert "相对" in out or "relative" in out.lower()

    def test_body_present(self):
        s = _skill(body="# 标题\n特殊指令 XYZ")
        assert "特殊指令 XYZ" in format_skill_invocation(s)


class TestDirectory:
    def test_lists_valid_skills_with_metadata(self):
        out = build_skills_directory([_skill("a-skill"), _skill("b-skill")])
        assert "<available_skills>" in out and "</available_skills>" in out
        assert "a-skill" in out and "b-skill" in out
        assert "desc-a-skill" in out
        assert "version" in out

    def test_directory_excludes_body(self):
        """目录只含 name/description/location/version，绝不含正文。"""
        s = _skill(body="绝密正文 SECRET_BODY_NO_LEAK")
        out = build_skills_directory([s])
        assert "SECRET_BODY_NO_LEAK" not in out

    def test_directory_excludes_invalid_skills(self):
        bad = _skill("Bad", valid=False)
        bad.error = "非法 name"
        out = build_skills_directory([_skill("good-skill"), bad])
        assert "good-skill" in out
        assert "Bad" not in out

    def test_empty_directory(self):
        out = build_skills_directory([])
        assert "<available_skills>" in out


class TestVersionChanges:
    def test_no_change(self):
        prev = {"a": "v1", "b": "v2"}
        cur = {"a": "v1", "b": "v2"}
        assert detect_version_changes(prev, cur) == []

    def test_changed_content_detected(self):
        prev = {"a": "v1"}
        cur = {"a": "v1-changed"}
        assert detect_version_changes(prev, cur) == ["a"]

    def test_new_skill_not_flagged_as_changed(self):
        prev = {"a": "v1"}
        cur = {"a": "v1", "b": "v2"}
        assert detect_version_changes(prev, cur) == []


class TestParseCommand:
    def test_parses_name_and_args(self):
        assert parse_skill_command("/generate-test-cases 读 specs/req.md") == (
            "generate-test-cases",
            "读 specs/req.md",
        )

    def test_parses_name_only(self):
        assert parse_skill_command("/summarize") == ("summarize", "")

    def test_leading_whitespace_ok(self):
        assert parse_skill_command("  /gen a b") == ("gen", "a b")

    def test_plain_text_not_activation(self):
        assert parse_skill_command("请帮我写个用例") is None
        assert parse_skill_command("帮忙看一下 /gen") is None  # 非开头斜杠不算激活

    def test_invalid_name_not_activation(self):
        # 非法 name（大写/中文）不算斜杠命令，按普通文本处理
        assert parse_skill_command("/BadName x") is None
        assert parse_skill_command("/中文 x") is None

    def test_double_slash_not_activation(self):
        assert parse_skill_command("//comment") is None


def test_directory_filters_invalid_or_invisible():
    valid_visible = ParsedSkill(name="a", description="d", body="b", prompt_version="h"*64, valid=True, visible=True)
    valid_hidden = ParsedSkill(name="b", description="d", body="b", prompt_version="h"*64, valid=True, visible=False)
    invalid_visible = ParsedSkill(name="c", description="d", body="b", prompt_version="h"*64, valid=False, visible=True)
    out = build_skills_directory([valid_visible, valid_hidden, invalid_visible])
    assert "name: a" in out
    assert "name: b" not in out   # 隐藏
    assert "name: c" not in out   # 不合法
