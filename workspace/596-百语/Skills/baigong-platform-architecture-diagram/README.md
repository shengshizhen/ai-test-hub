# 百工平台-架构图生成

> **版本**：1.2.0 | **更新时间**：2026-06-26
> **角色**：baigong-platform-architecture-diagram（基于 SKILL.md frontmatter 自动同步）


## 功能概述
基于需求功能点自动生成系统架构图，支持智能体平台、知识库、多Agent等多种场景。输出Mermaid源文件和PNG正式产物。

## 触发方式

### 触发词
- 架构图
- 生成架构图
- architecture-diagram

### 调用示例
```
用户: "生成这个需求的系统架构图 V1.0.0"
```

## 输入
- 需求功能点分析文档
- 已有系统架构（可选）

## 输出
- Mermaid架构图源文件（.mmd）
- PNG架构图（正式产物）

## v2.0 链路定位

本 skill 接入百工测试 v2.0 主链路, 位置是 **第 ② 步 (架构图生成)**。

上游：requirement-analyzer 输出需求功能点文档 → 喂给本 skill。
下游：本 skill 输出 Mermaid (.mmd) + PNG → 喂给 testscope-analyzer / testplan-generator / testcase-generator。

v2.0 主链路定位：需求分析 (①) → **架构图 (②)** → 范围 (③) → 方案 (④) → 用例 (⑤) → 上传 (⑥) → 报告 (⑦)。


## 强制规则
- 完整规则见本文件。

## 完成自检

- [x] 产物保存路径遵循 `release_version/<版本号>/<需求名>/`
- [x] PNG 必交付（R-012 强制）：先本地 mmdc → Kroki → Puppeteer → mermaid-py → mermaid.live 五级降级
- [x] R-004：产物禁止包含资源/排期/工时内容
- [x] 颜色规范、飞书自动上传链路正常
- [x] v2.0 链路定位：本 skill 位于 `需求分析 → 架构图` 节点（第 ② 步）

## 变更历史（v<x.y.z> 节按时间倒序追加）

### v1.2.0 - 2026-06-26
- ⚙️ R-012 PNG 必交付落地文档化（mmdc / Kroki / Puppeteer / mermaid-py / mermaid.live 五级降级）
- ⚙️ R-004 禁止资源/排期内容补强
- ⚙️ frontmatter 与 README 版本号对齐
---
*最后更新: 2026-06-26*
