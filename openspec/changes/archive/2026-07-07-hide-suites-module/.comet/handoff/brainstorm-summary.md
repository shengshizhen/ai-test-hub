# Brainstorm Summary

- Change: hide-suites-module
- Date: 2026-07-07

## 确认的技术方案

方案 A：纯注释。在 Sidebar.jsx 的 NAV_GROUPS 中注释 suites 导航项，在 App.jsx 中注释 SuitesPage 导入及路由。

## 关键取舍与风险

- 方案 B（环境变量开关）被否决：过度设计，不值得为临时隐藏加配置系统
- 风险极低，仅前端视图层，不涉及后端

## 测试策略

修改后手动验证：
1. 侧边栏不再显示"测试套件"
2. 访问 /suites 返回 404 或重定向
3. 其他导航项不受影响

## Spec Patch

无。
