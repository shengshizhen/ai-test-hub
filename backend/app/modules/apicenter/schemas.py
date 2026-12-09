"""接口中心请求 / 响应模型。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ── 项目 ──
class ProjectCreate(BaseModel):
    name: str
    slug: str | None = None
    description: str = ""


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class ProjectOut(BaseModel):
    id: int
    name: str
    slug: str
    description: str
    created_at: datetime
    counts: dict = Field(default_factory=dict)

    model_config = {"from_attributes": True}


# ── 环境 ──
class LoginConfig(BaseModel):
    enabled: bool = False
    operation_id: int | None = None
    method: str = "POST"
    path: str = ""
    body: dict = Field(default_factory=dict)
    token_path: str = ""
    token_var: str = "login_token"
    lease_seconds: int = 3000
    variable_name: str | None = None  # 兼容别名


class EnvironmentCreate(BaseModel):
    name: str
    base_url: str = ""
    login_config: LoginConfig = Field(default_factory=LoginConfig)
    secrets: dict = Field(default_factory=dict)


class EnvironmentUpdate(BaseModel):
    name: str | None = None
    base_url: str | None = None
    login_config: LoginConfig | None = None
    secrets: dict | None = None


class EnvironmentOut(BaseModel):
    id: int
    project_id: int
    name: str
    base_url: str
    login_config: dict = Field(default_factory=dict)
    secrets: dict = Field(default_factory=dict)
    secret_keys: list[str] = Field(default_factory=list)
    created_at: datetime
    task_count: int = 0

    model_config = {"from_attributes": True}


# ── 变量集 ──
class VariableEntryIn(BaseModel):
    name: str
    value: str = ""
    value_type: str = "text"


class VariableSetCreate(BaseModel):
    name: str
    scope: str = "project"
    entries: list[VariableEntryIn] = Field(default_factory=list)


class VariableSetUpdate(BaseModel):
    name: str | None = None
    scope: str | None = None


class VariableEntryOut(BaseModel):
    id: int
    name: str
    value: str
    value_type: str

    model_config = {"from_attributes": True}


class VariableSetOut(BaseModel):
    id: int
    project_id: int
    name: str
    scope: str
    created_at: datetime
    entries: list[VariableEntryOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


# ── 接口契约 ──
class ParamIn(BaseModel):
    name: str
    in_: str = "query"
    required: bool = False
    type: str = "string"
    description: str = ""
    example: Any = None


class OperationCreate(BaseModel):
    method: str = "GET"
    raw_path: str = "/"
    summary: str = ""
    description: str = ""
    domain: str = ""
    auth: str = ""
    auth_headers: list[str] = Field(default_factory=list)
    params: list[dict] = Field(default_factory=list)
    body_declared: bool = False
    request_body: dict = Field(default_factory=dict)
    headers: list[dict] = Field(default_factory=list)
    response_shape: Any = None
    source: str = "manual"


class OperationUpdate(BaseModel):
    method: str | None = None
    raw_path: str | None = None
    summary: str | None = None
    description: str | None = None
    domain: str | None = None
    auth: str | None = None
    auth_headers: list[str] | None = None
    params: list[dict] | None = None
    body_declared: bool | None = None
    request_body: dict | None = None
    headers: list[dict] | None = None
    response_shape: Any = None


class OperationOut(BaseModel):
    id: int
    project_id: int
    method: str
    raw_path: str
    normalized_path: str
    summary: str
    description: str
    domain: str
    auth: str
    auth_headers: list[str] = Field(default_factory=list)
    params: list[dict] = Field(default_factory=list)
    body_declared: bool
    request_body: dict = Field(default_factory=dict)
    headers: list[dict] = Field(default_factory=list)
    response_shape: Any = None
    source: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── 场景 ──
class StepIn(BaseModel):
    order: int = 0
    kind: str = "operation"
    operation_id: int | None = None
    name: str = ""
    enabled: bool = True
    args: dict = Field(default_factory=dict)
    query: dict = Field(default_factory=dict)
    header: dict = Field(default_factory=dict)
    body: Any = None
    form: dict = Field(default_factory=dict)
    auth_override: str = ""
    assertions: list[dict] = Field(default_factory=list)
    extract: list[dict] = Field(default_factory=list)
    depends_on: list[int] = Field(default_factory=list)
    dataset_id: int | None = None


class ScenarioCreate(BaseModel):
    name: str
    description: str = ""
    variable_set_id: int | None = None
    steps: list[StepIn] = Field(default_factory=list)


class ScenarioUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    variable_set_id: int | None = None
    steps: list[StepIn] | None = None


class StepOut(BaseModel):
    id: int
    scenario_id: int
    order: int
    kind: str
    operation_id: int | None
    name: str
    enabled: bool
    args: dict = Field(default_factory=dict)
    query: dict = Field(default_factory=dict)
    header: dict = Field(default_factory=dict)
    body: Any = None
    form: dict = Field(default_factory=dict)
    auth_override: str
    assertions: list[dict] = Field(default_factory=list)
    extract: list[dict] = Field(default_factory=list)
    depends_on: list[int] = Field(default_factory=list)
    dataset_id: int | None

    model_config = {"from_attributes": True}


class ScenarioOut(BaseModel):
    id: int
    project_id: int
    name: str
    status: str
    description: str
    variable_set_id: int | None
    created_at: datetime
    steps: list[StepOut] = Field(default_factory=list)
    step_count: int = 0
    used_by: int = 0

    model_config = {"from_attributes": True}


# ── 数据集 ──
class DatasetCreate(BaseModel):
    name: str
    columns: list[str] = Field(default_factory=list)
    rows: list[dict] = Field(default_factory=list)


class DatasetUpdate(BaseModel):
    name: str | None = None
    columns: list[str] | None = None
    rows: list[dict] | None = None


class DatasetOut(BaseModel):
    id: int
    project_id: int
    name: str
    columns: list[str] = Field(default_factory=list)
    rows: list[dict] = Field(default_factory=list)
    created_at: datetime
    row_count: int = 0
    used_by: int = 0

    model_config = {"from_attributes": True}


# ── 夹具 ──
class FixtureOut(BaseModel):
    id: int
    project_id: int
    name: str
    filename: str
    content_type: str
    size: int
    created_at: datetime

    model_config = {"from_attributes": True}


# ── 断言 / 执行 ──
class AssertionIn(BaseModel):
    target: str  # status | body.<path> | header.<name> | duration
    op: str  # eq | neq | contains | gt | gte | lt | lte | exists | in
    expect: Any = None
    label: str = ""


class RunStepOverride(BaseModel):
    args: dict = Field(default_factory=dict)
    query: dict = Field(default_factory=dict)
    header: dict = Field(default_factory=dict)
    body: Any = None
    form: dict = Field(default_factory=dict)
    auth_override: str = ""
    assertions: list[dict] = Field(default_factory=list)


class SingleRunRequest(BaseModel):
    environment_id: int | None = None
    variable_set_id: int | None = None
    overrides: RunStepOverride = Field(default_factory=RunStepOverride)
    trigger: str = "ui"


class ScenarioRunRequest(BaseModel):
    environment_id: int | None = None
    variable_set_id: int | None = None
    trigger: str = "ui"
    data_row: dict | None = None  # 可选的单行数据驱动


class ExecutionStepOut(BaseModel):
    id: int
    execution_id: int
    scenario_id: int | None
    operation_id: int | None
    step_order: int
    name: str
    status: str
    request: dict = Field(default_factory=dict)
    response: dict = Field(default_factory=dict)
    duration_ms: int
    error: str
    assertions_result: list[dict] = Field(default_factory=list)
    extracted: dict = Field(default_factory=dict)

    model_config = {"from_attributes": True}


class ExecutionOut(BaseModel):
    id: int
    project_id: int
    kind: str
    label: str
    environment_id: int | None
    variable_set_id: int | None
    status: str
    trigger: str
    started_at: datetime
    finished_at: datetime | None
    stats: dict = Field(default_factory=dict)
    task_id: int | None
    steps: list[ExecutionStepOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


# ── 任务 ──
class TaskCreate(BaseModel):
    name: str
    environment_id: int | None = None
    variable_set_id: int | None = None
    targets: list[int] = Field(default_factory=list)


class TaskOut(BaseModel):
    id: int
    project_id: int
    name: str
    environment_id: int | None
    variable_set_id: int | None
    targets: list[int] = Field(default_factory=list)
    status: str
    execution_id: int | None
    created_at: datetime
    finished_at: datetime | None
    stats: dict = Field(default_factory=dict)

    model_config = {"from_attributes": True}


# ── 摄取 / 覆盖率 ──
class IngestResponse(BaseModel):
    created: int
    skipped: int
    total: int
    message: str


class CoverageOut(BaseModel):
    operations_total: int
    scenarios_active: int
    covered_operations: int
    coverage_pct: float
    gaps: list[dict] = Field(default_factory=list)


class DomainOut(BaseModel):
    domain: str
    count: int


class ContractDigestOut(BaseModel):
    operations: int
    scenarios: int
    active_scenarios: int
    environments: int
    variable_sets: int
    datasets: int
