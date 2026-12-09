#!/usr/bin/env python3
"""
百工平台专属架构图生成器 (Baigong Architecture Diagram Generator)
Based on: architecture-diagram (通用层)
Extension: 百工平台特异性逻辑 (7种场景/特征注入/颜色规范/飞书集成)

Usage:
    python generate_baigong_diagram.py "生成百工智能体平台架构图"
    python generate_baigong_diagram.py --scene 工作流节点 "文生图节点" --keywords "对话流,LLM,赛博坦"
    python generate_baigong_diagram.py --scene 知识库 --doc-token MtSXdD9Hwo --inject
    python generate_baigong_diagram.py --input-json context.json
"""

import json
import os
import re
import sys
import time
import hashlib
import urllib.request
import urllib.parse
import base64
import zlib
import argparse
from typing import Dict, List, Optional, Tuple

# ===================== 常量定义 =====================

# 7种百工场景
BAIGONG_SCENES = {
    "智能体平台": {
        "id": 1,
        "keywords": ["智能体", "agent", "助手", "对话", "问答", "agent配置", "发布智能体"],
        "unique": ["智能体创建", "agent配置", "发布智能体", "智能体市场"],
        "weight": 1.0,
    },
    "工作流节点": {
        "id": 2,
        "keywords": ["工作流", "节点", "流程", "对话流", "chain", "流水线", "step"],
        "unique": ["节点配置", "流水线", "step", "节点链", "文生图节点"],
        "weight": 1.2,
    },
    "知识库RAG": {
        "id": 3,
        "keywords": ["知识库", "rag", "向量", "检索", "文档", "知识库管理"],
        "unique": ["embedding", "向量化", "分块", "chunking", "重排序"],
        "weight": 1.0,
    },
    "插件市场": {
        "id": 4,
        "keywords": ["插件", "plugin", "扩展", "市场", "注册", "插件审核"],
        "unique": ["插件审核", "沙箱", "插件开发", "插件市场"],
        "weight": 1.1,
    },
    "赛博坦后台": {
        "id": 5,
        "keywords": ["赛博坦", "后台", "管理", "运维", "运营", "saibotan"],
        "unique": ["saibotan", "模型管理", "权限管理", "赛博坦管理"],
        "weight": 1.0,
    },
    "批量任务": {
        "id": 6,
        "keywords": ["批量", "batch", "调度", "任务", "并行", "worker"],
        "unique": ["任务拆分", "worker", "任务队列", "批量提交"],
        "weight": 1.0,
    },
    "多Agent协作": {
        "id": 7,
        "keywords": ["协作", "多agent", "编排", "通信", "消息", "多智能体"],
        "unique": ["多智能体", "消息总线", "共享状态", "agent协作"],
        "weight": 1.3,
    }
}

