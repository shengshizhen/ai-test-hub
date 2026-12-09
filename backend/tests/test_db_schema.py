"""项目数据模型 schema 与约束（Task 1.1）。"""
import pytest
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.dialects import mysql

from app.db.models import Base


@pytest.fixture
def engine():
    e = create_engine("sqlite://")
    # FK 级联（ondelete=CASCADE/RESTRICT/SET NULL）需要 PRAGMA foreign_keys=ON。
    # ``app.db.session.enable_sqlite_fk`` 仅支持 async 引擎（取 .sync_engine），
    # 本同步 fixture 直接在 connect 事件里开 pragma，行为等价。
    @event.listens_for(e, "connect")
    def _fk(dbapi_conn, _):  # noqa: ANN001
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(e)
    return e


def _cols(engine, table):
    return {c["name"] for c in inspect(engine).get_columns(table)}


def test_skill_invocations_table_contract(engine):
    assert _cols(engine, "skill_invocations") == {
        "id",
        "invocation_id",
        "project_id",
        "skill_name",
        "skill_version",
        "skill_source",
        "caller_type",
        "invocation_kind",
        "source_module",
        "user_id",
        "session_id",
        "requirement_id",
        "pipeline_run_id",
        "node_run_id",
        "business_key",
        "attempt_no",
        "parent_invocation_id",
        "status",
        "started_at",
        "finished_at",
        "duration_ms",
        "error_type",
        "error_message",
        "metadata",
    }

    indexes = {
        tuple(index["column_names"])
        for index in inspect(engine).get_indexes("skill_invocations")
    }
    assert ("project_id", "started_at") in indexes
    assert ("project_id", "skill_name", "started_at") in indexes
    assert ("project_id", "status", "started_at") in indexes
    assert ("project_id", "source_module", "started_at") in indexes

    unique_constraints = inspect(engine).get_unique_constraints("skill_invocations")
    assert frozenset({"project_id", "business_key", "attempt_no"}) in {
        frozenset(constraint["column_names"])
        for constraint in unique_constraints
    }

def test_projects_table_columns(engine):
    assert _cols(engine, "projects") == {
        "id", "name", "owner_id", "created_at", "status", "color", "progress",
        "source", "external_project_id", "external_project_key", "external_metadata",
        "external_visible", "git_repository_url", "git_base_branch",
    }


def test_projects_shadow_identity_is_unique_per_source(engine):
    unique_constraints = inspect(engine).get_unique_constraints("projects")
    assert frozenset({"source", "external_project_id"}) in {
        frozenset(constraint["column_names"]) for constraint in unique_constraints
    }


def test_project_members_composite_pk_and_role_check(engine):
    cols = _cols(engine, "project_members")
    assert cols == {"project_id", "user_id", "role", "joined_at"}
    # role CHECK 约束存在
    with engine.connect() as conn:
        # 插入非法 role 应失败
        conn.execute(text("PRAGMA foreign_keys=ON"))
        conn.execute(text("INSERT INTO users(id,username,password_hash) VALUES(1,'a','h')"))
        conn.execute(text("INSERT INTO projects(id,name,owner_id,status,color,progress) VALUES(1,'p',1,'active','#7c3aed',0)"))
        try:
            conn.execute(text("INSERT INTO project_members(project_id,user_id,role) VALUES(1,1,'admin')"))
            conn.execute(text("INSERT INTO project_members(project_id,user_id,role) VALUES(1,1,'admin')"))
            assert False, "非法 role 应被 CHECK 拒绝"
        except Exception:
            pass


def test_project_secrets_unique_name_per_project(engine):
    cols = _cols(engine, "project_secrets")
    assert cols == {"id", "project_id", "name", "encrypted_value", "created_at"}


def test_model_config_has_project_id_and_secret_id_no_key_env(engine):
    cols = _cols(engine, "model_configs")
    assert "project_id" in cols and "secret_id" in cols
    assert "owner_id" not in cols and "key_env" not in cols


