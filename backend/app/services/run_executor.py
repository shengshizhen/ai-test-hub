"""横评 run 执行器：异步矩阵扇出 + 逐格 error 隔离 + 通过率汇总。

后台协程 ``execute_run`` 由 router（Task 3.2）经 ``asyncio.create_task`` 派发：
建 PipelineRun(pending) → 立即返回 run_id；本协程置 running → 对每个
(case, model_config) 单元格并发执行 provider.complete + evaluator.judge →
写每格 RunResult + 算 summary → 置 done。

硬约束（Design Doc §5、test-evaluation spec「横评 run 执行」scenario）：

  1. **逐格 error 隔离**：每格独立 try/except——provider 报错（ProviderError）、
     judge 判定 error、任何意外都只把**该格**置 error + 记录文本，绝不波及其他
     格或中断整个 run。这是并发正确性的关键不变量。
  2. **全局并发上限** ``asyncio.Semaphore(4)``：限制对 provider 的并发压力。
  3. **通过率分母含 error**：``pass_rate = pass / (pass + fail + error)``——
     error 视为未通过计入分母（已确认决策）。
  4. **防跨项目**：model_config 经 ``get_config(cid, project_id)`` project 作用域
     过滤，他项目 config_id 直接被跳过。
  5. **独立 DB session**：后台协程脱离请求 session，自己开 ``SessionLocal``。
  6. **YAGNI**：不做取消、超时、重试、僵尸 run 恢复（原型 DB wipe）。

api_key 经 provider.complete 内部内存解密喂 SDK；本模块不直接碰密钥。
"""
from __future__ import annotations

import asyncio
import time

from app.db.models import ModelConfig, RunResult
from app.services import model_repository as model_repo
from app.services import run_repository as run_repo
from app.services import suite_repository as suite_repo
from app.services.evaluator import judge
from app.services.provider import ProviderError, get_client


def _session_factory():
    """延迟取 ``app.db.session.SessionLocal``。

    必须延迟：conftest 经 ``monkeypatch.setattr(db_session, "SessionLocal", ...)``
    替换的是 ``app.db.session`` 模块属性；若在模块顶部 ``from app.db.session import
    SessionLocal`` 会绑定到导入期的旧对象（生产 engine），测试替换无法生效——
    后台协程将写入生产库而非测试临时库。每次开 session 时现取模块属性即可拿到最新值。
    """
    from app.db.session import SessionLocal
    return SessionLocal

# 全局并发上限（横评对所有 run 共享——单进程内任意时刻最多 4 格在飞）。
# 模块级单例：跨多次 execute_run 复用，避免每个 run 各自起 4 并发导致整体超压。
_SEMAPHORE = asyncio.Semaphore(4)


async def execute_run(
    run_id: int,
    project_id: int,
    suite_id: int,
    model_config_ids: list[int],
    default_matcher: str | None = None,
) -> None:
    """后台执行横评 run。逐格隔离 error，run 完成算 summary。

    流程：
      1. 取 suite + cases；解析 model_config_ids → ModelConfig 列表（project 过滤）。
      2. 置 status=running。
      3. 对每个 (case, cfg) 单元格建 ``run_cell`` 任务，``asyncio.gather(return_exceptions=True)``
         并发执行（每格独立 try/except）。
      4. 写每格 RunResult + 算 summary，置 status=done + finished_at。

    单元格 (case, model_config)：
      - ``async with _SEMAPHORE``（全局并发上限 4）
      - 计时（perf_counter）
      - ``provider.get_client(cfg).complete([{role:user, content:prompt}], max_tokens=1024)``
      - ``evaluator.judge(matcher, output, expected, params) → status``
      - 整格 try/except：ProviderError / judge error / 任何意外 → 该格 status=error + 文本

    case.matcher 优先；为空时回退 default_matcher；都无则回退 "exact"。
    """
    # ---- 阶段 1：取 suite/cases/configs，置 running（独立 session）----
    SessionLocal = _session_factory()
    async with SessionLocal() as db:
        suite = await suite_repo.get_suite(db, suite_id, project_id)
        if suite is None:
            # suite 不属当前 project（或被删）→ 无可执行格，直接收尾空 summary
            await run_repo.mark_done(db, run_id, _empty_summary())
            return
        cases = await suite_repo.list_cases(db, suite.id)
        # 解析 model_config_ids 为 ModelConfig 列表；get_config 自带 project 作用域过滤，
        # 他项目 / 已删的 config_id 返 None 被跳过——防跨项目引用。
        cfgs: list[ModelConfig] = []
        for cid in model_config_ids:
            cfg = await model_repo.get_config(db, cid, project_id)
            if cfg is not None:
                cfgs.append(cfg)
        # 快照用例字段：RunResult 自包含，抗 run 期间用例被删/改导致报告残缺。
        # matcher 解析：case.matcher 优先 → default_matcher → "exact" 兜底。
        case_snapshots = [
            (
                c.name,
                c.prompt,
                c.expected,
                (c.matcher or default_matcher or "exact"),
                (c.matcher_params or {}),
            )
            for c in cases
        ]
        await run_repo.mark_running(db, run_id)

    # cfgs 为空或 cases 为空 → 无单元格，直接收尾（避免 gather 空列表后仍走汇总路径，
    # 虽然空列表 gather 合法，但显式短路更清晰）
    if not case_snapshots or not cfgs:
        async with _session_factory()() as db:
            await run_repo.add_results(db, run_id, [])
            await run_repo.mark_done(db, run_id, _empty_summary())
        return

    # ---- 阶段 2：并发执行所有单元格 ----
    tasks = [
        _run_cell(run_id, name, prompt, expected, matcher, params, cfg)
        for (name, prompt, expected, matcher, params) in case_snapshots
        for cfg in cfgs
    ]
    raw = await asyncio.gather(*tasks, return_exceptions=True)

    # _run_cell 已 try 全覆盖，理论上永不向外抛；此处兜底过滤异常对象，
    # 保证汇总/写库不被任何意外格子污染（防御性，命中即丢弃该格数据）。
    results: list[RunResult] = [r for r in raw if isinstance(r, RunResult)]

    # ---- 阶段 3：写结果 + summary + 收尾（独立 session）----
    summary = _summarize(results)
    async with _session_factory()() as db:
        await run_repo.add_results(db, run_id, results)
        await run_repo.mark_done(db, run_id, summary)


