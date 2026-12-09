# 百工平台7种架构图模板

本文件为百工平台专属架构图生成器的7种预设场景模板，每个模板包含完整的Mermaid代码、适用说明和示例。

---

## 场景1: 智能体平台架构图

### 适用场景

智能体创建、配置、发布、调用全链路架构展示。

### 必含元素

- 用户（#ccffcc 绿色）
- 智能体开发者（#cce5ff 蓝色）
- LLM推理引擎（#e0e0e0 灰色）
- 知识库（#fff2cc 黄色）
- 工具集（#e0e0e0 灰色）
- 记忆管理（#e0e0e0 灰色）

### P0关键节点

- 智能体编排引擎（#ff6666 深红）
- LLM推理
- 知识库检索

### 基础模板

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#cce5ff','secondaryColor':'#ccffcc','tertiaryColor':'#e0e0e0','lineColor':'#333333'}}}%%
graph TD
    %% 用户层 - 绿色
    User[普通用户]:::user --> Platform[百工平台入口]:::service
    Dev[智能体开发者]:::dev --> Platform

    %% 智能体层
    Platform --> AgentEngine[智能体编排引擎]:::p0
    AgentEngine --> AgentA[智能体 A\n对话型]:::agent
    AgentEngine --> AgentB[智能体 B\n工作流型]:::agent
    AgentEngine --> AgentC[智能体 C\n写作型]:::agent

    %% Agent内部
    AgentA --> LLM[LLM推理]:::p0
    AgentA --> KB[知识库检索]:::p0
    AgentA --> Tools[工具调用]:::service
    AgentA --> Memory[记忆管理]:::service

    %% 数据层 - 黄色
    KB --> VectorDB[(向量数据库)]:::storage
    KB --> DocStore[(文档存储)]:::storage
    Memory --> MemStore[(记忆存储)]:::storage

    %% 外部依赖 - 红色
    Tools --> ExternalAPI[外部 API]:::external

    %% 百工规范颜色
    classDef user fill:#ccffcc,stroke:#66cc66,stroke-width:2px
    classDef dev fill:#cce5ff,stroke:#6699cc,stroke-width:2px
    classDef admin fill:#ffe5cc,stroke:#cc9966,stroke-width:2px
    classDef agent fill:#e8f0f8,stroke:#6699cc,stroke-width:1px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef storage fill:#fff2cc,stroke:#cccc66,stroke-width:1px
    classDef external fill:#ffcccc,stroke:#cc6666,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 模板变体: 带发布流程

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#cce5ff','secondaryColor':'#ccffcc','tertiaryColor':'#e0e0e0'}}}%%
graph LR
    Dev[开发者]:::dev --> Create[创建智能体]:::service
    Create --> Config[配置LLM/知识库/工具]:::service
    Config --> Test[沙箱测试]:::service
    Test --> Publish[发布上线]:::p0
    Publish --> Market[智能体市场]:::service
    Market --> User[用户使用]:::user
    User --> Feedback[反馈收集]:::dev

    classDef user fill:#ccffcc,stroke:#66cc66,stroke-width:2px
    classDef dev fill:#cce5ff,stroke:#6699cc,stroke-width:2px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 输入示例

```
智能体平台架构图
创建对话智能体，配置DeepSeek-LLM和知识库
```

### 输出风格

矩形节点 + 层级向左/向右布局 + 用户/开发者/服务/数据分层明确。

---

## 场景2: 工作流节点架构图

### 适用场景

对话流、工作流、写作Agent内的单节点或多节点编排架构。

### 必含元素

- 节点入口
- 配置抽屉
- 调用链
- 输出
- 异常处理

### P0关键节点

- 节点引擎（ChatFlow/WorkFlow/WriteAgent）
- 配置校验
- 前置/后置处理器

