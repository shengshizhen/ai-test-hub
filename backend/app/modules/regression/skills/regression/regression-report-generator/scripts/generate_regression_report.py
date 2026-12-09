#!/usr/bin/env python3
"""回归报告生成：由任务摘要 + 明细 + 失败分析生成 Markdown 报告与 JSON 摘要。

输入：--input <report_input.json>（任务/环境/明细/分析）
输出：--out-dir <目录>（写入 report.md 与 report.json）
"""
import argparse
import json
import sys
from pathlib import Path


def build_markdown(data: dict) -> str:
    task = data.get("task", {})
    env = data.get("environment", {})
    summary = data.get("summary", {})
    items = data.get("items", [])
    analyses = {item.get("item_id"): item.get("markdown", "") for item in data.get("analyses", [])}

    lines = [f"# 回归测试报告：{task.get('name') or '回归任务'}", ""]
    lines.append(f"- 执行编号：{task.get('execution_no') or '-'}")
    lines.append(f"- 环境：{env.get('name') or '-'}")
    lines.append(f"- 版本：{task.get('version') or '-'}")
    lines.append(f"- 任务状态：{task.get('status') or '-'}")
    lines.append(f"- 生成时间：{data.get('generated_at') or '-'}")
    lines.append("")

    lines.append("## 执行概览")
    lines.append("")
    lines.append(f"- 总数：{summary.get('total', 0)}")
    lines.append(f"- 通过：{summary.get('passed', 0)}")
    lines.append(f"- 失败：{summary.get('failed', 0)}")
    lines.append(f"- 跳过：{summary.get('skipped', 0)}")
    lines.append(f"- 通过率：{summary.get('pass_rate') or '-'}")
    failure_types = summary.get("failure_types") or {}
    if failure_types:
        lines.append("- 失败分类：" + "；".join(f"{key}={count}" for key, count in sorted(failure_types.items())))
    lines.append("")

    lines.append("## 执行明细")
    lines.append("")
    lines.append("| 明细 | 智能体 | 接口类型 | 状态 | 错误类型 | 失败原因 |")
    lines.append("|---|---|---|---|---|---|")
    for item in items:
        error = (item.get("error_message") or "-").replace("|", "\\|")
        if len(error) > 100:
            error = f"{error[:100]}…"
        lines.append(
            f"| {item.get('id')} | {item.get('agent') or '-'} | {item.get('api_type') or '-'} "
            f"| {item.get('status') or '-'} | {item.get('error_type') or '-'} | {error} |"
        )
    lines.append("")

    if analyses:
        lines.append("## 失败分析")
        lines.append("")
        for analysis in analyses.values():
            lines.append(analysis)
            lines.append("")

    lines.append("---")
    lines.append("*本报告由 AI Test Hub 回归测试模块自动生成。*")
    return "\n".join(lines)


def build_summary(data: dict) -> dict:
    return {
        "task_id": data.get("task", {}).get("id"),
        "task_name": data.get("task", {}).get("name"),
        "execution_no": data.get("task", {}).get("execution_no"),
        "environment": data.get("environment", {}).get("name"),
        "status": data.get("task", {}).get("status"),
        "total": data.get("summary", {}).get("total", 0),
        "passed": data.get("summary", {}).get("passed", 0),
        "failed": data.get("summary", {}).get("failed", 0),
        "skipped": data.get("summary", {}).get("skipped", 0),
        "pass_rate": data.get("summary", {}).get("pass_rate"),
        "failure_types": data.get("summary", {}).get("failure_types", {}),
        "generated_at": data.get("generated_at"),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="回归报告生成")
    parser.add_argument("--input", required=True, help="报告输入 JSON 文件路径")
    parser.add_argument("--out-dir", required=True, help="输出目录")
    args = parser.parse_args(argv)

    with open(args.input, encoding="utf-8") as file_obj:
        data = json.load(file_obj)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    markdown = build_markdown(data)
    summary = build_summary(data)

    (out_dir / "report.md").write_text(markdown, encoding="utf-8")
    (out_dir / "report.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({"status": "ok", "summary": summary}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
