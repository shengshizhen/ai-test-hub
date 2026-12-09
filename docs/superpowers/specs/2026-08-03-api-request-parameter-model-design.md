# 接口请求参数模型设计

## 1. 背景

当前接口管理同时保存 `path`、`url` 和 `request_schema`，但缺少严格约束：GET Query 可能同时存在于接口地址和参数区；执行器发现 URL 包含 `?` 时会忽略独立 Query；请求参数缺少 Path 模型；Body 无法准确表达表单、文件和二进制请求。

本设计统一接口管理、HAR 导入、场景执行、变量化和版本差异使用的请求参数模型。

## 2. 目标

1. 接口地址只保存路径模板，不携带 Query 参数。
2. 所有 HTTP 方法统一区分 Path、Query、Header 和 Body。
3. Body 支持 none、json、form-data、x-www-form-urlencoded、raw、binary。
4. 新增、编辑、详情、导入和执行使用统一数据契约。
5. 兼容并迁移现有接口资产、版本快照和自动化接口数据。
6. 保留参数顺序、同名参数、启用状态、类型、必填和描述。

## 3. 非目标

- 不新建独立参数数据库表。
- 不实现复杂 JSON Schema 可视化建模。
- 不把本机文件绝对路径保存到接口资产。
- 不调整断言和提取器的数据模型。

## 4. 推荐方案

继续使用 `ApiAsset.request_schema` JSON 字段作为请求定义事实源，但规范为稳定、有版本的数据结构。该方案可复用现有接口版本、变量化、差异分析、场景引用和 HAR 导入能力。

## 5. 地址规则

- `method`：HTTP 方法，统一大写。
- `path`：纯路径模板，例如 `/users/{user_id}`，禁止协议、域名和 Query。
- `url`：可选原始完整地址，例如 `https://api.example.com/users/{user_id}`，保存时移除 Query。
- 唯一键继续使用 `project_id + method + path`。

输入 `/users/{user_id}?page=1` 后保存为：

```json
{
  "path": "/users/{user_id}",
  "request_schema": {
    "path": [{ "name": "user_id", "value": "", "required": true, "enabled": true }],
    "query": [{ "name": "page", "value": "1", "required": false, "enabled": true }]
  }
}
```

接口列表展示纯 `path`；详情页可动态生成最终请求预览，但不把预览回写到 `path`。

## 6. 请求参数契约

```json
{
  "schema_version": 2,
  "path": [],
  "query": [],
  "headers": [],
  "body": { "type": "none" }
}
```

Path、Query、Header 和表单 Body 使用有序参数数组：

```json
{
  "name": "page",
  "value": "1",
  "data_type": "integer",
  "required": false,
  "enabled": true,
  "description": "当前页码"
}
```

使用数组而不是字典，以保留参数顺序和同名 Query/Header。

### 6.1 Path

Path 使用 OpenAPI 风格 `{name}` 占位符；`{{variable}}` 继续表示运行环境变量。

- Path 参数与路径占位符一一对应。
- Path 参数始终必填且启用。
- 修改路径时自动补充新增参数，并标记已失效参数。
- 保存前存在缺失值或失效参数时阻止保存。

### 6.2 Query

Query 永远只保存在 `request_schema.query`，不写回 `path` 或 `url`。允许同名参数并按顺序执行，例如两个 `tag` 生成 `?tag=api&tag=smoke`。

### 6.3 Header

Header 使用参数数组保存；名称比较不区分大小写，但保留原始大小写。执行时过滤禁用项、渲染变量，用户维护的 Content-Type 优先于自动值。

## 7. Body 契约

### none

```json
{ "type": "none" }
```

GET 和 HEAD 新建时默认 none。

### json

```json
{
  "type": "json",
  "content": { "username": "{{username}}", "roles": ["tester"] }
}
```

`content` 允许任意合法 JSON 值。

### form-data

```json
{
  "type": "form-data",
  "fields": [
    { "name": "description", "value_type": "text", "value": "测试文件", "enabled": true },
    { "name": "file", "value_type": "file", "value": "{{uploadFile}}", "required": true, "enabled": true }
  ]
}
```

文件值保存变量或项目产物引用，不保存开发机绝对路径。

### x-www-form-urlencoded

```json
{
  "type": "x-www-form-urlencoded",
  "fields": [{ "name": "username", "value": "{{username}}", "enabled": true }]
}
```

### raw

```json
{
  "type": "raw",
  "content_type": "application/xml",
  "content": "<user><id>{{userId}}</id></user>"
}
```

### binary

```json
{
  "type": "binary",
  "file": "{{binaryFile}}",
  "content_type": "application/octet-stream"
}
```

## 8. 前端交互

基础信息区包含模块、名称、方法、接口路径、原始 URL、状态和描述。请求配置区使用 `Path / Query / Header / Body` 四个 Tab。