### 基础模板

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#cce5ff','secondaryColor':'#ccffcc','tertiaryColor':'#e0e0e0'}}}%%
graph TD
    %% 入口层
    Trigger[用户触发]:::user --> Pipeline[流水线入口]:::service

    %% 流程编排
    Pipeline --> FlowType{流程类型}:::agent
    FlowType -->|对话流| ChatFlow[ChatFlow\n对话流引擎]:::p0
    FlowType -->|工作流| WorkFlow[WorkFlow\n工作流引擎]:::p0
    FlowType -->|写作Agent| WriteAgent[WriteAgent\n写作引擎]:::p0

    %% 节点配置
    ChatFlow --> NodeConfig[节点配置抽屉]:::service
    WorkFlow --> NodeConfig
    WriteAgent --> NodeConfig

    %% 节点链
    NodeConfig --> PreProc[前置处理器]:::service
    PreProc --> MainNode[主处理节点]:::p0
    MainNode --> PostProc[后置处理器]:::service

    %% 调用链
    MainNode --> ChainCall{调用链}:::service
    ChainCall -->|LLM调用| LLMCall[LLM推理]:::service
    ChainCall -->|工具调用| ToolCall[工具执行]:::service
    ChainCall -->|子流程| SubFlow[子流程]:::service

    %% 异常处理
    MainNode --> ErrorHandler[异常处理器]:::external
    ErrorHandler --> Retry[重试机制]:::external
    ErrorHandler --> Fallback[降级策略]:::external

    %% 输出
    PostProc --> Output[结果输出]:::user

    classDef user fill:#ccffcc,stroke:#66cc66,stroke-width:2px
    classDef agent fill:#e8f0f8,stroke:#6699cc,stroke-width:1px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef external fill:#ffcccc,stroke:#cc6666,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 模板变体: 多节点流水线

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#cce5ff','secondaryColor':'#ccffcc','tertiaryColor':'#e0e0e0'}}}%%
graph LR
    Input[输入]:::user --> Node1[节点1\n文本处理]:::service
    Node1 --> Node2[节点2\nLLM推理]:::p0
    Node2 --> Node3[节点3\n结果格式化]:::service
    Node3 --> Output[输出]:::user

    subgraph 节点1配置
        N1Config[配置参数]:::service
        N1Output[输出 schema]:::service
    end

    subgraph 节点2配置
        N2Prompt[Prompt模板]:::service
        N2Model[模型选择]:::service
    end

    classDef user fill:#ccffcc,stroke:#66cc66,stroke-width:2px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 输入示例

```
工作流节点架构图：文生图节点
对话流中包含文生图节点、LLM节点、结果输出节点
```

### 注意事项

- 三种流程类型（ChatFlow/WorkFlow/WriteAgent）必须全部展示
- 配置抽屉必须展示（这是百工工作流的特色之一）
- 异常处理不能省略

---

## 场景3: 知识库/RAG架构图

### 适用场景

文档上传、向量化、检索、问答全流程架构展示。

### 必含元素

- 文档（#fff2cc 黄色）
- Embedding向量化（#e0e0e0 灰色）
- 向量数据库（#fff2cc 黄色）
- 向量检索器（#e0e0e0 灰色）
- LLM推理（#e0e0e0 灰色）

### P0关键节点

- 文档解析器
- Embedding向量化
- 向量检索器
- RAG融合层

