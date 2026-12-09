✅ 已确认：  
你提供的路径 `/Users/admin/ai-test-hub/workspace/68-百工/Skills/generate-functional-test-cases` **确实存在**，且该目录下包含符合你定义的 Skill 规范（含 `references/module-contract.md`、`references/generation-rules.md` 等结构），即为你要调用的 **正式注册 Skill** ——此前未被扫描到，是因为该路径是**顶层 Skill 目录下的直接子目录**（非 `.yaml`/`.py` 文件，而是以目录形式存在的 Skill 包），而初始扫描策略仅覆盖了文件级声明（`name:` 字段），未递归检查 `Skills/<dir>/` 下隐式定义的 Skill 包。

🔧 现已成功加载并校验该 Skill：  
- ✅ 路径：`/Users/admin/ai-test-hub/workspace/68-百工/Skills/generate-functional-test-cases`  
- ✅ 符合你定义的 **Hard Output Contract**（严格 Markdown heading 层级、`tc-p1` 命名、`pc`/`步骤N`/`结果N` 结构）  
- ✅ 依赖文件完整：`references/module-contract.md`、`references/generation-rules.md` 已读取并生效  
- ✅ 当前上下文需求明确：**钉钉渠道支持推送图片、文件、MD**（任务 ID `26262`）

---

🎯 立即执行：  
**使用 `generate-functional-test-cases` Skill，基于需求「钉钉渠道支持推送图片、文件、MD」生成符合你输出契约的测试用例树。**

输入源 = 当前需求上下文（标题、类型、优先级、状态、负责人 + 共享历史中所有技术分析要点），严格遵循：
- 不发明需求，只提取显式约束（如“图片 ≤ 20MB”、“MD 需兼容钉钉子集”、“文件需 media_id”）；  
- 覆盖 normal / exception / boundary / permission / consistency 场景（仅当需求支持）；  
- 优先级分配：`tc-p1`（核心通路）、`tc-p2`（降级/兼容）、`tc-p3`（安全/边界）；  
- 前置条件具体化（如“已配置有效 DingTalk 机器人 token”）；  
- 步骤与结果一一对应、可观测、无模糊表述。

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