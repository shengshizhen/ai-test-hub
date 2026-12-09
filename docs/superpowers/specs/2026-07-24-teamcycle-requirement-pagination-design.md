# TeamCycle 需求分页设计

## 1. 目标与范围

需求列表改用 TeamCycle `requirement_list_page` 工具进行服务端分页，每页固定 10 条。前端新增符合现有页面样式的公共分页组件，需求页复用该组件。

本次范围：

- TeamCycle 需求列表按项目和页码获取。
- 后端返回稳定的分页响应信封。
- 需求页支持上一页、页码、下一页和总条数展示。
- 当前搜索和状态筛选只作用于当前页的 10 条数据。
- 保留现有需求工作流绑定、执行、历史和报告操作。

不在本次范围：

- 跨全部 TeamCycle 需求搜索或状态筛选。
- 可配置每页条数。
- 项目列表分页。
- 修改 TeamCycle 需求。

## 2. TeamCycle 接口

后端调用：

```json
{
  "toolId": "requirement_list_page",
  "arguments": {
    "payload": {
      "projectId": 68,
      "pageSize": 10,
      "page": 1
    }
  }
}
```

真实响应结构：

```json
{
  "tool_id": "requirement_list_page",
  "result": {
    "records": [],
    "total": 708
  }
}
```

Client 必须校验：

- `tool_id` 等于 `requirement_list_page`。
- `result` 为对象。
- `result.records` 为数组。
- `result.total` 为非负整数。
- 请求页码为大于等于 1 的整数。
- `pageSize` 固定为 10，不接受浏览器覆盖。

## 3. 后端 API

现有端点调整为：

```text
GET /api/projects/{pid}/requirements?page=1&page_size=10
```

为保持明确契约，`page_size` 只接受 10；省略时默认 10，其他值返回 422。

TeamCycle 项目响应：

```json
{
  "records": [
    {
      "id": 123,
      "teamcycle_requirement_id": 26629,
      "title": "agent对话界面上传附件",
      "manager": "陈冠宇",
      "status_name": "需求沟通中"
    }
  ],
  "total": 708,
  "page": 1,
  "page_size": 10,
  "total_pages": 71
}
```

`id` 继续是本地影子需求 ID，用于工作流操作；`teamcycle_requirement_id` 是外部 ID。

为兼容旧本地项目直链，本地项目也返回同一分页信封。其记录从本地数据库分页查询，总数由同一筛选条件计算。旧的本地增删改和材料操作不变。

## 4. 影子同步

分页同步与全量同步的关键区别：

- 只 upsert 当前页 `records`。
- 不得把当前页未返回的其他 TeamCycle 需求标记为 `external_visible=false`。
- 不得删除其他页的影子记录或工作流历史。
- 当前页已返回记录更新为 `external_visible=true`。
- TeamCycle 返回空页时不改变任何既有影子记录的可见性。

由于分页接口无法判断某条需求是否已从 TeamCycle 全局删除，本次取消需求列表调用中的“缺失即隐藏”逻辑。项目同步的可见性规则不变。

## 5. 字段映射

分页接口新增字段按以下规则映射：

- `requirementTitle`，缺失时回退 `title` → `Requirement.title`
- `customCols.负责人`，缺失时回退 `createPersionName` → `Requirement.manager`
- `statusName` → `external_status_name`
- `requirementState`，缺失时回退 `status` → `external_state`
- `versionId` → `external_version_id`
- `createTime`、`versionName`、`customCols`、`expandCols` 可放入外部元数据快照；本次页面只展示已有需求列需要的字段。

## 6. 前端数据流

`requirementsApi.list` 接受：

```javascript
requirementsApi.list(pid, {
  page: 1,
  pageSize: 10,
  status,
  q,
})
```

其中 `page` 和 `pageSize` 发给后端；`status` 和 `q` 只在前端当前页过滤，不再作为 TeamCycle 上游筛选条件。API 返回分页信封。

需求页状态：

- `page`：当前页，初始为 1。
- `pageSize`：常量 10。
- `total`：上游总数。
- `totalPages`：后端计算结果。
- `records`：当前页数据。
- `loading` / `refreshing` / `error`：沿用现有并发和错误保护。

行为：

- 切换页码时请求对应页。
- 换项目时同步重置到第 1 页并清除旧项目记录。
- 搜索或状态筛选变化时回到第 1 页；筛选仅作用于当前页记录。
- 请求返回的页码不是当前最新请求时忽略响应。
- 请求失败时保留当前页的成功快照和页码，显示错误与重试。
- 若删除或外部数据变化导致当前页超过 `total_pages`，自动请求最后一个有效页；总数为 0 时停留第 1 页。

## 7. 公共 Pagination 组件

新增 `frontend/src/components/Pagination.jsx`。

Props：

```javascript
{
  page: number,
  total: number,
  pageSize: number,
  onPageChange: (page: number) => void,
  disabled?: boolean
}
```

组件负责计算 `totalPages`，不请求数据。

展示规则：

- 左侧显示 `共 {total} 条`。
- 右侧显示“上一页”、页码窗口和“下一页”。
- 页码较少时全部展示；页码较多时显示当前页附近页码并用省略号折叠。
- 第 1 页禁用上一页，最后一页禁用下一页。
- `disabled=true` 时禁用全部分页按钮。
- 当前页使用 `aria-current="page"`。
- 总数为 0 或只有一页时仍显示总条数，但隐藏页码操作区。

样式复用现有按钮、边框、圆角和主题变量，不引入新的 UI 库。

## 8. 错误与边界

- 上游分页信封非法：后端返回 502，不覆盖前端旧快照。
- 页码小于 1：后端返回 422。
- `page_size` 不等于 10：后端返回 422。
- 页码超过总页数：允许上游返回空 `records`；前端根据 `total` 回退最后有效页。
- 快速连续翻页：只接受最后一次请求结果。
- 需求总数在翻页期间变化：以最新响应的 `total` 为准。

## 9. 测试与验收

后端：

- Client 使用 `requirement_list_page` 和准确的 `projectId/pageSize/page`。
- Client 校验 `records` 与 `total`。
- Router 返回分页信封和正确 `total_pages`。
- `page_size` 固定 10。
- 翻页同步不会隐藏或删除其他页影子需求。
- 本地项目分页信封兼容旧直链。
- 工作流操作继续使用本地影子 ID。

前端：

- Pagination 的首页、末页、单页、空结果和省略号。
- 加载期间按钮禁用，当前页具有 `aria-current`。
- 点击页码发送正确页码和固定 10。
- 换项目、搜索、状态变化回到第 1 页。
- 搜索和状态仅过滤当前页。
- 快速翻页忽略旧响应。
- 失败保留当前页并可重试。
- 超范围页自动回退最后有效页。

验收标准：

1. 需求列表调用 TeamCycle `requirement_list_page`。
2. 请求始终包含进入项目的外部 ID、`pageSize: 10` 和当前 `page`。
3. 页面每页最多展示 10 条需求。
4. 页面显示真实总条数并可上一页、选择页码、下一页。
5. 翻页不破坏其他页需求的工作流绑定和历史。
6. 需求原有工作流操作保持可用。
