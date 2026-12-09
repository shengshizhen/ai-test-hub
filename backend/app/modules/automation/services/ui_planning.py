from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ModelConfig
from app.services.provider import ProviderError, get_client


def fallback_steps(description: str) -> list[dict]:
    selector = "#target"
    if "login" in description.lower() or "登录" in description:
        selector = "#login"
    return [{"action": "click", "selector": selector, "value": ""}]


async def generate_ui_steps(db: AsyncSession, project_id: int, description: str) -> list[dict]:
    result = await db.execute(
        select(ModelConfig)
        .where(ModelConfig.project_id == project_id, ModelConfig.is_default == True)  # noqa: E712
        .order_by(ModelConfig.id.desc())
    )
    config = result.scalars().first()
    if config is None:
        return fallback_steps(description)

    prompt = (
        "你是 UI 自动化测试专家。请只返回 JSON 数组，每个元素包含 action、selector、value。"
        f"\n需求描述：{description}"
    )
    try:
        content = await get_client(config).complete([{"role": "user", "content": prompt}], max_tokens=800)
        parsed = json.loads(content)
        if isinstance(parsed, list):
            return [
                {
                    "action": str(item.get("action", "click")),
                    "selector": str(item.get("selector", "")),
                    "value": str(item.get("value", "")),
                }
                for item in parsed
                if isinstance(item, dict)
            ]
    except (ProviderError, json.JSONDecodeError, TypeError, ValueError):
        return fallback_steps(description)
    return fallback_steps(description)

