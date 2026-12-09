#!/usr/bin/env python3
"""回归失败分析：基于 error_type / error_message 生成结构化 Markdown 分析。

输入：--input <items.json>（失败明细摘要列表）
输出：--out <analyses.json>（[{item_id, agent, markdown}]）
"""
import argparse
import json
import sys


CLASSIFICATION_LABELS = {
    "timeout": "执行超时",
    "network": "网络异常",
    "config": "配置错误",
    "business": "业务/断言失败",
}

SUGGESTIONS = {
    "timeout": (
        "1. 检查目标服务处理耗时与单条超时配置（REGRESSION_ITEM_TIMEOUT / REGRESSION_OFFLINE_ITEM_TIMEOUT）；\n"
        "2. 对离线任务确认任务状态轮询是否推进；\n"
        "3. 必要时提高超时配置后重试。"
    ),
    "network": (
        "1. 检查环境 HTTP/WS 地址连通性；\n"
        "2. 确认环境鉴权 Token 有效且未过期；\n"
        "3. 稍后重试，或检查目标服务负载与网络策略。"
    ),
    "config": (
        "1. 核对 flow_uuid / file_format / robot_id / robot 凭据等配置；\n"
        "2. 确认是否为「对话流 + 上传文件」的正确数据组合；\n"
        "3. 修正配置后重新执行。"
    ),
    "business": (
        "1. 核对回答/响应与预期断言是否一致；\n"
        "2. 检查问题输入、租户与账号上下文是否合理；\n"
        "3. 属业务不符合预期则更新断言或预期结果。"
    ),
}

RETRY_TEXT = {
    "timeout": "建议重试（可能为瞬时性能问题）",
    "network": "建议重试（网络类错误已支持自动重试）",
    "config": "不建议直接重试，先修正配置",
    "business": "不建议直接重试，先确认业务/断言",
}


def _classify(error_type: str, error_message: str) -> str:
    key = (error_type or "").strip().lower()
    if key in CLASSIFICATION_LABELS:
        return key
    text = (error_message or "").lower()
    if "超时" in text:
        return "timeout"
    if any(word in text for word in ("连接", "网络", "econn", "502", "503", "504", "ws ")):
        return "network"
    if any(word in text for word in ("缺少", "未配置", "不支持", "无效", "不存在")):
        return "config"
    return "business"


def analyze(item: dict) -> dict:
    error_type = _classify(item.get("error_type"), item.get("error_message"))
    error_message = item.get("error_message") or ""
    agent = item.get("agent") or f"明细 {item.get('item_id', '')}"
    label = CLASSIFICATION_LABELS[error_type]
    suggestion = SUGGESTIONS[error_type]
    retry = RETRY_TEXT[error_type]

    lines = [f"#### {agent}"]
    lines.append(f"- **失败摘要**：{error_message or label}")
    lines.append(f"- **问题分类**：{label}")
    lines.append("**证据**：")
    lines.append(f"- 错误信息：`{error_message or '无'}`")
    if item.get("api_type"):
        lines.append(f"- 接口类型：{item['api_type']}")
    if item.get("duration_ms") is not None:
        lines.append(f"- 耗时：{item['duration_ms']}ms")
    lines.append("**可能原因**：")
    lines.append(f"- {label}；详见证据。")
    lines.append("**建议处理方式**：")
    lines.append(suggestion)
    lines.append(f"**是否建议重试**：{retry}")
    return {
        "item_id": item.get("item_id"),
        "agent": agent,
        "error_type": error_type,
        "markdown": "\n".join(lines),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="回归失败分析")
    parser.add_argument("--input", required=True, help="失败明细摘要 JSON 文件路径")
    parser.add_argument("--out", required=True, help="分析结果 JSON 输出路径")
    args = parser.parse_args(argv)

    with open(args.input, encoding="utf-8") as file_obj:
        items = json.load(file_obj)
    if not isinstance(items, list):
        items = [items]
    analyses = [analyze(item) for item in items if isinstance(item, dict)]
    with open(args.out, "w", encoding="utf-8") as file_obj:
        json.dump(analyses, file_obj, ensure_ascii=False, indent=2)
    print(json.dumps({"count": len(analyses)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
