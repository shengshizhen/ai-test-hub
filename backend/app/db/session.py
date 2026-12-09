"""异步 SQLite 引擎与会话工厂；启动时幂等建表。"""
import json
import logging
from pathlib import Path

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.db.models import Base
from app.modules.automation.services.api_request_schema import normalize_api_request

logger = logging.getLogger(__name__)

engine = create_async_engine(settings.database_url, echo=False)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def _is_sqlite_engine(target_engine) -> bool:
    return getattr(getattr(target_engine, "dialect", None), "name", None) == "sqlite"


def _is_mysql_engine(target_engine) -> bool:
    return getattr(getattr(target_engine, "dialect", None), "name", None) == "mysql"


def _dialect_name(target) -> str | None:
    return getattr(getattr(target, "dialect", None), "name", None)


def enable_sqlite_fk(target_engine) -> None:
    """对 aiosqlite 连接开 PRAGMA foreign_keys=ON，使 ondelete=CASCADE/RESTRICT 运行期生效。

    SQLite 默认关闭 FK 强制（PRAGMA foreign_keys=OFF），模型层声明的 ondelete 不会
    生效。本 helper 通过 SQLAlchemy ``connect`` 事件，在每个底层 dbapi 连接建立时
    执行 ``PRAGMA foreign_keys=ON``。生产引擎与测试替换引擎共用此 helper，避免
    逻辑重复，并保证 conftest 替换后的引擎与生产行为一致。
    """
    if not _is_sqlite_engine(target_engine):
        return

    @event.listens_for(target_engine.sync_engine, "connect")
    def _set_fk(dbapi_conn, _):  # noqa: ANN001
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()


# 模块级生产引擎立即注册，使真实路由路径的 ondelete 生效
enable_sqlite_fk(engine)


def ensure_db_parent_dir(database_url: str) -> None:
    """SQLite 连接前需父目录存在，否则报 unable to open database file。

    形如 ``sqlite+aiosqlite:///<abs>/data/app.db``；非 sqlite 或内存库跳过。
    幂等：目录已存在时不报错。
    """
    if not database_url.startswith("sqlite"):
        return
    path_part = database_url.split("://", 1)[-1]
    lstrip = path_part.lstrip("/")
    if not lstrip or lstrip.startswith(":memory:"):
        return
    #db_path = Path("/" + lstrip) if path_part.startswith("/") else Path(lstrip)
    if path_part.startswith("/") and not (len(lstrip) > 1 and lstrip[1] == ":"):
        db_path = Path("/" + lstrip)
    else:
        db_path = Path(lstrip)
    db_path.parent.mkdir(parents=True, exist_ok=True)


async def _ensure_model_configs_appkey(conn) -> None:
    """幂等补 model_configs.appkey_encrypted 列（既有库 schema 漂移兜底）。

    create_all 只建新表、从不对既有表加列；早于本列创建的库会缺该列，导致写入 500。
    启动期检测 PRAGMA table_info，缺列则 ALTER ADD（nullable，无默认，与 model 一致）。
    """
    rows = (await conn.execute(text("PRAGMA table_info(model_configs)"))).fetchall()
    columns = {row[1] for row in rows}
    if "appkey_encrypted" not in columns:
        await conn.execute(
            text("ALTER TABLE model_configs ADD COLUMN appkey_encrypted TEXT")
        )


async def _ensure_projects_enhanced_columns(conn) -> None:
    """幂等补 projects.status/color/progress 列（既有库 schema 漂移兜底）。

    create_all 只建新表、从不对既有表加列；早于本列创建的库会缺这三列。
    启动期检测 PRAGMA table_info，缺列则 ALTER ADD，并对已有行填充默认值。
    """
    rows = (await conn.execute(text("PRAGMA table_info(projects)"))).fetchall()
    columns = {row[1] for row in rows}
    for col_name, col_type, default_val in [
        ("status", "VARCHAR(16)", "active"),
        ("color", "VARCHAR(7)", "#7c3aed"),
        ("progress", "INTEGER", "0"),
    ]:
        if col_name not in columns:
            await conn.execute(
                text(f"ALTER TABLE projects ADD COLUMN {col_name} {col_type}")
            )
    # 填充已有行的默认值（仅对 NULL 行更新，避免覆盖用户设定值）
    await conn.execute(
        text(
            "UPDATE projects SET status='active' WHERE status IS NULL"
        )
    )
    await conn.execute(
        text(
            "UPDATE projects SET color='#7c3aed' WHERE color IS NULL"
        )
    )
    await conn.execute(
        text(
            "UPDATE projects SET progress=0 WHERE progress IS NULL"
        )
    )


async def _ensure_requirements_table(conn) -> None:
    """幂等创建 requirements 表（create_all 兜底）。"""
    await conn.execute(text("""
        CREATE TABLE IF NOT EXISTS requirements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            title VARCHAR(200) NOT NULL,
            priority VARCHAR(8) DEFAULT '中',
            status VARCHAR(8) DEFAULT '待处理',
            manager VARCHAR(64) DEFAULT '',
            create_date DATE DEFAULT (CURRENT_DATE),
            type VARCHAR(16) DEFAULT '功能需求',
            prd_filename VARCHAR(255),
            commit_id VARCHAR(128),
            stage_pipeline_ids JSON
        )
    """))