async def _run_cell(
    run_id: int,
    name: str,
    prompt: str,
    expected: str,
    matcher: str,
    params: dict,
    cfg: ModelConfig,
) -> RunResult:
    """执行单个 (case, model_config) 单元格。**永不向外抛**——任何异常转该格 error。

    并发受全局 ``_SEMAPHORE`` 节流；计时覆盖 complete + judge 两段。provider 报错
    （ProviderError）、judge 返 error、其他意外都隔离在本格，不影响其他格或 run。
    """
    async with _SEMAPHORE:
        t0 = time.perf_counter()
        try:
            client = get_client(cfg)
            output = await client.complete(
                [{"role": "user", "content": prompt}], max_tokens=1024
            )
            status, detail = judge(matcher, output, expected, params)
            duration_ms = int((time.perf_counter() - t0) * 1000)
            # judge 返 error 时把 detail 落 error 字段，便于排障；pass/fail 不带 error
            return _make_result(
                run_id, name, prompt, expected, matcher, params,
                cfg.model, status, output, duration_ms,
                None if status != "error" else detail,
            )
        except ProviderError as e:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            return _make_result(
                run_id, name, prompt, expected, matcher, params,
                cfg.model, "error", "", duration_ms, str(e),
            )
        except Exception as e:  # noqa: BLE001 — 逐格兜底：任何意外转 error，run 不中断
            duration_ms = int((time.perf_counter() - t0) * 1000)
            return _make_result(
                run_id, name, prompt, expected, matcher, params,
                cfg.model, "error", "", duration_ms, f"未知错误: {e}",
            )


def _make_result(
    run_id: int,
    name: str,
    prompt: str,
    expected: str,
    matcher: str,
    params: dict,
    model_label: str,
    status: str,
    output: str,
    duration_ms: int,
    error: str | None,
) -> RunResult:
    """构造自包含 RunResult 快照（不设 run_id 由 add_results 统一兜底，此处仍写入）。"""
    return RunResult(
        run_id=run_id,
        case_name=name,
        prompt=prompt,
        expected=expected,
        matcher=matcher,
        matcher_params=params,
        model_label=model_label,
        status=status,
        output=output,
        duration_ms=duration_ms,
        error=error,
    )


def _summarize(results: list[RunResult]) -> dict:
    """按 model_label 分组算通过率；``pass_rate = pass / (pass+fail+error)``（error 计分母）。

    分母为 0（该模型无任何格）→ pass_rate=0.0，避免除零。totals 汇总全部模型。
    """
    per_model: dict[str, dict] = {}
    totals = {"pass": 0, "fail": 0, "error": 0, "total": 0}

    for r in results:
        bucket = per_model.setdefault(
            r.model_label, {"pass": 0, "fail": 0, "error": 0, "total": 0}
        )
        if r.status in bucket:
            bucket[r.status] += 1
        bucket["total"] += 1
        if r.status in totals:
            totals[r.status] += 1
        totals["total"] += 1

    for bucket in per_model.values():
        denom = bucket["pass"] + bucket["fail"] + bucket["error"]
        bucket["pass_rate"] = bucket["pass"] / denom if denom else 0.0

    denom = totals["pass"] + totals["fail"] + totals["error"]
    totals["pass_rate"] = totals["pass"] / denom if denom else 0.0

    return {"per_model": per_model, "totals": totals}


def _empty_summary() -> dict:
    """空 run（无 suite / 无 config / 无 case）的占位 summary。"""
    return {
        "per_model": {},
        "totals": {"pass": 0, "fail": 0, "error": 0, "total": 0, "pass_rate": 0.0},
    }
