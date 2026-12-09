# 回归数据 `id=18`：新员工入职助手 WS 完整记录

> 说明：本文件记录本次回归数据 `id=18 / 新员工入职助手` 的真实链路，敏感信息已脱敏。  
> 结论先行：第二轮请求收到 `code=002005 / current_communication_complete`，说明会话已关闭，未进入新的可执行问答轮次。

## 1. 基本信息

- 数据类型：回归数据
- 数据名称：`新员工入职助手`
- 记录目标：整理分享页完整 WS 请求 / 响应链路，便于后续脚本封装
- 关键现象：
  - 第一轮问题可正常受理，返回 `send question success`
  - 第二轮问题仅返回会话关闭信息

## 2. 请求链路

### 2.1 业务接口

1. `get_robot_by_secret_id`
   - 作用：根据分享页参数换取机器人信息
   - 结果：返回 `owner_robot_id`
2. `get_conversation_segment_code_share`
   - 作用：生成分享页会话所需的 `segment_code` / `user_code`
3. `get_conversation_segment_list_share`
   - 作用：同步分享页会话列表信息
4. `GET /botWeb`
   - 作用：打开分享页页面
5. `WS /openapi/v1/ws/dialog/`
   - 作用：发送 `hello`，再发送实际问题

## 3. WS 请求结构

### 3.1 hello 报文

```json
{
  "HTTP_AUTHORIZATION": "Bearer null",
  "X-Auth-Provider": "",
  "username": "（已脱敏）",
  "cybertron_robot_key": "（已脱敏）",
  "cybertron_robot_token": "（已脱敏）",
  "segment_code": "（本次会话 segment_code）",
  "owner_robot_id": "（业务接口返回）",
  "question": "",
  "message_source": "web_share",
  "docTitle": "百融百工",
  "language": "zh_CN"
}
```

### 3.2 第一轮问题

```json
{
  "HTTP_AUTHORIZATION": "Bearer null",
  "X-Auth-Provider": "",
  "username": "（已脱敏）",
  "cybertron_robot_key": "（已脱敏）",
  "cybertron_robot_token": "（已脱敏）",
  "segment_code": "（本次会话 segment_code）",
  "owner_robot_id": "（业务接口返回）",
  "question": "姓名：测试实习转正式三，电话：13212133316",
  "message_source": "web_share",
  "docTitle": "百融百工",
  "language": "zh_CN"
}
```

### 3.3 第二轮问题

```json
{
  "HTTP_AUTHORIZATION": "Bearer null",
  "X-Auth-Provider": "",
  "username": "（已脱敏）",
  "cybertron_robot_key": "（已脱敏）",
  "cybertron_robot_token": "（已脱敏）",
  "segment_code": "（同一会话 segment_code）",
  "owner_robot_id": "（业务接口返回）",
  "question": "是",
  "message_source": "web_share",
  "docTitle": "百融百工",
  "language": "zh_CN",
  "dialog_id": "178714490393777"
}
```

## 4. WS 响应记录

### 4.1 第一轮

实际观测到：

- 收到 `send question success`
- `dialog_id = 178714490393777`
- 后续可继续收到业务结果帧
- 结束帧包含 `finish = y`

可用于脚本判定的最小成功条件：

- `send question success`
- `question` 与发送值一致
- `dialog_id` 非空
- 最终存在 `finish=y`
- 最终存在有效业务内容

### 4.2 第二轮

实际观测到：

- 未再收到新的 `send question success`
- 返回 `code = 002005`
- 返回 `answer = current_communication_complete`

这表示：

- 当前会话已关闭
- 不是“新的问题已受理”
- 不能继续按正常问答轮次处理

## 5. 与 `id=17 / 入职签到助手` 的差异

两条数据第一轮表现接近，但第二轮不同：

- `id=18 / 新员工入职助手`
  - 第二轮直接进入会话关闭态
  - 没有新的受理回执
- `id=17 / 入职签到助手`
  - 第二轮仍能收到新的 `send question success`
  - 并生成新的 `dialog_id = 178714490397766`
  - 后续返回正常业务内容

## 6. 结论

本条数据的失败不是单纯的 WS 连接问题，而是第二轮问答已被后端判定为会话结束。  
因此，回归执行器应把以下情况视为失败原因之一：

- `code = 002005`
- `answer = current_communication_complete`
- 未收到新的 `send question success`

## 7. 后续建议

- 如果要继续支持该类数据，需要先确认第二轮是否应复用首轮会话
- 若业务设计就是单轮完成，则回归数据应改为单轮断言
- 如果需要多轮执行，必须保证后端会话未被提前关闭

