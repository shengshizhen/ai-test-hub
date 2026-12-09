# 百工平台-TeamCycle上传

> **版本**：2.1.0 | **更新时间**：2026-07-06
> **角色**：baigong-platform-testcase-requirement（基于 SKILL.md frontmatter 自动同步）


## 功能概述
测试用例生成完成并用户确认后，将用例上传TeamCycle并绑定需求。支持从.md/.xlsx/.json文件解析用例并批量导入。

## 触发方式

### 触发词
- 上传TeamCycle
- 用例上传
- 绑定需求
- testcase-requirement

### 调用示例
```
用户: "上传测试用例到TeamCycle并绑定需求"
```

## 输入
- 测试用例文件（Excel/JSON）
- TeamCycle配置

## 输出
- 用例上传至TeamCycle
- 需求绑定结果
- 执行状态回写

## v2.0 链路定位

本 skill 接入百工测试 v2.0 主链路, 位置是 **第 ⑥ 步 (TeamCycle 上传 + 需求绑定)**。

上游：testcase-generator 输出用例文件 (.md / .xlsx / .json) → 喂给本 skill。
下游：本 skill 输出上传结果 + 状态回写 → 喂给 testreport-generator (第 ⑦ 步) 汇总。

v2.0 主链路定位：用例 (⑤) → **上传 (⑥)** → 报告 (⑦)。R-010 / R-011 在此步强制落地。


## 强制规则
- 完整规则见本文件。

## 完成自检

- [x] 支持 .md / .xlsx / .json 三种输入解析
- [x] R-010 TeamCycle JSON 字段必转换（state / priority / case_type 等）
- [x] R-011 上传后验证 + 状态回写
- [x] 两阶段工作流：Phase 1 纯解析（无需认证）→ 用户确认 → Phase 2 上传
- [x] 用户名/密码/需求名称三件套
- [x] v2.0 链路定位：本 skill 是链路第 ⑥ 步，承接 testcase-generator，喂给用例管理系统

## 变更历史（v<x.y.z> 节按时间倒序追加）

### v2.0.1 - 2026-06-26
- ⚙️ 两阶段工作流强化（Phase 1 parse + Phase 2 upload 显式拆分）
- ⚙️ R-010 / R-011 落地文档化

### v2.0.0 - 2026-06-11
- ✅ 加入 R-010 TeamCycle JSON 字段必转换、R-011 上传后验证
---
*最后更新: 2026-06-26*
