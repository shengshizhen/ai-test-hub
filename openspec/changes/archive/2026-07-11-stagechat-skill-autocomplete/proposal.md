# 对话模块输入框输入 / 后不显示技能提示

## 问题描述

对话模块（StageChat）中输入 `/` 后，没有弹出可用技能的下拉提示框。用户需要手动输入完整技能名称，体验不佳。

## 根因分析

1. `handleInputChange` 中 `allSkills.length > 0` 条件不满足，`allSkills` 为空
2. `allSkills` 初始值来自 `graph.nodes[*].data.skill`，但运行时阶段节点不一定绑定了 skill
3. `api.listSkills()` 异步加载系统级技能，但可能返回空或调用失败（.catch 静默吞错）
4. 用户 pipeline 中未绑定 skill 到 graph 节点时，`allSkills` 无从填充

## 修复目标

1. 确保 `api.listSkills()` 加载的技能可靠地填充到 `allSkills`
2. 即使 API 失败，也给出有意义的提示