# 百工关键词 → 特征元素映射
BAIGONG_KEYWORDS = {
    "对话流": {"element": "ChatFlow[ChatFlow\n对话流引擎]:::p0", "scene": "工作流节点"},
    "chatflow": {"element": "ChatFlow[ChatFlow\n对话流引擎]:::p0", "scene": "工作流节点"},
    "工作流": {"element": "WorkFlow[WorkFlow\n工作流引擎]:::p0", "scene": "工作流节点"},
    "workflow": {"element": "WorkFlow[WorkFlow\n工作流引擎]:::p0", "scene": "工作流节点"},
    "写作agent": {"element": "WriteAgent[WriteAgent\n写作引擎]:::p0", "scene": "工作流节点"},
    "写作": {"element": "WriteAgent[WriteAgent\n写作引擎]:::p0", "scene": "工作流节点"},
    "writeagent": {"element": "WriteAgent[WriteAgent\n写作引擎]:::p0", "scene": "工作流节点"},
    "智能体": {"element": "Agent[智能体]:::agent", "scene": "智能体平台"},
    "agent": {"element": "Agent[智能体]:::agent-->\n    LLM[LLM推理]:::service-->\n    Memory[记忆管理]:::service-->\n    Tools[工具调用]:::service", "scene": "智能体平台"},
    "知识库": {"element": "KB[知识库检索]:::p0\n    KB --> VectorDB[(向量数据库)]:::storage\n    KB --> DocStore[(文档存储)]:::storage", "scene": "知识库RAG"},
    "rag": {"element": "RAG[RAG融合层]:::p0", "scene": "知识库RAG"},
    "向量": {"element": "VectorDB[(向量数据库)]:::storage", "scene": "知识库RAG"},
    "embedding": {"element": "Embedding[Embedding向量化]:::p0", "scene": "知识库RAG"},
    "插件": {"element": "PluginMarket[插件市场]:::service", "scene": "插件市场"},
    "plugin": {"element": "PluginMarket[插件市场]:::service", "scene": "插件市场"},
    "赛博坦": {"element": "SaiBoTan[赛博坦管理后台]:::p0", "scene": "赛博坦后台"},
    "saibotan": {"element": "SaiBoTan[赛博坦管理后台]:::p0", "scene": "赛博坦后台"},
    "批量": {"element": "BatchTask[批量任务调度器]:::p0", "scene": "批量任务"},
    "batch": {"element": "BatchTask[批量任务调度器]:::p0", "scene": "批量任务"},
    "协作": {"element": "MessageBus[消息总线]:::p0", "scene": "多Agent协作"},
    "编排": {"element": "Orchestrator[主Agent编排器]:::p0", "scene": "多Agent协作"},
    "部署": {"element": "Deploy[部署服务]:::service", "scene": "智能体平台"},
    "监控": {"element": "Monitor[监控告警]:::admin", "scene": "赛博坦后台"},
    "llm": {"element": "LLM[LLM推理]:::service", "scene": "智能体平台"},
    "大模型": {"element": "LLM[LLM推理]:::service", "scene": "智能体平台"},
    "gpt": {"element": "LLM[LLM推理]:::service", "scene": "智能体平台"},
    "deepseek": {"element": "LLM[LLM推理]:::service", "scene": "智能体平台"},
}

# 百工强制颜色规范
BAIGONG_COLORS = {
    "user":     {"fill": "#ccffcc", "stroke": "#66cc66", "width": 2, "label": "普通用户"},
    "dev":      {"fill": "#cce5ff", "stroke": "#6699cc", "width": 2, "label": "开发者"},
    "admin":    {"fill": "#ffe5cc", "stroke": "#cc9966", "width": 2, "label": "管理员"},
    "agent":    {"fill": "#e8f0f8", "stroke": "#6699cc", "width": 1, "label": "智能体"},
    "service":  {"fill": "#e0e0e0", "stroke": "#999999", "width": 1, "label": "系统服务"},
    "storage":  {"fill": "#fff2cc", "stroke": "#cccc66", "width": 1, "label": "数据库/存储"},
    "external": {"fill": "#ffcccc", "stroke": "#cc6666", "width": 1, "label": "三方/外部"},
    "p0":       {"fill": "#ff6666", "stroke": "#cc3333", "width": 3, "label": "P0关键节点", "color": "#ffffff"},
}

COLOR_CLASS_DEF = """    %% 百工平台强制颜色规范
    classDef user fill:#ccffcc,stroke:#66cc66,stroke-width:2px
    classDef dev fill:#cce5ff,stroke:#6699cc,stroke-width:2px
    classDef admin fill:#ffe5cc,stroke:#cc9966,stroke-width:2px
    classDef agent fill:#e8f0f8,stroke:#6699cc,stroke-width:1px
    classDef service fill:#e0e0e0,stroke:#999999,stroke-width:1px
    classDef storage fill:#fff2cc,stroke:#cccc66,stroke-width:1px
    classDef external fill:#ffcccc,stroke:#cc6666,stroke-width:1px
    classDef p0 fill:#ff6666,stroke:#cc3333,stroke-width:3px,color:#ffffff"""

