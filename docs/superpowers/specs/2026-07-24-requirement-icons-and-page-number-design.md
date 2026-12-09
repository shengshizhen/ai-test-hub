# 需求列表图标与分页参数修复设计

## 目标

- 使用公共图标组件替换需求列表中手写的上传字符和对话文案。
- 修复 TeamCycle 需求列表翻页参数，使第二页及后续页能够正确加载。

## 实现

- 前端新增 `lucide-react` 依赖。
- 主需求文档上传使用 `Upload` 图标；需求对话使用 `MessageCircle` 图标。
- 两个入口使用统一的紧凑图标按钮样式，保留 `title` 和 `aria-label`，不改变现有上传状态、文件选择和对话弹窗逻辑。
- 前端调用本地 `/api/projects/{pid}/requirements?page=...` 的方式保持不变。
- 后端调用 TeamCycle `requirement_list_page` 时，将 payload 的页码字段从 `"page"` 改为 `"pageNo"`：

```json
{
  "projectId": 68,
  "pageSize": 10,
  "pageNo": 1
}
```

## 验证

- 后端测试断言 TeamCycle 请求使用 `pageNo` 且不再发送 `page`。
- 前端测试断言上传与对话按钮只显示公共图标，并保留可访问名称。
- 执行相关前后端测试及前端生产构建。
