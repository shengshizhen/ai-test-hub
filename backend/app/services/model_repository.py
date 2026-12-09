"""模型配置的异步 CRUD（per-project）。密钥经 ProjectSecret 加密落盘，仅 secret_id 引用。"""
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ModelConfig


async def create_config(db: AsyncSession, *, project_id: int, provider: str,
                        base_url: str | None, model: str, secret_id: int | None,
                        appkey_encrypted: str | None = None) -> ModelConfig:
    cfg = ModelConfig(project_id=project_id, provider=provider, base_url=base_url,
                      model=model, secret_id=secret_id, appkey_encrypted=appkey_encrypted)
    db.add(cfg)
    await db.commit()
    await db.refresh(cfg)
    return cfg


async def list_configs(db: AsyncSession, project_id: int) -> list[ModelConfig]:
    result = await db.execute(
        select(ModelConfig).where(ModelConfig.project_id == project_id).order_by(ModelConfig.id)
    )
    return list(result.scalars())


async def get_config(db: AsyncSession, config_id: int, project_id: int) -> ModelConfig | None:
    """按 id+project 查；不存在或属他项目都返回 None（router 决定 403/404 语义）。"""
    result = await db.execute(
        select(ModelConfig).where(
            ModelConfig.id == config_id, ModelConfig.project_id == project_id
        )
    )
    return result.scalars().first()


async def get_default(db: AsyncSession, project_id: int) -> ModelConfig | None:
    result = await db.execute(
        select(ModelConfig).where(
            ModelConfig.project_id == project_id, ModelConfig.is_default.is_(True)
        )
    )
    return result.scalars().first()


async def set_default(db: AsyncSession, config_id: int, project_id: int) -> ModelConfig | None:
    """事务内先清同 project 其他默认，再置目标。返回更新后的对象；找不到返回 None。"""
    cfg = await get_config(db, config_id, project_id)
    if cfg is None:
        return None
    await db.execute(
        update(ModelConfig)
        .where(ModelConfig.project_id == project_id, ModelConfig.is_default.is_(True))
        .values(is_default=False)
    )
    cfg.is_default = True
    await db.commit()
    await db.refresh(cfg)
    return cfg


async def delete_config(db: AsyncSession, config_id: int, project_id: int) -> bool:
    cfg = await get_config(db, config_id, project_id)
    if cfg is None:
        return False
    await db.delete(cfg)
    await db.commit()
    return True