# 默认输出目录
DEFAULT_OUTPUT_DIR = os.path.join(
    os.environ.get("USERPROFILE", "."),
    ".openclaw", "workspace", "output"
)

# 缓存目录
CACHE_DIR = os.path.join(DEFAULT_OUTPUT_DIR, "baigong-arch-cache")

# ===================== 模板加载 =====================

# 场景1: 智能体平台
TEMPLATE_SCENE_1 = """%%{{init: {{'theme':'base', 'themeVariables': {{'primaryColor':'#cce5ff','secondaryColor':'#ccffcc','tertiaryColor':'#e0e0e0','lineColor':'#333333'}}}}}}%%
graph TD
    %% 用户层 - 绿色
    User[普通用户]:::user --> Platform[百工平台入口]:::service
    Dev[智能体开发者]:::dev --> Platform

    %% 智能体层
    Platform --> AgentEngine[智能体编排引擎]:::p0
    AgentEngine --> AgentA[智能体 A\\n对话型]:::agent
    AgentEngine --> AgentB[智能体 B\\n工作流型]:::agent
    AgentEngine --> AgentC[智能体 C\\n写作型]:::agent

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

{color_def}"""

# 场景2: 工作流节点
TEMPLATE_SCENE_2 = """%%{{init: {{'theme':'base', 'themeVariables': {{'primaryColor':'#cce5ff','secondaryColor':'#ccffcc','tertiaryColor':'#e0e0e0'}}}}}}%%
graph TD
    %% 入口层
    Trigger[用户触发]:::user --> Pipeline[流水线入口]:::service

    %% 流程编排
    Pipeline --> FlowType{{流程类型}}:::agent
    FlowType -->|对话流| ChatFlow[ChatFlow\\n对话流引擎]:::p0
    FlowType -->|工作流| WorkFlow[WorkFlow\\n工作流引擎]:::p0
    FlowType -->|写作Agent| WriteAgent[WriteAgent\\n写作引擎]:::p0

    %% 节点配置
    ChatFlow --> NodeConfig[节点配置抽屉]:::service
    WorkFlow --> NodeConfig
    WriteAgent --> NodeConfig

    %% 节点链
    NodeConfig --> PreProc[前置处理器]:::service
    PreProc --> MainNode[主处理节点]:::p0
    MainNode --> PostProc[后置处理器]:::service

    %% 调用链
    MainNode --> ChainCall{{调用链}}:::service
    ChainCall -->|LLM调用| LLMCall[LLM推理]:::service
    ChainCall -->|工具调用| ToolCall[工具执行]:::service
    ChainCall -->|子流程| SubFlow[子流程]:::service

    %% 异常处理
    MainNode --> ErrorHandler[异常处理器]:::external
    ErrorHandler --> Retry[重试机制]:::external
    ErrorHandler --> Fallback[降级策略]:::external

    %% 输出
    PostProc --> Output[结果输出]:::user

{color_def}"""

# 场景3: 知识库RAG
TEMPLATE_SCENE_3 = """%%{{init: {{'theme':'base', 'themeVariables': {{'primaryColor':'#fff2cc','secondaryColor':'#cce5ff','tertiaryColor':'#e0e0e0'}}}}}}%%
graph TD
    %% 输入层
    Upload[文档上传]:::user --> DocParser[文档解析器]:::p0

    %% 预处理
    DocParser --> ChunkSplit[文本分块\\nChunking]:::service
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

{color_def}"""

