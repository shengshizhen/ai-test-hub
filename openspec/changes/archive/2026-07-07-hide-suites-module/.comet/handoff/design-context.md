# Comet Design Handoff

- Change: hide-suites-module
- Phase: design
- Mode: compact
- Context hash: 23d3cc54aea7b1419e8c866f269ff2ae3c48d2fcad4f3d086821edc51c360225

Generated-by: comet-handoff.sh

OpenSpec remains the canonical capability spec. This handoff is a deterministic, source-traceable context pack, not an agent-authored summary.

## openspec/changes/hide-suites-module/proposal.md

- Source: openspec/changes/hide-suites-module/proposal.md
- Lines: 1-29
- SHA256: 810f7c488db96c49f564970ff9b0833d48b0d735464624b5d96a7e7aa5104bdd

```md
# 隐藏前端测试套件模块

## 问题背景

"测试套件"模块当前在侧边栏导航和路由中可见，但该功能暂时不需要开放给用户使用。为避免用户困惑，需要将其从前端 UI 中隐藏。

## 目标

- 将前端"测试套件"模块暂时隐藏，不在侧边栏显示
- 移除 `/suites` 路由，直接访问返回 404 或重定向到首页
- 仅注释代码，不做删除，方便后续恢复

## 范围

- **Sidebar.jsx**：从 `NAV_GROUPS` 中注释掉 suites 导航项
- **App.jsx**：注释掉 `/suites` 路由及 `<SuitesPage />` 导入

## 非目标

- 不修改或删除 `SuitesPage.jsx` 页面组件
- 不修改后端 API（suites 相关端点保持可用）
- 不修改 api.js（接口函数保留）
- 不影响其他前端模块

## 验收场景

1. 侧边栏"系统设置"分组不再显示"测试套件"菜单项
2. 直接访问 `/suites` 路径返回 404 或重定向
3. 取消注释 Sidebar.jsx 和 App.jsx 中对应代码即可完全恢复
```

## openspec/changes/hide-suites-module/design.md

- Source: openspec/changes/hide-suites-module/design.md
- Lines: 1-39
- SHA256: 50a80b8e62ac5cdde9b78b2d5a1aab6cce2286bae276cb8da7bc81a3338c4563

```md
# 隐藏测试套件模块 — 设计

## 架构影响

无。纯前端 UI 变更，不涉及后端、数据库或 API。

## 修改方案

### 1. Sidebar.jsx — 注释导航项

在 `NAV_GROUPS` 数组的"系统设置"分组中，注释掉 suites 条目：

```js
// 修改前：
{ key: "suites", label: "测试套件", to: "/suites", needsProject: true },

// 修改后（注释保留）：
// { key: "suites", label: "测试套件", to: "/suites", needsProject: true },
```

### 2. App.jsx — 注释路由

注释掉 suites 路由及其组件导入：

```js
// import SuitesPage from "./pages/SuitesPage.jsx";    ← 保留导入注释

// 注释路由：
// <Route path="/suites" element={<ProtectedRoute><SuitesPage /></ProtectedRoute>} />
```

## 恢复方式

取消上述两处注释即可恢复，无需其他操作。

## 风险

- 低。仅涉及前端视图层，无数据影响
- 路由注释后，用户无法通过 URL 直接访问该页面
```

## openspec/changes/hide-suites-module/tasks.md

- Source: openspec/changes/hide-suites-module/tasks.md
- Lines: 1-6
- SHA256: 7a134f139a8584c73a328f4e5581d93ede0b7f8d0c06a2db11c4c3b89a350b6d

```md
# 隐藏测试套件模块 — 任务清单

- [x] **需求确认**: 完成需求澄清与 proposal 确认
- [ ] **T1: 注释 Sidebar.jsx 导航项** — 从 `NAV_GROUPS` 中注释 suites 菜单项
- [ ] **T2: 注释 App.jsx 路由** — 注释 `/suites` 路由及相应导入
- [ ] **T3: 验证** — 确认侧边栏无"测试套件"、访问 `/suites` 返回 404
```

