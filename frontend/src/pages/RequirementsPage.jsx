import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowRight, MessageCircle, TriangleAlert, Upload } from "lucide-react";
import { useNavigate, useParams } from "react-router-dom";
import { ApiError, api, requirementsApi } from "../api.js";
import Breadcrumb from "../components/Breadcrumb.jsx";
import Pagination from "../components/Pagination.jsx";
import SearchBox from "../components/SearchBox.jsx";
import StatsCard from "../components/StatsCard.jsx";
import StatusBadge from "../components/StatusBadge.jsx";
import { useToast } from "../components/Toast.jsx";
import { hasCurrentWorkflowRun } from "../utils/requirementWorkflow.js";

const STATUS_CARD_COLORS = ["info", "warning", "success", "primary"];
const PRIORITY_OPTIONS = ["高", "中", "低"];
const STATUS_OPTIONS = ["待处理", "测试中", "已完成"];
const TYPE_OPTIONS = ["功能需求", "接口需求"];
const PIPELINE_STAGES = [
  { id: "analyze", name: "分析阶段" },
  { id: "design", name: "设计阶段" },
  { id: "execute", name: "执行阶段" },
  { id: "evaluate", name: "评估阶段" },
  { id: "archive", name: "归档阶段" },
];
const REQUIREMENTS_PAGE_SIZE = 10;

function parseFieldError(detail) {
  const errors = {};
  if (!detail || typeof detail !== "string") return errors;
  const lower = detail.toLowerCase();
  if (lower.includes("title") || detail.includes("标题")) {
    errors.title = detail;
  } else if (lower.includes("prd") || detail.includes("PRD")) {
    errors.prd = detail;
  } else if (lower.includes("commit")) {
    errors.commit = detail;
  } else {
    errors._general = detail;
  }
  return errors;
}

function workflowStatus(req) {
  if (!req.latest_workflow_run_id) return "暂无执行";
  const labels = {
    running: "执行中",
    ready_to_archive: "待归档",
    archived: "已归档",
    failed: "失败",
  };
  return labels[req.latest_workflow_status] || req.pipeline_status || "已有执行";
}

function workflowType(req) {
  if (req.execution_mode === "chat") return "对话类型";
  if (req.execution_mode === "workflow") return "节点类型";
  return "未绑定";
}

