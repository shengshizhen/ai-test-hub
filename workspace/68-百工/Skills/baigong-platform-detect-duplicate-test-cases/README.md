# 百工平台-用例去重审计

> **版本**：1.1.0 | **更新时间**：2026-06-30
> **角色**：baigong-platform-detect-duplicate-test-cases（基于 SKILL.md frontmatter 自动同步）


## 功能概述
扫描 Step 5 生成的测试用例与项目历史存量用例，识别 Level 1~4 重复用例，输出 keep/merge/remove 决策清单。在百工 v2.0 链路 Step 5 后、Step 6 前作为 **强联动关卡** 执行，阻断重复用例进 TeamCycle。

## 触发方式

### 触发词
- 自动触发：orchestrator 在 Step 5 用例生成完成后自动调度本关卡
- 用户主动触发：「用例查重」「重复用例」「find duplicates」「duplicate tests」「overlapping tests」「similar tests」「clean up tests」「deduplicate」

### 调用示例
```
用户: "用例查重"
```

## 输入
- 必填：Step 5 产物 `06测试用例/*.md` / `*.xlsx` / `*.json`
- 可选：项目历史存量 `/tests/*.md`（手工）、`*.feature`（Gherkin）、`*.spec.ts` / `*.test.js` / `*.cy.js`（自动化）

## 输出
- 主报告：`06测试用例/duplicate-audit/<需求名>-重复用例审计报告.md`
- 决策清单：`06测试用例/duplicate-audit/decision-list.json`（含 keep / merge / remove 标记 + canonical ID 引用）
- 状态回写：`流程状态记录` 5.5_dedup 节点

## v2.0 链路定位

本 skill 是百工测试 v2.0 主链路的 **强联动关卡 (Step 5.5)**，位于 Step 5 (testcase-generator) 与 Step 6 (testcase-requirement) 之间。

上游：Step 5 (testcase-generator) 生成 06测试用例/*.md + *.xlsx + *.json 后自动调度
下游：Step 6 (testcase-requirement) 在 Phase 0.5 读取决策清单 decision-list.json，Level 1/2 未确认则阻塞上传

v2.0 链路位置：**Step 5.5 用例去重审计关卡 (R-022)**，对应规则见 `baigong-platform-common/本文件` R-022 章节。

## 检测算法 (4 个 Level)

| Level | 名称 | 判定标准 | 默认动作 |
|---|---|---|---|
| L1 | 完全重复 | 步骤 / 预期 / 前置 三元组完全一致 | remove (保留 canonical) |
| L2 | 语义重复 | 步骤不同但目标/预期等价（向量相似度 ≥ 0.92） | merge / remove |
| L3 | 重叠子集 | A 用例步骤 ⊇ B 用例步骤 | remove B (保留 A) |
| L4 | 冗余变体 | 仅步骤顺序/参数不同，业务目标一致 | merge |

算法详情见：`本文件内的去重规则`

## 强制规则
- 完整规则见本文件。 (R-022)
- 决策清单 schema: `decision-list.json` 含 metadata + decisions 两段, 字段约束见 SKILL.md

## 完成自检

- [x] 输出 `06测试用例/duplicate-audit/<需求名>-重复用例审计报告.md`
- [x] 报告含 4 个 Level 分类汇总 + 每组的 keep/merge/remove 建议
- [x] `decision-list.json` 格式合法, 字段符合 schema (含 scanner_version)
- [x] `流程状态记录` 5.5_dedup 节点已写入
- [x] Level 1 / Level 2 重复 `user_confirmed=false` 时 Step 6 必须等用户确认
- [x] v2.0 链路定位: 本 skill 是 Step 5.5 强联动关卡 (R-022)

## 变更历史（v<x.y.z> 节按时间倒序追加）

### v1.1.0 - 2026-06-30
- 🔴 R-022 全链路贯通: 本文件 R-022 章节同步登记
- 📋 decision-list.json schema 标准化: 含 metadata + decisions, Level 1~4 字段约束
- 🔗 流程状态记录 5.5_dedup 节点 schema 与 Step 6 闸门契约固化
- 🔄 联动变更: orchestrator/README 调度链插 5.5, testcase-requirement Phase 0.5 闸门落地, testcase-generator 上游职责声明
- 📚 新建 README.md (R-001 合规: SKILL.md ↔ README.md 同步)

### v1.0.0 - 2026-06-30
- 重命名: `detect-duplicate-test-cases` → `baigong-platform-detect-duplicate-test-cases` (统一 baigong- 前缀)
- 登记: 插入百工 v2.0 链路 ⑤ ~ ⑥ 步之间, 强联动关卡 (R-022)
- 模板: 改写为 baigong 标准模板 (补 version / last_updated / chain_position / 完成自检)
- 引用: 同步更新 `本文件内的去重规则`

---
*最后更新: 2026-06-30*
