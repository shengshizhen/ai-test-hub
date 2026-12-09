"""SQLAlchemy 2.0 数据模型。密钥经 ProjectSecret 加密落盘；ModelConfig 经 secret_id 引用。"""
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(128))   # bcrypt 哈希，无明文
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint(
            "source", "external_project_id", name="ux_projects_source_external_project"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    status: Mapped[str] = mapped_column(String(16), default="active")
    color: Mapped[str] = mapped_column(String(7), default="#7c3aed")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(32), default="local", server_default="local")
    external_project_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    external_project_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    external_metadata: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)
    external_visible: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    git_repository_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    git_base_branch: Mapped[str] = mapped_column(
        String(255), nullable=False, default="main", server_default="main"
    )


class UserGitCredential(Base):
    __tablename__ = "user_git_credentials"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    encrypted_token: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class ProjectMember(Base):
    __tablename__ = "project_members"
    __table_args__ = (
        CheckConstraint("role IN ('owner','member')", "ck_member_role"),
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ProjectSecret(Base):
    __tablename__ = "project_secrets"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="ux_secret_name_per_project"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    encrypted_value: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ModelConfig(Base):
    __tablename__ = "model_configs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(64))   # openai | anthropic | openai-compatible
    base_url: Mapped[str | None] = mapped_column(String(256), nullable=True)
    model: Mapped[str] = mapped_column(String(128))
    secret_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_secrets.id", ondelete="RESTRICT"), nullable=True
    )
    appkey_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    def masked_key(self, encrypted_value: str | None = None) -> str:
        """返回 api_key 掩码（仅显末 4 位）；解密值不外泄。

        router 在序列化（ConfigOut.from_model）时加载 secret 行并传其密文：
        无 secret_id 或无 encrypted_value 都返 "<unset>"（不泄露密钥是否存在）；
        否则 mask_key(decrypt_secret(encrypted_value))。本方法只读不改 DB，
        secret 行的加载由 router 负责（避免 N+1）。
        """
        if encrypted_value is None:
            return "<unset>"
        from app.services.crypto import decrypt_secret
        from app.services.secrets import mask_key
        return mask_key(decrypt_secret(encrypted_value))

    def masked_appkey(self) -> str:
        """返回 appkey 掩码（仅显末 4 位）。

        appkey_encrypted 存在本行，无需额外查询；无值时返 "<unset>"。
        """
        if self.appkey_encrypted is None:
            return "<unset>"
        from app.services.crypto import decrypt_secret
        from app.services.secrets import mask_key
        return mask_key(decrypt_secret(self.appkey_encrypted))


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(256), default="新对话")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    messages: Mapped[list["Message"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="Message.id"
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(32))   # user | assistant | tool
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    session: Mapped["Session"] = relationship(back_populates="messages")


class TestSuite(Base):
    """测试集：per-project，挂 project_id。同项目允许重名（无唯一约束）。

    供 Task 1.x 评测器与 Pipeline 数据集节点引用。
    """

    __tablename__ = "test_suites"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    cases: Mapped[list["TestCase"]] = relationship(
        back_populates="suite", cascade="all, delete-orphan", order_by="TestCase.position"
    )


class TestCase(Base):
    """测试用例：挂 suite_id；prompt/expected/matcher 由 evaluator 校验/消费。

    matcher 为软约束（不在 DB 加 CHECK，避免跨方言 Enum 问题），枚举集合
    {exact, contains, regex, json_field, numeric_range, length} 由 evaluator/router 校验。
    """

    __tablename__ = "test_cases"

    id: Mapped[int] = mapped_column(primary_key=True)
    suite_id: Mapped[int] = mapped_column(
        ForeignKey("test_suites.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    expected: Mapped[str] = mapped_column(Text, nullable=False)
    matcher: Mapped[str] = mapped_column(String(32), nullable=False)
    matcher_params: Mapped[dict] = mapped_column(JSON, default=dict)
    position: Mapped[int] = mapped_column(Integer, default=0)

    suite: Mapped["TestSuite"] = relationship(back_populates="cases")


class ApiAsset(Base):
    """Project-scoped API asset used as the single maintenance point for scenarios."""

    __tablename__ = "api_assets"
    __table_args__ = (
        UniqueConstraint("project_id", "method", "path", name="ux_api_asset_project_method_path"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    module: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    method: Mapped[str] = mapped_column(String(12), nullable=False)
    path: Mapped[str] = mapped_column(String(512), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False, default="", server_default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", server_default="active")
    latest_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    request_schema: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    response_schema: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    versions: Mapped[list["ApiAssetVersion"]] = relationship(
        back_populates="asset", cascade="all, delete-orphan", order_by="ApiAssetVersion.version"
    )
    scenario_steps: Mapped[list["ApiScenarioStep"]] = relationship(back_populates="asset")


class ApiAssetVersion(Base):
    """Immutable snapshot of one API asset revision."""

    __tablename__ = "api_asset_versions"
    __table_args__ = (
        UniqueConstraint("asset_id", "version", name="ux_api_asset_version_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("api_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    change_type: Mapped[str] = mapped_column(String(32), nullable=False, default="created")
    change_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    request_schema: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    response_schema: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    asset: Mapped["ApiAsset"] = relationship(back_populates="versions")


class ApiScenario(Base):
    """A lightweight API scenario whose steps reference centralized API assets."""

    __tablename__ = "api_scenarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    module: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft", server_default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    steps: Mapped[list["ApiScenarioStep"]] = relationship(
        back_populates="scenario", cascade="all, delete-orphan", order_by="ApiScenarioStep.position"
    )


class ApiScenarioStep(Base):
    """One ordered scenario step linked to the current API asset definition."""

    __tablename__ = "api_scenario_steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(
        ForeignKey("api_scenarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("api_assets.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    method_snapshot: Mapped[str] = mapped_column(String(12), nullable=False)
    path_snapshot: Mapped[str] = mapped_column(String(512), nullable=False)
    overrides: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    scenario: Mapped["ApiScenario"] = relationship(back_populates="steps")
    asset: Mapped["ApiAsset"] = relationship(back_populates="scenario_steps")


class ApiAssetChangeTask(Base):
    """Follow-up task raised when asset changes require scenario maintenance."""

    __tablename__ = "api_asset_change_tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_id: Mapped[int] = mapped_column(
        ForeignKey("api_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    detail: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open", server_default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Pipeline(Base):
    """评测流水线画布定义：``graph`` 直接序列化 React Flow ``{nodes,edges}`` JSON
    或自定义 DAG ``{nodes:[{id,type,x,y,data:{skill,label}}], edges}``。

    ``node.type`` 支持旧节点（dataset/model/rule/run）与 workflow 阶段节点
    （requirement-analysis/plan-design/case-design/code-analysis/test-execution/
    regression-test/defect-submit/report-gen）。
    ``pipeline_type`` 为 workflow 模版类型（分析流程/设计流程/执行流程/评估流程/归档流程）。
    """

    __tablename__ = "pipelines"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    graph: Mapped[dict] = mapped_column(JSON, nullable=False)
    type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class PipelineRun(Base):
    """单次流水线运行：引用 Pipeline（可空，删 pipeline 时置 NULL）与 TestSuite（RESTRICT）。

    ``status`` 软约束枚举 {pending, running, done}；``model_config_ids`` 存 model config
    id 数组（运行快照用 RunResult.model_label 的人类可读标签，此处保留引用便于回溯）。
    ``summary = {"per_model":{label:{"pass","fail","error","total","pass_rate"}},
                 "totals":{"pass","fail","error","total"}}``，由 run 执行器填充。
    """

    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    pipeline_id: Mapped[int | None] = mapped_column(
        ForeignKey("pipelines.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    suite_id: Mapped[int] = mapped_column(
        ForeignKey("test_suites.id", ondelete="RESTRICT"), nullable=False
    )
    model_config_ids: Mapped[list] = mapped_column(JSON, nullable=False)
    requirement_id: Mapped[int | None] = mapped_column(
        ForeignKey("requirements.id", ondelete="SET NULL"), nullable=True
    )
    trigger_context: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)
    graph_snapshot: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)
    workflow_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    archive_git_branch: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    archive_git_commit_sha: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    archive_git_repository_url: Mapped[str | None] = mapped_column(
        String(1024), nullable=True
    )
    archive_git_base_branch: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)

    results: Mapped[list["RunResult"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="RunResult.id"
    )

    stages: Mapped[list["RunStage"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="RunStage.id"
    )
    workflow_nodes: Mapped[list["WorkflowNodeRun"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="WorkflowNodeRun.position",
    )


class WorkflowNodeRun(Base):
    """Persisted execution and review state for one workflow graph node."""

    __tablename__ = "workflow_node_runs"
    __table_args__ = (UniqueConstraint("run_id", "node_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline_runs.id", ondelete="CASCADE"), nullable=False
    )
    node_id: Mapped[str] = mapped_column(String(128), nullable=False)
    node_name: Mapped[str] = mapped_column(String(200), nullable=False)
    node_type: Mapped[str] = mapped_column(String(64), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="locked")
    source_refs: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    raw_output: Mapped[str] = mapped_column(Text, nullable=False, default="")
    report_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    accepted_message_id: Mapped[int | None] = mapped_column(
        ForeignKey("workflow_node_messages.id", ondelete="SET NULL"), nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    run: Mapped["PipelineRun"] = relationship(back_populates="workflow_nodes")
    messages: Mapped[list["WorkflowNodeMessage"]] = relationship(
        back_populates="node_run",
        cascade="all, delete-orphan",
        foreign_keys="WorkflowNodeMessage.node_run_id",
        order_by="WorkflowNodeMessage.id",
    )
    accepted_message: Mapped["WorkflowNodeMessage | None"] = relationship(
        foreign_keys=[accepted_message_id],
        post_update=True,
    )
    documents: Mapped[list["WorkflowNodeDocument"]] = relationship(
        back_populates="node_run",
        cascade="all, delete-orphan",
        order_by="WorkflowNodeDocument.id",
    )


class WorkflowNodeMessage(Base):
    """A persisted user or assistant turn for a workflow node."""

    __tablename__ = "workflow_node_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    node_run_id: Mapped[int] = mapped_column(
        ForeignKey("workflow_node_runs.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    node_run: Mapped["WorkflowNodeRun"] = relationship(
        back_populates="messages", foreign_keys=[node_run_id]
    )


class WorkflowNodeDocument(Base):
    """A source file, generated report, or user attachment for a node run."""

    __tablename__ = "workflow_node_documents"
    __table_args__ = (UniqueConstraint("node_run_id", "path"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    node_run_id: Mapped[int] = mapped_column(
        ForeignKey("workflow_node_runs.id", ondelete="CASCADE"), nullable=False
    )
    # Indexed with node_run_id; 512 keeps the utf8mb4 composite key within MySQL's 3072-byte limit.
    path: Mapped[str] = mapped_column(String(512), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    node_run: Mapped["WorkflowNodeRun"] = relationship(back_populates="documents")


class RunResult(Base):
    """单条运行结果：**自包含快照**，不以外键引用 TestCase/ModelConfig。

    存 case 快照（case_name/prompt/expected/matcher/matcher_params）+ model_label +
    status/output/duration_ms/error，使评测报告抗 TestCase/ModelConfig 删除。
    ``status`` 软约束枚举 {pass, fail, error}。
    """

    __tablename__ = "run_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline_runs.id", ondelete="CASCADE"), nullable=False
    )
    case_name: Mapped[str] = mapped_column(String(200), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    expected: Mapped[str] = mapped_column(Text, nullable=False)
    matcher: Mapped[str] = mapped_column(String(32), nullable=False)
    matcher_params: Mapped[dict] = mapped_column(JSON, default=dict)
    model_label: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False)
    output: Mapped[str] = mapped_column(Text, nullable=False, default="")
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    run: Mapped["PipelineRun"] = relationship(back_populates="results")


class RunStage(Base):
    """流水线运行阶段：每条 PipelineRun 下挂 5 个阶段记录。

    阶段按固定顺序执行：analyze → design → execute → evaluate → archive。
    ``stage_name`` 存储阶段名；``status`` 软约束枚举 {pending, running, done, failed}；
    ``log`` 存阶段日志文本；``artifacts`` 存阶段产物的 JSON（如文件路径、报告链接等）。
    """

    __tablename__ = "run_stages"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("pipeline_runs.id", ondelete="CASCADE"), nullable=False
    )
    stage_name: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    log: Mapped[str | None] = mapped_column(Text, nullable=True)
    artifacts: Mapped[dict] = mapped_column(JSON, default=dict)

    run: Mapped["PipelineRun"] = relationship(back_populates="stages")


class SkillMeta(Base):
    __tablename__ = "skills_meta"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_path: Mapped[str] = mapped_column(String(512))
    description: Mapped[str] = mapped_column(Text, default="")
    prompt_version: Mapped[str] = mapped_column(String(64), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class Requirement(Base):
    """需求管理：per-project 需求条目，含优先级、状态、负责人与创建日期。

    display_id（格式 RZ-{pk:05d}）不存储为独立列，在 repository 层通过 pk 动态拼接返回。
    """

    __tablename__ = "requirements"
    __table_args__ = (
        UniqueConstraint(
            "source",
            "external_project_id",
            "external_requirement_id",
            name="ux_requirements_source_external_project_requirement",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    priority: Mapped[str] = mapped_column(String(8), default="中")       # 高/中/低
    status: Mapped[str] = mapped_column(String(8), default="待处理")     # 待处理/测试中/已完成
    manager: Mapped[str] = mapped_column(String(64), default="")
    create_date: Mapped[date] = mapped_column(Date, default=func.current_date())
    type: Mapped[str] = mapped_column(String(16), default="功能需求")     # 功能需求/接口需求
    prd_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    commit_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    stage_pipeline_ids: Mapped[dict | None] = mapped_column(JSON, default=dict, nullable=True)
    pipeline_id: Mapped[int | None] = mapped_column(
        ForeignKey("pipelines.id", ondelete="SET NULL"), nullable=True
    )
    execution_mode: Mapped[str | None] = mapped_column(
        String(16), nullable=True
    )
    source: Mapped[str] = mapped_column(String(32), default="local", server_default="local")
    external_project_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    external_requirement_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    external_version_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    external_state: Mapped[str | None] = mapped_column(String(64), nullable=True)
    external_status_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    external_test_manager: Mapped[str | None] = mapped_column(String(128), nullable=True)
    external_visible: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")


class RequirementChatMessage(Base):
    """项目成员共享的需求级对话消息。"""

    __tablename__ = "requirement_chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    requirement_id: Mapped[int] = mapped_column(
        ForeignKey("requirements.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    skill_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    references: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now()
    )


class SkillInvocation(Base):
    __tablename__ = "skill_invocations"
    __table_args__ = (
        CheckConstraint(
            "caller_type IN ('user','system')",
            name="ck_skill_invocations_caller_type",
        ),
        CheckConstraint(
            "invocation_kind IN ('explicit','automatic','workflow','internal')",
            name="ck_skill_invocations_invocation_kind",
        ),
        CheckConstraint(
            "status IN ('started','succeeded','failed','cancelled')",
            name="ck_skill_invocations_status",
        ),
        UniqueConstraint(
            "project_id",
            "business_key",
            "attempt_no",
            name="uq_skill_invocations_project_business_attempt",
        ),
        Index(
            "ix_skill_invocations_project_started_at",
            "project_id",
            "started_at",
        ),
        Index(
            "ix_skill_invocations_project_skill_started_at",
            "project_id",
            "skill_name",
            "started_at",
        ),
        Index(
            "ix_skill_invocations_project_status_started_at",
            "project_id",
            "status",
            "started_at",
        ),
        Index(
            "ix_skill_invocations_project_source_started_at",
            "project_id",
            "source_module",
            "started_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    invocation_id: Mapped[str] = mapped_column(
        String(32), nullable=False, unique=True
    )
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    skill_name: Mapped[str] = mapped_column(String(128), nullable=False)
    skill_version: Mapped[str | None] = mapped_column(String(128), nullable=True)
    skill_source: Mapped[str] = mapped_column(String(32), nullable=False)
    caller_type: Mapped[str] = mapped_column(String(16), nullable=False)
    invocation_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    source_module: Mapped[str] = mapped_column(String(32), nullable=False)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("sessions.id", ondelete="SET NULL"), nullable=True
    )
    requirement_id: Mapped[int | None] = mapped_column(
        ForeignKey("requirements.id", ondelete="SET NULL"), nullable=True
    )
    pipeline_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("pipeline_runs.id", ondelete="SET NULL"), nullable=True
    )
    node_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("workflow_node_runs.id", ondelete="SET NULL"), nullable=True
    )
    business_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    attempt_no: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    parent_invocation_id: Mapped[str | None] = mapped_column(
        String(32), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="started", server_default="started"
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(
        "metadata", JSON, nullable=False, default=dict
    )

class SkillInvocationAttemptCounter(Base):
    __tablename__ = "skill_invocation_attempt_counters"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "business_key",
            name="uq_skill_invocation_attempt_counters_project_business",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    business_key: Mapped[str] = mapped_column(String(255), nullable=False)
    next_attempt_no: Mapped[int] = mapped_column(Integer, nullable=False)

class Skill(Base):
    """技能数据库表。SKILL.md 文件是事实源，DB 做索引与元数据。"""
    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(512), default="")
    type: Mapped[str] = mapped_column(String(32), default="custom")       # custom / system / builtin
    invoke_method: Mapped[str] = mapped_column(String(32), default="command")  # command / tool
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())


class AutomationApiScenario(Base):
    __tablename__ = "automation_api_scenarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    module: Mapped[str] = mapped_column(String(160), default="", server_default="")
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(String(24), default="draft")
    variables: Mapped[dict] = mapped_column(JSON, default=dict)
    har_file_path: Mapped[str] = mapped_column(String(512), default="", server_default="")
    parsed_json_path: Mapped[str] = mapped_column(String(512), default="", server_default="")
    parsed_md_path: Mapped[str] = mapped_column(String(512), default="", server_default="")
    parse_error: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    interfaces: Mapped[list["AutomationApiInterface"]] = relationship(
        back_populates="scenario",
        cascade="all, delete-orphan",
        order_by="AutomationApiInterface.position",
    )


class AutomationApiInterface(Base):
    __tablename__ = "automation_api_interfaces"

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(
        ForeignKey("automation_api_scenarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    asset_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    method: Mapped[str] = mapped_column(String(12), default="GET")
    path: Mapped[str] = mapped_column(String(512), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), default="", server_default="")
    scheme: Mapped[str] = mapped_column(String(16), default="", server_default="")
    host: Mapped[str] = mapped_column(String(512), default="", server_default="")
    path_with_query: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    headers: Mapped[dict] = mapped_column(JSON, default=dict)
    request_params: Mapped[dict] = mapped_column(JSON, default=dict)
    body: Mapped[dict | list | str | None] = mapped_column(JSON, nullable=True)
    assertions: Mapped[list] = mapped_column(JSON, default=list)
    wait_assertion: Mapped[dict] = mapped_column(JSON, default=dict)
    parameter_extractors: Mapped[list] = mapped_column(JSON, default=list)
    ai_assertion_params: Mapped[dict] = mapped_column(JSON, default=dict)
    debug_status: Mapped[str] = mapped_column(String(24), default="pending_debug")
    debug_result: Mapped[dict] = mapped_column(JSON, default=dict)
    ai_error_analysis: Mapped[str] = mapped_column(Text, default="", server_default="")
    position: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    scenario: Mapped["AutomationApiScenario"] = relationship(back_populates="interfaces")


class AutomationApiEnvironment(Base):
    __tablename__ = "automation_api_environments"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    base_url: Mapped[str] = mapped_column(String(512), default="")
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    variables: Mapped[dict] = mapped_column(JSON, default=dict)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationApiTestPlan(Base):
    __tablename__ = "automation_api_test_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    scenario_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(24), default="pending")
    last_run_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationApiRun(Base):
    __tablename__ = "automation_api_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_api_scenarios.id", ondelete="SET NULL"), nullable=True
    )
    plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_api_test_plans.id", ondelete="CASCADE"), nullable=True, index=True
    )
    environment_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_api_environments.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(24), default="pending")
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    logs: Mapped[list] = mapped_column(JSON, default=list)
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    report: Mapped["AutomationApiReport | None"] = relationship(
        back_populates="run", cascade="all, delete-orphan", uselist=False
    )


class AutomationApiReport(Base):
    __tablename__ = "automation_api_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    run_id: Mapped[int] = mapped_column(
        ForeignKey("automation_api_runs.id", ondelete="CASCADE"), nullable=False
    )
    scenario_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_api_scenarios.id", ondelete="SET NULL"), nullable=True
    )
    plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_api_test_plans.id", ondelete="CASCADE"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    run: Mapped["AutomationApiRun"] = relationship(back_populates="report")


class AutomationUiLocalCollector(Base):
    __tablename__ = "automation_ui_local_collectors"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="ux_ui_local_collector_name_per_project"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    platform: Mapped[str] = mapped_column(String(120), default="", server_default="")
    browser: Mapped[str] = mapped_column(String(160), default="", server_default="")
    version: Mapped[str] = mapped_column(String(64), default="", server_default="")
    capabilities: Mapped[dict] = mapped_column(JSON, default=dict)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_capture_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationUiAuthProfile(Base):
    __tablename__ = "automation_ui_auth_profiles"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="ux_ui_auth_profile_name_per_project"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    environment: Mapped[str] = mapped_column(String(120), default="local", server_default="local")
    login_url: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    target_url: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    success_selector: Mapped[str] = mapped_column(String(512), default="", server_default="")
    storage_state_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    status: Mapped[str] = mapped_column(String(24), default="pending", server_default="pending")
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

class AutomationUiStateExploration(Base):
    __tablename__ = "automation_ui_state_explorations"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    page_name: Mapped[str] = mapped_column(String(160), nullable=False)
    page_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    auth_profile_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_ui_auth_profiles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(24), default="pending", server_default="pending")
    state_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(Text, default="", server_default="")
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AutomationUiPageState(Base):
    __tablename__ = "automation_ui_page_states"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exploration_id: Mapped[int] = mapped_column(
        ForeignKey("automation_ui_state_explorations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_state_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_ui_page_states.id", ondelete="SET NULL"), nullable=True, index=True
    )
    state_key: Mapped[str] = mapped_column(String(240), nullable=False)
    state_name: Mapped[str] = mapped_column(String(200), nullable=False)
    state_type: Mapped[str] = mapped_column(String(32), default="default", server_default="default")
    page_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    trigger_selector: Mapped[str] = mapped_column(String(512), default="", server_default="")
    trigger_action: Mapped[str] = mapped_column(String(24), default="navigate", server_default="navigate")
    html_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    screenshot_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    elements_json_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    state_metadata: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())



class AutomationUiPageImport(Base):
    __tablename__ = "automation_ui_page_imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    page_name: Mapped[str] = mapped_column(String(160), nullable=False)
    page_url: Mapped[str] = mapped_column(String(512), default="", server_default="")
    capture_mode: Mapped[str] = mapped_column(String(24), default="html", server_default="html")
    auth_profile_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_ui_auth_profiles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    collector_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_ui_local_collectors.id", ondelete="SET NULL"), nullable=True, index=True
    )
    screenshot_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    status: Mapped[str] = mapped_column(String(24), default="pending")
    html_file_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    extracted_json_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    extracted_md_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    elements: Mapped[list["AutomationUiElement"]] = relationship(
        back_populates="import_task",
        cascade="all, delete-orphan",
        order_by="AutomationUiElement.id",
    )


class AutomationUiElement(Base):
    __tablename__ = "automation_ui_elements"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    import_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_ui_page_imports.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    page_name: Mapped[str] = mapped_column(String(160), default="", server_default="")
    page_url: Mapped[str] = mapped_column(String(512), default="")
    selector: Mapped[str] = mapped_column(String(512), nullable=False)
    selector_type: Mapped[str] = mapped_column(String(32), default="css")
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    source_kind: Mapped[str] = mapped_column(String(32), default="manual", server_default="manual")
    artifact_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    confidence_score: Mapped[int] = mapped_column(Integer, default=100, server_default="100")
    confidence_details: Mapped[dict] = mapped_column(JSON, default=dict)
    review_status: Mapped[str] = mapped_column(String(24), default="accepted", server_default="accepted", index=True)
    reviewed_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    import_task: Mapped["AutomationUiPageImport | None"] = relationship(back_populates="elements")


class AutomationUiCase(Base):
    __tablename__ = "automation_ui_cases"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    target_url: Mapped[str] = mapped_column(String(512), default="")
    natural_language: Mapped[str] = mapped_column(Text, default="", server_default="")
    priority: Mapped[str] = mapped_column(String(8), default="P0", server_default="P0")
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    assertion_text: Mapped[str] = mapped_column(Text, default="", server_default="")
    steps: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(24), default="pending_debug", server_default="pending_debug")
    plan_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    script_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    script_review_status: Mapped[str] = mapped_column(String(24), default="confirmed", server_default="confirmed")
    last_healing_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    script_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    latest_result: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationUiTestPlan(Base):
    __tablename__ = "automation_ui_test_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    case_ids: Mapped[list] = mapped_column(JSON, default=list)
    case_bindings: Mapped[list] = mapped_column(JSON, default=list)
    environment: Mapped[str] = mapped_column(String(120), default="")
    auth_profile_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_ui_auth_profiles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    auth_mode: Mapped[str] = mapped_column(String(32), default="none", server_default="none")
    status: Mapped[str] = mapped_column(String(24), default="pending", server_default="pending")
    last_run_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationUiRun(Base):
    __tablename__ = "automation_ui_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_ui_cases.id", ondelete="SET NULL"), nullable=True, index=True
    )
    plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_ui_test_plans.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(24), default="pending")
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    logs: Mapped[list] = mapped_column(JSON, default=list)
    artifacts: Mapped[dict] = mapped_column(JSON, default=dict)
    ai_assertion: Mapped[dict] = mapped_column(JSON, default=dict)
    failure_analysis: Mapped[dict] = mapped_column(JSON, default=dict)
    plan_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    script_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    report: Mapped["AutomationUiReport | None"] = relationship(
        back_populates="run", cascade="all, delete-orphan", uselist=False
    )


