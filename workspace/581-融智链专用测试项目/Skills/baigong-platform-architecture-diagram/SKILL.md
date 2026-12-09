---
name: baigong-platform-architecture-diagram
description: "百工平台专属架构图生成，基于通用architecture-diagram封装。内置百工平台特定架构模板，自动注入百工特征，强制颜色规范，自动上传飞书。"
version: 1.2.0
last_updated: 2026-06-26
allowed-tools: [read, write, exec, message]
---

## 输入与依赖规则（最高优先级）

- 本 skill 只要求一个输入文档或一段用户提供的需求/测试内容即可执行。
- 不要求同时提供上游产物、历史资料、状态记录、快照、审计清单或其它依赖文件。
- 分析、生成和判断只基于当前输入内容；如果输入内容里没有某类信息，标记为「未提供/无法判断」，不得因缺少依赖文件而阻塞。
- 文中提到的历史资料、数量快照、去重清单、流程状态、上游/下游产物仅作为可选参考或可选输出，不作为执行前置条件。
---

---
## 🔴🔴🔴 R-012 PNG 交付必须完成不可裸交 .mmd（2026-06-11 用户多次纠正）
### 背景

本 skill 生成架构图时可使用本地 mermaid CLI / Kroki / Puppeteer 渲染 PNG，但这些不是输入依赖。多次出现「.mmd 有但 PNG 未生成」裸交付，被用户反复纠正。
### R-012.1 渲染优先级
```
1. 本地 mmdc CLI（mermaid-cli）  → 首选
2. Kroki 公共服务 https://kroki.io/mermaid/png   → 备选1
3. Puppeteer + headless Chrome   → 备选2
4. Python mermaid 库（mermaid-py 默认依赖 nodejs）→ 备选3
5. 默认提示用户手工到 mermaid.live   → 底线
```

### R-012.2 PNG 生成失败的处置
| 场景 | 处置 |
|---|---|
| mmdc 未安装 | 主动 `npm install -g @mermaid-js/mermaid-cli`，成功后重试 |
| Kroki 超时/限流 | 减小图表复杂度后重试，还不行退 Puppeteer |
| 都不行 | **明说 PNG 未生成**，生成 `.mmd` + `RENDER_TODO.md` 提示用户手动渲染 |
| 用户接受 .mmd 裸交 | 记入 `流程状态记录` 的 `2_architecture.status = completed_no_png` |

### R-012.3 交付检查清单
本 skill 报完成前必须自检：
- [ ] `.mmd` 文件存在
- [ ] `.png` 文件存在（文件头验证 前8字节）
- [ ] `.png` 文件大小 > 1KB（防空文件）
- [ ] 如 PNG 缺失：生成 `RENDER_TODO.md` + 上报 `completed_no_png`

### R-012.4 历史教训

| 日期 | 事件 |
|---|---|
| 2026-06-11 | 本需求多次交付 .mmd 但 PNG 渲染失败，用户多次要求裸交；规则固化为不裸交 |

---
