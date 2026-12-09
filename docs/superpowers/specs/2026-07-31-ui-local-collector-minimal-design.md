# UI 本地采集器最小版本设计

## 目标

为智能 UI 元素管理增加 Chrome/Edge 扩展式本地采集器，使用户能够在已登录的当前标签页中采集内网、VPN、SSO/MFA 页面，并将 HTML 与可见区域截图上传到服务端，继续复用现有 web-page-extractor Skill、截图融合、上传记录和元素入库链路。

## 范围

- 项目级本地采集器注册、一次性访问令牌、令牌轮换和删除。
- 扩展每 30 秒发送心跳，平台按 90 秒窗口计算在线/离线状态。
- Chrome/Edge 当前活动标签页采集 URL、标题、完整 DOM HTML 和可见区域截图。
- 采集数据上传后创建普通元素导入任务，capture_mode 为 local_collector。
- 服务端执行现有 Skill 与多模态解析，结果进入上传记录和元素库。
- 元素管理页面提供本地采集器管理抽屉，显示在线状态、版本、浏览器、最后心跳和最近采集时间。
- 仓库提供可直接“加载已解压扩展程序”的 Manifest V3 扩展目录和使用说明。

## 非目标

- 不接管或自动操作用户浏览器。
- 不读取、导出或上传 Cookie、LocalStorage、账号密码和 MFA 信息。
- 不实现全页滚动截图、录制操作、CDP 调试连接和自动页面状态探索。
- 不修改项目管理、需求流水线和流程编排模块。

## 架构

1. 用户在元素管理中创建项目级采集器，平台只返回一次明文令牌，数据库仅保存 SHA-256 摘要。
2. 用户将平台地址、项目 ID、采集器 ID 和令牌配置到 Chrome/Edge 扩展。
3. 扩展后台 Service Worker 定时调用心跳接口，平台记录版本、浏览器和最后在线时间。
4. 用户在目标标签页点击“采集当前页面”，扩展通过 activeTab 与 scripting 权限读取 DOM，通过 captureVisibleTab 获取截图。
5. 扩展使用采集器令牌上传 multipart 数据；后端验证项目、采集器和令牌后保存文件。
6. 后端调用现有 process_ui_element_import，复用 Skill、AI 视觉融合、元素同步和上传记录。

## 数据模型

### AutomationUiLocalCollector

- project_id
- name
- token_hash
- enabled
- platform
- browser
- version
- capabilities
- last_seen_at
- last_capture_at
- created_at
- updated_at

### AutomationUiPageImport 扩展

- collector_id，可空外键，采集器删除时 SET NULL。
- capture_mode 使用 local_collector 标识本地采集。

## API

用户登录接口：

- POST /api/projects/{pid}/automation/ui/local-collectors
- GET /api/projects/{pid}/automation/ui/local-collectors
- POST /api/projects/{pid}/automation/ui/local-collectors/{id}/rotate-token
- DELETE /api/projects/{pid}/automation/ui/local-collectors/{id}

扩展令牌接口：

- POST /api/projects/{pid}/automation/ui/local-collectors/{id}/heartbeat
- POST /api/projects/{pid}/automation/ui/local-collectors/{id}/captures

扩展接口使用 X-Collector-Token，不依赖用户 Cookie 或 JWT。

## 安全

- 明文采集器令牌只在创建和轮换响应中返回一次。
- 数据库只保存令牌 SHA-256 摘要，并使用常量时间比较。
- 采集器严格绑定项目，跨项目 ID 无法复用。
- 扩展只在用户主动点击时读取当前标签页，不后台抓取页面内容。
- 服务端只接受 HTML/HTM 和 PNG/JPEG/WebP 截图，并限制上传大小。
- 不上传 Cookie、Authorization、LocalStorage 或 SessionStorage。

## 验收标准

- 创建采集器后可得到一次性配置令牌。
- 正确令牌心跳后页面显示在线；超过 90 秒显示离线。
- 错误令牌和跨项目调用返回 403。
- 扩展可采集当前已登录页面并上传 HTML 与截图。
- 上传记录显示本地采集来源、页面 URL、状态和解析结果。
- 解析出的元素进入当前项目元素库。