async def _ensure_requirements_extra_columns(conn) -> None:
    """幂等补 requirements 类型、材料和 pipeline 相关列。"""
    dialect = _dialect_name(conn)
    if dialect == "sqlite":
        rows = (await conn.execute(text("PRAGMA table_info(requirements)"))).fetchall()
        columns = {row[1] for row in rows}
    elif dialect == "mysql":
        rows = (await conn.execute(text("SHOW COLUMNS FROM requirements"))).fetchall()
        columns = {row[0] for row in rows}
    else:
        return

    if "type" not in columns:
        sql = (
            "ALTER TABLE requirements ADD COLUMN type VARCHAR(16) DEFAULT '功能需求'"
            if dialect == "sqlite"
            else "ALTER TABLE requirements ADD COLUMN `type` VARCHAR(16) DEFAULT '功能需求'"
        )
        await conn.execute(text(sql))
    if "prd_filename" not in columns:
        await conn.execute(
            text("ALTER TABLE requirements ADD COLUMN prd_filename VARCHAR(255)")
        )
    if "commit_id" not in columns:
        await conn.execute(
            text("ALTER TABLE requirements ADD COLUMN commit_id VARCHAR(128)")
        )
    if "stage_pipeline_ids" not in columns:
        await conn.execute(
            text("ALTER TABLE requirements ADD COLUMN stage_pipeline_ids JSON")
        )
    if "pipeline_id" not in columns:
        sql = (
            "ALTER TABLE requirements ADD COLUMN pipeline_id INTEGER REFERENCES pipelines(id) ON DELETE SET NULL"
            if dialect == "sqlite"
            else "ALTER TABLE requirements ADD COLUMN pipeline_id INTEGER NULL"
        )
        await conn.execute(text(sql))
    if "execution_mode" not in columns:
        await conn.execute(
            text(
                "ALTER TABLE requirements "
                "ADD COLUMN execution_mode VARCHAR(16) NULL"
            )
        )
    await conn.execute(
        text(
            "UPDATE requirements SET execution_mode='workflow' "
            "WHERE execution_mode IS NULL AND pipeline_id IS NOT NULL"
        )
    )
    await conn.execute(
        text(
            "UPDATE requirements SET execution_mode='chat' "
            "WHERE execution_mode IS NULL AND EXISTS ("
            "SELECT 1 FROM requirement_chat_messages "
            "WHERE requirement_chat_messages.requirement_id=requirements.id"
            ")"
        )
    )
    await conn.execute(
        text("UPDATE requirements SET type='功能需求' WHERE type IS NULL")
    )


async def _table_columns(conn, table_name: str) -> set[str]:
    """返回 SQLite/MySQL 表的列名；未知方言不执行迁移。"""
    dialect = _dialect_name(conn)
    if dialect == "sqlite":
        rows = (await conn.execute(text(f"PRAGMA table_info({table_name})"))).fetchall()
        return {row[1] for row in rows}
    if dialect == "mysql":
        rows = (await conn.execute(text(f"SHOW COLUMNS FROM {table_name}"))).fetchall()
        return {row[0] for row in rows}
    return set()


async def _table_index_names(conn, table_name: str) -> set[str]:
    """返回 SQLite/MySQL 表的索引名，用于避免重复创建唯一索引。"""
    dialect = _dialect_name(conn)
    if dialect == "sqlite":
        rows = (await conn.execute(text(f"PRAGMA index_list({table_name})"))).fetchall()
        return {row[1] for row in rows}
    if dialect == "mysql":
        rows = (await conn.execute(text(f"SHOW INDEX FROM {table_name}"))).fetchall()
        return {row[2] for row in rows}
    return set()


async def _table_unique_index_columns(
    conn, table_name: str
) -> set[tuple[str, ...]]:
    """Return ordered column signatures for existing unique indexes."""
    dialect = _dialect_name(conn)
    if dialect == "sqlite":
        rows = (
            await conn.execute(text(f"PRAGMA index_list({table_name})"))
        ).fetchall()
        signatures: set[tuple[str, ...]] = set()
        for row in rows:
            if len(row) < 3 or not row[2]:
                continue
            index_name = str(row[1]).replace("'", "''")
            info = (
                await conn.execute(
                    text(f"PRAGMA index_info('{index_name}')")
                )
            ).fetchall()
            signatures.add(
                tuple(
                    item[2]
                    for item in sorted(info, key=lambda item: item[0])
                )
            )
        return signatures
    if dialect == "mysql":
        rows = (
            await conn.execute(text(f"SHOW INDEX FROM {table_name}"))
        ).fetchall()
        grouped: dict[str, list[tuple[int, str]]] = {}
        for row in rows:
            if len(row) < 5 or row[1] not in {0, "0", False}:
                continue
            grouped.setdefault(str(row[2]), []).append(
                (int(row[3]), str(row[4]))
            )
        return {
            tuple(column for _position, column in sorted(items))
            for items in grouped.values()
        }
    return set()


async def _ensure_unique_index(conn, table_name: str, index_name: str, columns: str) -> None:
    """仅在目标表的全部列就绪后创建唯一索引，重复运行安全。"""
    existing_names = await _table_index_names(conn, table_name)
    column_signature = tuple(
        column.strip().strip("`\"") for column in columns.split(",")
    )
    existing_signatures = await _table_unique_index_columns(
        conn, table_name
    )
    if index_name in existing_names or column_signature in existing_signatures:
        return
    await conn.execute(
        text(f"CREATE UNIQUE INDEX {index_name} ON {table_name} ({columns})")
    )


async def _ensure_teamcycle_project_columns(conn) -> None:
    """为旧 projects 表补 TeamCycle shadow 字段和外部身份唯一索引。"""
    dialect = _dialect_name(conn)
    if dialect not in {"sqlite", "mysql"}:
        return

    columns = await _table_columns(conn, "projects")
    column_sql = {
        "source": "VARCHAR(32) DEFAULT 'local'",
        "external_project_id": "VARCHAR(128)",
        "external_project_key": "VARCHAR(128)",
        "external_metadata": "JSON",
        "external_visible": "BOOLEAN DEFAULT 1",
    }
    for name, definition in column_sql.items():
        if name not in columns:
            await conn.execute(text(f"ALTER TABLE projects ADD COLUMN {name} {definition}"))

    await conn.execute(text("UPDATE projects SET source='local' WHERE source IS NULL"))
    await conn.execute(text("UPDATE projects SET external_metadata='{}' WHERE external_metadata IS NULL"))
    await conn.execute(text("UPDATE projects SET external_visible=1 WHERE external_visible IS NULL"))
    await _ensure_unique_index(
        conn,
        "projects",
        "ux_projects_source_external_project",
        "source, external_project_id",
    )


