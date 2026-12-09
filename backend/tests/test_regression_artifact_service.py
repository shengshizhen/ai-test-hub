"""Artifact path compatibility tests for regression storage."""

from pathlib import Path

from app.modules.regression.services import artifact_service


def test_storage_directories_preserve_existing_layout(tmp_path):
    assert artifact_service.import_storage_dir(tmp_path, 8, 12) == (
        tmp_path / "8" / "automation" / "regression" / "imports" / "12"
    )
    assert artifact_service.report_storage_dir(tmp_path, 8, 34) == (
        tmp_path / "8" / "automation" / "regression" / "reports" / "34"
    )


def test_resolve_artifact_path_supports_absolute_and_workspace_relative_paths(tmp_path):
    absolute = tmp_path / "8" / "automation" / "regression" / "reports" / "1" / "report.md"

    assert artifact_service.resolve_artifact_path(tmp_path, absolute) == absolute
    assert artifact_service.resolve_artifact_path(
        tmp_path,
        "8/automation/regression/reports/1/report.md",
    ) == absolute
    assert artifact_service.resolve_artifact_path(
        tmp_path,
        r"8\automation\regression\reports\1\report.md",
    ) == absolute


def test_write_helpers_create_parent_directories(tmp_path):
    binary_path = tmp_path / "imports" / "source.xlsx"
    text_path = tmp_path / "reports" / "report.md"
    json_path = tmp_path / "reports" / "report.json"

    artifact_service.write_bytes(binary_path, b"xlsx")
    artifact_service.write_text(text_path, "# 报告")
    artifact_service.write_json(json_path, {"passed": 1})

    assert binary_path.read_bytes() == b"xlsx"
    assert text_path.read_text(encoding="utf-8") == "# 报告"
    assert json_path.read_text(encoding="utf-8") == '{\n  "passed": 1\n}'
