import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useProject } from "../context/ProjectContext.jsx";
import { api } from "../api.js";
import { useToast } from "../components/Toast.jsx";
import StatsCard from "../components/StatsCard.jsx";

const STATUS_LABELS = {
  started: "执行中",
  succeeded: "成功",
  failed: "失败",
  cancelled: "取消",
};
const CALLER_LABELS = { user: "用户", system: "系统" };
const KIND_LABELS = {
  explicit: "显式",
  automatic: "自动",
  workflow: "工作流",
  internal: "内部",
};
const SOURCE_MODULES = [
  "chat",
  "requirement_chat",
  "pipeline",
  "requirement_workflow",
  "har_import",
  "api_automation",
  "ui_automation",
];
const SUMMARY_METADATA_KEYS = [
  "summary",
  "input_count",
  "output_count",
  "result_count",
  "artifact_id",
  "artifact_ids",
  "file_name",
  "file_names",
];

const SENSITIVE_METADATA_KEY = /authorization|cookie|api[_-]?key|token|secret|password|credential/i;
const METADATA_MAX_DEPTH = 4;
const METADATA_MAX_ITEMS = 32;
const METADATA_MAX_STRING_LENGTH = 256;

// 统一的筛选对象：数组字段为空时省略，range 展开为 started_from/started_to。
const EMPTY_FILTERS = {
  project_ids: [],
  range: { from: "", to: "" },
  skill_names: [],
  caller_types: [],
  invocation_kinds: [],
  source_modules: [],
  statuses: [],
  user_ids: [],
};

const METRIC_ICONS = {
  total: (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M4 19V5 M4 19h16 M8 15l4-5 3 3 5-7" /></svg>
  ),
  rate: (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 2a10 10 0 100 20 10 10 0 000-20z M12 6v6l4 2" /></svg>
  ),
  failure: (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M6 6l12 12 M18 6L6 18" /></svg>
  ),
  duration: (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 8v4l3 2 M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
  ),
  active: (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" /></svg>
  ),
};

function skillSourceLabel(source) {
  return (
    {
      project: "项目",
      global: "全局",
      automation: "自动化",
      system: "系统",
    }[source] || source
  );
}