### 基础模板

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#fff2cc','secondaryColor':'#cce5ff','tertiaryColor':'#e0e0e0'}}}%%
graph TD
    %% 输入层
    Upload[文档上传]:::user --> DocParser[文档解析器]:::p0

    %% 预处理
    DocParser --> ChunkSplit[文本分块\nChunking]:::service
    ChunkSplit --> Embedding[Embedding向量化]:::p0

    %% 向量存储
    Embedding --> VectorDB[(向量数据库)]:::storage
    DocParser --> DocStore[(原始文档存储)]:::storage

    %% 检索层
    Query[用户提问]:::user --> Retriever[向量检索器]:::p0
    Retriever --> VectorDB
    Retriever --> Reranker[重排序]:::service
    Reranker --> Fusion[RAG融合层]:::p0

    %% 生成层
    Fusion --> LLM[LLM推理]:::service
    LLM --> Answer[生成回答]:::user

    %% 管理后台
    DocStore --> KBAdmin[知识库管理后台]:::admin
    VectorDB --> KBAdmin

    classDef user fill:#ccffcc,stroke:#66cc66,stroke-width:2px
    classDef admin fill:#ffe5cc,stroke:#cc9966,stroke-width:2px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef storage fill:#fff2cc,stroke:#cccc66,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 模板变体: 多知识源RAG

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#fff2cc','secondaryColor':'#e0e0e0'}}}%%
graph TD
    Query[用户提问]:::user --> RAGRouter[RAG路由]:::p0

    subgraph 知识源1: 通用知识库
        KB1[(通用知识库)]:::storage
        KB1 --> Emb1[Embedding]:::service
    end

    subgraph 知识源2: 企业知识库
        KB2[(企业文档库)]:::storage
        KB2 --> Emb2[Embedding]:::service
    end

    subgraph 知识源3: 实时数据
        KB3[(实时数据库)]:::storage
        KB3 --> Emb3[Embedding]:::service
    end

    RAGRouter --> KB1
    RAGRouter --> KB2
    RAGRouter --> KB3
    Emb1 & Emb2 & Emb3 --> Fusion[RAG融合]:::p0
    Fusion --> LLM[LLM推理]:::service
    LLM --> Answer[回答]:::user

    classDef user fill:#ccffcc,stroke:#66cc66,stroke-width:2px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef storage fill:#fff2cc,stroke:#cccc66,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 输入示例

```
知识库RAG架构图
文档上传后经过解析、分块、向量化存入向量数据库，用户提问时检索+LLM生成
```

### 注意事项

- Embedding过程必须展示（这是RAG的核心步骤）
- 向量数据库与原始存储分离展示
- RAG融合层是P0节点

---

## 场景4: 插件市场架构图

### 适用场景

插件注册、审核、上架、调用全流程架构展示。

### 必含元素

- 插件开发者（#cce5ff 蓝色）
- 插件注册（#e0e0e0 灰色）
- 插件审核（#ffe5cc 橙色）
- 插件市场（#e0e0e0 灰色）
- 智能体调用（#cce5ff 蓝色）

### P0关键节点

- 插件审核
- 插件沙箱执行
- API网关

### 基础模板

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#cce5ff','secondaryColor':'#ffe5cc','tertiaryColor':'#e0e0e0'}}}%%
graph TD
    %% 开发者端 - 蓝色
    Dev[插件开发者]:::dev
    Dev --> PluginReg[插件注册]:::service
    PluginReg --> PluginDev[插件开发SDK]:::dev

    %% 审核端 - 橙色
    PluginReg --> Audit[插件审核]:::p0
    Audit --> SecurityScan[安全扫描]:::admin
    Audit --> FunctionTest[功能测试]:::admin
    SecurityScan --> AuditResult{审核结果}:::admin
    FunctionTest --> AuditResult

    %% 市场上架
    AuditResult -->|通过| PluginMarket[插件市场]:::service
    AuditResult -->|拒绝| RejectInfo[拒绝说明]:::external

    %% 调用端
    Agent[智能体]:::agent --> PluginMarket
    Agent --> PluginAPI[插件API网关]:::p0
    PluginAPI --> Sandbox[插件沙箱执行]:::p0
    Sandbox --> ExternalAPI[外部服务]:::external

    classDef dev fill:#cce5ff,stroke:#6699cc,stroke-width:2px
    classDef agent fill:#e8f0f8,stroke:#6699cc,stroke-width:1px
    classDef admin fill:#ffe5cc,stroke:#cc9966,stroke-width:2px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef external fill:#ffcccc,stroke:#cc6666,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 模板变体: 插件生态全景

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#cce5ff','secondaryColor':'#ffe5cc','tertiaryColor':'#e0e0e0'}}}%%
graph LR
    subgraph 开发端
        Dev[开发者]:::dev --> SDK[SDK开发]:::dev
        SDK --> Upload[上传插件]:::dev
    end

    subgraph 审核端
        Upload --> AutoCheck[自动检查]:::admin
        AutoCheck --> ManualAudit[人工审核]:::admin
        ManualAudit --> Approve{通过?}:::admin
        Approve -->|是| Market[上架市场]:::service
        Approve -->|否| Reject[退回]:::external
    end

    subgraph 调用端
        Market --> Agent[智能体]:::agent
        Agent --> Run[运行插件]:::p0
        Run --> Monitor[调用监控]:::admin
    end

    classDef dev fill:#cce5ff,stroke:#6699cc,stroke-width:2px
    classDef agent fill:#e8f0f8,stroke:#6699cc,stroke-width:1px
    classDef admin fill:#ffe5cc,stroke:#cc9966,stroke-width:2px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef external fill:#ffcccc,stroke:#cc6666,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 输入示例