export default function RequirementsPage() {
  const { pid } = useParams();
  const currentPid = String(pid);
  const navigate = useNavigate();
  const toast = useToast();
  const currentPidRef = useRef(currentPid);
  const currentPageRef = useRef(1);
  const listRequestIdRef = useRef(0);
  const historyRequestIdRef = useRef(0);
  const historyCloseRef = useRef(null);
  const historyTriggerRef = useRef(null);
  currentPidRef.current = currentPid;

  const [project, setProject] = useState(null);
  const [projectLoading, setProjectLoading] = useState(true);
  const [requirementSnapshot, setRequirementSnapshot] = useState({
    pid: currentPid,
    page: 1,
    rows: [],
    total: 0,
  });
  const [listLoading, setListLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState("");
  const [retryPage, setRetryPage] = useState(null);
  const [filterStatus, setFilterStatus] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [executingId, setExecutingId] = useState(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingReq, setEditingReq] = useState(null);
  const [formTitle, setFormTitle] = useState("");
  const [formPriority, setFormPriority] = useState("中");
  const [formStatus, setFormStatus] = useState("待处理");
  const [formManager, setFormManager] = useState("");
  const [formType, setFormType] = useState("功能需求");
  const [formPrdFile, setFormPrdFile] = useState(null);
  const [formPrdFilename, setFormPrdFilename] = useState("");
  const [formCommitId, setFormCommitId] = useState("");
  const [saving, setSaving] = useState(false);
  const [formErrors, setFormErrors] = useState({});
  const [deletingId, setDeletingId] = useState(null);
  const [uploadingMaterialId, setUploadingMaterialId] = useState(null);
  const [modeSwitchRequest, setModeSwitchRequest] = useState(null);
  const [switchingMode, setSwitchingMode] = useState(false);

  const [pipelineModalOpen, setPipelineModalOpen] = useState(false);
  const [pipelineModalForReq, setPipelineModalForReq] = useState(null);
  const [projectPipelines, setProjectPipelines] = useState([]);
  const [pipelinesLoading, setPipelinesLoading] = useState(false);
  const [selectedPipelineId, setSelectedPipelineId] = useState(null);
  const [triggering, setTriggering] = useState(false);
  const [historyFor, setHistoryFor] = useState(null);
  const [historyRuns, setHistoryRuns] = useState([]);
  const [historyBatches, setHistoryBatches] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");

  const requirements =
    requirementSnapshot.pid === currentPid ? requirementSnapshot.rows : [];
  const currentPage =
    requirementSnapshot.pid === currentPid ? requirementSnapshot.page : 1;
  currentPageRef.current = currentPage;
  const requirementTotal =
    requirementSnapshot.pid === currentPid ? requirementSnapshot.total : 0;
  const pageSource = project?.source || requirements[0]?.source;
  const isLocalProject = pageSource === "local";

  useEffect(() => {
    let active = true;
    setProject(null);
    setProjectLoading(true);
    api
      .getProject(Number(currentPid))
      .then((data) => {
        if (active) setProject(data);
      })
      .catch((error) => {
        if (error instanceof ApiError && error.status === 403) {
          toast.show("您无权查看该项目需求");
        } else {
          toast.show(error instanceof ApiError ? error.message : "项目信息加载失败");
        }
      })
      .finally(() => {
        if (active) setProjectLoading(false);
      });
    return () => {
      active = false;
    };
  }, [currentPid, toast]);

  const loadRequirements = useCallback(
    async ({ initial = false, requestedPage = currentPageRef.current } = {}) => {
      const targetPid = currentPid;
      const requestId = ++listRequestIdRef.current;
      if (initial) setListLoading(true);
      else setRefreshing(true);
      setRefreshError("");
      setRetryPage(null);
      try {
        let data = await requirementsApi.list(targetPid, {
          page: requestedPage,
          pageSize: REQUIREMENTS_PAGE_SIZE,
        });
        if (data.total_pages > 0 && requestedPage > data.total_pages) {
          data = await requirementsApi.list(targetPid, {
            page: data.total_pages,
            pageSize: REQUIREMENTS_PAGE_SIZE,
          });
        }
        if (
          requestId !== listRequestIdRef.current ||
          targetPid !== currentPidRef.current
        ) {
          return;
        }
        setRequirementSnapshot({
          pid: targetPid,
          page: data.page,
          rows: data.records,
          total: data.total,
        });
        setRetryPage(null);
      } catch (error) {
        if (
          requestId !== listRequestIdRef.current ||
          targetPid !== currentPidRef.current
        ) {
          return;
        }
        setRefreshError("需求刷新失败，请稍后重试");
        setRetryPage(requestedPage);
        if (error instanceof ApiError && error.status === 403) {
          toast.show("您无权查看该项目需求");
        }
      } finally {
        if (
          requestId !== listRequestIdRef.current ||
          targetPid !== currentPidRef.current
        ) {
          return;
        }
        if (initial) setListLoading(false);
        else setRefreshing(false);
      }
    },
    [currentPid, toast],
  );

  useEffect(() => {
    setFilterStatus("");
    setSearchQuery("");
    setRefreshError("");
    setRetryPage(null);
    setRefreshing(false);
    setListLoading(true);
    setExecutingId(null);
    setDialogOpen(false);
    setEditingReq(null);
    setSaving(false);
    setDeletingId(null);
    setUploadingMaterialId(null);
    setPipelineModalOpen(false);
    setPipelineModalForReq(null);
    setPipelinesLoading(false);
    setTriggering(false);
    setHistoryFor(null);
    setHistoryRuns([]);
    setHistoryBatches([]);
    setHistoryError("");
    loadRequirements({ initial: true, requestedPage: 1 });
    return () => {
      listRequestIdRef.current += 1;
      historyRequestIdRef.current += 1;
    };
  }, [loadRequirements]);

  const statusCounts = useMemo(() => {
    const counts = new Map();
    requirements.forEach((requirement) => {
      const status = isLocalProject
        ? requirement.status || "待处理"
        : requirement.status_name || "未命名状态";
      counts.set(status, (counts.get(status) || 0) + 1);
    });
    return Array.from(counts, ([status, count]) => ({ status, count }));
  }, [requirements, isLocalProject]);

  const localStats = useMemo(
    () => ({
      total: requirementTotal,
      pending: requirements.filter((requirement) => requirement.status === "待处理")
        .length,
      testing: requirements.filter((requirement) => requirement.status === "测试中")
        .length,
      completed: requirements.filter(
        (requirement) => requirement.status === "已完成",
      ).length,
    }),
    [requirements, requirementTotal],
  );

  const resetToFirstPageIfNeeded = () => {
    if (currentPage !== 1) {
      loadRequirements({ requestedPage: 1 });
    }
  };

  const applyExecutionMode = async (requirement, mode, confirmed = false) => {
    try {
      if (requirement.execution_mode !== mode) {
        await requirementsApi.setExecutionMode(
          currentPid,
          requirement.id,
          mode,
          confirmed,
        );
      }
      navigate(
        `/projects/${currentPid}/requirements/${requirement.id}/${
          mode === "chat" ? "chat" : "pipeline"
        }`,
      );
      return true;
    } catch (error) {
      toast.show(
        error instanceof ApiError ? error.message : "执行方式切换失败",
      );
      return false;
    }
  };

  const openExecutionMode = async (requirement, mode) => {
    const changing =
      requirement.execution_mode &&
      requirement.execution_mode !== mode;
    if (changing) {
      setModeSwitchRequest({ requirement, mode });
      return;
    }
    await applyExecutionMode(requirement, mode);
  };

  const confirmExecutionModeSwitch = async () => {
    if (!modeSwitchRequest || switchingMode) return;
    setSwitchingMode(true);
    try {
      const switched = await applyExecutionMode(
        modeSwitchRequest.requirement,
        modeSwitchRequest.mode,
        true,
      );
      if (switched) setModeSwitchRequest(null);
    } finally {
      setSwitchingMode(false);
    }
  };

  const selectStatus = (status) => {
    setFilterStatus(status);
    resetToFirstPageIfNeeded();
  };

  const searchCurrentPage = (query) => {
    setSearchQuery(query);
    resetToFirstPageIfNeeded();
  };

  const filteredRequirements = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return requirements.filter((requirement) => {
      const status = isLocalProject
        ? requirement.status || "待处理"
        : requirement.status_name || "未命名状态";
      if (filterStatus && status !== filterStatus) return false;
      if (!query) return true;
      return [
        isLocalProject
          ? requirement.display_id
          : requirement.teamcycle_requirement_id,
        requirement.title,
        isLocalProject ? requirement.manager : requirement.test_manager,
      ].some((value) => String(value || "").toLowerCase().includes(query));
    });
  }, [requirements, filterStatus, searchQuery, isLocalProject]);

  const openCreate = () => {
    setEditingReq(null);
    setFormTitle("");
    setFormPriority("中");
    setFormStatus("待处理");
    setFormManager("");
    setFormType("功能需求");
    setFormPrdFile(null);
    setFormPrdFilename("");
    setFormCommitId("");
    setFormErrors({});
    setDialogOpen(true);
  };

  const openEdit = (requirement) => {
    setEditingReq(requirement);
    setFormTitle(requirement.title);
    setFormPriority(requirement.priority);
    setFormStatus(requirement.status);
    setFormManager(requirement.manager || "");
    setFormType(requirement.type || "功能需求");
    setFormPrdFile(null);
    setFormPrdFilename(requirement.prd_filename || "");
    setFormCommitId(requirement.commit_id || "");
    setFormErrors({});
    setDialogOpen(true);
  };

  const closeDialog = () => {
    setDialogOpen(false);
    setEditingReq(null);
    setFormErrors({});
  };

  const handleSave = async (event) => {
    event.preventDefault();
    if (!formTitle.trim()) {
      setFormErrors({ title: "请输入需求标题" });
      return;
    }
    if (formType === "功能需求" && !formPrdFilename.trim()) {
      setFormErrors({ prd: "请上传 PRD 文档" });
      return;
    }
    if (formType === "接口需求" && !formCommitId.trim()) {
      setFormErrors({ commit: "请输入 commit ID" });
      return;
    }

    const targetPid = currentPid;
    setSaving(true);
    setFormErrors({});
    try {
      const payload = {
        title: formTitle.trim(),
        priority: formPriority,
        status: formStatus,
        manager: formManager.trim(),
        type: formType,
        prd_filename: formType === "功能需求" ? formPrdFilename.trim() : null,
        commit_id: formType === "接口需求" ? formCommitId.trim() : null,
      };
      const saved = editingReq
        ? await requirementsApi.update(targetPid, editingReq.id, payload)
        : await requirementsApi.create(targetPid, payload);
      if (formType === "功能需求" && formPrdFile) {
        await requirementsApi.uploadMaterial(targetPid, saved.id, formPrdFile);
      }
      if (targetPid !== currentPidRef.current) return;
      closeDialog();
      await loadRequirements();
    } catch (error) {
      if (targetPid !== currentPidRef.current) return;
      if (error instanceof ApiError && error.status === 404) {
        toast.show("该需求不存在或已被删除");
        closeDialog();
        await loadRequirements();
      } else if (error instanceof ApiError) {
        const fieldErrors = parseFieldError(error.message);
        if (fieldErrors.title || fieldErrors.prd || fieldErrors.commit) {
          setFormErrors(fieldErrors);
        } else {
          toast.show(fieldErrors._general || error.message);
        }
      } else {
        toast.show("网络连接失败，请检查网络后重试");
      }
    } finally {
      if (targetPid === currentPidRef.current) setSaving(false);
    }
  };

  const handleDelete = async (requirement) => {
    if (!window.confirm(`确定删除需求「${requirement.title}」？此操作不可撤销。`)) {
      return;
    }
    const targetPid = currentPid;
    setDeletingId(requirement.id);
    try {
      await requirementsApi.delete(targetPid, requirement.id);
      if (targetPid === currentPidRef.current) await loadRequirements();
    } catch (error) {
      if (targetPid !== currentPidRef.current) return;
      if (error instanceof ApiError && error.status === 404) {
        toast.show("该需求不存在或已被删除");
        await loadRequirements();
      } else {
        toast.show(
          error instanceof ApiError
            ? error.message
            : "网络连接失败，请检查网络后重试",
        );
      }
    } finally {
      if (targetPid === currentPidRef.current) setDeletingId(null);
    }
  };

  const materialSummary = (requirement) => {
    if ((requirement.type || "功能需求") === "接口需求") {
      return requirement.commit_id || "—";
    }
    return requirement.prd_filename
      ? requirement.prd_filename.split("/").pop()
      : "—";
  };

  const handleTeamCycleMaterialUpload = async (requirement, file) => {
    if (!file) return;
    const targetPid = currentPid;
    setUploadingMaterialId(requirement.id);
    try {
      await requirementsApi.uploadMaterial(targetPid, requirement.id, file);
      if (targetPid !== currentPidRef.current) return;
      toast.show(requirement.prd_filename ? "主需求文档已替换" : "主需求文档已上传");
      await loadRequirements({ requestedPage: currentPageRef.current });
    } catch (error) {
      if (targetPid !== currentPidRef.current) return;
      toast.show(
        error instanceof ApiError
          ? error.message
          : "文档上传失败，请检查网络后重试",
      );
    } finally {
      if (targetPid === currentPidRef.current) setUploadingMaterialId(null);
    }
  };

  const handlePipelineSelect = async () => {
    if (
      !selectedPipelineId ||
      !pipelineModalForReq ||
      pipelineModalForReq.routePid !== currentPid
    ) {
      return;
    }

    const targetPid = pipelineModalForReq.routePid;
    const targetRid = pipelineModalForReq.id;
    setTriggering(true);
    try {
      await requirementsApi.bindPipeline(
        targetPid,
        targetRid,
        selectedPipelineId,
      );
      if (targetPid !== currentPidRef.current) return;
      const result = await requirementsApi.createWorkflowRun(
        targetPid,
        targetRid,
      );
      if (targetPid !== currentPidRef.current) return;
      setPipelineModalOpen(false);
      toast.show("工作流已启动");
      navigate(
        `/projects/${targetPid}/requirements/${targetRid}/workflow-runs/${result.run_id}`,
      );
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "操作失败");
    } finally {
      setTriggering(false);
    }
  };

  const handleExecuteRequirement = async (requirement) => {
    const targetPid = currentPid;
    const targetRid = requirement.id;
    if (requirement.execution_mode === "chat") {
      setModeSwitchRequest({ requirement, mode: "workflow" });
      return;
    }
    if (hasCurrentWorkflowRun(requirement)) {
      navigate(
        `/projects/${targetPid}/requirements/${targetRid}/workflow-runs/${requirement.latest_workflow_run_id}`,
      );
      return;
    }

    if (!requirement.pipeline_id) {
      setPipelineModalForReq({ ...requirement, routePid: targetPid });
      setSelectedPipelineId(null);
      setPipelineModalOpen(true);
      setPipelinesLoading(true);
      try {
        const pipelines = await api.listPipelines(targetPid);
        if (targetPid !== currentPidRef.current) return;
        setProjectPipelines(pipelines);
      } catch (error) {
        toast.show(error instanceof ApiError ? error.message : "加载工作流失败");
      } finally {
        setPipelinesLoading(false);
      }
      return;
    }

    setExecutingId(targetRid);
    try {
      const result = await requirementsApi.createWorkflowRun(
        targetPid,
        targetRid,
      );
      if (targetPid !== currentPidRef.current) return;
      toast.show("工作流已启动");
      navigate(
        `/projects/${targetPid}/requirements/${targetRid}/workflow-runs/${result.run_id}`,
      );
    } catch (error) {
      toast.show(error instanceof ApiError ? error.message : "启动工作流失败");
    } finally {
      setExecutingId(null);
    }
  };

  const openLatestRun = (requirement) => {
    if (!requirement.latest_workflow_run_id) return;
    navigate(
      `/projects/${currentPid}/requirements/${requirement.id}/workflow-runs/${requirement.latest_workflow_run_id}`,
    );
  };

  const closeHistory = () => {
    const trigger = historyTriggerRef.current;
    historyRequestIdRef.current += 1;
    setHistoryFor(null);
    setHistoryRuns([]);
    setHistoryBatches([]);
    setHistoryError("");
    setHistoryLoading(false);
    queueMicrotask(() => trigger?.focus());
  };

  const openHistory = async (requirement, trigger = null) => {
    const targetPid = currentPid;
    const targetRid = requirement.id;
    const requestId = ++historyRequestIdRef.current;
    if (trigger) historyTriggerRef.current = trigger;
    setHistoryFor({
      pid: targetPid,
      rid: targetRid,
      title: requirement.title,
    });
    setHistoryRuns([]);
    setHistoryBatches([]);
    setHistoryError("");
    setHistoryLoading(true);
    try {
      const [runs, batches] = await Promise.all([
        requirementsApi.getRuns(targetPid, targetRid),
        requirementsApi.listRunBatches(targetPid, targetRid),
      ]);
      if (
        requestId !== historyRequestIdRef.current ||
        targetPid !== currentPidRef.current
      ) {
        return;
      }
      setHistoryRuns(
        runs.filter((run) => run.workflow_status != null),
      );
      setHistoryBatches(batches);
    } catch (error) {
      if (
        requestId !== historyRequestIdRef.current ||
        targetPid !== currentPidRef.current
      ) {
        return;
      }
      setHistoryError(
        error instanceof ApiError ? error.message : "运行历史加载失败，请重试",
      );
    } finally {
      if (
        requestId === historyRequestIdRef.current &&
        targetPid === currentPidRef.current
      ) {
        setHistoryLoading(false);
      }
    }
  };

  useEffect(() => {
    if (!historyFor) return undefined;
    historyCloseRef.current?.focus();
    const onKeyDown = (event) => {
      if (event.key === "Escape") closeHistory();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [historyFor]);

  const openHistoricalRun = (runId) => {
    if (!historyFor || historyFor.pid !== currentPid) return;
    navigate(
      `/projects/${historyFor.pid}/requirements/${historyFor.rid}/workflow-runs/${runId}`,
    );
  };

  return (
    <div className="page">
      <div style={{ marginBottom: 16 }}>
        <Breadcrumb
          items={[
            { label: "项目列表", path: "/" },
            ...(projectLoading
              ? [{ label: "加载中…" }]
              : [{ label: project?.name || "未知项目", path: "/" }]),
            { label: "需求管理" },
          ]}
        />
      </div>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          gap: 12,
          marginBottom: 20,
        }}
      >
        <div>
          <h2 style={{ margin: 0 }}>
            {isLocalProject ? "需求管理" : "TeamCycle 需求"}
          </h2>
          <p className="hint" style={{ marginTop: 4, marginBottom: 0 }}>
            {isLocalProject
              ? "管理项目需求，通过测试流水线验证需求质量"
              : "需求业务信息只读；工作流类型、执行、历史和报告仍在本系统中管理。"}
          </p>
        </div>
        <div className="toolbar" style={{ marginTop: 0 }}>
          <button className="btn" onClick={() => navigate("/projects")}>
            返回项目管理
          </button>
          {isLocalProject ? (
            <button className="btn btn-primary" onClick={openCreate}>
              新建需求
            </button>
          ) : (
            <button
              className="btn"
              disabled={listLoading || refreshing}
              onClick={() => loadRequirements({ requestedPage: currentPage })}
            >
              {refreshing ? "刷新中…" : "刷新"}
            </button>
          )}
        </div>
      </div>

      {refreshError && (
        <div className="retry-state" role="alert">
          <span>{refreshError}</span>
          <button
            className="btn"
            disabled={refreshing}
            onClick={() =>
              loadRequirements({ requestedPage: retryPage ?? currentPage })
            }
          >
            重试
          </button>
        </div>
      )}

      <div className="stats-row">
        <StatsCard
          icon="📋"
          value={isLocalProject ? localStats.total : requirementTotal}
          label="需求总数"
          color="primary"
        />
        {isLocalProject ? (
          <>
            <StatsCard
              icon="⏳"
              value={localStats.pending}
              label="待处理"
              color="info"
            />
            <StatsCard
              icon="🔄"
              value={localStats.testing}
              label="测试中"
              color="warning"
            />
            <StatsCard
              icon="✅"
              value={localStats.completed}
              label="已完成"
              color="success"
            />
          </>
        ) : (
          statusCounts.map(({ status, count }, index) => (
            <StatsCard
              key={status}
              icon="●"
              value={count}
              label={status}
              color={STATUS_CARD_COLORS[index % STATUS_CARD_COLORS.length]}
            />
          ))
        )}
      </div>

      <div className="project-table-container">
        <div className="project-table-header">
          <h3>需求列表</h3>
          <div
            style={{
              display: "flex",
              gap: 8,
              flexWrap: "wrap",
              alignItems: "center",
            }}
          >
            <button
              className={`filter-btn${filterStatus === "" ? " active" : ""}`}
              onClick={() => selectStatus("")}
            >
              全部
            </button>
            {(isLocalProject
              ? STATUS_OPTIONS.map((status) => ({ status }))
              : statusCounts
            ).map(({ status }) => (
              <button
                key={status}
                className={`filter-btn${filterStatus === status ? " active" : ""}`}
                onClick={() => selectStatus(status)}
              >
                {status}
              </button>
            ))}
            <SearchBox
              key={currentPid}
              placeholder={
                isLocalProject
                  ? "搜索需求标题..."
                  : "搜索需求 ID、标题、负责人..."
              }
              onSearch={searchCurrentPage}
            />
          </div>
        </div>

        <div className="requirements-table-scroll">
          {isLocalProject ? (
          <div className="project-table-row project-table-header-row req-row">
            <div>需求 ID</div>
            <div>标题</div>
            <div>类型</div>
            <div>需求材料</div>
            <div>工作流类型</div>
            <div>阶段输出</div>
            <div>优先级</div>
            <div>状态</div>
            <div>负责人</div>
            <div>创建日期</div>
            <div>操作</div>
          </div>
        ) : (
          <div className="project-table-row project-table-header-row teamcycle-req-row">
            <div>TeamCycle 需求 ID</div>
            <div>标题</div>
            <div>测试负责人</div>
            <div>状态</div>
            <div>主需求文档</div>
            <div>工作流类型</div>
            <div>最近执行</div>
            <div>操作</div>
          </div>
        )}

          {listLoading && requirements.length === 0 ? (
          <div className="empty-state">
            <p>加载中…</p>
          </div>
        ) : filteredRequirements.length === 0 ? (
          <div className="empty-state">
            <p>
              {requirements.length === 0
                ? isLocalProject
                  ? "暂无需求，点击上方按钮新建"
                  : "暂无可见的 TeamCycle 需求。"
                : "没有符合筛选条件的需求。"}
            </p>
          </div>
        ) : (
          filteredRequirements.map((requirement) => {
            const hasLatestRun = Boolean(requirement.latest_workflow_run_id);
            const canContinue = hasCurrentWorkflowRun(requirement);
            if (isLocalProject) {
              return (
                <div
                  key={requirement.id}
                  className="project-table-row req-row clickable"
                >
                  <div>
                    <span className="mono">{requirement.display_id}</span>
                  </div>
                  <div className="teamcycle-cell-ellipsis">
                    {requirement.title}
                  </div>
                  <div>
                    <StatusBadge status={requirement.type || "功能需求"} />
                  </div>
                  <div className="mono teamcycle-cell-ellipsis">
                    {materialSummary(requirement)}
                  </div>
                  <div>
                    <StatusBadge status={workflowType(requirement)} />
                  </div>
                  <div className="requirement-stage-outputs">
                    {PIPELINE_STAGES.filter(
                      (stage) => requirement.stage_outputs?.[stage.id],
                    ).length === 0 ? (
                      <span className="hint">—</span>
                    ) : (
                      PIPELINE_STAGES.filter(
                        (stage) => requirement.stage_outputs?.[stage.id],
                      ).map((stage) => (
                        <div
                          key={stage.id}
                          title={requirement.stage_outputs[stage.id]}
                        >
                          <strong>{stage.name.replace("阶段", "")}</strong>
                          <span>{requirement.stage_outputs[stage.id]}</span>
                        </div>
                      ))
                    )}
                  </div>
                  <div>
                    <StatusBadge status={requirement.priority} />
                  </div>
                  <div>
                    <StatusBadge status={requirement.status} />
                  </div>
                  <div className="hint">{requirement.manager || "—"}</div>
                  <div className="hint">{requirement.create_date || "—"}</div>
                  <div className="teamcycle-row-actions">
                    <button
                      type="button"
                      className="btn"
                      onClick={() => openExecutionMode(requirement, "chat")}
                    >
                      对话
                    </button>
                    <button className="btn" onClick={() => openEdit(requirement)}>
                      编辑
                    </button>
                    <button
                      className="btn btn-danger"
                      disabled={deletingId === requirement.id}
                      onClick={() => handleDelete(requirement)}
                    >
                      {deletingId === requirement.id ? "删除中…" : "删除"}
                    </button>
                    <button
                      className="btn btn-primary"
                      onClick={() =>
                        openExecutionMode(requirement, "workflow")
                      }
                    >
                      编排
                    </button>
                    <button
                      className="btn btn-primary"
                      disabled={executingId === requirement.id}
                      onClick={() => handleExecuteRequirement(requirement)}
                    >
                      {executingId === requirement.id
                        ? "执行中…"
                        : canContinue
                          ? "继续执行"
                          : "执行"}
                    </button>
                    <button
                      className="btn"
                      onClick={(event) =>
                        openHistory(requirement, event.currentTarget)
                      }
                    >
                      查看历史
                    </button>
                    <button
                      className="btn"
                      disabled={!hasLatestRun}
                      onClick={() => openLatestRun(requirement)}
                    >
                      查看报告
                    </button>
                  </div>
                </div>
              );
            }
            return (
              <div
                key={requirement.id}
                className="project-table-row teamcycle-req-row"
              >
                <div>
                  <span className="mono">
                    {requirement.teamcycle_requirement_id ?? "—"}
                  </span>
                </div>
                <div className="teamcycle-cell-ellipsis" title={requirement.title}>
                  {requirement.title}
                </div>
                <div>{requirement.test_manager || "—"}</div>
                <div>
                  <span className="status-badge status-badge-fallback">
                    {requirement.status_name || "未命名状态"}
                  </span>
                </div>
                <div className="teamcycle-material-cell">
                  <span
                    className="teamcycle-cell-ellipsis"
                    title={requirement.prd_filename || ""}
                  >
                    {requirement.prd_filename
                      ? requirement.prd_filename.split("/").pop()
                      : "未上传"}
                  </span>
                  <span className="teamcycle-material-upload">
                    <button
                      type="button"
                      className="btn btn-sm teamcycle-icon-button"
                      title={
                        requirement.prd_filename
                          ? "替换主需求文档"
                          : "上传主需求文档"
                      }
                      aria-label={
                        requirement.prd_filename
                          ? "替换主需求文档"
                          : "上传主需求文档"
                      }
                      disabled={uploadingMaterialId === requirement.id}
                      onClick={(event) =>
                        event.currentTarget.nextElementSibling?.click()
                      }
                    >
                      {uploadingMaterialId === requirement.id ? (
                        <span aria-hidden="true">…</span>
                      ) : (
                        <Upload aria-hidden="true" size={16} />
                      )}
                    </button>
                    <input
                      type="file"
                      accept=".txt,.md,.docx,.pdf"
                      tabIndex={-1}
                      disabled={uploadingMaterialId === requirement.id}
                      onChange={(event) => {
                        const file = event.target.files?.[0];
                        event.target.value = "";
                        handleTeamCycleMaterialUpload(requirement, file);
                      }}
                    />
                  </span>
                </div>
                <div>
                  <StatusBadge status={workflowType(requirement)} />
                  {requirement.execution_mode === "workflow" &&
                    requirement.pipeline_name && (
                    <div className="hint teamcycle-cell-ellipsis">
                      {requirement.pipeline_name}
                    </div>
                    )}
                </div>
                <div>
                  <StatusBadge status={workflowStatus(requirement)} />
                </div>
                <div className="teamcycle-row-actions">
                  <button
                    type="button"
                    className="btn btn-sm teamcycle-icon-button"
                    title="需求对话"
                    aria-label="需求对话"
                    onClick={() => openExecutionMode(requirement, "chat")}
                  >
                    <MessageCircle aria-hidden="true" size={16} />
                  </button>
                  <button
                    className="btn"
                    onClick={() =>
                      openExecutionMode(requirement, "workflow")
                    }
                  >
                    {requirement.pipeline_id ? "调整绑定" : "绑定工作流"}
                  </button>
                  <button
                    className="btn btn-primary"
                    disabled={executingId === requirement.id}
                    onClick={() => handleExecuteRequirement(requirement)}
                  >
                    {executingId === requirement.id
                      ? "执行中…"
                      : canContinue
                        ? "继续执行"
                        : "执行"}
                  </button>
                  <button
                    className="btn"
                    onClick={(event) =>
                      openHistory(requirement, event.currentTarget)
                    }
                  >
                    查看历史
                  </button>
                  <button
                    className="btn"
                    disabled={!hasLatestRun}
                    onClick={() => openLatestRun(requirement)}
                  >
                    查看报告
                  </button>
                </div>
              </div>
            );
          })
          )}
        </div>
        <Pagination
          page={currentPage}
          total={requirementTotal}
          pageSize={REQUIREMENTS_PAGE_SIZE}
          disabled={listLoading || refreshing}
          onPageChange={(page) => loadRequirements({ requestedPage: page })}
        />
      </div>

      {modeSwitchRequest && (
        <div
          className="modal-mask"
          onClick={() => {
            if (!switchingMode) setModeSwitchRequest(null);
          }}
        >
          <section
            className="modal execution-mode-switch-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="execution-mode-switch-title"
            onClick={(event) => event.stopPropagation()}
          >
            <header className="modal-header execution-mode-switch-header">
              <div className="execution-mode-switch-heading">
                <span className="execution-mode-switch-icon">
                  <TriangleAlert size={20} aria-hidden="true" />
                </span>
                <div>
                  <h3 id="execution-mode-switch-title">切换执行方式</h3>
                  <p>请确认本次切换及数据清理范围</p>
                </div>
              </div>
              <button
                type="button"
                className="modal-close"
                aria-label="关闭"
                disabled={switchingMode}
                onClick={() => setModeSwitchRequest(null)}
              >
                &#10005;
              </button>
            </header>
            <div className="modal-body execution-mode-switch-body">
              <p className="execution-mode-switch-requirement">
                {modeSwitchRequest.requirement.title}
              </p>
              <div className="execution-mode-switch-route">
                <span>
                  {modeSwitchRequest.requirement.execution_mode === "chat"
                    ? "对话方式"
                    : "节点流程"}
                </span>
                <ArrowRight size={18} aria-hidden="true" />
                <strong>
                  {modeSwitchRequest.mode === "workflow"
                    ? "节点流程"
                    : "对话方式"}
                </strong>
              </div>
              <div className="execution-mode-switch-warning">
                <strong>将永久删除旧方式产生的数据</strong>
                <p>
                {modeSwitchRequest.requirement.execution_mode === "chat"
                  ? "切换后将删除当前对话产生的全部消息、Skill 产物和执行日志。"
                  : "切换后将删除当前节点流程产生的数据，包括运行记录、节点输入和输出文件。"}
                  此操作不可撤销。
                </p>
              </div>
            </div>
            <footer className="modal-footer execution-mode-switch-actions">
              <button
                type="button"
                className="btn"
                disabled={switchingMode}
                onClick={() => setModeSwitchRequest(null)}
              >
                取消
              </button>
              <button
                type="button"
                className="btn btn-danger"
                disabled={switchingMode}
                onClick={confirmExecutionModeSwitch}
              >
                {switchingMode ? "切换中…" : "确认切换"}
              </button>
            </footer>
          </section>
        </div>
      )}

      {dialogOpen && isLocalProject && (
        <div className="modal-mask" onClick={closeDialog}>
          <div
            className="modal"
            onClick={(event) => event.stopPropagation()}
            style={{ width: 500 }}
          >
            <header>
              <h3>{editingReq ? "编辑需求" : "新建需求"}</h3>
              <button className="btn btn-sm" onClick={closeDialog} aria-label="关闭">
                &#10005;
              </button>
            </header>
            <div className="body">
              <form
                onSubmit={handleSave}
                style={{ display: "flex", flexDirection: "column", gap: 14 }}
              >
                <div className="form-field">
                  <label>需求标题 *</label>
                  <input
                    value={formTitle}
                    onChange={(event) => {
                      setFormTitle(event.target.value);
                      setFormErrors({});
                    }}
                    maxLength={200}
                    autoFocus
                    placeholder="请输入需求标题"
                  />
                  {formErrors.title && (
                    <span className="inline-error">{formErrors.title}</span>
                  )}
                </div>
                <div className="form-field">
                  <label>需求类型 *</label>
                  <select
                    value={formType}
                    onChange={(event) => {
                      setFormType(event.target.value);
                      setFormErrors({});
                    }}
                  >
                    {TYPE_OPTIONS.map((value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    ))}
                  </select>
                </div>
                {formType === "功能需求" ? (
                  <div className="form-field">
                    <label>PRD 文档 *</label>
                    <input
                      type="file"
                      accept=".doc,.docx,.pdf,.md,.txt"
                      onChange={(event) => {
                        const file = event.target.files?.[0] || null;
                        setFormPrdFile(file);
                        setFormPrdFilename(file?.name || "");
                        setFormErrors({});
                      }}
                    />
                    {formPrdFilename && (
                      <span className="hint">
                        {formPrdFile ? "已选择：" : "当前文档："}
                        {formPrdFilename}
                      </span>
                    )}
                    {formErrors.prd && (
                      <span className="inline-error">{formErrors.prd}</span>
                    )}
                  </div>
                ) : (
                  <div className="form-field">
                    <label>commit ID *</label>
                    <input
                      value={formCommitId}
                      onChange={(event) => {
                        setFormCommitId(event.target.value);
                        setFormErrors({});
                      }}
                      maxLength={128}
                      placeholder="请输入 commit ID"
                    />
                    {formErrors.commit && (
                      <span className="inline-error">{formErrors.commit}</span>
                    )}
                  </div>
                )}
                <div className="form-row">
                  <div className="form-field">
                    <label>优先级</label>
                    <select
                      value={formPriority}
                      onChange={(event) => setFormPriority(event.target.value)}
                    >
                      {PRIORITY_OPTIONS.map((value) => (
                        <option key={value} value={value}>
                          {value}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="form-field">
                    <label>状态</label>
                    <select
                      value={formStatus}
                      onChange={(event) => setFormStatus(event.target.value)}
                    >
                      {STATUS_OPTIONS.map((value) => (
                        <option key={value} value={value}>
                          {value}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="form-field">
                  <label>负责人</label>
                  <input
                    value={formManager}
                    onChange={(event) => setFormManager(event.target.value)}
                    maxLength={64}
                    placeholder="选填"
                  />
                </div>
                <div className="toolbar" style={{ justifyContent: "flex-end" }}>
                  <button type="button" className="btn" onClick={closeDialog}>
                    取消
                  </button>
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={saving}
                  >
                    {saving ? "保存中…" : editingReq ? "保存" : "新建"}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}

      {pipelineModalOpen && pipelineModalForReq?.routePid === currentPid && (
        <div className="modal-mask" onClick={() => setPipelineModalOpen(false)}>
          <div
            className="modal"
            onClick={(event) => event.stopPropagation()}
            style={{ width: 500 }}
          >
            <header>
              <h3>选择测试流水线</h3>
              <button
                className="btn btn-sm"
                onClick={() => setPipelineModalOpen(false)}
                aria-label="关闭"
              >
                &#10005;
              </button>
            </header>
            <div className="body">
              {pipelinesLoading ? (
                <p className="hint">加载中…</p>
              ) : projectPipelines.length === 0 ? (
                <p className="hint">该项目暂无流水线，请先创建。</p>
              ) : (
                <div
                  style={{ display: "flex", flexDirection: "column", gap: 8 }}
                >
                  {projectPipelines.map((pipeline) => (
                    <label
                      key={pipeline.id}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 8,
                        padding: "10px 12px",
                        border: `1px solid ${
                          selectedPipelineId === pipeline.id
                            ? "var(--primary)"
                            : "var(--border)"
                        }`,
                        borderRadius: "var(--radius)",
                        cursor: "pointer",
                      }}
                    >
                      <input
                        type="radio"
                        name="pipeline"
                        value={pipeline.id}
                        checked={selectedPipelineId === pipeline.id}
                        onChange={() => setSelectedPipelineId(pipeline.id)}
                      />
                      <div>
                        <div style={{ fontWeight: 500 }}>{pipeline.name}</div>
                        {pipeline.updated_at && (
                          <div className="hint">
                            更新于{" "}
                            {new Date(pipeline.updated_at).toLocaleString("zh-CN")}
                          </div>
                        )}
                      </div>
                    </label>
                  ))}
                </div>
              )}
              <div
                className="toolbar"
                style={{ justifyContent: "flex-end", marginTop: 16 }}
              >
                <button
                  type="button"
                  className="btn"
                  onClick={() => setPipelineModalOpen(false)}
                >
                  取消
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={!selectedPipelineId || triggering}
                  onClick={handlePipelineSelect}
                >
                  {triggering ? "触发中…" : "绑定并运行"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {historyFor?.pid === currentPid && (
        <div className="modal-mask" onClick={closeHistory}>
          <div
            className="modal requirement-history-modal"
            onClick={(event) => event.stopPropagation()}
            role="dialog"
            aria-modal="true"
            aria-labelledby="requirement-history-title"
          >
            <header>
              <div>
                <h3 id="requirement-history-title">运行历史</h3>
                <div className="hint">{historyFor.title}</div>
              </div>
              <button
                ref={historyCloseRef}
                className="btn btn-sm"
                onClick={closeHistory}
                aria-label="关闭"
              >
                &#10005;
              </button>
            </header>
            <div className="body">
              {historyLoading ? (
                <p className="hint">历史加载中…</p>
              ) : historyError ? (
                <div className="retry-state" role="alert">
                  <span>{historyError}</span>
                  <button
                    className="btn"
                    onClick={() =>
                      openHistory({
                        id: historyFor.rid,
                        title: historyFor.title,
                      })
                    }
                  >
                    重试
                  </button>
                </div>
              ) : historyRuns.length === 0 && historyBatches.length === 0 ? (
                <p className="hint">暂无运行历史。</p>
              ) : (
                <div className="requirement-history-sections">
                  <section>
                    <h4>工作流运行</h4>
                    {historyRuns.length === 0 ? (
                      <p className="hint">暂无独立运行记录。</p>
                    ) : (
                      <div className="requirement-history-list">
                        {historyRuns.map((run) => (
                          <div className="requirement-history-item" key={run.id}>
                            <div>
                              <strong>运行 #{run.id}</strong>
                              <div className="hint">
                                {run.pipeline_name || "未命名工作流"} ·{" "}
                                {formatHistoryTime(run.started_at)}
                              </div>
                            </div>
                            <StatusBadge
                              status={
                                run.workflow_status || run.status || "pending"
                              }
                            />
                            <button
                              className="btn"
                              aria-label={`打开运行 #${run.id}`}
                              onClick={() => openHistoricalRun(run.id)}
                            >
                              打开
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </section>

                  <section>
                    <h4>阶段执行批次</h4>
                    {historyBatches.length === 0 ? (
                      <p className="hint">暂无阶段执行批次。</p>
                    ) : (
                      <div className="requirement-history-list">
                        {historyBatches.map((batch) => (
                          <div
                            className="requirement-history-batch"
                            key={batch.batch_id}
                          >
                            <div className="requirement-history-batch-heading">
                              <div>
                                <strong>批次 {batch.batch_id}</strong>
                                <div className="hint">
                                  {formatHistoryTime(batch.started_at)}
                                </div>
                              </div>
                              <StatusBadge status={batch.status || "pending"} />
                            </div>
                            <div className="requirement-history-stages">
                              {Object.values(batch.stages || {}).map((stage) => (
                                <div key={`${batch.batch_id}-${stage.run_id}`}>
                                  <span>{stage.stage_name}</span>
                                  <span>{stage.pipeline_name || "未命名流水线"}</span>
                                  <StatusBadge status={stage.status || "pending"} />
                                </div>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </section>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function formatHistoryTime(value) {
  if (!value) return "时间未知";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString("zh-CN");
}