export default function SkillUsagePage() {
  const { projects } = useProject();
  const toast = useToast();

  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [range, setRange] = useState({ from: "", to: "" });
  const [summary, setSummary] = useState(null);
  const [trend, setTrend] = useState([]);
  const [skillRanking, setSkillRanking] = useState([]);
  const [projectRanking, setProjectRanking] = useState([]);
  const [stages, setStages] = useState({ summary: true, charts: true });
  const [detail, setDetail] = useState(null);
  const [detailTab, setDetailTab] = useState("basic");
  const dashboardAbortRef = useRef(null);
  const detailAbortRef = useRef(null);

  const queryFilters = useMemo(
    () => ({ ...filters, range }),
    [filters, range],
  );

  const refresh = useCallback(async () => {
    dashboardAbortRef.current?.abort();
    detailAbortRef.current?.abort();
    const controller = new AbortController();
    dashboardAbortRef.current = controller;
    const signal = controller.signal;

    setStages({ summary: true, charts: true });
    try {
      const summaryResult = await api.getSkillUsageSummary(queryFilters, { signal });
      if (signal.aborted) return;
      setSummary(summaryResult);
      setStages((s) => ({ ...s, summary: false }));

      const [trendResult, skillResult, projectResult] = await Promise.all([
        api.getSkillUsageTrend(queryFilters, { signal }),
        api.getSkillUsageSkillRanking(queryFilters, { signal }),
        api.getSkillUsageProjectRanking(queryFilters, { signal }),
      ]);
      if (signal.aborted) return;
      setTrend(trendResult);
      setSkillRanking(skillResult);
      setProjectRanking(projectResult);
      setStages((s) => ({ ...s, charts: false }));
    } catch (error) {
      if (error.name === "AbortError") return;
      toast.show(error.message || "加载失败，请稍后重试");
      setStages({ summary: false, charts: false });
    }
  }, [queryFilters, toast]);

  useEffect(() => {
    refresh();
    return () => {
      dashboardAbortRef.current?.abort();
      detailAbortRef.current?.abort();
    };
  }, [refresh]);

  function applyFilters(nextFilters, nextRange = range) {
    setFilters(nextFilters);
    setRange(nextRange);
  }

  function handleProjectFilter(projectId) {
    applyFilters({
      ...filters,
      project_ids: projectId === "" ? [] : [Number(projectId)],
    });
  }

  function handleSourceModuleFilter(sourceModule) {
    applyFilters({
      ...filters,
      source_modules: sourceModule === "" ? [] : [sourceModule],
    });
  }

  function handleSkillFilter(skillName) {
    applyFilters({ ...filters, skill_names: skillName ? [skillName] : [] });
  }

  async function openDetail(invocationId) {
    detailAbortRef.current?.abort();
    const controller = new AbortController();
    detailAbortRef.current = controller;
    try {
      const result = await api.getSkillInvocation(
        invocationId,
        queryFilters,
        { signal: controller.signal },
      );
      if (controller.signal.aborted) return;
      setDetail(result);
      setDetailTab("basic");
    } catch (error) {
      if (error.name === "AbortError") return;
      toast.show(error.message || "详情加载失败");
    }
  }

  const exportUrl = api.skillUsageExportUrl(queryFilters);

  return (
    <div className="page skill-usage-page">
      <div className="page-heading">
        <h2>Skills 调用统计</h2>
        <a className="btn" href={exportUrl} download="skill-usage.csv">
          导出 CSV
        </a>
      </div>

      <section className="card skill-usage-filter-card" aria-label="筛选区">
        <div className="skill-usage-filter-grid skill-usage-filter-grid-compact">
          <label className="form-field">
            <span className="form-label">项目</span>
            <select
              className="form-select"
              value={filters.project_ids[0] ?? ""}
              onChange={(event) => handleProjectFilter(event.target.value)}
            >
              <option value="">全部项目</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
          </label>

          <label className="form-field">
            <span className="form-label">来源模块</span>
            <select
              className="form-select"
              value={filters.source_modules[0] ?? ""}
              onChange={(event) => handleSourceModuleFilter(event.target.value)}
            >
              <option value="">全部模块</option>
              {SOURCE_MODULES.map((sourceModule) => (
                <option key={sourceModule} value={sourceModule}>{sourceModule}</option>
              ))}
            </select>
          </label>

        </div>
      </section>

      <section className="skill-usage-summary-grid" aria-label="摘要指标">
        <StatsCard icon={METRIC_ICONS.total} value={summary?.total_invocations ?? "—"} label="总调用次数" />
        <StatsCard icon={METRIC_ICONS.rate} value={summary ? `${summary.success_rate}%` : "—"} label="成功率" />
        <StatsCard icon={METRIC_ICONS.failure} value={summary?.failure_count ?? "—"} label="失败次数" color="danger" />
        <StatsCard icon={METRIC_ICONS.duration} value={summary ? `${summary.average_duration_ms}ms` : "—"} label="平均耗时" />
        <StatsCard icon={METRIC_ICONS.active} value={summary?.active_skill_count ?? "—"} label="活跃 Skills" />
      </section>

      <div className="skill-usage-chart-rankings skill-usage-chart-rankings-equal-height">
        <section className="card skill-usage-chart-card">
          <h3>调用趋势</h3>
          {stages.charts ? (
            <p className="hint">加载中…</p>
          ) : trend.length === 0 ? (
            <p className="hint">暂无趋势数据</p>
          ) : (
            <SkillTrendChart points={trend} />
          )}
        </section>

        <section className="card skill-usage-ranking-grid" aria-label="Skills 调用排行">
          <h3>Skills 调用排行</h3>
          {stages.charts ? (
            <p className="hint">加载中…</p>
          ) : skillRanking.length === 0 ? (
            <p className="hint">暂无排行数据</p>
          ) : (
            <ul className="skill-usage-ranking-list skill-usage-ranking-list-full">
              {skillRanking.map((row) => (
                <li key={row.skill_name}>
                  <button
                    type="button"
                    className={`skill-usage-ranking-row${filters.skill_names.includes(row.skill_name) ? " active" : ""}`}
                    onClick={() => handleSkillFilter(row.skill_name)}
                    title={`${row.skill_name}：${row.total_invocations} 次，成功率 ${row.success_rate}%`}
                  >
                    <span className="skill-usage-ranking-name">{row.skill_name}</span>
                    <span className="skill-usage-ranking-count">{row.total_invocations} 次</span>
                    <span className="skill-usage-ranking-meta">成功率 {row.success_rate}% · 平均 {row.average_duration_ms}ms</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="card skill-usage-ranking-grid" aria-label="项目调用排行">
        <h3>项目调用排行</h3>
        {stages.charts ? (
          <p className="hint">加载中…</p>
        ) : projectRanking.length === 0 ? (
          <p className="hint">暂无排行数据</p>
        ) : (
          <ul className="skill-usage-project-list">
            {projectRanking.map((row) => (
              <li key={row.project_id}>
                <button
                  type="button"
                  className={`skill-usage-ranking-row${filters.project_ids.includes(row.project_id) ? " active" : ""}`}
                  onClick={() => handleProjectFilter(String(row.project_id))}
                  title={`${row.project_name}：${row.total_invocations} 次，成功率 ${row.success_rate}%`}
                >
                  <span className="skill-usage-ranking-name">{row.project_name}</span>
                  <span className="skill-usage-ranking-count">{row.total_invocations} 次</span>
                  <span className="skill-usage-ranking-meta">
                    {row.active_skill_count} 个 Skills · 成功率 {row.success_rate}% · 平均 {row.average_duration_ms}ms
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {detail && (
        <SkillUsageDrawer
          detail={detail}
          tab={detailTab}
          onTabChange={setDetailTab}
          onClose={() => {
            detailAbortRef.current?.abort();
            setDetail(null);
          }}
        />
      )}
    </div>
  );
}

function SkillTrendChart({ points }) {
  const width = 640;
  const height = 220;
  const pad = { top: 24, right: 20, bottom: 30, left: 40 };
  const totals = points.map((point) => point.total);
  const maxValue = Math.max(1, ...totals);
  const innerW = width - pad.left - pad.right;
  const innerH = height - pad.top - pad.bottom;
  const x = (index) =>
    pad.left + (points.length <= 1 ? innerW / 2 : (index * innerW) / (points.length - 1));
  const y = (value) => pad.top + innerH - (value / maxValue) * innerH;

  const line = points
    .map((point, index) => `${x(index).toFixed(1)},${y(point.total).toFixed(1)}`)
    .join(" ");
  const area = `${pad.left},${pad.top + innerH} ${line} ${x(points.length - 1).toFixed(1)},${pad.top + innerH}`;
  const gridValues = [
    { fraction: 1, label: String(maxValue) },
    { fraction: 0.5, label: String(Math.round(maxValue / 2)) },
    { fraction: 0, label: "0" },
  ];
  const totalInRange = points.reduce((sum, point) => sum + point.total, 0);
  const gradientId = "skill-trend-area-gradient";

  return (
    <div className="skill-usage-trend-wrap">
      <svg
        className="skill-usage-trend"
        role="img"
        aria-label="Skills 调用趋势"
        viewBox={`0 0 ${width} ${height}`}
      >
        <defs>
          <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--primary)" stopOpacity="0.32" />
            <stop offset="100%" stopColor="var(--primary)" stopOpacity="0.02" />
          </linearGradient>
        </defs>

        {gridValues.map((row) => (
          <g key={row.fraction}>
            <line
              className="skill-usage-trend-grid"
              x1={pad.left}
              y1={y(maxValue * row.fraction)}
              x2={width - pad.right}
              y2={y(maxValue * row.fraction)}
            />
            <text
              className="skill-usage-trend-axis"
              x={pad.left - 8}
              y={y(maxValue * row.fraction) + 4}
              textAnchor="end"
            >
              {row.label}
            </text>
          </g>
        ))}

        <polygon points={area} fill={`url(#${gradientId})`} />
        <polyline
          points={line}
          className="skill-usage-trend-line"
          fill="none"
        />

        {points.map((point, index) => (
          <circle
            key={point.bucket}
            className="skill-usage-trend-dot"
            cx={x(index)}
            cy={y(point.total)}
            r="3.5"
          >
            <title>{point.bucket}：{point.total} 次</title>
          </circle>
        ))}

        {points.length > 1 &&
          points.filter((_, index) => index % Math.max(1, Math.ceil(points.length / 6)) === 0)
            .map((point, index) => {
              const actualIndex = points.findIndex((item) => item === point);
              return (
                <text
                  key={point.bucket}
                  className="skill-usage-trend-axis"
                  x={x(actualIndex)}
                  y={height - 8}
                  textAnchor="middle"
                >
                  {shortBucketLabel(point.bucket)}
                </text>
              );
            })}
      </svg>
      <div className="skill-usage-trend-legend" aria-hidden="true">
        <span className="skill-usage-trend-legend-item">总调用</span>
        <span className="skill-usage-trend-legend-total">{totalInRange} 次</span>
      </div>
    </div>
  );
}

function shortBucketLabel(bucket) {
  if (!bucket) return "";
  const value = String(bucket);
  const match = /^\d{4}-(\d{2}-\d{2})/.exec(value);
  return match ? match[1] : value.slice(0, 5);
}

function SkillUsageDrawer({ detail, tab, onTabChange, onClose }) {
  const tabs = [
    { key: "basic", label: "基本信息" },
    { key: "association", label: "关联对象" },
    { key: "summary", label: "输入/输出摘要" },
    { key: "error", label: "错误信息" },
    { key: "metadata", label: "元数据" },
    { key: "retries", label: "重试记录" },
  ];

  return (
    <div className="drawer-overlay" onClick={onClose}>
      <aside
        className="drawer-panel skill-usage-drawer"
        role="complementary"
        aria-label="Skills 调用详情"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="drawer-head">
          <h3>Skills 调用详情</h3>
          <button type="button" className="btn btn-sm" aria-label="关闭" onClick={onClose}>
            ×
          </button>
        </div>
        <div className="drawer-tabs" role="tablist">
          {tabs.map((item) => (
            <button
              key={item.key}
              type="button"
              role="tab"
              aria-selected={tab === item.key}
              className={`drawer-tab${tab === item.key ? " active" : ""}`}
              onClick={() => onTabChange(item.key)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <div className="drawer-body">
          {tab === "basic" && <DetailBasic detail={detail} />}
          {tab === "association" && <DetailAssociation detail={detail} />}
          {tab === "summary" && <DetailSummary detail={detail} />}
          {tab === "error" && <DetailError detail={detail} />}
          {tab === "metadata" && <DetailMetadata detail={detail} />}
          {tab === "retries" && <DetailRetries detail={detail} />}
        </div>
      </aside>
    </div>
  );
}

function DetailRow({ label, value }) {
  return (
    <div className="detail-row">
      <span className="detail-row-label">{label}</span>
      <span className="detail-row-value">{value == null || value === "" ? "—" : value}</span>
    </div>
  );
}

function DetailBasic({ detail }) {
  return (
    <div className="detail-grid">
      <DetailRow label="调用 ID" value={detail.invocation_id} />
      <DetailRow label="Skill" value={detail.skill_name} />
      <DetailRow label="版本" value={detail.skill_version} />
      <DetailRow label="来源" value={skillSourceLabel(detail.skill_source)} />
      <DetailRow label="状态" value={STATUS_LABELS[detail.status] || detail.status} />
      <DetailRow label="调用主体" value={CALLER_LABELS[detail.caller_type] || detail.caller_type} />
      <DetailRow label="调用方式" value={KIND_LABELS[detail.invocation_kind] || detail.invocation_kind} />
      <DetailRow label="来源模块" value={detail.source_module} />
      <DetailRow label="用户" value={detail.username} />
      <DetailRow label="开始时间" value={formatTime(detail.started_at)} />
      <DetailRow label="结束时间" value={formatTime(detail.finished_at)} />
      <DetailRow label="耗时" value={detail.duration_ms != null ? `${detail.duration_ms}ms` : null} />
      <DetailRow label="执行序号" value={detail.attempt_no} />
    </div>
  );
}

function DetailAssociation({ detail }) {
  return (
    <div className="detail-grid">
      <DetailRow label="项目" value={detail.project_name} />
      <DetailRow label="会话 ID" value={detail.session_id} />
      <DetailRow label="需求 ID" value={detail.requirement_id} />
      <DetailRow label="流水线运行 ID" value={detail.pipeline_run_id} />
      <DetailRow label="节点运行 ID" value={detail.node_run_id} />
      <DetailRow label="业务标识" value={detail.business_key} />
      <DetailRow label="父调用 ID" value={detail.parent_invocation_id} />
    </div>
  );
}

function DetailError({ detail }) {
  if (!detail.error_type && !detail.error_message) {
    return <p className="hint">无错误信息</p>;
  }
  return (
    <div className="detail-grid">
      <DetailRow label="错误类型" value={detail.error_type} />
      <pre className="detail-pre">{detail.error_message || ""}</pre>
    </div>
  );
}

function DetailSummary({ detail }) {
  const metadata = sanitizeMetadata(detail.metadata || {});
  const entries = SUMMARY_METADATA_KEYS
    .filter((key) => metadata[key] != null)
    .map((key) => [key, metadata[key]]);
  if (entries.length === 0) {
    return <p className="hint">无安全摘要信息</p>;
  }
  return (
    <div className="detail-grid">
      {entries.map(([key, value]) => (
        <DetailRow
          key={key}
          label={key}
          value={typeof value === "object" ? JSON.stringify(value) : value}
        />
      ))}
    </div>
  );
}

function DetailMetadata({ detail }) {
  const metadata = sanitizeMetadata(detail.metadata || {});
  const entries = Object.entries(metadata);
  if (entries.length === 0) {
    return <p className="hint">无扩展数据</p>;
  }
  return (
    <div className="detail-grid">
      {entries.map(([key, value]) => (
        <DetailRow
          key={key}
          label={key}
          value={typeof value === "object" ? JSON.stringify(value) : value}
        />
      ))}
    </div>
  );
}

function sanitizeMetadata(value, depth = 0) {
  if (depth >= METADATA_MAX_DEPTH) return "[TRUNCATED]";
  if (typeof value === "string") {
    return value.length > METADATA_MAX_STRING_LENGTH
      ? `${value.slice(0, METADATA_MAX_STRING_LENGTH)}…`
      : value;
  }
  if (Array.isArray(value)) {
    return value.slice(0, METADATA_MAX_ITEMS).map((item) => sanitizeMetadata(item, depth + 1));
  }
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value)
        .filter(([key]) => !SENSITIVE_METADATA_KEY.test(key))
        .slice(0, METADATA_MAX_ITEMS)
        .map(([key, item]) => [key, sanitizeMetadata(item, depth + 1)]),
    );
  }
  return value;
}

function DetailRetries({ detail }) {
  const retries = detail.retries || [];
  if (retries.length === 0) {
    return <p className="hint">无重试记录</p>;
  }
  return (
    <div className="detail-retries">
      {retries.map((row) => (
        <div key={row.invocation_id} className="detail-retry-row">
          <span>#{row.attempt_no}</span>
          <span className="skill-usage-ellipsis" title={row.skill_name}>{row.skill_name}</span>
          <span>{STATUS_LABELS[row.status] || row.status}</span>
          <span>{row.duration_ms != null ? `${row.duration_ms}ms` : "—"}</span>
          <span title={formatTime(row.started_at)}>{formatTime(row.started_at)}</span>
        </div>
      ))}
    </div>
  );
}

export function formatTime(value) {
  if (!value) return "—";
  const source = String(value);
  const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(source) ? source : `${source}+08:00`;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat("zh-CN", {
    timeZone: "Asia/Shanghai",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(date).replace(/\//g, "-");
}
