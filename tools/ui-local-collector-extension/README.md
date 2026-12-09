# AI Test Hub UI 本地采集器

这是第四期最小版本的 Chrome/Edge Manifest V3 扩展。它在用户主动点击时采集当前活动标签页的完整 DOM HTML 和可见区域截图，然后上传到 AI Test Hub，由服务端复用现有 web-page-extractor Skill、截图融合和元素入库链路。

## 安装

### Chrome

1. 打开 `chrome://extensions`。
2. 开启右上角“开发者模式”。
3. 点击“加载已解压的扩展程序”。
4. 选择本目录 `tools/ui-local-collector-extension`。

### Edge

1. 打开 `edge://extensions`。
2. 开启左侧“开发人员模式”。
3. 点击“加载解压缩的扩展”。
4. 选择本目录。

## 配置与采集

1. 在 AI Test Hub 中选择项目，进入“工作台 → 智能 UI → 元素管理”。
2. 点击“本地采集器”并创建采集器。
3. 将一次性连接信息填写到扩展，点击“保存并测试连接”。
4. 在 Chrome/Edge 打开目标页面并完成 SSO、MFA 或 VPN 内网页面登录。
5. 保持目标页面为当前活动标签页，点击扩展中的“采集当前页面”。
6. 在平台“上传记录”查看解析结果，在元素列表查看入库元素。

## 点选单个元素

1. 按上面的步骤完成采集器连接。
2. 打开目标业务页面，并保持该页面为当前活动标签页。
3. 点击扩展中的“开始点选元素”。
4. 回到业务页面，鼠标悬浮时会显示蓝色高亮框。
5. 点击目标元素；本次点击不会触发业务操作，而是保存元素信息。
6. 回到 AI Test Hub 的“元素管理 → 待审核”，确认名称、页面和定位器。
7. 点击“采纳”后，该元素才会参与 PageObject 封装和 UI 自动化脚本生成。

点选保存的主定位器会使用 Playwright 表达式，例如 `page.getByRole(...)`、`page.getByPlaceholder(...)` 或 `page.locator(...)`，便于后续直接生成 PageObject 和脚本。

## 安全边界

- 仅在用户主动点击时读取页面。
- 不读取或上传 Cookie、LocalStorage、SessionStorage、Authorization Header、账号密码和 MFA 信息。
- 不自动全页面扫描；点选模式每次只保存用户点击的单个元素。
- 平台数据库只保存采集器令牌摘要。
- 当前版本截图范围为浏览器可见区域，不包含自动滚动拼接。
