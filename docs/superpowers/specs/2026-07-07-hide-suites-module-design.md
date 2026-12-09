---
comet_change: hide-suites-module
role: technical-design
canonical_spec: openspec
---

# 隐藏测试套件模块 — Design Doc

## 概述

将前端"测试套件"模块从 UI 中隐藏。该模块暂时不需要开放给用户使用，但需保留代码便于后续恢复。

## 修改范围

### 1. Sidebar.jsx — 导航项隐藏

**位置**: `frontend/src/components/Sidebar.jsx` 第 59 行，`NAV_GROUPS` 数组的"系统设置"分组

```js
// 注释掉：
// { key: "suites", label: "测试套件", to: "/suites", needsProject: true },
```

效果：侧边栏不再显示"测试套件"菜单项，其他导航项不受影响。

### 2. App.jsx — 路由隐藏

**位置**: `frontend/src/App.jsx`

- 注释掉 `SuitesPage` 的导入语句
- 注释掉对应的 `<Route>` 路由声明

```js
// 导入注释：
// import SuitesPage from "./pages/SuitesPage.jsx";

// 路由注释：
// <Route path="/suites" element={<ProtectedRoute><RequireProject><SuitesPage /></RequireProject></ProtectedRoute>} />
```

效果：直接访问 `/suites` URL 将无法匹配路由，返回 404。

## 不变内容

- `SuitesPage.jsx` 组件文件完整保留
- `api.js` 中 suites 相关 API 函数保留
- 所有后端 suites 接口保持可用
- 其他前端模块（概览、项目管理、技能管理、模型管理、流程编排、对话、运行历史）完全不受影响

## 恢复方式

取消上述两处注释，重启 Vite dev server 即可。

## 风险与回退

| 风险 | 影响 | 概率 |
|------|------|------|
| 注释遗漏其中一个位置 | 侧边栏有菜单但路由不可访问，或反之 | 低 |
| 误注释其他代码 | 前端编译/运行出错 | 极低（是行级注释） |

回退：取消注释即可。