async def _ensure_project_git_columns(conn) -> None:
    """为旧 projects 表幂等补项目 Git 仓库配置列。"""
    if _dialect_name(conn) not in {"sqlite", "mysql"}:
        return

    columns = await _table_columns(conn, "projects")
    if "git_repository_url" not in columns:
        await conn.execute(
            text(
                "ALTER TABLE projects "
                "ADD COLUMN git_repository_url VARCHAR(1024)"
            )
        )
    if "git_base_branch" not in columns:
        await conn.execute(
            text(
                "ALTER TABLE projects "
                "ADD COLUMN git_base_branch VARCHAR(255) "
                "NOT NULL DEFAULT 'main'"
            )
        )
    await conn.execute(
        text(
            "UPDATE projects SET git_base_branch='main' "
            "WHERE git_base_branch IS NULL"
        )
    )


async def _ensure_teamcycle_requirement_columns(conn) -> None:
    """为旧 requirements 表补 TeamCycle shadow 字段和外部身份唯一索引。"""
    dialect = _dialect_name(conn)
    if dialect not in {"sqlite", "mysql"}:
        return

    columns = await _table_columns(conn, "requirements")
    column_sql = {
        "source": "VARCHAR(32) DEFAULT 'local'",
        "external_project_id": "VARCHAR(128)",
        "external_requirement_id": "VARCHAR(128)",
        "external_version_id": "VARCHAR(128)",
        "external_state": "VARCHAR(64)",
        "external_status_name": "VARCHAR(128)",
        "external_test_manager": "VARCHAR(128)",
        "external_visible": "BOOLEAN DEFAULT 1",
    }
    for name, definition in column_sql.items():
        if name not in columns:
            await conn.execute(text(f"ALTER TABLE requirements ADD COLUMN {name} {definition}"))

    await conn.execute(text("UPDATE requirements SET source='local' WHERE source IS NULL"))
    await conn.execute(text("UPDATE requirements SET external_visible=1 WHERE external_visible IS NULL"))
    await _ensure_unique_index(
        conn,
        "requirements",
        "ux_requirements_source_external_project_requirement",
        "source, external_project_id, external_requirement_id",
    )


async def _ensure_user_git_credentials_table(conn) -> None:
    """为旧库幂等创建每用户一条的 Git 凭据表。"""
    await conn.run_sync(
        lambda sync_conn: Base.metadata.tables["user_git_credentials"].create(
            sync_conn, checkfirst=True
        )
    )


async def _ensure_requirement_chat_messages_table(conn) -> None:
    """幂等创建需求共享对话表及其普通查询索引。"""
    if _dialect_name(conn) not in {"sqlite", "mysql"}:
        return
    table = Base.metadata.tables["requirement_chat_messages"]

    def _create(sync_conn) -> None:
        table.create(sync_conn, checkfirst=True)
        for index in table.indexes:
            index.create(sync_conn, checkfirst=True)

    await conn.run_sync(_create)
    columns = await _table_columns(conn, "requirement_chat_messages")
    if "references" not in columns:
        await conn.execute(
            text(
                "ALTER TABLE requirement_chat_messages "
                "ADD COLUMN `references` JSON"
            )
        )


async def _ensure_pipeline_runs_requirement_id(conn) -> None:
    """幂等补 pipeline_runs requirement/trigger context 相关列。"""
    dialect = _dialect_name(conn)
    if dialect == "sqlite":
        rows = (await conn.execute(text("PRAGMA table_info(pipeline_runs)"))).fetchall()
        columns = {row[1] for row in rows}
    elif dialect == "mysql":
        rows = (await conn.execute(text("SHOW COLUMNS FROM pipeline_runs"))).fetchall()
        columns = {row[0] for row in rows}
    else:
        return

    if "requirement_id" not in columns:
        sql = (
            "ALTER TABLE pipeline_runs ADD COLUMN requirement_id INTEGER REFERENCES requirements(id) ON DELETE SET NULL"
            if dialect == "sqlite"
            else "ALTER TABLE pipeline_runs ADD COLUMN requirement_id INTEGER NULL"
        )
        await conn.execute(text(sql))
    if "trigger_context" not in columns:
        await conn.execute(
            text("ALTER TABLE pipeline_runs ADD COLUMN trigger_context JSON")
        )
    for name, column_type in [
        ("graph_snapshot", "JSON"),
        ("workflow_status", "VARCHAR(24)"),
        ("archived_at", "TIMESTAMP"),
        ("archive_git_branch", "VARCHAR(255)"),
        ("archive_git_commit_sha", "VARCHAR(64)"),
        ("archive_git_repository_url", "VARCHAR(1024)"),
        ("archive_git_base_branch", "VARCHAR(255)"),
    ]:
        if name not in columns:
            await conn.execute(
                text(f"ALTER TABLE pipeline_runs ADD COLUMN {name} {column_type}")
            )


async def _ensure_workflow_node_runs_message_column(conn) -> None:
    """幂等补已采纳消息引用列，兼容已有的工作流运行记录。"""
    dialect = _dialect_name(conn)
    if dialect == "sqlite":
        rows = (await conn.execute(text("PRAGMA table_info(workflow_node_runs)"))).fetchall()
        columns = {row[1] for row in rows}
    elif dialect == "mysql":
        rows = (await conn.execute(text("SHOW COLUMNS FROM workflow_node_runs"))).fetchall()
        columns = {row[0] for row in rows}
    else:
        return

    if "accepted_message_id" not in columns:
        await conn.execute(
            text("ALTER TABLE workflow_node_runs ADD COLUMN accepted_message_id INTEGER NULL")
        )


async def _ensure_run_stages_table(conn) -> None:
    """幂等创建 run_stages 表（create_all 兜底）。"""
    await conn.execute(text("""
        CREATE TABLE IF NOT EXISTS run_stages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL REFERENCES pipeline_runs(id) ON DELETE CASCADE,
            stage_name VARCHAR(32) NOT NULL,
            status VARCHAR(16) DEFAULT 'pending',
            started_at TIMESTAMP,
            finished_at TIMESTAMP,
            log TEXT,
            artifacts TEXT DEFAULT '{}'
        )
    """))


async def _ensure_pipelines_type_column(conn) -> None:
    """幂等补 pipelines.type 列（workflow 模版类型）。"""
    rows = (await conn.execute(text("PRAGMA table_info(pipelines)"))).fetchall()
    columns = {row[1] for row in rows}
    if "type" not in columns:
        await conn.execute(
            text("ALTER TABLE pipelines ADD COLUMN type VARCHAR(32)")
        )