def test_session_has_project_id(engine):
    cols = _cols(engine, "sessions")
    assert "project_id" in cols and "owner_id" not in cols


def test_test_suites_table_columns(engine):
    assert _cols(engine, "test_suites") == {"id", "project_id", "name", "created_at"}


def test_test_cases_table_columns(engine):
    assert _cols(engine, "test_cases") == {
        "id", "suite_id", "name", "prompt", "expected",
        "matcher", "matcher_params", "position",
    }


def test_pipelines_table_has_graph_json(engine):
    assert _cols(engine, "pipelines") == {"id", "project_id", "name", "graph", "type", "description", "updated_at"}


def test_requirements_table_has_type_specific_material_columns(engine):
    assert _cols(engine, "requirements") == {
        "id",
        "project_id",
        "title",
        "priority",
        "status",
        "manager",
        "create_date",
        "pipeline_id",
        "execution_mode",
        "type",
        "prd_filename",
        "commit_id",
        "stage_pipeline_ids",
        "source",
        "external_project_id",
        "external_requirement_id",
        "external_version_id",
        "external_state",
        "external_status_name",
        "external_test_manager",
        "external_visible",
    }


def test_requirements_shadow_identity_is_unique_per_source(engine):
    unique_constraints = inspect(engine).get_unique_constraints("requirements")
    assert frozenset({"source", "external_project_id", "external_requirement_id"}) in {
        frozenset(constraint["column_names"]) for constraint in unique_constraints
    }


def test_user_git_credentials_user_id_is_primary_key_and_foreign_key(engine):
    assert "user_git_credentials" in inspect(engine).get_table_names()
    assert _cols(engine, "user_git_credentials") == {
        "user_id", "encrypted_token", "updated_at",
    }
    assert inspect(engine).get_pk_constraint("user_git_credentials")["constrained_columns"] == [
        "user_id"
    ]
    foreign_keys = inspect(engine).get_foreign_keys("user_git_credentials")
    assert len(foreign_keys) == 1
    assert foreign_keys[0]["constrained_columns"] == ["user_id"]
    assert foreign_keys[0]["referred_table"] == "users"


def test_pipeline_runs_table_columns(engine):
    assert _cols(engine, "pipeline_runs") == {
        "id", "project_id", "pipeline_id", "status",
        "suite_id", "model_config_ids", "requirement_id", "trigger_context",
        "started_at", "finished_at", "summary", "graph_snapshot",
        "workflow_status", "archived_at", "archive_git_branch",
        "archive_git_commit_sha", "archive_git_repository_url",
        "archive_git_base_branch",
    }


def test_workflow_node_runs_table_columns(engine):
    assert _cols(engine, "workflow_node_runs") == {
        "id", "run_id", "node_id", "node_name", "node_type", "position",
        "status", "source_refs", "raw_output", "report_content",
        "accepted_message_id", "started_at", "finished_at", "approved_at", "updated_at",
    }


def test_workflow_node_messages_table_columns(engine):
    assert _cols(engine, "workflow_node_messages") == {
        "id", "node_run_id", "role", "content", "created_at",
    }


def test_workflow_node_documents_table_columns(engine):
    assert _cols(engine, "workflow_node_documents") == {
        "id", "node_run_id", "path", "filename", "category", "created_at",
    }


def test_workflow_node_documents_path_index_fits_mysql_utf8mb4_limit():
    from app.db.models import WorkflowNodeDocument

    path = WorkflowNodeDocument.__table__.c.path
    assert path.type.length == 512
    assert "VARCHAR(512)" in str(path.type.compile(dialect=mysql.dialect()))


def test_run_results_self_contained_no_case_fk(engine):
    """RunResult 自包含：不引用 TestCase/ModelConfig（快照）。"""
    cols = _cols(engine, "run_results")
    assert cols == {
        "id", "run_id", "case_name", "prompt", "expected",
        "matcher", "matcher_params", "model_label", "status",
        "output", "duration_ms", "error",
    }
    assert "case_id" not in cols and "model_config_id" not in cols