```
插件市场架构图
开发者上传插件，经过安全扫描和功能测试后上架市场，智能体调用时沙箱执行
```

### 注意事项

- 审核流程必须包含安全扫描和功能测试两个环节
- 插件沙箱执行是安全关键点，必须P0标记
- 拒绝流程也要展示

---

## 场景5: 赛博坦后台架构图

### 适用场景

后台管理系统架构展示：模型管理、用户管理、权限管理、监控告警。

### 必含元素

- 管理员/超级管理员（#ffe5cc 橙色）
- 核心管理模块（#ffe5cc / #e0e0e0）
- 数据库（#fff2cc 黄色）
- 审计日志（#fff2cc 黄色）

### P0关键节点

- 赛博坦管理后台
- 权限管理
- 监控告警

### 基础模板

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#ffe5cc','secondaryColor':'#e0e0e0','tertiaryColor':'#fff2cc'}}}%%
graph TD
    %% 管理入口 - 橙色
    SuperAdmin[超级管理员]:::admin
    Operator[运维管理员]:::admin
    SuperAdmin --> Dashboard[赛博坦管理后台]:::p0
    Operator --> Dashboard

    %% 核心管理模块
    Dashboard --> ModelMgr[模型管理]:::admin
    Dashboard --> UserMgr[用户管理]:::admin
    Dashboard --> PermMgr[权限管理]:::p0
    Dashboard --> Monitor[监控告警]:::p0

    %% 模型管理子模块
    ModelMgr --> ModelDeploy[模型部署]:::admin
    ModelMgr --> ModelConfig[模型配置]:::admin
    ModelMgr --> ModelVersion[版本管理]:::admin

    %% 数据层 - 黄色
    ModelDeploy --> ModelDB[(模型元数据)]:::storage
    UserMgr --> UserDB[(用户数据)]:::storage
    PermMgr --> PermDB[(权限数据)]:::storage
    Monitor --> MonitorDB[(监控数据)]:::storage

    %% 审计日志
    Dashboard --> AuditLog[审计日志]:::storage
    AuditLog --> LogStore[(日志存储)]:::storage

    classDef admin fill:#ffe5cc,stroke:#cc9966,stroke-width:2px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef storage fill:#fff2cc,stroke:#cccc66,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 模板变体: 模型部署全景

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#ffe5cc','secondaryColor':'#e0e0e0','tertiaryColor':'#fff2cc'}}}%%
graph LR
    Admin[管理员]:::admin --> ModelHub[模型中心]:::p0

    subgraph 模型仓库
        Upstream[上游模型]:::service
        Custom[自定义模型]:::service
    end

    ModelHub --> Upstream
    ModelHub --> Custom

    subgraph 部署环节
        Deploy[部署服务]:::p0
        Deploy --> GPU[GPU资源池]:::service
        Deploy --> LB[负载均衡]:::service
        Deploy --> Monitor[监控]:::admin
    end

    Upstream --> Deploy
    Custom --> Deploy

    Deploy --> API[推理API]:::service
    API --> Agent[智能体]:::agent

    classDef admin fill:#ffe5cc,stroke:#cc9966,stroke-width:2px
    classDef agent fill:#e8f0f8,stroke:#6699cc,stroke-width:1px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 输入示例

```
赛博坦后台架构图
管理员通过赛博坦后台管理模型部署、用户权限、监控告警
```

### 注意事项

- 管理员角色必须使用橙色（#ffe5cc）
- 审计日志是合规要求，必须展示
- 如果没有特定要求，模型管理模块可以拆解出子模块

---

## 场景6: 批量任务架构图

### 适用场景

批量任务创建、调度、执行、结果汇总架构展示。