async def _ensure_pipelines_description_column(conn) -> None:
    """幂等补 pipelines.description 列（模版描述）。

    create_all 只建新表、从不对既有表加列；早于本列创建的库会缺该列。
    带 DEFAULT '' 加列，既有行自动填空串（与 model server_default 一致）。
    """
    rows = (await conn.execute(text("PRAGMA table_info(pipelines)"))).fetchall()
    columns = {row[1] for row in rows}
    if "description" not in columns:
        await conn.execute(
            text("ALTER TABLE pipelines ADD COLUMN description TEXT DEFAULT ''")
        )


async def _ensure_automation_api_columns(conn) -> None:
    """Idempotently add automation API columns for existing SQLite/MySQL databases."""
    dialect = _dialect_name(conn)
    await conn.run_sync(
        lambda sync_conn: Base.metadata.tables["automation_api_test_plans"].create(
            sync_conn, checkfirst=True
        )
    )
    if dialect == "sqlite":
        scenario_rows = (await conn.execute(text("PRAGMA table_info(automation_api_scenarios)"))).fetchall()
        environment_rows = (await conn.execute(text("PRAGMA table_info(automation_api_environments)"))).fetchall()
        interface_rows = (await conn.execute(text("PRAGMA table_info(automation_api_interfaces)"))).fetchall()
        run_rows = (await conn.execute(text("PRAGMA table_info(automation_api_runs)"))).fetchall()
        report_rows = (await conn.execute(text("PRAGMA table_info(automation_api_reports)"))).fetchall()
        scenario_columns = {row[1] for row in scenario_rows}
        environment_columns = {row[1] for row in environment_rows}
        interface_columns = {row[1] for row in interface_rows}
        run_columns = {row[1] for row in run_rows}
        report_columns = {row[1] for row in report_rows}
    elif dialect == "mysql":
        scenario_rows = (await conn.execute(text("SHOW COLUMNS FROM automation_api_scenarios"))).fetchall()
        environment_rows = (await conn.execute(text("SHOW COLUMNS FROM automation_api_environments"))).fetchall()
        interface_rows = (await conn.execute(text("SHOW COLUMNS FROM automation_api_interfaces"))).fetchall()
        run_rows = (await conn.execute(text("SHOW COLUMNS FROM automation_api_runs"))).fetchall()
        report_rows = (await conn.execute(text("SHOW COLUMNS FROM automation_api_reports"))).fetchall()
        scenario_columns = {row[0] for row in scenario_rows}
        environment_columns = {row[0] for row in environment_rows}
        interface_columns = {row[0] for row in interface_rows}
        run_columns = {row[0] for row in run_rows}
        report_columns = {row[0] for row in report_rows}
    else:
        return

    scenario_defs = [
        ("module", "VARCHAR(160) DEFAULT ''"),
        ("variables", "JSON"),
        ("har_file_path", "VARCHAR(512) DEFAULT ''"),
        ("parsed_json_path", "VARCHAR(512) DEFAULT ''"),
        ("parsed_md_path", "VARCHAR(512) DEFAULT ''"),
        ("parse_error", "TEXT"),
    ]
    for name, column_type in scenario_defs:
        if name not in scenario_columns:
            await conn.execute(text(f"ALTER TABLE automation_api_scenarios ADD COLUMN {name} {column_type}"))

    environment_defs = [
        ("description", "TEXT"),
    ]
    for name, column_type in environment_defs:
        if name not in environment_columns:
            await conn.execute(text(f"ALTER TABLE automation_api_environments ADD COLUMN {name} {column_type}"))

    interface_defs = [
        ("asset_id", "INTEGER NULL"),
        ("asset_version", "INTEGER NULL"),
        ("url", "VARCHAR(2048) DEFAULT ''"),
        ("scheme", "VARCHAR(16) DEFAULT ''"),
        ("host", "VARCHAR(512) DEFAULT ''"),
        ("path_with_query", "VARCHAR(1024) DEFAULT ''"),
        ("request_params", "JSON"),
        ("wait_assertion", "JSON"),
        ("parameter_extractors", "JSON"),
        ("ai_assertion_params", "JSON"),
        ("debug_status", "VARCHAR(24) DEFAULT 'pending_debug'"),
        ("debug_result", "JSON"),
        ("ai_error_analysis", "TEXT"),
    ]
    for name, column_type in interface_defs:
        if name not in interface_columns:
            await conn.execute(text(f"ALTER TABLE automation_api_interfaces ADD COLUMN {name} {column_type}"))

    if "plan_id" not in run_columns:
        await conn.execute(text("ALTER TABLE automation_api_runs ADD COLUMN plan_id INTEGER NULL"))
    if "plan_id" not in report_columns:
        await conn.execute(text("ALTER TABLE automation_api_reports ADD COLUMN plan_id INTEGER NULL"))


def _decode_json_value(value):
    if isinstance(value, (dict, list)):
        return value
    if value in (None, ""):
        return {}
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return {}