Path、Query、Header 表格字段：启用、参数名、参数值、数据类型、必填、描述、操作。支持新增、删除、排序；超长值单行省略并通过 Tooltip 展示完整内容。

Body Tab 顶部使用类型选择器：

- none：空状态。
- json：JSON 编辑器和格式化按钮。
- form-data：支持 text/file 的参数表。
- x-www-form-urlencoded：普通参数表。
- raw：Content-Type 和多行编辑器。
- binary：文件变量或产物引用。

用户粘贴包含 Query 的地址时立即拆分：地址保留 `?` 前内容，Query 写入参数 Tab，同名参数按顺序保留，重复的同名同值参数不再次添加，并提示“已将地址中的请求参数移动到 Query”。

详情页使用相同的只读 Tab，并展示最终请求预览和未解析变量数量。

## 9. 后端归一化

新增统一请求模型归一化服务，供接口创建、编辑、HAR 导入、场景绑定和数据迁移调用：

1. 从完整 URL 解析 scheme、host、path 和 Query。
2. 从 `path` 剥离 Query。
3. 将历史 Header 字典转换为参数数组。
4. 将历史 Query 字典或数组转换为规范数组。
5. 根据路径占位符同步 Path 参数。
6. 将历史 Body 转换为带 `type` 的结构。
7. 设置 `schema_version=2`。
8. 校验参数名称、Body 类型和 Path 参数一致性。

创建和编辑必须在唯一性检查前归一化，避免 `/users?page=1` 和 `/users?page=2` 被识别为两个接口资产。

## 10. 执行器映射

执行顺序：环境 `base_url`、纯 `path`、Path 替换、Query `params`、Header 渲染、Body 映射。

- none：不传请求体。
- json：使用 `json=`。
- form-data：文本使用 `data=`，文件使用 `files=`。
- x-www-form-urlencoded：使用 `data=`。
- raw：使用 `content=` 并设置 Content-Type。
- binary：读取文件字节后使用 `content=`。

删除当前“URL 中存在 `?` 时忽略独立 Query 参数”的逻辑。Query 只能从规范参数模型进入执行器。

## 11. HAR 导入

- URL Query 与 HAR `queryString` 合并并去重。
- URL 和 Path 最终不保存 Query。
- Path 占位符生成 Path 参数。
- Header 转换为参数数组。
- 根据 `postData.mimeType` 识别 Body。

MIME 映射：

- `application/json` 和 `+json`：json。
- `multipart/form-data`：form-data。
- `application/x-www-form-urlencoded`：x-www-form-urlencoded。
- `application/octet-stream`：binary。
- XML、文本及其他可读内容：raw。
- 无 `postData`：none。

## 12. 历史数据迁移

幂等迁移处理 `api_assets`、`api_asset_versions` 和 `automation_api_interfaces`：

1. 解析 `path`、`url`、`path_with_query` 中的 Query。
2. 合并到规范 Query 数组并移除地址中的 Query。
3. 转换 Header、Query 和 Body 历史格式。
4. 根据路径生成 Path 参数。
5. 设置 `schema_version=2`。
6. 无法安全识别的 Body 设置 `migration_review_required=true`。

迁移重复执行结果必须一致，并输出处理、跳过和待确认数量。接口历史版本同步迁移，保证版本回看和差异分析只有一种结构。

## 13. 变量化与差异分析

变量化字段路径调整为：

```text
request_schema.path.user_id.value
request_schema.query.page.value
request_schema.headers.Authorization.value
request_schema.body.content.username
request_schema.body.fields.file.value
```

差异分析按参数名称和出现顺序匹配，识别新增、删除、修改、启用状态变化和 Body 类型变化。Body 类型变化标记为高风险维护任务。

## 14. 校验与错误提示

- Path 不得包含 `?`。
- Path 占位符必须有对应参数和值。
- 参数名称不能为空。
- JSON Body 必须合法。
- form-data 文件字段和 binary Body 必须提供文件引用。
- GET、HEAD 使用非 none Body 时警告但不强制禁止。
- 执行错误明确指出参数区域、参数名和失败原因。

## 15. 验收标准

1. GET 地址中的 Query 自动拆分，列表只显示纯路径。
2. 新增、编辑、详情可独立维护 Path、Query、Header 和 Body。
3. 六种 Body 类型正确保存、读取和回显。
4. HAR 导入不把 Query 保留在接口地址中。
5. 同名 Query 参数能够保留并按顺序执行。
6. 执行器不再因 URL 存在 `?` 而丢失 Query。
7. Path 参数正确替换并报告缺失值。
8. 各 Body 类型映射到正确的 HTTP 客户端参数。
9. 历史迁移可重复执行且不生成重复参数。
10. 变量化、版本差异和待维护任务识别新结构。