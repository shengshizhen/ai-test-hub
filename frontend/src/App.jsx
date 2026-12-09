import { lazy, Suspense, useEffect, useState } from "react";
import { Navigate, Routes, Route } from "react-router-dom";
import AppLayout from "./components/AppLayout";
const ConfigPage = lazy(() => import("./pages/ConfigPage.jsx"));
// import SuitesPage from "./pages/SuitesPage.jsx";
const RunsPage = lazy(() => import("./pages/RunsPage.jsx"));
const SkillsPage = lazy(() => import("./pages/SkillsPage.jsx"));
const ProjectsPage = lazy(() => import("./pages/ProjectsPage.jsx"));
const RequirementsPage = lazy(() => import("./pages/RequirementsPage.jsx"));
const RequirementChatPage = lazy(() => import("./pages/RequirementChatPage.jsx"));
const RequirementWorkflowBindingPage = lazy(() => import("./pages/RequirementWorkflowBindingPage.jsx"));
const RequirementWorkflowRunPage = lazy(() => import("./pages/RequirementWorkflowRunPage.jsx"));
const ProfilePage = lazy(() => import("./pages/ProfilePage.jsx"));
const SkillUsagePage = lazy(() => import("./pages/SkillUsagePage.jsx"));
const UiStabilityPage = lazy(() => import("./pages/workspace/UiStabilityPage.jsx"));
const ChatPage = lazy(() => import("./pages/ChatPage.jsx"));
const ApiAssetsPage = lazy(() => import("./pages/ApiAssetsPage.jsx"));
const Login = lazy(() => import("./pages/Login.jsx"));
const Register = lazy(() => import("./pages/Register.jsx"));
const PipelineListPage = lazy(() => import("./pages/PipelineListPage.jsx"));
const ReleaseBoardPage = lazy(() => import("./pages/ReleaseBoardPage.jsx"));
const PipelineDetailPage = lazy(() => import("./pages/PipelineDetailPage.jsx"));
const PipelineEditPage = lazy(() => import("./pages/PipelineEditPage.jsx"));
const PipelineRunPage = lazy(() => import("./pages/PipelineRunPage.jsx"));
const loadAutomationWorkbenchPages = () => import("./pages/workspace/AutomationWorkbenchPages.jsx");
const ApiEnvironmentPage = lazy(() => loadAutomationWorkbenchPages().then((module) => ({ default: module.ApiEnvironmentPage })));
const ApiReportPage = lazy(() => loadAutomationWorkbenchPages().then((module) => ({ default: module.ApiReportPage })));
const ApiScenarioDetailPage = lazy(() => loadAutomationWorkbenchPages().then((module) => ({ default: module.ApiScenarioDetailPage })));
const ApiScenarioPage = lazy(() => loadAutomationWorkbenchPages().then((module) => ({ default: module.ApiScenarioPage })));
const ApiTestingPage = lazy(() => loadAutomationWorkbenchPages().then((module) => ({ default: module.ApiTestingPage })));
const UiCasePage = lazy(() => loadAutomationWorkbenchPages().then((module) => ({ default: module.UiCasePage })));
const UiElementPage = lazy(() => loadAutomationWorkbenchPages().then((module) => ({ default: module.UiElementPage })));
const UiPlanPage = lazy(() => loadAutomationWorkbenchPages().then((module) => ({ default: module.UiPlanPage })));
const UiReportPage = lazy(() => loadAutomationWorkbenchPages().then((module) => ({ default: module.UiReportPage })));
const RegressionOverviewPage = lazy(() => import("./pages/workspace/regression/overview/RegressionOverviewPage.jsx"));
const RegressionEnvironmentPage = lazy(() => import("./pages/workspace/regression/environments/RegressionEnvironmentPage.jsx"));
const RegressionDataPage = lazy(() => import("./pages/workspace/regression/data/RegressionDataPage.jsx"));
const RegressionTaskPage = lazy(() => import("./pages/workspace/regression/RegressionTaskPages.jsx").then((module) => ({ default: module.RegressionTaskPage })));
const RegressionTaskDetailPage = lazy(() => import("./pages/workspace/regression/RegressionTaskPages.jsx").then((module) => ({ default: module.RegressionTaskDetailPage })));
const RegressionReportPage = lazy(() => import("./pages/workspace/regression/RegressionReportPage.jsx").then((module) => ({ default: module.RegressionReportPage })));
const RegressionOperationsPage = lazy(() => import("./pages/workspace/regression/RegressionOperationsPage.jsx").then((module) => ({ default: module.RegressionOperationsPage })));
import ProtectedRoute from "./components/ProtectedRoute.jsx";
// ── 接口中心（API Center）：从接口平台迁移而来的全新模块，独立于既有「接口测试」 ──
import { ApiCenterProvider } from "./pages/apicenter/ApiCenterContext.jsx";
const ApiCenterLayout = lazy(() => import("./pages/apicenter/ApiCenterLayout.jsx"));
const ApiCenterDashboard = lazy(() => import("./pages/apicenter/DashboardPage.jsx"));
const ApiCenterProjects = lazy(() => import("./pages/apicenter/ProjectsPage.jsx"));
const ApiCenterOperations = lazy(() => import("./pages/apicenter/OperationsPage.jsx"));
const ApiCenterScenarios = lazy(() => import("./pages/apicenter/ScenariosPage.jsx"));
const ApiCenterScenarioDetail = lazy(() => import("./pages/apicenter/ScenarioDetailPage.jsx"));
const ApiCenterEnvironments = lazy(() => import("./pages/apicenter/EnvironmentsPage.jsx"));
const ApiCenterVariables = lazy(() => import("./pages/apicenter/VariableSetsPage.jsx"));
const ApiCenterDatasets = lazy(() => import("./pages/apicenter/DatasetsPage.jsx"));
const ApiCenterFixtures = lazy(() => import("./pages/apicenter/FixturesPage.jsx"));
const ApiCenterRuns = lazy(() => import("./pages/apicenter/RunsPage.jsx"));
const ApiCenterCoverage = lazy(() => import("./pages/apicenter/CoveragePage.jsx"));
import EmptyProjectGuide from "./components/EmptyProjectGuide.jsx";
import { ProjectProvider, useProject } from "./context/ProjectContext.jsx";
import { api } from "./api.js";