def _json_storage_value(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


async def _normalize_api_request_data(conn) -> None:
    """Upgrade legacy API request data to canonical schema version 2."""
    dialect = _dialect_name(conn)
    if dialect not in {"sqlite", "mysql"}:
        return

    asset_rows = (
        await conn.execute(
            text(
                "SELECT id, project_id, method, path, url, request_schema "
                "FROM api_assets ORDER BY id"
            )
        )
    ).mappings().all()
    for row in asset_rows:
        normalized = normalize_api_request(
            row["method"], row["path"], row["url"] or "", _decode_json_value(row["request_schema"])
        )
        duplicate = (
            await conn.execute(
                text(
                    "SELECT id FROM api_assets "
                    "WHERE project_id=:project_id AND method=:method AND path=:path AND id<>:id "
                    "LIMIT 1"
                ),
                {
                    "project_id": row["project_id"],
                    "method": normalized.method,
                    "path": normalized.path,
                    "id": row["id"],
                },
            )
        ).first()
        if duplicate is not None:
            continue
        schema_value = _json_storage_value(normalized.request_schema)
        if (
            row["method"] != normalized.method
            or row["path"] != normalized.path
            or (row["url"] or "") != normalized.url
            or _decode_json_value(row["request_schema"]) != normalized.request_schema
        ):
            await conn.execute(
                text(
                    "UPDATE api_assets SET method=:method, path=:path, url=:url, "
                    "request_schema=:request_schema WHERE id=:id"
                ),
                {
                    "id": row["id"],
                    "method": normalized.method,
                    "path": normalized.path,
                    "url": normalized.url,
                    "request_schema": schema_value,
                },
            )

    version_rows = (
        await conn.execute(
            text(
                "SELECT v.id, a.method, a.path, a.url, v.request_schema "
                "FROM api_asset_versions v JOIN api_assets a ON a.id=v.asset_id"
            )
        )
    ).mappings().all()
    for row in version_rows:
        normalized = normalize_api_request(
            row["method"], row["path"], row["url"] or "", _decode_json_value(row["request_schema"])
        )
        if _decode_json_value(row["request_schema"]) != normalized.request_schema:
            await conn.execute(
                text("UPDATE api_asset_versions SET request_schema=:request_schema WHERE id=:id"),
                {"id": row["id"], "request_schema": _json_storage_value(normalized.request_schema)},
            )

    interface_rows = (
        await conn.execute(
            text(
                "SELECT id, method, path, url, path_with_query, headers, request_params, body "
                "FROM automation_api_interfaces"
            )
        )
    ).mappings().all()
    for row in interface_rows:
        source_path = row["path_with_query"] or row["path"] or "/"
        normalized = normalize_api_request(
            row["method"],
            source_path,
            row["url"] or "",
            {
                "headers": _decode_json_value(row["headers"]),
                "query": _decode_json_value(row["request_params"]),
                "body": _decode_json_value(row["body"]),
            },
        )
        await conn.execute(
            text(
                "UPDATE automation_api_interfaces SET method=:method, path=:path, url=:url, "
                "path_with_query=:path_with_query, headers=:headers, request_params=:request_params, "
                "body=:body WHERE id=:id"
            ),
            {
                "id": row["id"],
                "method": normalized.method,
                "path": normalized.path,
                "url": normalized.url,
                "path_with_query": normalized.path,
                "headers": _json_storage_value(normalized.request_schema["headers"]),
                "request_params": _json_storage_value(normalized.request_schema["query"]),
                "body": _json_storage_value(normalized.request_schema["body"]),
            },
        )

async def _ensure_automation_ui_import_columns(conn) -> None:
    """Idempotently add automation UI import columns for existing SQLite/MySQL databases."""
    dialect = _dialect_name(conn)
    if dialect == "sqlite":
        rows = (await conn.execute(text("PRAGMA table_info(automation_ui_page_imports)"))).fetchall()
        columns = {row[1] for row in rows}
    elif dialect == "mysql":
        rows = (await conn.execute(text("SHOW COLUMNS FROM automation_ui_page_imports"))).fetchall()
        columns = {row[0] for row in rows}
    else:
        return

    import_defs = [
        ("page_url", "VARCHAR(512) DEFAULT ''"),
        ("capture_mode", "VARCHAR(24) DEFAULT 'html'"),
        ("auth_profile_id", "INTEGER"),
        ("collector_id", "INTEGER"),
        ("screenshot_path", "VARCHAR(1024) DEFAULT ''"),
        ("status", "VARCHAR(24) DEFAULT 'pending'"),
        ("html_file_path", "VARCHAR(1024) DEFAULT ''"),
        ("extracted_json_path", "VARCHAR(1024) DEFAULT ''"),
        ("extracted_md_path", "VARCHAR(1024) DEFAULT ''"),
        ("summary", "JSON"),
        ("error", "TEXT"),
        ("updated_at", "TIMESTAMP"),
    ]
    for name, column_type in import_defs:
        if name not in columns:
            await conn.execute(text(f"ALTER TABLE automation_ui_page_imports ADD COLUMN {name} {column_type}"))


async def _ensure_automation_ui_columns(conn) -> None:
    """Idempotently add automation UI import/element columns for existing SQLite/MySQL databases."""
    await conn.run_sync(
        lambda sync_conn: Base.metadata.tables["automation_ui_runs"].create(
            sync_conn, checkfirst=True
        )
    )
    await conn.run_sync(
        lambda sync_conn: Base.metadata.tables["automation_ui_reports"].create(
            sync_conn, checkfirst=True
        )
    )
    await conn.run_sync(
        lambda sync_conn: Base.metadata.tables["automation_ui_script_healings"].create(
            sync_conn, checkfirst=True
        )
    )
    dialect = _dialect_name(conn)
    if dialect == "sqlite":
        element_rows = (await conn.execute(text("PRAGMA table_info(automation_ui_elements)"))).fetchall()
        element_columns = {row[1] for row in element_rows}
        case_rows = (await conn.execute(text("PRAGMA table_info(automation_ui_cases)"))).fetchall()
        case_columns = {row[1] for row in case_rows}
        plan_rows = (await conn.execute(text("PRAGMA table_info(automation_ui_test_plans)"))).fetchall()
        plan_columns = {row[1] for row in plan_rows}
        run_rows = (await conn.execute(text("PRAGMA table_info(automation_ui_runs)"))).fetchall()
        run_columns = {row[1] for row in run_rows}
        report_rows = (await conn.execute(text("PRAGMA table_info(automation_ui_reports)"))).fetchall()
        report_columns = {row[1] for row in report_rows}
    elif dialect == "mysql":
        element_rows = (await conn.execute(text("SHOW COLUMNS FROM automation_ui_elements"))).fetchall()
        element_columns = {row[0] for row in element_rows}
        case_rows = (await conn.execute(text("SHOW COLUMNS FROM automation_ui_cases"))).fetchall()
        case_columns = {row[0] for row in case_rows}
        plan_rows = (await conn.execute(text("SHOW COLUMNS FROM automation_ui_test_plans"))).fetchall()
        plan_columns = {row[0] for row in plan_rows}
        run_rows = (await conn.execute(text("SHOW COLUMNS FROM automation_ui_runs"))).fetchall()
        run_columns = {row[0] for row in run_rows}
        report_rows = (await conn.execute(text("SHOW COLUMNS FROM automation_ui_reports"))).fetchall()
        report_columns = {row[0] for row in report_rows}
    else:
        return

    element_defs = [
        ("import_id", "INTEGER"),
        ("page_name", "VARCHAR(160) DEFAULT ''"),
        ("page_url", "VARCHAR(512) DEFAULT ''"),
        ("source_kind", "VARCHAR(32) DEFAULT 'manual'"),
        ("artifact_path", "VARCHAR(1024) DEFAULT ''"),
        ("updated_at", "TIMESTAMP"),
        ("confidence_score", "INTEGER DEFAULT 100"),
        ("confidence_details", "JSON"),
        ("review_status", "VARCHAR(24) DEFAULT 'accepted'"),
        ("reviewed_by", "INTEGER NULL"),
        ("reviewed_at", "TIMESTAMP NULL"),
    ]
    for name, column_type in element_defs:
        if name not in element_columns:
            await conn.execute(text(f"ALTER TABLE automation_ui_elements ADD COLUMN {name} {column_type}"))

    case_defs = [
        ("target_url", "VARCHAR(512) DEFAULT ''"),
        ("natural_language", "TEXT"),
        ("priority", "VARCHAR(8) DEFAULT 'P0'"),
        ("description", "TEXT"),
        ("assertion_text", "TEXT"),
        ("steps", "JSON"),
        ("status", "VARCHAR(24) DEFAULT 'pending_debug'"),
        ("plan_path", "VARCHAR(1024) DEFAULT ''"),
        ("script_path", "VARCHAR(1024) DEFAULT ''"),
        ("script_review_status", "VARCHAR(24) DEFAULT 'confirmed'"),
        ("last_healing_id", "INTEGER"),
        ("script_version", "INTEGER DEFAULT 0"),
        ("latest_result", "JSON"),
        ("created_at", "TIMESTAMP NULL"),
        ("updated_at", "TIMESTAMP NULL"),
    ]
    for name, column_type in case_defs:
        if name not in case_columns:
            await conn.execute(text(f"ALTER TABLE automation_ui_cases ADD COLUMN {name} {column_type}"))
            case_columns.add(name)

    plan_defs = [
        ("case_ids", "JSON"),
        ("case_bindings", "JSON"),
        ("environment", "VARCHAR(120) DEFAULT ''"),
        ("auth_profile_id", "INTEGER"),
        ("auth_mode", "VARCHAR(32) DEFAULT 'none'"),
        ("status", "VARCHAR(24) DEFAULT 'pending'"),
        ("last_run_id", "INTEGER"),
        ("created_at", "TIMESTAMP NULL"),
        ("updated_at", "TIMESTAMP NULL"),
    ]
    for name, column_type in plan_defs:
        if name not in plan_columns:
            await conn.execute(text(f"ALTER TABLE automation_ui_test_plans ADD COLUMN {name} {column_type}"))
            plan_columns.add(name)

    run_defs = [
        ("case_id", "INTEGER"),
        ("artifacts", "JSON"),
        ("ai_assertion", "JSON"),
        ("failure_analysis", "JSON"),
        ("plan_path", "VARCHAR(1024) DEFAULT ''"),
        ("script_path", "VARCHAR(1024) DEFAULT ''"),
    ]
    for name, column_type in run_defs:
        if name not in run_columns:
            await conn.execute(text(f"ALTER TABLE automation_ui_runs ADD COLUMN {name} {column_type}"))
            run_columns.add(name)

    report_defs = [
        ("artifact_json_path", "VARCHAR(1024) DEFAULT ''"),
        ("artifact_md_path", "VARCHAR(1024) DEFAULT ''"),
    ]
    for name, column_type in report_defs:
        if name not in report_columns:
            await conn.execute(text(f"ALTER TABLE automation_ui_reports ADD COLUMN {name} {column_type}"))
            report_columns.add(name)

    await conn.execute(
        text(
            "UPDATE automation_ui_cases "
            "SET priority='P0' "
            "WHERE priority IS NULL OR priority=''"
        )
    )
    await conn.execute(
        text(
            "UPDATE automation_ui_cases "
            "SET natural_language=description "
            "WHERE (natural_language IS NULL OR natural_language='') AND description IS NOT NULL"
        )
    )
    await conn.execute(
        text(
            "UPDATE automation_ui_cases "
            "SET natural_language='' "
            "WHERE natural_language IS NULL"
        )
    )
    await conn.execute(
        text(
            "UPDATE automation_ui_cases "
            "SET status='pending_debug' "
            "WHERE status IS NULL OR status='' OR status='draft'"
        )
    )
    await conn.execute(
        text(
            "UPDATE automation_ui_cases "
            "SET script_review_status='confirmed' "
            "WHERE script_review_status IS NULL OR script_review_status=''"
        )
    )
    await conn.execute(
        text(
            "UPDATE automation_ui_cases "
            "SET script_version=0 "
            "WHERE script_version IS NULL"
        )
    )


async def _ensure_regression_tables(conn) -> None:
    """幂等创建回归测试模块相关表（create_all 兜底，避免表因故缺失时启动报错）。"""
    from app.db.models import (
        AutomationRegressionAlert,
        AutomationRegressionData,
        AutomationRegressionEnvironment,
        AutomationRegressionImport,
        AutomationRegressionReport,
        AutomationRegressionSchedule,
        AutomationRegressionTask,
        AutomationRegressionTaskItem,
        AutomationRegressionWorkerState,
    )

    for table_model in (
        AutomationRegressionEnvironment,
        AutomationRegressionData,
        AutomationRegressionImport,
        AutomationRegressionTask,
        AutomationRegressionTaskItem,
        AutomationRegressionReport,
        AutomationRegressionWorkerState,
        AutomationRegressionSchedule,
        AutomationRegressionAlert,
    ):
        table = table_model.__table__
        await conn.run_sync(table.create, checkfirst=True)


_TASK_NEW_COLUMNS: dict[str, str] = {
    "total_count": "INTEGER DEFAULT 0",
    "pending_count": "INTEGER DEFAULT 0",
    "running_count": "INTEGER DEFAULT 0",
    "passed_count": "INTEGER DEFAULT 0",
    "failed_count": "INTEGER DEFAULT 0",
    "skipped_count": "INTEGER DEFAULT 0",
    "progress": "INTEGER DEFAULT 0",
    "cancel_requested": "BOOLEAN DEFAULT 0",
    "worker_id": "VARCHAR(64) DEFAULT ''",
    "lease_expires_at": "DATETIME",
    "heartbeat_at": "DATETIME",
    "source_task_id": "INTEGER",
    "execution_no": "VARCHAR(32) DEFAULT ''",
    "started_at": "DATETIME",
    "finished_at": "DATETIME",
}
_ITEM_NEW_COLUMNS: dict[str, str] = {
    "error_type": "VARCHAR(24) DEFAULT ''",
    "debug_status": "VARCHAR(20) DEFAULT ''",
    "debug_error_type": "VARCHAR(24) DEFAULT ''",
    "debug_error_message": "TEXT",
    "debug_result_data": "JSON",
    "debug_started_at": "DATETIME",
    "debugged_at": "DATETIME",
    "debug_duration_ms": "INTEGER DEFAULT 0",
    "attempt_no": "INTEGER DEFAULT 0",
    "max_attempts": "INTEGER DEFAULT 1",
    "started_at": "DATETIME",
    "finished_at": "DATETIME",
    "duration_ms": "INTEGER DEFAULT 0",
}


async def _ensure_index(conn, table_name: str, index_name: str, columns: str) -> None:
    """Create a non-unique index for existing regression databases."""
    if index_name in await _table_index_names(conn, table_name):
        return
    await conn.execute(
        text(f"CREATE INDEX {index_name} ON {table_name} ({columns})")
    )


async def _ensure_regression_indexes(conn) -> None:
    indexes = (
        ("automation_regression_data", "ix_regression_data_project_environment_id", "project_id, environment_id, id"),
        ("automation_regression_data", "ix_regression_data_project_enabled_id", "project_id, is_enabled, id"),
        ("automation_regression_tasks", "ix_regression_tasks_project_status_id", "project_id, status, id"),
        ("automation_regression_tasks", "ix_regression_tasks_project_environment_id", "project_id, environment_id, id"),
        ("automation_regression_task_items", "ix_regression_task_items_task_status_id", "task_id, status, id"),
        ("automation_regression_reports", "ix_regression_reports_project_status_id", "project_id, status, id"),
        ("automation_regression_reports", "ix_regression_reports_task_status_id", "task_id, status, id"),
    )
    for table_name, index_name, columns in indexes:
        await _ensure_index(conn, table_name, index_name, columns)

async def _ensure_regression_task_columns(conn) -> None:
    """幂等补回归任务 / 明细的 Phase 2 列（create_all 不对既有表加列的兜底）。"""
    dialect = _dialect_name(conn)

    async def existing_columns(table: str) -> set[str]:
        if dialect == "sqlite":
            rows = await conn.run_sync(
                lambda sync_conn: sync_conn.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()
            )
            return {str(row[1]) for row in rows}
        if dialect == "mysql":
            rows = await conn.run_sync(
                lambda sync_conn: sync_conn.exec_driver_sql(f"SHOW COLUMNS FROM {table}").fetchall()
            )
            return {str(row[0]) for row in rows}
        return set()

    async def add_columns(table: str, columns: dict[str, str]) -> None:
        current = await existing_columns(table)
        for name, definition in columns.items():
            if name in current:
                continue
            sql = f"ALTER TABLE {table} ADD COLUMN {name} {definition}"
            await conn.run_sync(
                lambda sync_conn, statement=sql: sync_conn.exec_driver_sql(statement)
            )

    await add_columns("automation_regression_tasks", _TASK_NEW_COLUMNS)
    await add_columns("automation_regression_task_items", _ITEM_NEW_COLUMNS)


async def _drop_regression_business_type(conn) -> None:
    """幂等删除 automation_regression_data.business_type（该字段已废弃）。

    它原本是「接口端点」选择，但 schema 白名单只剩 openapi/空、前端也不再展示，
    存量值 internal_api 只是「数据从内网面板导入」的痕迹，却一度被当成链路路由
    依据，把 openapi 对话流判成「不生成执行项」。路由已改为只看 data_type +
    verification_method，该列不再有任何消费者。

    删列失败（老版本 SQLite / 无 ALTER 权限）时只清值、保留列，不影响启动。
    整体 best-effort，不阻断启动。
    """
    dialect = _dialect_name(conn)
    table = "automation_regression_data"
    try:
        if dialect == "sqlite":
            rows = await conn.run_sync(
                lambda sync_conn: sync_conn.exec_driver_sql(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            )
            columns = {str(row[1]) for row in rows}
        elif dialect == "mysql":
            rows = await conn.run_sync(
                lambda sync_conn: sync_conn.exec_driver_sql(
                    f"SHOW COLUMNS FROM {table}"
                ).fetchall()
            )
            columns = {str(row[0]) for row in rows}
        else:
            return
        if "business_type" not in columns:
            return

        await conn.run_sync(
            lambda sync_conn: sync_conn.exec_driver_sql(
                f"ALTER TABLE {table} DROP COLUMN business_type"
            )
        )
        logger.info("已删除废弃列 %s.business_type", table)
    except Exception as exc:  # noqa: BLE001 — 迁移失败不能阻断启动
        logger.warning("删除 %s.business_type 失败，改为清空保留列: %s", table, exc)
        try:
            await conn.run_sync(
                lambda sync_conn: sync_conn.exec_driver_sql(
                    f"UPDATE {table} SET business_type = '' "
                    "WHERE business_type IS NOT NULL AND business_type != ''"
                )
            )
        except Exception:  # noqa: BLE001
            logger.warning("清空 %s.business_type 也失败，跳过", table)


async def _ensure_api_contract_columns(conn) -> None:
    """幂等补 api_contract_operations 的元平台来源列（create_all 不对既有表加列的兜底）。"""
    dialect = _dialect_name(conn)
    if dialect == "sqlite":
        rows = (await conn.execute(text("PRAGMA table_info(api_contract_operations)"))).fetchall()
        columns = {row[1] for row in rows}
    elif dialect == "mysql":
        rows = (await conn.execute(text("SHOW COLUMNS FROM api_contract_operations"))).fetchall()
        columns = {row[0] for row in rows}
    else:
        return
    for name, column_type in [
        ("source_project_id", "INTEGER NULL"),
        ("source_operation_id", "INTEGER NULL"),
    ]:
        if name not in columns:
            await conn.execute(
                text(f"ALTER TABLE api_contract_operations ADD COLUMN {name} {column_type}")
            )


async def _ensure_apicenter_env_varset(conn) -> None:
    """幂等补 ac_environments.variable_set_id 列（环境→鉴权变量集关联）。

    既有库在引入“环境绑定鉴权变量集”之前创建，会缺该列，导致读取/写入 500。
    启动期检测列是否存在，缺则 ALTER ADD（nullable，与 model 一致）。
    """
    dialect = _dialect_name(conn)
    if dialect == "sqlite":
        rows = (await conn.execute(text("PRAGMA table_info(ac_environments)"))).fetchall()
        columns = {row[1] for row in rows}
    elif dialect == "mysql":
        rows = (await conn.execute(text("SHOW COLUMNS FROM ac_environments"))).fetchall()
        columns = {row[0] for row in rows}
    else:
        return
    if "variable_set_id" not in columns:
        if dialect == "sqlite":
            await conn.execute(text("ALTER TABLE ac_environments ADD COLUMN variable_set_id INTEGER"))
        else:
            await conn.execute(text("ALTER TABLE ac_environments ADD COLUMN variable_set_id INTEGER NULL"))


async def _ensure_apicenter_step_files(conn) -> None:
    """幂等补 ac_scenario_steps.files 列（步骤文件上传部件）。"""
    dialect = _dialect_name(conn)
    if dialect == "sqlite":
        rows = (await conn.execute(text("PRAGMA table_info(ac_scenario_steps)"))).fetchall()
        columns = {row[1] for row in rows}
    elif dialect == "mysql":
        rows = (await conn.execute(text("SHOW COLUMNS FROM ac_scenario_steps"))).fetchall()
        columns = {row[0] for row in rows}
    else:
        return
    if "files" not in columns:
        if dialect == "sqlite":
            await conn.execute(text("ALTER TABLE ac_scenario_steps ADD COLUMN files JSON"))
        else:
            await conn.execute(text("ALTER TABLE ac_scenario_steps ADD COLUMN files JSON NULL"))


async def _ensure_apicenter_fixture_blob(conn) -> None:
    """把 ac_fixtures.data 提升为 LONGBLOB（原为 BLOB，>64KB 文件会被截断）。"""
    if _dialect_name(conn) != "mysql":
        return
    try:
        row = (await conn.execute(text(
            "SELECT DATA_TYPE FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='ac_fixtures' AND COLUMN_NAME='data'"
        ))).fetchone()
        if row and str(row[0]).lower() in ("blob", "tinyblob", "mediumblob"):
            await conn.execute(text("ALTER TABLE ac_fixtures MODIFY COLUMN data LONGBLOB NULL"))
    except Exception:  # noqa: BLE001 - 启动期兜底不应阻断服务
        pass


async def init_db() -> None:
    """Create tables if they don't exist (idempotent, preserves data).

    另对既有库幂等补 appkey_encrypted 列（create_all 不对既有表加列的兜底）。
    """
    is_sqlite = _is_sqlite_engine(engine)
    is_mysql = _is_mysql_engine(engine)
    if is_sqlite:
        ensure_db_parent_dir(settings.database_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if is_sqlite:
            await _ensure_model_configs_appkey(conn)
            await _ensure_projects_enhanced_columns(conn)
            await _ensure_requirements_table(conn)
            await _ensure_requirements_extra_columns(conn)
            await _ensure_pipeline_runs_requirement_id(conn)
            await _ensure_workflow_node_runs_message_column(conn)
            await _ensure_run_stages_table(conn)
            await _ensure_pipelines_type_column(conn)
            await _ensure_pipelines_description_column(conn)
            await _ensure_teamcycle_project_columns(conn)
            await _ensure_project_git_columns(conn)
            await _ensure_teamcycle_requirement_columns(conn)
            await _ensure_user_git_credentials_table(conn)
            await _ensure_requirement_chat_messages_table(conn)
            await _ensure_automation_api_columns(conn)
            await _normalize_api_request_data(conn)
            await _ensure_automation_ui_import_columns(conn)
            await _ensure_automation_ui_columns(conn)
            await _ensure_regression_tables(conn)
            await _ensure_regression_task_columns(conn)
            await _drop_regression_business_type(conn)
            await _ensure_regression_indexes(conn)
            await _ensure_api_contract_columns(conn)
            await _ensure_apicenter_env_varset(conn)
            await _ensure_apicenter_step_files(conn)
            await _ensure_apicenter_fixture_blob(conn)
        elif is_mysql:
            await _ensure_requirements_extra_columns(conn)
            await _ensure_pipeline_runs_requirement_id(conn)
            await _ensure_workflow_node_runs_message_column(conn)
            await _ensure_teamcycle_project_columns(conn)
            await _ensure_project_git_columns(conn)
            await _ensure_teamcycle_requirement_columns(conn)
            await _ensure_user_git_credentials_table(conn)
            await _ensure_requirement_chat_messages_table(conn)
            await _ensure_automation_api_columns(conn)
            await _normalize_api_request_data(conn)
            await _ensure_automation_ui_import_columns(conn)
            await _ensure_automation_ui_columns(conn)
            await _ensure_regression_tables(conn)
            await _ensure_regression_task_columns(conn)
            await _drop_regression_business_type(conn)
            await _ensure_regression_indexes(conn)
            await _ensure_api_contract_columns(conn)
            await _ensure_apicenter_env_varset(conn)
            await _ensure_apicenter_step_files(conn)
            await _ensure_apicenter_fixture_blob(conn)


async def get_session() -> AsyncSession:
    async with SessionLocal() as session:
        yield session
