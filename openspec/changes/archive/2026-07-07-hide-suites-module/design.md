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