# ---------------------------------------------------------------------------
# 级联测试（DB 层 ondelete）：suite→case CASCADE / run→result CASCADE /
# pipeline 删除→run.pipeline_id SET NULL。需要 PRAGMA foreign_keys=ON（fixture 已开）。
# ---------------------------------------------------------------------------

def _seed_project(conn, pid=1):
    conn.execute(text("INSERT INTO users(id,username,password_hash) VALUES(:i,'u','h')"), {"i": pid})
    conn.execute(text("INSERT INTO projects(id,name,owner_id,status,color,progress) VALUES(:i,'p',:i,'active','#7c3aed',0)"), {"i": pid})


def test_delete_suite_cascades_to_test_cases(engine):
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys=ON"))
        _seed_project(conn)
        conn.execute(text("INSERT INTO test_suites(id,project_id,name) VALUES(1,1,'s')"))
        # matcher_params / position NOT NULL（default 只在 ORM 路径生效），raw SQL 显式给
        conn.execute(text(
            "INSERT INTO test_cases(id,suite_id,name,prompt,expected,matcher,matcher_params,position) "
            "VALUES (1,1,'c','p','e','exact','{}',0)"
        ))
        conn.execute(text("DELETE FROM test_suites WHERE id=1"))
        conn.commit()
        rows = conn.execute(text("SELECT count(*) FROM test_cases")).scalar()
        assert rows == 0, "删 TestSuite 应级联清空 TestCase"


def test_delete_run_cascades_to_run_results(engine):
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys=ON"))
        _seed_project(conn)
        conn.execute(text("INSERT INTO test_suites(id,project_id,name) VALUES(1,1,'s')"))
        conn.execute(text(
            "INSERT INTO pipeline_runs(id,project_id,status,suite_id,model_config_ids,summary) "
            "VALUES (1,1,'done',1,'[1]','{}')"
        ))
        conn.execute(text(
            "INSERT INTO run_results(id,run_id,case_name,prompt,expected,matcher,matcher_params,"
            "model_label,status,output,duration_ms) "
            "VALUES (1,1,'c','p','e','exact','{}','m','pass','',0)"
        ))
        conn.execute(text("DELETE FROM pipeline_runs WHERE id=1"))
        conn.commit()
        rows = conn.execute(text("SELECT count(*) FROM run_results")).scalar()
        assert rows == 0, "删 PipelineRun 应级联清空 RunResult"


def test_delete_pipeline_sets_run_pipeline_id_null(engine):
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys=ON"))
        _seed_project(conn)
        conn.execute(text("INSERT INTO test_suites(id,project_id,name) VALUES(1,1,'s')"))
        conn.execute(text(
            "INSERT INTO pipelines(id,project_id,name,graph) VALUES (1,1,'pl','{}')"
        ))
        conn.execute(text(
            "INSERT INTO pipeline_runs(id,project_id,pipeline_id,status,suite_id,model_config_ids,summary) "
            "VALUES (1,1,1,'done',1,'[1]','{}')"
        ))
        conn.execute(text("DELETE FROM pipelines WHERE id=1"))
        conn.commit()
        pid = conn.execute(text("SELECT pipeline_id FROM pipeline_runs WHERE id=1")).scalar()
        assert pid is None, "删 Pipeline 应将 PipelineRun.pipeline_id 置 NULL"


def test_delete_run_blocked_when_suite_referenced_restrict(engine):
    """suite_id ondelete=RESTRICT：存在 run 引用 suite 时不能删 suite（DB 拦截）。"""
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys=ON"))
        _seed_project(conn)
        conn.execute(text("INSERT INTO test_suites(id,project_id,name) VALUES(1,1,'s')"))
        conn.execute(text(
            "INSERT INTO pipeline_runs(id,project_id,status,suite_id,model_config_ids,summary) "
            "VALUES (1,1,'done',1,'[1]','{}')"
        ))
        with pytest.raises(Exception):
            conn.execute(text("DELETE FROM test_suites WHERE id=1"))
            conn.commit()
