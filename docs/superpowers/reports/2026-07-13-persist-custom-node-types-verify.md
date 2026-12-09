# 自定义节点类型持久化验证报告

## 结论

验证通过。流程模板自定义节点类型现在随 `graph.custom_types` 保存和恢复，未拖入画布的类型也能在重新打开编辑页后显示。

## 需求覆盖

- 保存自定义类型：`PipelineEditPage` 创建和更新时提交 `custom_types`。
- 恢复未使用类型：编辑页从 Pipeline graph 恢复 `customTypes`，不依赖画布节点。
- 历史兼容：缺少 `custom_types` 时返回空数组；后端模型默认空集合。
- 删除结果持久化：保存时以当前 `customTypes` 覆盖服务端 graph 集合。
- 元数据完整：后端校验并保存 `id`、`name`、`icon`、`color`、`pipeline_type`。

## TDD 证据

- 后端 RED：`test_save_and_reopen_pipeline` 在实现前因响应缺少 `custom_types` 产生 `KeyError`。
- 后端 GREEN：Graph 模型扩展后 Pipeline API 测试通过。
- 前端 RED：工具测试在实现前分别报 `createPipelineGraph is not a function` 和 `getCustomNodeTypes is not a function`。
- 前端 GREEN：实现纯函数并接入编辑页后测试通过。

## 最终验证

执行：

```bash
openspec/changes/persist-custom-node-types/verify.sh
git diff --check 082e5a3a01889873d3822cb33ee50518fdad67fd..HEAD
git status --porcelain
```

结果：

- 后端 `tests/test_pipelines_api.py`：18 passed。
- 前端 `pipelineNodes.test.js` 与 `NodePalette.test.jsx`：7 passed。
- Vite 生产构建：成功，235 modules transformed。
- 提交区间格式检查：通过。
- 工作树：验证时干净。

## 已知提示

- pytest 输出已有 `python_multipart` PendingDeprecationWarning，与本变更无关。
- `npm install` 报告现有依赖漏洞，本变更未升级依赖，未运行破坏性 `npm audit fix --force`。

## 安全检查

未增加密钥、凭据、外部网络调用或新的运行时依赖。自定义类型字段受 Pydantic 长度和 `custom-` 前缀校验约束。