### 必含元素

- 任务源（用户输入 + 系统触发）
- 任务调度器
- Worker集群
- 结果存储
- 结果汇总

### P0关键节点

- 任务调度器
- Worker执行
- 结果汇总

### 基础模板

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#cce5ff','secondaryColor':'#e0e0e0','tertiaryColor':'#fff2cc'}}}%%
graph TD
    %% 任务源
    User[用户]:::user
    User --> TaskSubmit[批量任务提交]:::service

    %% 调度层
    TaskSubmit --> TaskScheduler[任务调度器]:::p0
    TaskScheduler --> Queue[任务队列]:::service
    TaskScheduler --> Strategy[调度策略]:::service
    Strategy -->|FIFO| FIFO[先进先出]:::service
    Strategy -->|优先级| Priority[优先级调度]:::service
    Strategy -->|分片| Shard[分片并行]:::service

    %% 执行层
    Queue --> WorkerPool[Worker集群]:::p0
    WorkerPool --> Worker1[Worker 1]:::service
    WorkerPool --> Worker2[Worker 2]:::service
    WorkerPool --> WorkerN[Worker N]:::service

    %% 数据层
    Worker1 --> ResultStore[(结果存储)]:::storage
    Worker2 --> ResultStore
    WorkerN --> ResultStore

    %% 汇总层
    ResultStore --> ResultAgg[结果汇总]:::p0
    ResultAgg --> Report[结果报表]:::user

    %% 监控
    TaskScheduler --> TaskMonitor[任务监控]:::admin
    WorkerPool --> TaskMonitor

    classDef user fill:#ccffcc,stroke:#66cc66,stroke-width:2px
    classDef admin fill:#ffe5cc,stroke:#cc9966,stroke-width:2px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef storage fill:#fff2cc,stroke:#cccc66,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 模板变体: 分片并行任务

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#cce5ff','secondaryColor':'#e0e0e0','tertiaryColor':'#fff2cc'}}}%%
graph TD
    User[用户]:::user --> BatchSubmit[批量提交]:::service
    BatchSubmit --> ShardTask[分片器]:::p0

    subgraph 并行Worker
        W1[Worker 分片1]:::service
        W2[Worker 分片2]:::service
        W3[Worker 分片3]:::service
    end

    ShardTask --> W1
    ShardTask --> W2
    ShardTask --> W3

    W1 & W2 & W3 --> Merge[合并结果]:::p0
    Merge --> Output[输出]:::user

    classDef user fill:#ccffcc,stroke:#66cc66,stroke-width:2px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 输入示例

```
批量任务架构图
用户提交批量LLM推理任务，调度器分片后由Worker集群并行执行，结果汇总输出
```

### 注意事项

- Worker集群必须展示3个以上实例（展示可扩展性）
- 调度策略的多种模式要展示
- 任务监控是后台管理的一部分

---

## 场景7: 多Agent协作架构图

### 适用场景

Agent间协作、通信、编排架构展示。

### 必含元素

- 主Agent编排器（#cce5ff 蓝色 -> #ff6666 深红/P0）
- 消息总线（#e0e0e0 灰色）
- 子Agent集群（#cce5ff/#e8f0f8 蓝色）
- 共享状态（#fff2cc 黄色）

### P0关键节点

- 主Agent编排器
- 消息总线
- 共享状态同步

### 基础模板

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#cce5ff','secondaryColor':'#e0e0e0','tertiaryColor':'#fff2cc'}}}%%
graph TD
    %% 编排层
    Orchestrator[主Agent编排器]:::p0
    Orchestrator --> TaskBreak[任务拆解]:::p0

    %% 消息总线
    TaskBreak --> MessageBus[消息总线]:::p0

    %% 子Agent集群
    MessageBus --> Agent1[子Agent A\n知识问答]:::agent
    MessageBus --> Agent2[子Agent B\n代码生成]:::agent
    MessageBus --> Agent3[子Agent C\n数据分析]:::agent
    MessageBus --> Agent4[子Agent D\n文档写作]:::agent

    %% 协作通信
    Agent1 <--> MessageBus
    Agent2 <--> MessageBus
    Agent3 <--> MessageBus
    Agent4 <--> MessageBus

    %% 共享状态
    Agent1 --> SharedState[(共享状态)]:::storage
    Agent2 --> SharedState
    Agent3 --> SharedState
    Agent4 --> SharedState
    Orchestrator --> SharedState

    %% 结果汇聚
    Orchestrator --> ResultMerge[结果汇聚]:::service
    ResultMerge --> FinalOutput[最终输出]:::user

    classDef user fill:#ccffcc,stroke:#66cc66,stroke-width:2px
    classDef agent fill:#e8f0f8,stroke:#6699cc,stroke-width:1px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef storage fill:#fff2cc,stroke:#cccc66,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 模板变体: 链式Agent协作