function RequireProject({ children }) {
  const {
    projectId,
    selectedProject,
    loading,
    error,
    refresh,
  } = useProject();
  const [retrying, setRetrying] = useState(false);

  async function retryProjectSync() {
    setRetrying(true);
    try {
      await refresh();
    } catch {
      // ProjectContext retains the synchronization error for this warning.
    } finally {
      setRetrying(false);
    }
  }

  if (loading) return <div className="content">加载中…</div>;
  const hasValidSelection =
    projectId != null &&
    selectedProject != null &&
    String(selectedProject.id) === String(projectId);
  if (!hasValidSelection) return <EmptyProjectGuide error={error} />;
  return (
    <>
      {error && (
        <div className="retry-state" role="alert">
          <span>TeamCycle 项目同步失败，请稍后重试</span>
          <button
            type="button"
            className="btn"
            disabled={retrying}
            onClick={retryProjectSync}
          >
            {retrying ? "同步中…" : "重新同步项目"}
          </button>
        </div>
      )}
      {children}
    </>
  );
}

export default function App() {
  const [user, setUser] = useState(null);

  useEffect(() => {
    api.me().then(setUser).catch(() => setUser(null));
  }, []);

  return (
    <ProjectProvider user={user}>
      <Suspense fallback={<div className="content">加载中…</div>}>
        <Routes>
        {/* Standalone full-screen routes (no AppLayout) */}
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

        {/* All other routes nested inside AppLayout */}
        <Route element={<AppLayout />}>
          <Route path="/" element={<ProtectedRoute><ProjectsPage /></ProtectedRoute>} />
          <Route path="/projects" element={<ProtectedRoute><ProjectsPage /></ProtectedRoute>} />
          <Route path="/profile" element={
            <ProtectedRoute>
              <Suspense fallback={<div className="content">加载中…</div>}>
                <ProfilePage />
              </Suspense>
            </ProtectedRoute>
          } />
          <Route path="/chat" element={<ProtectedRoute><RequireProject><ChatPage /></RequireProject></ProtectedRoute>} />
          <Route path="/workbench/api-assets" element={<ProtectedRoute><RequireProject><ApiAssetsPage /></RequireProject></ProtectedRoute>} />
          <Route path="/skills" element={<ProtectedRoute><SkillsPage /></ProtectedRoute>} />
          <Route path="/config" element={<ProtectedRoute><RequireProject><ConfigPage /></RequireProject></ProtectedRoute>} />
          {/* <Route path="/suites" element={<ProtectedRoute><RequireProject><SuitesPage /></RequireProject></ProtectedRoute>} /> */}
          <Route path="/runs" element={<ProtectedRoute><RequireProject><RunsPage /></RequireProject></ProtectedRoute>} />
          <Route path="/settings/skill-usage" element={
            <ProtectedRoute>
              <Suspense fallback={<div className="content">加载中…</div>}>
                <SkillUsagePage />
              </Suspense>
            </ProtectedRoute>
          } />
          <Route path="/projects/:pid/requirements/:rid/pipeline" element={
            <ProtectedRoute>
              <Suspense fallback={<div className="content">加载中…</div>}>
                <RequirementWorkflowBindingPage />
              </Suspense>
            </ProtectedRoute>
          } />
          <Route path="/projects/:pid/requirements/:rid/workflow-runs/:runId" element={
            <ProtectedRoute>
              <Suspense fallback={<div className="content">加载中…</div>}>
                <RequirementWorkflowRunPage />
              </Suspense>
            </ProtectedRoute>
          } />
          <Route path="/projects/:pid/requirements/:rid/chat" element={
            <ProtectedRoute>
              <RequireProject>
                <Suspense fallback={<div className="content">加载中…</div>}>
                  <RequirementChatPage />
                </Suspense>
              </RequireProject>
            </ProtectedRoute>
          } />
          <Route path="/projects/:pid/requirements" element={
            <ProtectedRoute>
              <Suspense fallback={<div className="content">加载中…</div>}>
                <RequirementsPage />
              </Suspense>
            </ProtectedRoute>
          } />
          <Route path="/pipelines" element={<ProtectedRoute><RequireProject><PipelineListPage /></RequireProject></ProtectedRoute>} />
          <Route path="/pipelines/new" element={<ProtectedRoute><RequireProject><PipelineEditPage /></RequireProject></ProtectedRoute>} />
          <Route path="/pipelines/:id" element={<ProtectedRoute><RequireProject><PipelineDetailPage /></RequireProject></ProtectedRoute>} />
          <Route path="/pipelines/:id/edit" element={<ProtectedRoute><RequireProject><PipelineEditPage /></RequireProject></ProtectedRoute>} />
          <Route path="/pipelines/:id/runs/:runId" element={<ProtectedRoute><RequireProject><PipelineRunPage /></RequireProject></ProtectedRoute>} />
          <Route path="/release" element={<ProtectedRoute><ReleaseBoardPage /></ProtectedRoute>} />
          <Route path="/workspace/api" element={<ProtectedRoute><RequireProject><Navigate to="/workspace/api/scenarios" replace /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/api/assets" element={<ProtectedRoute><RequireProject><ApiAssetsPage /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/api/scenarios" element={<ProtectedRoute><RequireProject><ApiScenarioPage /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/api/scenarios/:scenarioId" element={<ProtectedRoute><RequireProject><ApiScenarioDetailPage /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/api/testing" element={<ProtectedRoute><RequireProject><ApiTestingPage /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/api/environments" element={<ProtectedRoute><RequireProject><ApiEnvironmentPage /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/api/reports" element={<ProtectedRoute><RequireProject><ApiReportPage /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/ui" element={<ProtectedRoute><RequireProject><Navigate to="/workspace/ui/elements" replace /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/ui/elements" element={<ProtectedRoute><RequireProject><UiElementPage /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/ui/cases" element={<ProtectedRoute><RequireProject><UiCasePage /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/ui/plans" element={<ProtectedRoute><RequireProject><UiPlanPage /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/ui/reports" element={<ProtectedRoute><RequireProject><UiReportPage /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/ui/stability" element={<ProtectedRoute><RequireProject><Suspense fallback={<div className="content">加载中…</div>}><UiStabilityPage /></Suspense></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/regression" element={<ProtectedRoute><RequireProject><Navigate to="/workspace/regression/overview" replace /></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/regression/overview" element={<ProtectedRoute><RequireProject><Suspense fallback={<div className="content">加载中…</div>}><RegressionOverviewPage /></Suspense></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/regression/environments" element={<ProtectedRoute><RequireProject><Suspense fallback={<div className="content">加载中…</div>}><RegressionEnvironmentPage /></Suspense></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/regression/data" element={<ProtectedRoute><RequireProject><Suspense fallback={<div className="content">加载中…</div>}><RegressionDataPage /></Suspense></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/regression/tasks" element={<ProtectedRoute><RequireProject><Suspense fallback={<div className="content">加载中…</div>}><RegressionTaskPage /></Suspense></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/regression/tasks/:taskId" element={<ProtectedRoute><RequireProject><Suspense fallback={<div className="content">加载中…</div>}><RegressionTaskDetailPage /></Suspense></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/regression/reports" element={<ProtectedRoute><RequireProject><Suspense fallback={<div className="content">加载中…</div>}><RegressionReportPage /></Suspense></RequireProject></ProtectedRoute>} />
          <Route path="/workspace/regression/operations" element={<ProtectedRoute><RequireProject><Suspense fallback={<div className="content">加载中…</div>}><RegressionOperationsPage /></Suspense></RequireProject></ProtectedRoute>} />
          {/* 接口中心：自包含模块，使用自身 Project 体系，不依赖 RequireProject */}
          <Route path="/apicenter" element={<ProtectedRoute><ApiCenterProvider><ApiCenterLayout /></ApiCenterProvider></ProtectedRoute>}>
            <Route index element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterDashboard /></Suspense>} />
            <Route path="projects" element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterProjects /></Suspense>} />
            <Route path="operations" element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterOperations /></Suspense>} />
            <Route path="scenarios" element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterScenarios /></Suspense>} />
            <Route path="scenarios/new" element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterScenarioDetail /></Suspense>} />
            <Route path="scenarios/:sid" element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterScenarioDetail /></Suspense>} />
            <Route path="environments" element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterEnvironments /></Suspense>} />
            <Route path="variables" element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterVariables /></Suspense>} />
            <Route path="datasets" element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterDatasets /></Suspense>} />
            <Route path="fixtures" element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterFixtures /></Suspense>} />
            <Route path="runs" element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterRuns /></Suspense>} />
            <Route path="coverage" element={<Suspense fallback={<div className="content">加载中…</div>}><ApiCenterCoverage /></Suspense>} />
          </Route>
        </Route>
        </Routes>
      </Suspense>
    </ProjectProvider>
  );
}