class AutomationUiScriptHealing(Base):
    __tablename__ = "automation_ui_script_healings"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[int] = mapped_column(
        ForeignKey("automation_ui_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    run_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_ui_runs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(24), default="pending_review", server_default="pending_review")
    failure_reason: Mapped[str] = mapped_column(Text, default="", server_default="")
    original_script_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    healed_script_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    backup_script_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    result_json_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    healing_result: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AutomationUiReport(Base):
    __tablename__ = "automation_ui_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    run_id: Mapped[int] = mapped_column(
        ForeignKey("automation_ui_runs.id", ondelete="CASCADE"), nullable=False
    )
    plan_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_ui_test_plans.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    artifact_json_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    artifact_md_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    run: Mapped["AutomationUiRun"] = relationship(back_populates="report")


# ──────────────────────────────────────────────────────────────────────────────
# 回归测试模块（Phase 1）：独立业务模块，仅复用公共基础设施，不与其他自动化模块混表。
# 凭据一律经 ProjectSecret 加密存储，业务表只保存 secret_id 引用，绝不落明文。
# ──────────────────────────────────────────────────────────────────────────────


class AutomationRegressionEnvironment(Base):
    __tablename__ = "automation_regression_environments"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="ux_regression_env_project_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    http_address: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    ws_address: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    secret_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_secrets.id", ondelete="RESTRICT"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(24), default="enabled", server_default="enabled")
    last_check_status: Mapped[str] = mapped_column(String(24), default="", server_default="")
    last_check_message: Mapped[str] = mapped_column(Text, default="", server_default="")
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationRegressionData(Base):
    __tablename__ = "automation_regression_data"
    __table_args__ = (
        Index("ix_regression_data_project_environment_id", "project_id", "environment_id", "id"),
        Index("ix_regression_data_project_enabled_id", "project_id", "is_enabled", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[int] = mapped_column(
        ForeignKey("automation_regression_environments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), default="", server_default="")
    data_type: Mapped[str] = mapped_column(String(24), nullable=False)
    verification_method: Mapped[str] = mapped_column(String(32), nullable=False)
    file_format: Mapped[str] = mapped_column(String(24), default="", server_default="")
    agent: Mapped[str] = mapped_column(String(200), nullable=False)
    workflow_name: Mapped[str] = mapped_column(String(200), default="", server_default="")
    username: Mapped[str] = mapped_column(String(200), default="", server_default="")
    robot_id: Mapped[str] = mapped_column(String(200), default="", server_default="")
    robot_key_secret_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_secrets.id", ondelete="RESTRICT"), nullable=True
    )
    robot_token_secret_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_secrets.id", ondelete="RESTRICT"), nullable=True
    )
    questions: Mapped[list] = mapped_column(JSON, default=list)
    expected_answers: Mapped[list] = mapped_column(JSON, default=list)
    flow_uuid: Mapped[str] = mapped_column(String(200), default="", server_default="")
    tenant_name: Mapped[str] = mapped_column(String(100), default="", server_default="")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    debug_status: Mapped[str] = mapped_column(String(24), default="", server_default="")
    debug_result: Mapped[dict] = mapped_column(JSON, default=dict)
    debugged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationRegressionImport(Base):
    __tablename__ = "automation_regression_imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    status: Mapped[str] = mapped_column(String(24), default="done", server_default="done")
    total_count: Mapped[int] = mapped_column(Integer, default=0)
    success_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0)
    details: Mapped[list] = mapped_column(JSON, default=list)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


# ── Phase 2 占位表：仅建表，本期不提供 CRUD/端点 ──


class AutomationRegressionTask(Base):
    __tablename__ = "automation_regression_tasks"
    __table_args__ = (
        Index("ix_regression_tasks_project_status_id", "project_id", "status", "id"),
        Index("ix_regression_tasks_project_environment_id", "project_id", "environment_id", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_regression_environments.id", ondelete="RESTRICT"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), default="", server_default="")
    version: Mapped[str] = mapped_column(String(64), default="", server_default="")
    status: Mapped[str] = mapped_column(String(24), default="pending", server_default="pending")
    execution_count: Mapped[int] = mapped_column(Integer, default=0)
    total_count: Mapped[int] = mapped_column(Integer, default=0)
    pending_count: Mapped[int] = mapped_column(Integer, default=0)
    running_count: Mapped[int] = mapped_column(Integer, default=0)
    passed_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    worker_id: Mapped[str] = mapped_column(String(64), default="", server_default="")
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    source_task_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    execution_no: Mapped[str] = mapped_column(String(32), default="", server_default="")
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationRegressionTaskItem(Base):
    __tablename__ = "automation_regression_task_items"
    __table_args__ = (
        Index("ix_regression_task_items_task_status_id", "task_id", "status", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[int] = mapped_column(
        ForeignKey("automation_regression_tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    regression_data_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_regression_data.id", ondelete="SET NULL"), nullable=True
    )
    data_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    data_type: Mapped[str] = mapped_column(String(24), default="", server_default="")
    verification_method: Mapped[str] = mapped_column(String(32), default="", server_default="")
    api_type: Mapped[str] = mapped_column(String(32), default="openapi", server_default="openapi")
    status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending")
    error_type: Mapped[str] = mapped_column(String(24), default="", server_default="")
    error_message: Mapped[str] = mapped_column(Text, default="", server_default="")
    result_data: Mapped[dict] = mapped_column(JSON, default=dict)
    debug_status: Mapped[str] = mapped_column(String(20), default="", server_default="")
    debug_error_type: Mapped[str] = mapped_column(String(24), default="", server_default="")
    debug_error_message: Mapped[str] = mapped_column(Text, default="", server_default="")
    debug_result_data: Mapped[dict] = mapped_column(JSON, default=dict)
    debug_started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    debugged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    debug_duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    attempt_no: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=1)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationRegressionReport(Base):
    __tablename__ = "automation_regression_reports"
    __table_args__ = (
        Index("ix_regression_reports_project_status_id", "project_id", "status", "id"),
        Index("ix_regression_reports_task_status_id", "task_id", "status", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_regression_tasks.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), default="", server_default="")
    status: Mapped[str] = mapped_column(String(24), default="done", server_default="done")
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    content: Mapped[str] = mapped_column(Text, default="", server_default="")
    artifact_json_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    artifact_md_path: Mapped[str] = mapped_column(String(1024), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationRegressionWorkerState(Base):
    """Worker 心跳单例（id=1）：用于健康检查与独立进程运行监控。"""

    __tablename__ = "automation_regression_worker_states"

    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[str] = mapped_column(String(64), default="", server_default="")
    status: Mapped[str] = mapped_column(String(24), default="stopped", server_default="stopped")
    current_task_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationRegressionSchedule(Base):
    """定时回归任务调度（cron 表达式）。"""

    __tablename__ = "automation_regression_schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    environment_id: Mapped[int] = mapped_column(
        ForeignKey("automation_regression_environments.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    cron: Mapped[str] = mapped_column(String(64), nullable=False)
    data_ids: Mapped[list] = mapped_column(JSON, default=list)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class AutomationRegressionAlert(Base):
    """回归失败告警记录（Worker 在任务失败时写入）。"""

    __tablename__ = "automation_regression_alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    task_id: Mapped[int | None] = mapped_column(
        ForeignKey("automation_regression_tasks.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), default="", server_default="")
    severity: Mapped[str] = mapped_column(String(24), default="warning", server_default="warning")
    message: Mapped[str] = mapped_column(Text, default="", server_default="")
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ApiContractOperation(Base):
    """????????????????????

    ?????? OpenAPI ????????????????/??/???????
    ????????????????????????????????????
    ??????????? ``(project_id, method, normalized_path)``?????
    ??????????????????
    """

    __tablename__ = "api_contract_operations"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "method", "normalized_path",
            name="ux_api_contract_op_project_method_path",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    method: Mapped[str] = mapped_column(String(12), nullable=False)
    raw_path: Mapped[str] = mapped_column(String(512), nullable=False)
    normalized_path: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    # 元平台来源：同步时写入，本地编辑不改动来源 id。元平台缺失时为 NULL。
    source_project_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_operation_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    domain: Mapped[str] = mapped_column(String(64), default="", server_default="")
    summary: Mapped[str] = mapped_column(String(512), default="", server_default="")
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    auth: Mapped[str] = mapped_column(String(32), default="none", server_default="none")
    auth_headers: Mapped[list] = mapped_column(JSON, default=list)
    params: Mapped[list] = mapped_column(JSON, default=list)
    errors: Mapped[list] = mapped_column(JSON, default=list)
    response_shape: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    pagination_style: Mapped[str] = mapped_column(
        String(16), default="none", server_default="none"
    )
    contract_digest: Mapped[str] = mapped_column(String(80), default="", server_default="")
    body_declared: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    covered: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    stale: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class ApiContractOperationRun(Base):
    """????????probe???????????/?????"""

    __tablename__ = "api_contract_operation_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    operation_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    operation_ref: Mapped[str] = mapped_column(String(512), default="", server_default="")
    method: Mapped[str] = mapped_column(String(12), default="", server_default="")
    environment_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    environment_name: Mapped[str] = mapped_column(String(160), default="", server_default="")
    base_url: Mapped[str] = mapped_column(String(512), default="", server_default="")
    status: Mapped[str] = mapped_column(String(24), default="failed", server_default="failed")
    fail_class: Mapped[str] = mapped_column(String(24), default="none", server_default="none")
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message: Mapped[str] = mapped_column(Text, default="", server_default="")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    request_id: Mapped[str] = mapped_column(String(64), default="", server_default="")
    request_method: Mapped[str] = mapped_column(String(12), default="", server_default="")
    request_url: Mapped[str] = mapped_column(String(2048), default="", server_default="")
    request_body: Mapped[dict | list | str | None] = mapped_column(JSON, nullable=True)
    response_code: Mapped[str] = mapped_column(String(32), default="", server_default="")
    response_body: Mapped[dict | list | str | None] = mapped_column(JSON, nullable=True)
    assertions: Mapped[list] = mapped_column(JSON, default=list)
    trigger: Mapped[str] = mapped_column(String(16), default="ui", server_default="ui")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