# 场景4: 插件市场
TEMPLATE_SCENE_4 = """%%{{init: {{'theme':'base', 'themeVariables': {{'primaryColor':'#cce5ff','secondaryColor':'#ffe5cc','tertiaryColor':'#e0e0e0'}}}}}}%%
graph TD
    %% 开发者端 - 蓝色
    Dev[插件开发者]:::dev
    Dev --> PluginReg[插件注册]:::service
    PluginReg --> PluginDev[插件开发SDK]:::dev

    %% 审核端 - 橙色
    PluginReg --> Audit[插件审核]:::p0
    Audit --> SecurityScan[安全扫描]:::admin
    Audit --> FunctionTest[功能测试]:::admin
    SecurityScan --> AuditResult{{审核结果}}:::admin
    FunctionTest --> AuditResult

    %% 市场上架
    AuditResult -->|通过| PluginMarket[插件市场]:::service
    AuditResult -->|拒绝| RejectInfo[拒绝说明]:::external

    %% 调用端
    Agent[智能体]:::agent --> PluginMarket
    Agent --> PluginAPI[插件API网关]:::p0
    PluginAPI --> Sandbox[插件沙箱执行]:::p0
    Sandbox --> ExternalAPI[外部服务]:::external

{color_def}"""

# 场景5: 赛博坦后台
TEMPLATE_SCENE_5 = """%%{{init: {{'theme':'base', 'themeVariables': {{'primaryColor':'#ffe5cc','secondaryColor':'#e0e0e0','tertiaryColor':'#fff2cc'}}}}}}%%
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

{color_def}"""

# 场景6: 批量任务
TEMPLATE_SCENE_6 = """%%{{init: {{'theme':'base', 'themeVariables': {{'primaryColor':'#cce5ff','secondaryColor':'#e0e0e0','tertiaryColor':'#fff2cc'}}}}}}%%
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

{color_def}"""

# 场景7: 多Agent协作
TEMPLATE_SCENE_7 = """%%{{init: {{'theme':'base', 'themeVariables': {{'primaryColor':'#cce5ff','secondaryColor':'#e0e0e0','tertiaryColor':'#fff2cc'}}}}}}%%
graph TD
    %% 编排层
    Orchestrator[主Agent编排器]:::p0
    Orchestrator --> TaskBreak[任务拆解]:::p0

    %% 消息总线
    TaskBreak --> MessageBus[消息总线]:::p0

    %% 子Agent集群
    MessageBus --> Agent1[子Agent A\\n知识问答]:::agent
    MessageBus --> Agent2[子Agent B\\n代码生成]:::agent
    MessageBus --> Agent3[子Agent C\\n数据分析]:::agent
    MessageBus --> Agent4[子Agent D\\n文档写作]:::agent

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

{color_def}"""

# 场景模板映射
SCENE_TEMPLATES = {
    "智能体平台": TEMPLATE_SCENE_1,
    "工作流节点": TEMPLATE_SCENE_2,
    "知识库RAG": TEMPLATE_SCENE_3,
    "插件市场": TEMPLATE_SCENE_4,
    "赛博坦后台": TEMPLATE_SCENE_5,
    "批量任务": TEMPLATE_SCENE_6,
    "多Agent协作": TEMPLATE_SCENE_7,
}


# ===================== 核心函数 =====================

def encode_mermaid(mermaid_code: str) -> str:
    """编码Mermaid代码为Kroki URL安全格式"""
    mermaid_code = mermaid_code.strip()
    if mermaid_code.startswith("```mermaid"):
        mermaid_code = mermaid_code[10:]
    if mermaid_code.startswith("```"):
        mermaid_code = mermaid_code[3:]
    if mermaid_code.endswith("```"):
        mermaid_code = mermaid_code[:-3]
    mermaid_code = mermaid_code.strip()
    compressed = zlib.compress(mermaid_code.encode("utf-8"))
    encoded = base64.urlsafe_b64encode(compressed).decode("ascii")
    return encoded


def detect_baigong_scene(text: str) -> Dict:
    """
    从输入文本自动检测百工场景类型
    
    返回:
        {"scene": str, "scene_id": int, "confidence": float, "all_scores": Dict}
    """
    text_lower = text.lower()
    scores = {}

    for scene, config in BAIGONG_SCENES.items():
        score = 0
        # 普通关键词
        for kw in config["keywords"]:
            if kw.lower() in text_lower:
                score += 10
        # 独有关键词（加权）
        for ukw in config["unique"]:
            if ukw.lower() in text_lower:
                score += 25 * config["weight"]
        scores[scene] = score

    best_scene = max(scores, key=scores.get)
    best_score = scores[best_scene]
    total_score = sum(scores.values()) or 1
    confidence = best_score / total_score if total_score > 0 else 0

    return {
        "scene": best_scene if best_score >= 10 else "通用",
        "scene_id": list(BAIGONG_SCENES.keys()).index(best_scene) + 1
                    if best_score >= 10 else 0,
        "confidence": round(confidence, 2) if best_score >= 10 else 0,
        "all_scores": scores,
    }