```mermaid
%%{init: {'theme':'base', 'themeVariables': {'primaryColor':'#cce5ff','secondaryColor':'#e0e0e0','tertiaryColor':'#fff2cc'}}}%%
graph LR
    Input[用户输入]:::user --> Orchestrator[编排器]:::p0

    Orchestrator --> AgentA[Agent A\n意图识别]:::agent
    AgentA --> AgentB[Agent B\n信息检索]:::agent
    AgentB --> AgentC[Agent C\n内容生成]:::agent
    AgentC --> AgentD[Agent D\n格式检查]:::agent

    AgentD --> Output[最终输出]:::user

    %% 共享上下文
    AgentA <--> SharedContext[(共享\n上下文)]:::storage
    AgentB <--> SharedContext
    AgentC <--> SharedContext
    AgentD <--> SharedContext

    classDef user fill:#ccffcc,stroke:#66cc66,stroke-width:2px
    classDef agent fill:#e8f0f8,stroke:#6699cc,stroke-width:1px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef storage fill:#fff2cc,stroke:#cccc66,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff
```

### 输入示例

```
多Agent协作架构图
主编排器协调4个子Agent协作完成复杂任务，通过消息总线通信，共享状态管理
```

### 注意事项

- 消息总线（MessageBus）是多Agent协作的核心，必须P0标记
- 至少展示3个以上子Agent
- 共享状态与主Agent的连接不可省略
- 子Agent之间用双向箭头（<-->）表示双向通信

---

## 模板选择流程图

```
用户输入
    │
    ├─ 包含"智能体"/"agent" → 场景1 (智能体平台)
    ├─ 包含"工作流"/"节点"/"对话流" → 场景2 (工作流节点)
    ├─ 包含"知识库"/"rag"/"向量" → 场景3 (知识库RAG)
    ├─ 包含"插件"/"plugin" → 场景4 (插件市场)
    ├─ 包含"赛博坦"/"后台"/"管理" → 场景5 (赛博坦后台)
    ├─ 包含"批量"/"batch"/"调度" → 场景6 (批量任务)
    ├─ 包含"协作"/"多agent"/"编排" → 场景7 (多Agent协作)
    └─ 无匹配 → 默认场景1 (智能体平台)
```

---

## 高级用法: 多场景混合

当输入涉及多个场景时，默认选择最高分的单一场景。如果需要混合多个场景：

### 混合示例: 智能体 + 插件市场

要求用户明确指定或使用"包含"语法：

```
百工架构图 智能体平台 包含插件市场
```

混合渲染技巧：在基础场景模板的末尾追加其他场景的节点，通过虚线边连接。

### 混合示例: 工作流节点 + 赛博坦后台

```
百工架构图 工作流节点 包含赛博坦
```

在场景2模板底部添加赛博坦管理模块作为子图，用虚线连接。

---

## 模板使用规范

1. **颜色不可修改**: 所有模板必须使用预设的7色规范
2. **P0节点不可降级**: 预设的P0节点必须保持 `:::p0` 标记
3. **布局方向**: 默认 `TD` (top-down)，复杂体系可用 `LR` (left-right)
4. **节点数量**: 控制在15-30个节点，超过30个建议分拆
5. **子图数量**: 控制在3-5个集群，避免渲染过慢
6. **Mermaid版本**: 使用最新稳定版 Mermaid 语法（支持 `%%{init}` 配置）