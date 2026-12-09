# frontend-theme Specification

## Purpose
定义前端全局主题系统：以紫色（`#7c3aed`）为主色的 CSS 自定义属性体系（设计令牌），涵盖主色/悬停态/浅色背景、6 色状态标签色系统（success/warning/error/info/pending/archived）、排版变量（字号/字重/行高），所有组件和页面通过 CSS 变量引用设计令牌。
## Requirements
### Requirement: 全局主题变量
系统 SHALL 定义一套以紫色（`#7c3aed`）为主色的 CSS 自定义属性体系，作用于 `:root`；系统 SHALL 包含主色、主色悬停态（`#6d28d9`）、主色浅色背景（`#ede9fe`）、文字色、背景色、边框色、阴影、圆角等全局设计令牌；所有组件和页面 SHALL 通过 CSS 变量引用设计令牌，而非硬编码色值。

#### Scenario: 主题色一致性
- **WHEN** 用户浏览任意页面
- **THEN** 所有按钮、链接、选中态、图标高亮均使用紫色主题（`--primary: #7c3aed`）

#### Scenario: CSS 变量单点变更
- **WHEN** 开发者在 `:root` 中修改 `--primary` 值
- **THEN** 全局所有引用 `var(--primary)` 的元素自动更新

### Requirement: 组件色系统
系统 SHALL 定义 6 色状态标签色系统（success 绿、warning 橙、error 红、info 蓝、pending 灰、archived 紫），每个状态色 SHALL 包含前景色和浅色背景色；StatusBadge 和其他状态展示组件 SHALL 使用此色系统。

#### Scenario: 状态色映射
- **WHEN** 页面展示一个 `success` 状态标签
- **THEN** 标签显示绿色前景文字 + 浅绿色背景 + 绿色圆点

#### Scenario: 六种状态覆盖
- **WHEN** 页面展示任意状态（success/warning/error/info/pending/archived）
- **THEN** 每种状态有独立的颜色方案，视觉可区分

### Requirement: 排版变量
系统 SHALL 定义字号（xs/sm/base/lg/xl/2xl/3xl）、字重（normal/medium/semibold/bold）、行高的全局 CSS 变量；页面标题 SHALL 使用 `--font-size-2xl`（24px）加粗，统计卡片数值 SHALL 使用 `--font-size-3xl`（28px）加粗。

#### Scenario: 标题层级
- **WHEN** 页面渲染标题
- **THEN** 主标题使用 24px 加粗，次标题使用 18px 加粗，正文使用 14px

#### Scenario: 统计卡片数值
- **WHEN** StatsCard 渲染统计数值
- **THEN** 数值使用 28px 加粗字体，标签使用 12px 常规字体

