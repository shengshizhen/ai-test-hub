"""接口中心（API Center）领域模型。

把「接口平台」的能力完整迁移到 AI 测试中心，自包含、不复用 TeamCycle 项目体系：
本模块维护自己的 Project 实体，所有资源按 project_id 隔离。

表前缀 ``ac_``，避免与既有 automation / regression / contract 模块冲突。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    LargeBinary,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.models import Base


# ─────────────────────────────── 项目 ───────────────────────────────
class ACProject(Base):
    __tablename__ = "ac_projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


# ─────────────────────────────── 环境 ───────────────────────────────
class ACEnvironment(Base):
    __tablename__ = "ac_environments"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("ac_projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    base_url: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    # 登录令牌提取配置：{enabled, operation_id, method, path, body, token_path, token_var, lease_seconds}
    login_config: Mapped[dict] = mapped_column(JSON, default=dict)
    # 密钥型变量（不展示明文逻辑由前端控制）：{name: value}
    secrets: Mapped[dict] = mapped_column(JSON, default=dict)
    # 关联到鉴权变量集：该环境的鉴权令牌（token 等密钥型变量）集中存放于此变量集
    variable_set_id: Mapped[int | None] = mapped_column(
        ForeignKey("ac_variable_sets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


# ─────────────────────────────── 变量集 ───────────────────────────────
class ACVariableSet(Base):
    __tablename__ = "ac_variable_sets"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("ac_projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    scope: Mapped[str] = mapped_column(String(16), default="project", server_default="project")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    entries: Mapped[list["ACVariableEntry"]] = relationship(
        back_populates="variable_set", cascade="all, delete-orphan", lazy="selectin"
    )


class ACVariableEntry(Base):
    __tablename__ = "ac_variable_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    variable_set_id: Mapped[int] = mapped_column(ForeignKey("ac_variable_sets.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    value: Mapped[str] = mapped_column(Text, default="", server_default="")
    value_type: Mapped[str] = mapped_column(String(16), default="text", server_default="text")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    variable_set: Mapped["ACVariableSet"] = relationship(back_populates="entries")


# ─────────────────────────────── 接口契约（操作） ───────────────────────────────
class ACOperation(Base):
    __tablename__ = "ac_operations"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("ac_projects.id", ondelete="CASCADE"), index=True)
    method: Mapped[str] = mapped_column(String(8), nullable=False, default="GET")
    raw_path: Mapped[str] = mapped_column(String(1024), nullable=False, default="/")
    normalized_path: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    summary: Mapped[str] = mapped_column(String(255), default="", server_default="")
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    domain: Mapped[str] = mapped_column(String(120), default="", server_default="")
    auth: Mapped[str] = mapped_column(String(120), default="", server_default="")
    auth_headers: Mapped[list] = mapped_column(JSON, default=list)
    params: Mapped[list] = mapped_column(JSON, default=list)
    body_declared: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    request_body: Mapped[dict] = mapped_column(JSON, default=dict)
    headers: Mapped[list] = mapped_column(JSON, default=list)
    response_shape: Mapped[Any] = mapped_column(JSON, nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="manual", server_default="manual")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


# ─────────────────────────────── 场景与步骤 ───────────────────────────────
class ACScenario(Base):
    __tablename__ = "ac_scenarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("ac_projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="draft", server_default="draft")
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    variable_set_id: Mapped[int | None] = mapped_column(ForeignKey("ac_variable_sets.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    steps: Mapped[list["ACScenarioStep"]] = relationship(
        back_populates="scenario", cascade="all, delete-orphan", order_by="ACScenarioStep.order", lazy="selectin"
    )


class ACScenarioStep(Base):
    __tablename__ = "ac_scenario_steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("ac_scenarios.id", ondelete="CASCADE"), index=True)
    order: Mapped[int] = mapped_column(Integer, default=0)
    kind: Mapped[str] = mapped_column(String(16), default="operation", server_default="operation")
    operation_id: Mapped[int | None] = mapped_column(ForeignKey("ac_operations.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(255), default="", server_default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    # 运行期覆盖：args / query / header / body / form
    args: Mapped[dict] = mapped_column(JSON, default=dict)
    query: Mapped[dict] = mapped_column(JSON, default=dict)
    header: Mapped[dict] = mapped_column(JSON, default=dict)
    body: Mapped[Any] = mapped_column(JSON, nullable=True)
    form: Mapped[dict] = mapped_column(JSON, default=dict)
    # 文件上传部件：{字段名: {filename, length, fixture_id}}
    files: Mapped[dict] = mapped_column(JSON, default=dict)
    auth_override: Mapped[str] = mapped_column(String(120), default="", server_default="")
    # 断言：[{target, op, expect, label}]
    assertions: Mapped[list] = mapped_column(JSON, default=list)
    # 提取：[{name, path, scope}] scope=local|run
    extract: Mapped[list] = mapped_column(JSON, default=list)
    depends_on: Mapped[list] = mapped_column(JSON, default=list)
    dataset_id: Mapped[int | None] = mapped_column(ForeignKey("ac_datasets.id", ondelete="SET NULL"), nullable=True)

    scenario: Mapped["ACScenario"] = relationship(back_populates="steps")


# ─────────────────────────────── 数据集 ───────────────────────────────
class ACDataset(Base):
    __tablename__ = "ac_datasets"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("ac_projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    columns: Mapped[list] = mapped_column(JSON, default=list)
    rows: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


# ─────────────────────────────── 夹具 ───────────────────────────────
class ACFixture(Base):
    __tablename__ = "ac_fixtures"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("ac_projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    filename: Mapped[str] = mapped_column(String(512), default="", server_default="")
    content_type: Mapped[str] = mapped_column(String(128), default="application/octet-stream", server_default="application/octet-stream")
    size: Mapped[int] = mapped_column(Integer, default=0)
    # LONGBLOB（MySQL BLOB 上限 64KB 会把大文件截断，导致上传 MD5 校验失败）
    data: Mapped[bytes | None] = mapped_column(LargeBinary(4294967295), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


# ─────────────────────────────── 执行与步骤结果 ───────────────────────────────
class ACExecution(Base):
    __tablename__ = "ac_executions"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("ac_projects.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="scenario", server_default="scenario")
    label: Mapped[str] = mapped_column(String(255), default="", server_default="")
    environment_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    variable_set_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="running", server_default="running")
    trigger: Mapped[str] = mapped_column(String(16), default="ui", server_default="ui")
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    stats: Mapped[dict] = mapped_column(JSON, default=dict)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("ac_tasks.id", ondelete="SET NULL"), nullable=True)


class ACExecutionStep(Base):
    __tablename__ = "ac_execution_steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    execution_id: Mapped[int] = mapped_column(ForeignKey("ac_executions.id", ondelete="CASCADE"), index=True)
    scenario_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    operation_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    step_order: Mapped[int] = mapped_column(Integer, default=0)
    name: Mapped[str] = mapped_column(String(255), default="", server_default="")
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    request: Mapped[dict] = mapped_column(JSON, default=dict)
    response: Mapped[dict] = mapped_column(JSON, default=dict)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="", server_default="")
    assertions_result: Mapped[list] = mapped_column(JSON, default=list)
    extracted: Mapped[dict] = mapped_column(JSON, default=dict)


# ─────────────────────────────── 回归任务 ───────────────────────────────
class ACTask(Base):
    __tablename__ = "ac_tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("ac_projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    environment_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    variable_set_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    targets: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    execution_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    stats: Mapped[dict] = mapped_column(JSON, default=dict)
