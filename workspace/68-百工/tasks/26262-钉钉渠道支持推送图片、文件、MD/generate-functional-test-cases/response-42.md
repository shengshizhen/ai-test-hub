```markdown
# 测试用例
## 钉钉消息富媒体能力
### Markdown 消息推送
#### tc-p1:发送标准 Markdown 消息（标题、加粗、列表、链接）
##### pc:已配置具备「发送群消息」权限的企业自建应用，并获取有效 access_token
###### 已通过 DingTalk OpenAPI 获取 access_token，且 token 未过期
##### 步骤1:调用 send 接口，msgtype=markdown，text 字段包含 # 标题、**加粗**、- 列表项、[链接](https://example.com)
###### 结果1:返回 HTTP 200，response.body.errcode=0，消息在 PC/iOS/Android 端均正确渲染标题、加粗、列表、可点击链接
#### tc-p2:发送含钉钉不支持语法的 Markdown（表格、脚注、HTML）
##### pc:已配置具备「发送群消息」权限的企业自建应用，并获取有效 access_token
###### 已通过 DingTalk OpenAPI 获取 access_token，且 token 未过期
##### 步骤1:调用 send 接口，msgtype=markdown，text 字段包含 | 表格 |、[^1] 脚注、<span>HTML</span>
###### 结果1:返回 HTTP 200，response.body.errcode=0，PC 端表格渲染为纯文本对齐，iOS/Android 端表格不显示，脚注和 HTML 标签被自动移除，无报错
#### tc-p3:发送含 XSS 注入尝试的 Markdown（javascript:alert()、onerror=）
##### pc:已配置具备「发送群消息」权限的企业自建应用，并获取有效 access_token
###### 已通过 DingTalk OpenAPI 获取 access_token，且 token 未过期
##### 步骤1:调用 send 接口，msgtype=markdown，text 字段包含 [恶意链接](javascript:alert('xss'))、<img onerror="alert(1)" src=x>
###### 结果1:返回 HTTP 200，response.body.errcode=0，所有注入代码被钉钉前端完全过滤，消息正文显示为纯文本 `[恶意链接](javascript:alert('xss'))`，无弹窗/执行
### 图片消息推送
#### tc-p1:上传并发送合规 JPG 图片（≤5MB，尺寸适配）
##### pc:已配置具备「发送群消息」权限的企业自建应用，并获取有效 access_token
###### 已通过 DingTalk OpenAPI 获取 access_token，且 token 未过期
##### 步骤1:调用 media/upload 接口，type=image，上传本地 test.jpg（4.2MB，1920x1080）
###### 结果1:返回 HTTP 200，response.body.media_id 存在且非空，media_id 可用于后续消息发送
##### 步骤2:调用 send 接口，msgtype=image，body.media_id=步骤1 返回的 media_id
###### 结果2:返回 HTTP 200，response.body.errcode=0，消息卡片在 PC/iOS/Android 端均显示缩略图，点击可查看原图
#### tc-p2:上传超限 PNG 图片（>20MB）
##### pc:已配置具备「发送群消息」权限的企业自建应用，并获取有效 access_token
###### 已通过 DingTalk OpenAPI 获取 access_token，且 token 未过期
##### 步骤1:调用 media/upload 接口，type=image，上传 local-big.png（21.3MB）
###### 结果1:返回 HTTP 400，response.body.errcode=40037，response.body.errmsg="file size too large"
#### tc-p3:上传非法格式文件（.exe）伪装为 image
##### pc:已配置具备「发送群消息」权限的企业自建应用，并获取有效 access_token
###### 已通过 DingTalk OpenAPI 获取 access_token，且 token 未过期
##### 步骤1:调用 media/upload 接口，type=image，上传 fake.jpg（实际为 PE 文件头）
###### 结果1:返回 HTTP 400，response.body.errcode=40039，response.body.errmsg="invalid file type"
### 文件消息推送
#### tc-p1:上传并发送合规 PDF 文件（≤20MB，非敏感内容）
##### pc:已配置具备「发送群消息」权限的企业自建应用，并获取有效 access_token
###### 已通过 DingTalk OpenAPI 获取 access_token，且 token 未过期
##### 步骤1:调用 media/upload 接口，type=file，上传 contract.pdf（8.7MB，无病毒）
###### 结果1:返回 HTTP 200，response.body.media_id 存在且非空
##### 步骤2:调用 send 接口，msgtype=file，body.media_id=步骤1 返回的 media_id
###### 结果2:返回 HTTP 200，response.body.errcode=0，消息显示为「文件卡片」，标题=contract.pdf，点击可下载
#### tc-p2:上传含敏感词的 DOCX 文件（触发内容安全拦截）
##### pc:已集成阿里云内容安全 API 并开启文档扫描
###### 内容安全服务已启用，策略配置为「含违禁词则拦截」
##### 步骤1:调用 media/upload 接口，type=file，上传 report.docx（含「翻墙」关键词）
###### 结果1:返回 HTTP 200，response.body.errcode=0，但 response.body.safescore=0，response.body.suggestion="block"，media_id 不可用于 send
##### 步骤2:尝试用该 media_id 调用 send 接口
###### 结果2:返回 HTTP 400，response.body.errcode=40042，response.body.errmsg="media_id blocked by content security"
#### tc-p3:发送文件消息后，验证临时链接有效期（24小时）
##### pc:已成功发送文件消息并获取消息 ID
###### 消息已成功投递，钉钉后台记录该消息 ID 对应文件 media_id
##### 步骤1:在发送后 25 小时，通过钉钉客户端点击该文件卡片下载链接
###### 结果1:跳转至 404 页面或提示「链接已失效」，HTTP 状态码为 404 或 410
```