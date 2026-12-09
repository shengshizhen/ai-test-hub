# frontend-layout Specification

## Purpose
定义前端全局布局系统：220px 固定侧边栏导航（Sidebar，含 Logo 区、项目切换器、主导航分组菜单）、56px 固定顶栏（TopBar，含面包屑、搜索框、用户操作区）、以及跨页面复用的通用 UI 组件（StatsCard 统计卡片、StatusBadge 状态标签、Breadcrumb 面包屑、SearchBox 防抖搜索框、Toast 增强通知）。
## Requirements
### Requirement: 侧边栏导航
系统 SHALL 提供固定宽 220px 的左侧侧边栏（Sidebar），包含 Logo 区、项目切换器、主导航菜单；侧边栏 SHALL 在页面切换时保持挂载不刷新；当前活跃菜单项 SHALL 高亮显示（紫色背景 + 白色文字）。

#### Scenario: 侧边栏常驻
- **WHEN** 用户在页面间切换
- **THEN** 侧边栏保持渲染不闪烁，当前路由对应的菜单项高亮

#### Scenario: 项目切换
- **WHEN** 用户点击项目切换器
- **THEN** 显示项目下拉列表，选择后切换上下文并刷新内容区

#### Scenario: 导航菜单项
- **WHEN** 侧边栏渲染
- **THEN** 显示导航项：概览、项目管理、需求管理、技能管理、模型管理、流程编排、用例集、对话、Run 历史

#### Scenario: 导航分组
- **WHEN** 侧边栏渲染导航菜单
- **THEN** 导航项分为两组：主导航（概览、项目管理）和测试工作流（需求管理、技能管理、模型管理、流程编排、用例集、对话、Run 历史），两组间以视觉分隔线区分

### Requirement: 顶栏
系统 SHALL 在内容区顶部提供固定高 56px 的顶栏（TopBar），包含面包屑导航、全局搜索框、用户操作区（通知图标 + 用户头像/退出）；面包屑 SHALL 根据当前路由动态生成。

#### Scenario: 面包屑导航
- **WHEN** 用户访问 `/pipelines/123/edit`
- **THEN** 顶栏显示面包屑：流程编排 > Pipeline 名称 > 编辑

#### Scenario: 全局搜索
- **WHEN** 用户在搜索框输入关键词并回车
- **THEN** 系统执行全局搜索并展示结果

### Requirement: 统计卡片组件
系统 SHALL 提供 StatsCard 组件（4 列网格），每个卡片包含图标、数值（28px bold）、标签文字；StatsCard SHALL 接收 `icon`、`value`、`label`、`color` props；卡片 SHALL 带圆角、浅色背景、悬停微动效。

#### Scenario: 四列统计展示
- **WHEN** 页面顶部渲染 StatsCard
- **THEN** 显示 4 列等宽统计卡片，每列含图标 + 数值 + 标签

#### Scenario: 数值格式化
- **WHEN** StatsCard 接收数值 > 999
- **THEN** 显示千位分隔符（如 1,234）

### Requirement: 状态标签组件
系统 SHALL 提供 StatusBadge 组件，包含颜色圆点（`.status-dot`）+ 状态文字；StatusBadge SHALL 接收 `status` prop（success/warning/error/info/pending/archived），映射到对应色系。

#### Scenario: 六色渲染
- **WHEN** StatusBadge 接收任意有效 status 值
- **THEN** 渲染对应颜色的圆点 + 状态文字

#### Scenario: 未知状态回退
- **WHEN** StatusBadge 接收未定义的 status 值
- **THEN** 使用默认灰色渲染，不崩溃

### Requirement: 面包屑组件
系统 SHALL 提供 Breadcrumb 组件，接收 `items` 数组（`{label, path?}`），渲染为 `> ` 分隔的面包屑路径；最后一项 SHALL 为非链接纯文本（当前页），前面各项 SHALL 为可点击链接。

#### Scenario: 多级面包屑
- **WHEN** Breadcrumb 接收 3 个 items
- **THEN** 渲染为 "项目 > 流程编排 > Pipeline 名称"，前两项可点击

### Requirement: 搜索框组件
系统 SHALL 提供 SearchBox 组件，包含搜索图标 + 输入框 + 清除按钮；SearchBox SHALL 支持 `placeholder`、`onSearch`、`debounceMs`（默认 300ms）props。

#### Scenario: 防抖搜索
- **WHEN** 用户连续输入 "hello"
- **THEN** 仅在停止输入 300ms 后触发 `onSearch`

#### Scenario: 清除搜索
- **WHEN** 用户点击清除按钮
- **THEN** 输入框清空并触发 `onSearch('')`

### Requirement: 项目表格网格布局
系统 SHALL 在所有项目管理页面（项目管理、需求管理、模型管理等）的表格中采用 CSS Grid `repeat(N, 1fr)` 均分列宽布局，列数 N 与表格实际列数一致；操作列中的按钮 SHALL NOT 设置固定 `minWidth`，SHALL 根据中文字数自适应宽度。

#### Scenario: 均分列宽
- **WHEN** 任意项目管理页面的数据表格渲染
- **THEN** 各列等宽分布（使用 `grid-template-columns: repeat(N, 1fr)`），不出现固定像素列宽

#### Scenario: 操作按钮自适应
- **WHEN** 操作列按钮文本为不同字数的中文（如"编辑"、"测试"、"默认"、"删除"）
- **THEN** 按钮宽度根据文本字数自动伸缩，不设最小宽度限制

### Requirement: Toast 增强
系统 SHALL 在现有 Toast 系统（error/success 变体）基础上增强 success 变体的视觉样式：绿色图标 + 绿色边框 + 浅绿色背景；Toast SHALL 支持 3 秒自动消失。

#### Scenario: 成功 Toast
- **WHEN** 操作成功触发 success Toast
- **THEN** 显示绿色 Toast 通知，3 秒后自动消失

