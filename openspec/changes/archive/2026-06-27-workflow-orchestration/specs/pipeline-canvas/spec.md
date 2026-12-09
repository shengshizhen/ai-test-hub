## ADDED Requirements

### Requirement: 画布节点与连线
系统 SHALL 提供可视化画布编辑器，节点类型 SHALL 限定为评测域四类：`dataset`（引用一个项目内 TestSuite）、`model`（引用一个项目内 ModelConfig）、`rule`（设默认 matcher）、`run`（触发执行并汇出结果）；节点间 SHALL 以有向连线表达数据流；同一画布 SHALL 允许放置多个 model 节点以表达横评扇出；系统 SHALL NOT 支持任意条件分支、循环或自定义代码节点。

#### Scenario: 组装评测流程
- **WHEN** 成员在画布上放置并连接 dataset、model、rule、run 节点
- **THEN** 系统记录节点与其有向连线，形成评测流程图

#### Scenario: 多模型扇出
- **WHEN** 成员在画布上放置多个 model 节点并连向 run
- **THEN** 触发 run 时系统对全部 model 节点执行横评（用例集 × 各模型）

#### Scenario: 节点引用项目资源
- **WHEN** 成员配置 dataset/model 节点
- **THEN** 节点引用该项目内的 TestSuite / ModelConfig；跨项目引用被拒

#### Scenario: 不支持的控制流被拒
- **WHEN** 成员试图配置条件分支/循环/自定义代码节点
- **THEN** 系统不提供此类节点类型（前端无该入口，后端拒绝此类图）

### Requirement: 画布持久化
系统 SHALL 将画布图（含节点、连线、各节点 config）持久化为 Pipeline，归属单一项目；系统 SHALL 支持画布的创建、读取、更新、删除与列表；重新打开画布 SHALL 还原完整图结构与节点配置。

#### Scenario: 保存画布
- **WHEN** 成员保存当前画布
- **THEN** 系统持久化其节点/连线/节点 config 为项目内 Pipeline

#### Scenario: 重新打开还原
- **WHEN** 成员重新打开已保存的 Pipeline
- **THEN** 画布还原全部节点、连线与节点配置

#### Scenario: 列出与删除画布
- **WHEN** 成员请求项目内 Pipeline 列表或删除某 Pipeline
- **THEN** 系统返回项目内 Pipeline 或删除之，均限定在该项目

### Requirement: 运行前结构校验
系统 SHALL 在从画布触发 run 前校验图结构：图中 SHALL 至少含 1 个 dataset、1 个 model、1 个 run 节点，且从 dataset 经 model 到 run 的数据流 SHALL 连通；校验不通过 SHALL 拒绝触发并返回可定位的友好错误，SHALL NOT 启动 run。

#### Scenario: 连通图通过校验
- **WHEN** 成员触发一个 dataset→model→run 连通且各 ≥1 的画布
- **THEN** 校验通过，run 启动

#### Scenario: 断图被拒
- **WHEN** 成员触发一个 model 节点未连到 run 的画布
- **THEN** 校验失败，系统拒绝触发并提示断开位置，不启动 run

#### Scenario: 缺节点被拒
- **WHEN** 成员触发一个缺少 dataset 节点的画布
- **THEN** 校验失败，系统拒绝触发并提示缺失节点类型

### Requirement: 从画布触发横评 run
系统 SHALL 允许成员从校验通过的画布一键触发 run；触发时系统 SHALL 解析 dataset 节点为受测用例集、各 model 节点为受测模型、rule 节点为默认 matcher（用例未显式指定时回退），随后执行横评 run（见 test-evaluation 能力）；触发的 run SHALL 关联到该 Pipeline，便于从画布查看其结果矩阵。

#### Scenario: 一键触发
- **WHEN** 成员在校验通过的画布点击运行
- **THEN** 系统解析节点并启动横评 run，返回 run 标识

#### Scenario: rule 节点设默认 matcher
- **WHEN** 画布含 rule 节点指定默认 matcher，而某用例未显式指定 matcher
- **THEN** 该用例回退使用 rule 节点的默认 matcher 判定；用例显式指定的优先

#### Scenario: 从画布查看 run 结果
- **WHEN** 成员在画布查看某次已触发 run 的结果
- **THEN** 系统返回该 run 的用例×模型结果矩阵与通过率