def extract_baigong_keywords(text: str) -> List[str]:
    """
    从文本中提取百工平台相关关键词
    
    返回匹配的百工域特征元素列表（去重）
    """
    text_lower = text.lower()
    matched = []
    for keyword, info in BAIGONG_KEYWORDS.items():
        if keyword.lower() in text_lower:
            element = info["element"]
            if element not in matched:
                matched.append(element)
    return matched


def get_scene_template(scene: str) -> str:
    """获取指定场景的Mermaid模板"""
    if scene in SCENE_TEMPLATES:
        return SCENE_TEMPLATES[scene].format(color_def=COLOR_CLASS_DEF)
    return SCENE_TEMPLATES["智能体平台"].format(color_def=COLOR_CLASS_DEF)


def inject_baigong_features(mermaid_code: str, keywords: List[str]) -> str:
    """
    根据关键词列表向Mermaid代码注入百工特征元素
    
    去重检查，在graph定义后注入
    """
    injections = []
    for element in keywords:
        # 去重：检查该元素是否已存在于代码中
        element_id = element.split("[")[0].strip() if "[" in element else ""
        if element_id and element_id in mermaid_code:
            continue
        if element not in mermaid_code:
            injections.append(element)

    if injections:
        injection_code = "\n    ".join(injections)
        # 在graph TD/LR 定义后注入
        mermaid_code = re.sub(
            r"(graph\s+(TD|LR|BT|RL)\s*)\n",
            f"\\1    %% 百工特征注入\n    {injection_code}\n",
            mermaid_code,
            count=1,
        )

    return mermaid_code


def apply_baigong_colors(mermaid_code: str) -> str:
    """
    应用百工平台强制颜色规范
    
    确保所有classDef定义存在
    """
    # 检查是否已有classDef定义
    if "classDef user" not in mermaid_code:
        mermaid_code += f"\n\n{COLOR_CLASS_DEF}"
    return mermaid_code


def validate_color_compliance(mermaid_code: str) -> Dict:
    """
    颜色合规性检查
    
    返回:
        {"pass": bool, "issues": List[str], "missing_p0": bool, "missing_colors": List[str]}
    """
    issues = []
    missing_colors = []

    # 检查P0标记
    has_p0 = ":::p0" in mermaid_code
    if not has_p0:
        issues.append("缺少P0关键节点标记 (:::p0)")
        missing_colors.append("p0")

    # 检查颜色classDef
    for color_name in BAIGONG_COLORS:
        if f"classDef {color_name}" not in mermaid_code:
            issues.append(f"缺少颜色定义: {color_name}")
            missing_colors.append(color_name)

    # 检查至少有一个用户类型
    has_user_type = any(f":::{t}" in mermaid_code for t in BAIGONG_COLORS)
    if not has_user_type:
        issues.append("没有任何节点应用百工颜色样式")

    return {
        "pass": len(issues) == 0,
        "issues": issues,
        "missing_p0": not has_p0,
        "missing_colors": missing_colors,
    }


