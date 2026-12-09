## MODIFIED Requirements

### Requirement: 画布节点与连线
系统 SHALL 通过 API 接受并持久化评测流程图：节点类型 SHALL 限定为评测域四类——`dataset`（引用一个项目内 TestSuite）、`model`（引用一个项目内 ModelConfig）、`rule`（设默认 matcher）、`run`（触发执行并汇出结果）；节点间 SHALL 以有向连线表达数据流；同一图 SHALL 允许放置多个 model 节点以表达横评扇出；系统 SHALL NOT 支持任意条件分支、循环或自定义代码节点。作为产品简化，系统**不再在前端提供可视化画布编辑器 UI**，但 SHALL 继续通过后端 API 维护上述图语义，供 API / skill 驱动的 run 使用。

#### Scenario: 组装评测流程
- **WHEN** 成员通过 API 提交并连接 dataset、model、rule、run 节点
- **THEN** 系统记录节点与其有向连线，形成评测流程图

#### Scenario: 多模型扇出
- **WHEN** 图中放置多个 model 节点并连向 run
- **THEN** 触发 run 时系统对全部 model 节点执行横评（用例集 × 各模型）

#### Scenario: 节点引用项目资源
- **WHEN** 成员配置 dataset/model 节点
- **THEN** 节点引用该项目内的 TestSuite / ModelConfig；跨项目引用被拒

#### Scenario: 不支持的控制流被拒
- **WHEN** 成员试图配置条件分支/循环/自定义代码节点
- **THEN** 系统后端拒绝此类图（不提供此类节点类型）

#### Scenario: 前端不再提供可视化画布编辑器
- **WHEN** 成员在前端导航中寻找画布入口
- **THEN** 系统不提供画布编辑器页面或导航项（`/canvas` 路由与画布导航已移除），后端 pipeline API 仍可用
