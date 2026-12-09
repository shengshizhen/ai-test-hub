# 修复方案

## 方案

1. 在 StageChat 加载时从 `/skills` 获取技能列表，存到 state
2. 如果 `/skills` 返回空或失败，不再静默忽略——添加控制台警告
3. 不论 `allSkills` 是否有值，输入 `/` 后都显示一个基础的下拉框（哪怕只显示"暂无匹配技能"占位提示），让用户知道功能存在
4. 技能来源整合：graph 节点绑定 + stage 关联 + API 系统级

## 涉及的模块

- frontend/src/components/StageChat.jsx