def generate_png_via_kroki(
    mermaid_code: str, output_path: str = None
) -> Dict:
    """
    通过Kroki API生成PNG图片
    
    返回:
        {"path": str, "bytes": int, "kroki_url": str, "edit_url": str}
    """
    if output_path is None:
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        output_path = os.path.join(DEFAULT_OUTPUT_DIR, f"baigong-arch-{timestamp}.png")

    # 确保输出目录存在
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    encoded = encode_mermaid(mermaid_code)
    kroki_url = f"https://kroki.io/mermaid/png/{encoded}"
    edit_url = f"https://mermaid.live/edit#pako:{encoded}"

    # 下载PNG
    print(f"📥 Downloading PNG from Kroki API...")
    req = urllib.request.Request(
        kroki_url, headers={"User-Agent": "Mozilla/5.0"}
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            content = response.read()
            with open(output_path, "wb") as f:
                f.write(content)
        print(f"✅ PNG saved: {output_path} ({len(content)} bytes)")
    except urllib.error.URLError as e:
        print(f"⚠️  Kroki API error: {e}")
        print(f"📝 Falling back to Mermaid code only")
        # 保存Mermaid代码到文件
        code_path = output_path.replace(".png", ".mmd")
        with open(code_path, "w", encoding="utf-8") as f:
            f.write(mermaid_code)
        print(f"💾 Mermaid code saved: {code_path}")
        return {
            "path": None,
            "bytes": 0,
            "kroki_url": kroki_url,
            "edit_url": edit_url,
            "mermaid_path": code_path,
            "error": str(e),
        }

    return {
        "path": output_path,
        "bytes": len(content),
        "kroki_url": kroki_url,
        "edit_url": edit_url,
        "mermaid_path": None,
        "error": None,
    }


def upload_to_feishu(png_path: str, doc_token: str) -> str:
    """
    上传PNG到飞书文档
    
    注意: 此函数需要 feishu_doc API 支持, 在独立CLI运行时返回占位符。
    实际使用中通过 feishu_doc upload_image tool 调用。
    
    返回: image_block_id 或 None
    """
    if not png_path or not os.path.exists(png_path):
        print(f"⚠️  PNG not found, cannot upload to Feishu: {png_path}")
        return None

    print(f"📤 Uploading to Feishu doc: {doc_token}")
    print(f"   Image: {png_path}")
    print(f"   ⚠️  实际上传请通过 feishu_doc upload_image tool 执行")
    print(f"   参考命令: feishu_doc action=upload_image doc_token={doc_token} file_path={png_path}")

    # 占位返回
    return f"feishu_pending_{doc_token}"


def cache_key(scene: str, keywords: List[str]) -> str:
    """生成缓存key"""
    raw = f"{scene}|{sorted(keywords)}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def load_cached(cache_key_str: str) -> Optional[Dict]:
    """从缓存加载"""
    cache_path = os.path.join(CACHE_DIR, f"{cache_key_str}.json")
    if os.path.exists(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def save_cache(cache_key_str: str, data: Dict):
    """保存到缓存"""
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(CACHE_DIR, f"{cache_key_str}.json")
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def generate_baigong_arch_diagram(context: Dict) -> Dict:
    """
    百工架构图生成完整流程入口
    
    输入context:
        scene_type: 可选，预指定的场景类型
        keywords: 可选，关键词列表
        doc_token: 可选，飞书文档token
        inject_to_doc: 可选，是否上传飞书
        mermaid_custom: 可选，自定义Mermaid覆盖模板
        requirement_text: 可选，需求文本（用于自动识别）
        output_path: 可选，输出路径
        no_cache: 可选，禁用缓存
    
    返回:
        {png_path, kroki_url, mermaid_code, edit_url, 
         feishu_block_id, scene_detected, features_injected, ...}
    """
    start_time = time.time()
    result = {
        "status": "success",
        "png_path": None,
        "png_kroki_url": None,
        "mermaid_code": None,
        "edit_url": None,
        "feishu_image_block_id": None,
        "scene_detected": None,
        "scene_confidence": 0,
        "features_injected": [],
        "injections_count": 0,
        "color_compliance": None,
        "execution_time_ms": 0,
        "warnings": [],
        "errors": [],
    }

    try:
        # ---- 步骤1: 解析输入 ----
        scene_type = context.get("scene_type", None)
        keywords = context.get("keywords", [])
        requirement_text = context.get("requirement_text", "")
        doc_token = context.get("doc_token", None)
        inject_to_doc = context.get("inject_to_doc", False)
        mermaid_custom = context.get("mermaid_custom", None)
        output_path = context.get("output_path", None)
        no_cache = context.get("no_cache", False)

        # ---- 步骤2: 智能识别场景 ----
        if scene_type and scene_type in BAIGONG_SCENES:
            result["scene_detected"] = scene_type
            result["scene_confidence"] = 0.90
        elif requirement_text:
            detection = detect_baigong_scene(requirement_text)
            result["scene_detected"] = detection["scene"]
            result["scene_confidence"] = detection["confidence"]
            if detection["scene"] == "通用":
                # 默认使用智能体平台
                result["scene_detected"] = "智能体平台"
                result["scene_confidence"] = 0.50
                result["warnings"].append("场景识别置信度低，默认使用智能体平台")
        else:
            result["scene_detected"] = "智能体平台"
            result["scene_confidence"] = 0.50
            result["warnings"].append("未提供场景类型和需求文本，默认使用智能体平台")

        # ---- 步骤3: 检查缓存 ----
        cache_key_str = cache_key(
            result["scene_detected"],
            keywords + (result["warnings"] if result.get("warnings") else []),
        )
        if not no_cache:
            cached = load_cached(cache_key_str)
            if cached:
                result.update(cached)
                result["from_cache"] = True
                result["execution_time_ms"] = int((time.time() - start_time) * 1000)
                return result

        # ---- 步骤4: 生成或获取模板 ----
        if mermaid_custom:
            mermaid_code = mermaid_custom
        else:
            mermaid_code = get_scene_template(result["scene_detected"])

        # ---- 步骤5: 注入百工特征 ----
        if keywords and len(keywords) > 0:
            injected_code = inject_baigong_features(mermaid_code, keywords)
            result["features_injected"] = keywords
            result["injections_count"] = len(keywords)
            mermaid_code = injected_code

        # 从需求文本提取关键词
        if requirement_text:
            extracted = extract_baigong_keywords(requirement_text)
            if extracted:
                mermaid_code = inject_baigong_features(mermaid_code, extracted)
                result["features_injected"] = list(
                    set(result["features_injected"]) | set(extracted)
                )
                result["injections_count"] = len(result["features_injected"])

        # ---- 步骤6: 应用颜色规范 ----
        mermaid_code = apply_baigong_colors(mermaid_code)

        # 合规检查
        compliance = validate_color_compliance(mermaid_code)
        result["color_compliance"] = compliance
        if not compliance["pass"]:
            result["warnings"].extend(
                [f"颜色合规: {issue}" for issue in compliance["issues"]]
            )
            # 自动修复缺失的classDef
            mermaid_code = apply_baigong_colors(mermaid_code)

        result["mermaid_code"] = mermaid_code

        # ---- 步骤7: 生成PNG ----
        png_result = generate_png_via_kroki(mermaid_code, output_path)
        result["png_path"] = png_result["path"]
        result["png_kroki_url"] = png_result["kroki_url"]
        result["edit_url"] = png_result["edit_url"]

        if png_result.get("error"):
            result["warnings"].append(f"PNG生成失败: {png_result['error']}")
            result["mermaid_path"] = png_result.get("mermaid_path")

        # ---- 步骤8: 飞书上传 ----
        if inject_to_doc and doc_token and result["png_path"]:
            feishu_id = upload_to_feishu(result["png_path"], doc_token)
            result["feishu_image_block_id"] = feishu_id

        # 保存缓存
        save_cache(cache_key_str, {
            k: v for k, v in result.items()
            if k != "from_cache"
        })

    except Exception as e:
        result["status"] = "error"
        result["errors"].append(str(e))
        import traceback
        result["errors"].append(traceback.format_exc())

    finally:
        result["execution_time_ms"] = int((time.time() - start_time) * 1000)

    return result


# ===================== CLI入口 =====================

def main():
    parser = argparse.ArgumentParser(
        description="百工平台专属架构图生成器"
    )
    parser.add_argument(
        "description", nargs="?", default="",
        help="架构图描述/需求文本"
    )
    parser.add_argument(
        "--scene", "-s",
        choices=list(BAIGONG_SCENES.keys()),
        help="强制指定场景类型"
    )
    parser.add_argument(
        "--keywords", "-k", default="",
        help="百工关键词列表 (逗号分隔)"
    )
    parser.add_argument(
        "--output", "-o", default=None,
        help="输出PNG路径"
    )
    parser.add_argument(
        "--doc-token", default=None,
        help="飞书文档token"
    )
    parser.add_argument(
        "--inject", action="store_true",
        help="自动上传到飞书文档"
    )
    parser.add_argument(
        "--input-json", default=None,
        help="从JSON文件读取context"
    )
    parser.add_argument(
        "--no-cache", action="store_true",
        help="禁用缓存"
    )
    parser.add_argument(
        "--code-only", action="store_true",
        help="只输出Mermaid代码,不生成PNG"
    )
    parser.add_argument(
        "--list-scenes", action="store_true",
        help="列出所有场景"
    )

    args = parser.parse_args()

    # 列出场景
    if args.list_scenes:
        print("百工平台7种架构图场景:")
        print("=" * 40)
        for scene_id, (scene, config) in enumerate(BAIGONG_SCENES.items(), 1):
            print(f"  {scene_id}. {scene}")
            print(f"     关键词: {', '.join(config['keywords'][:5])}...")
        return

    # 从JSON文件读取context
    if args.input_json:
        with open(args.input_json, "r", encoding="utf-8") as f:
            context = json.load(f)
    else:
        # 构建context
        keyword_list = [kw.strip() for kw in args.keywords.split(",") if kw.strip()]
        context = {
            "scene_type": args.scene,
            "keywords": keyword_list,
            "requirement_text": args.description,
            "doc_token": args.doc_token,
            "inject_to_doc": args.inject,
            "output_path": args.output,
            "no_cache": args.no_cache,
        }

    # 只输出代码
    if args.code_only:
        mermaid_code = get_scene_template(
            context.get("scene_type", "智能体平台")
        )
        if context.get("keywords"):
            mermaid_code = inject_baigong_features(
                mermaid_code, context["keywords"]
            )
        mermaid_code = apply_baigong_colors(mermaid_code)
        print(mermaid_code)
        return

    # 全流程生成
    result = generate_baigong_arch_diagram(context)

    # 输出结果
    print("\n" + "=" * 50)
    print("📊 百工架构图生成结果")
    print("=" * 50)
    print(f"状态:       {result['status']}")
    print(f"场景:       {result['scene_detected']} (置信度: {result['scene_confidence']})")
    print(f"注入特征:   {result['injections_count']} 个")
    if result["features_injected"]:
        print(f"  关键词:   {', '.join(result['features_injected'][:10])}")
    print(f"颜色合规:   {'✅ 通过' if result.get('color_compliance', {}).get('pass') else '❌ 有警告'}")
    print(f"执行时间:   {result['execution_time_ms']}ms")

    if result["png_path"]:
        print(f"\n🖼️ PNG:    {result['png_path']}")
        print(f"🔗 Kroki:  {result['png_kroki_url'][:80]}...")
    else:
        print(f"\n📝 Mermaid代码已保存到: {result.get('mermaid_path', 'N/A')}")

    print(f"🔗 在线编辑: {result['edit_url']}")

    if result.get("feishu_image_block_id"):
        print(f"📤 飞书图片ID: {result['feishu_image_block_id']}")

    if result.get("warnings"):
        print(f"\n⚠️  警告:")
        for w in result["warnings"]:
            print(f"  - {w}")

    if result.get("errors"):
        print(f"\n❌ 错误:")
        for e in result["errors"]:
            print(f"  - {e}")

    # JSON输出
    print("\n" + "=" * 50)
    print("📋 JSON Result:")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()