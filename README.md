# 多 Agent 智能客服 — 高情商聊天助手

基于 FastAPI + Vue3/Streamlit 的多 Agent 协同智能客服系统，对接 DeepSeek V4 Pro 大模型，支持意图识别、多 Agent 分工协作、RAG 混合检索知识库、会话管理。核心设计理念：「干活 Agent」负责查询真实数据并返回结构化参数，「美化 Agent（Beautifier）」负责用高情商人设把参数说成人话——全程口语化、隐藏幕后机制、绝不暴露 AI/检索身份。

## 功能特性

### 双前端定位

| 前端 | 访问地址 | 定位 | 链路 |
|------|----------|------|------|
| Vue3 | `:8000` | **智能客服** — 自动识别意图，多 Agent 协同处理 | Orchestrator → 干活 Agent → Beautifier |
| Streamlit | `:8501` | **高情商聊天助手** — 角色扮演，高情商人设回复 | 独立聊天链路 + Function Calling Agent |

### Streamlit — 高情商聊天
- **角色化聊天**：自定义 AI 昵称（扮演角色）与对方身份，AI 按设定语气与关系回复；未设置时默认扮演一位亲切的朋友，绝不暴露 AI/知识库身份
- **流式输出**：SSE 流式传输，打字机效果实时渲染
- **思考增强**：启用 DeepSeek `reasoning_effort="high"` + `thinking` 模式，生成更深度的回复
- **高情商回答策略**：无论事实、资料还是闲聊，先以口语化的方式自然开场再给结论；带情绪的问题先共情安抚；检索不到资料时用自然的话如实告知，绝不编造、也绝不暴露「知识库/检索」等幕后机制
- **口语化人设**：像朋友发微信一样说话，多用「诶、呢、哈、嘛」等口语词，句子简短自然，避免书面/汇报腔
- **Function Calling Agent**：可开启工具模式，AI 自主调用时间/计算器/天气/倒计时/知识库检索/联网搜索工具

### Vue3 — 多 Agent 协同（智能客服核心架构）
不同于传统的单 Agent + 工具调用模式，Vue3 智能客服采用**多 Agent 分工协作**架构：

```
用户消息 → Orchestrator 意图识别 → 按意图路由给干活 Agent（并行执行）
→ 干活 Agent 返回结构化参数 → Beautifier 高情商美化 → 流式返回用户
```

| Agent | 类型 | 能力 | 功能 |
|-------|------|------|------|
| `OrderAgent` | 干活 | 订单/物流 | 订单查询、物流跟踪、催单、修改地址、取消订单 |
| `AfterSalesAgent` | 干活 | 售后/工单 | 售后工单查询与创建（模拟工单库） |
| `KBAgent` | 干活 | 知识库 | 知识库混合检索，返回带来源的知识片段 |
| `HumanAgent` | 干活 | 转人工 | 生成转人工工单，记录转接信息 |
| `CouponAgent` | 干活 | 优惠券/促销 | 查询优惠券列表与促销活动 |
| `FAQAgent` | 干活 | FAQ | 常见问题关键词匹配，返回预设答案 |
| `ComplaintAgent` | 干活 | 投诉/建议 | 记录投诉与建议，生成投诉编号 |
| `Beautifier` | 美化 | 高情商回复 | 接收结构化参数，注入人设 Prompt，生成自然口语化回复 |

**意图识别规则**：基于正则关键词匹配，支持 7 种意图：

| 意图 | 触发关键词（部分） |
|------|-------------------|
| `order` | 订单、物流、快递、发货、DD 开头编号、催单、修改地址、取消订单 |
| `after_sales` | 售后、退款、退货、换货、维修、工单、TK 开头编号 |
| `kb` | 查/找/搜 + 文档/资料/知识库/说明/手册 |
| `human` | 转人工、人工客服、人工坐席 |
| `coupon` | 优惠券、折扣、促销、活动、满减 |
| `faq` | 退换货政策、发货时间、支付方式、会员权益等 |
| `complaint` | 投诉、建议、反馈、不满、差评 |

### 会话管理
- **多会话支持**：对话持久化存储（JSON 文件 + DB 双写），支持新建 / 加载 / 删除 / 重命名会话
- **自动保存**：每次 AI 回复后自动保存，切换/加载会话前自动保存当前对话，防止数据丢失
- **智能命名**：根据 AI 角色名自动命名会话，重名时自动编号

### RAG 知识库
- **文件上传**：支持 txt / md / csv 格式文件
- **智能分块**：LangChain 递归字符分割（优先在段落/换行/中文标点处切分，避免切断句子；默认 500 字/块，重叠 50 字）
- **混合检索**：Embedding 向量语义检索 + jieba BM25 关键词检索，用 RRF（Reciprocal Rank Fusion）融合排序，兼顾语义与关键词命中
- **来源引用**：检索结果带来源(source)，回答时标注"（参考自：文件名）"
- **三级去重**：
  1. 文件内精确去重（set）
  2. 文件内近似去重（字符级 Jaccard 相似度，阈值 0.85）
  3. 跨文件向量相似度去重（L2 → 余弦相似度，阈值 0.92）
- **同名覆盖**：上传同名文件时自动清除旧数据再入库

### LLM 多模型网关
- **统一接口**：支持 DeepSeek / OpenAI / 通义千问 多 Provider
- **多模型切换**：网关模式，不同 Agent 可配置不同模型
- **流式/非流式**：统一支持两种调用方式
- **Token 统计**：每次调用返回 usage 信息

### 双前端

项目提供两套独立前端，定位不同：

#### Vue3 前端 — 智能客服（`http://localhost:8000`）
- 现代化 Web 界面，响应式设计
- 对接**多 Agent 协同链路**，自动识别意图并路由到对应 Agent
- 支持会话搜索、重命名、模型切换
- 快捷操作入口：查订单、查物流、催单、退货、优惠券、常见问题、投诉、转人工
- SSE 流式聊天，支持中途停止

#### Streamlit 前端 — 高情商聊天助手（`http://localhost:8501`）
- 独立聊天链路，侧重**高情商人设**角色扮演
- 自定义 AI 角色与对方身份，口语化自然回复
- 工具模式（Function Calling Agent）：时间/计算器/天气/倒计时/知识库检索/联网搜索
- 知识库管理：上传/检索/删除/清空文档
- 流式输出，支持思考过程展示

#### Swagger 文档
- 自动生成 API 文档（`/docs`），可直接在线调试所有端点

## 项目结构

```
AI_Chat_bot/
├── backend/                          # 后端核心模块
│   ├── agent/                        # Agent 引擎层
│   │   ├── state.py                  # Agent 状态管理
│   │   ├── memory.py                 # 对话记忆管理（内存）
│   │   ├── memory_db.py              # 对话记忆管理（DB 持久化）
│   │   ├── engine.py                 # Agent 执行引擎
│   │   ├── factory.py                # Agent 工厂
│   │   ├── registry.py               # Agent 工具注册
│   │   └── tool_spec.py              # 工具定义规范
│   ├── agent_core/                   # 多 Agent 协同框架
│   │   ├── base.py                   # Agent 抽象基类 + AgentRequest/AgentResult 协议
│   │   ├── registry.py               # Agent 注册中心（按能力名路由）
│   │   ├── orchestrator.py           # 编排器：意图识别 → 路由 → 并行执行 → 美化
│   │   └── agents/                   # 8 个 Agent 实现
│   │       ├── order_agent.py        # 订单 Agent（查/物流/催单/改地址/取消）
│   │       ├── after_sales_agent.py  # 售后 Agent（工单查询/创建）
│   │       ├── kb_agent.py           # 知识库 Agent（混合检索）
│   │       ├── human_agent.py        # 转人工 Agent
│   │       ├── coupon_agent.py       # 优惠券 Agent
│   │       ├── faq_agent.py          # FAQ Agent
│   │       ├── complaint_agent.py    # 投诉建议 Agent
│   │       └── beautifier.py         # 美化 Agent（高情商回复生成）
│   ├── llm/                          # LLM 多模型网关
│   │   ├── base.py                   # Provider 抽象基类
│   │   ├── gateway.py                # 多模型网关（路由/切换）
│   │   ├── agent_tools.py            # Agent 工具实现（计算器/时间/天气/倒计时/搜索）
│   │   └── providers/                # 模型 Provider 实现
│   │       ├── deepseek.py           # DeepSeek V4 Pro
│   │       ├── openai.py             # OpenAI
│   │       ├── openai_compat.py      # OpenAI 兼容接口
│   │       └── dashscope.py          # 通义千问（阿里 DashScope）
│   ├── RAG/                          # RAG 知识库
│   │   ├── rag.py                    # RAG 流水线主入口（入库 + 检索增强）
│   │   ├── embed.py                  # 智能分块 + 文件内去重
│   │   ├── vector_db.py              # ChromaDB 增删查 + 跨文件去重
│   │   ├── hybrid_retrieve.py        # 混合检索（Embedding + BM25 + RRF 融合）
│   │   └── retrieve.py               # 相似度召回封装
│   ├── db/                           # 数据库层
│   │   ├── engine.py                 # SQLAlchemy 引擎配置
│   │   ├── models.py                 # ORM 数据模型
│   │   └── repo.py                   # Repository 数据访问层
│   ├── session_manager.py            # 会话管理（JSON + DB 双写）
│   └── observability.py              # 可观测性（structlog 日志）
├── api/                              # FastAPI 接口层
│   ├── app.py                        # 应用入口 + 静态前端挂载
│   └── routes/                       # 路由模块
│       ├── chat.py                   # /api/chat、/api/chat/stream
│       ├── agents.py                 # /api/agents/*（7 个 Agent 端点）
│       ├── sessions.py               # /api/sessions CRUD
│       ├── health.py                 # /api/health
│       └── auth.py                   # /api/auth
├── frontend/                         # 前端
│   ├── main.py                       # Streamlit 前端
│   └── web/index.html                # Vue3 前端（SPA）
├── tests/                            # 测试
│   ├── test_agent_core.py            # Agent 协同框架测试
│   ├── test_agent_state.py           # Agent 状态管理测试
│   ├── test_agent_tools.py           # Agent 工具测试
│   ├── test_hybrid_retrieve.py       # 混合检索测试
│   ├── test_embed.py                 # 分块/去重测试
│   ├── test_gateway.py               # LLM 网关测试
│   ├── test_api_integration.py       # API 集成测试
│   ├── test_auth.py                  # 认证测试
│   ├── test_session_manager_db.py    # 会话 DB 测试
│   ├── test_tool_registry.py         # 工具注册测试
│   ├── benchmark_retrieval.py        # 检索效果评测
│   └── conftest.py                   # pytest 公共配置
├── alembic/                          # 数据库迁移
│   ├── env.py
│   └── versions/
├── alembic.ini
├── config.py                         # 全局配置
├── data/                             # ChromaDB 向量库 + 上传文件
├── session/                          # JSON 会话文件
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

## 核心工作流

```
1. 意图识别
   Orchestrator.classify_intent(user_message)
   → 基于正则关键词匹配，返回 intent（order/after_sales/kb/human/coupon/faq/complaint）

2. Agent 路由
   Orchestrator._pick_agents(intent)
   → 从 AgentRegistry 按 capability 匹配对应 Agent
   → get_default_orchestrator() 是全局单例

3. 并行执行干活 Agent
   _gather() 方法并行调用多个 Agent.run()

4. Beautifier 美化回复
   将干活 Agent 的结构化参数注入高情商人设 Prompt，调用 LLM 生成自然口语化回复
   支持流式/非流式两种模式

5. 返回用户
   SSE 流式推送或一次性返回
```

## 数据流

```
用户输入（Vue3/Streamlit）
    │
    ▼
FastAPI /api/chat 或 /api/chat/stream
    │
    ▼
Orchestrator.classify_intent() ── 基于关键词正则匹配识别意图
    │
    ▼
Orchestrator._pick_agents() ── 按意图从注册中心匹配 Agent
    │
    ├── order      → OrderAgent.run()      → 订单数据/物流信息
    ├── after_sales→ AfterSalesAgent.run() → 工单信息
    ├── kb         → KBAgent.run()         → 知识片段 + 来源
    ├── human      → HumanAgent.run()      → 转人工工单
    ├── coupon     → CouponAgent.run()     → 优惠券/促销列表
    ├── faq        → FAQAgent.run()        → 常见问题答案
    └── complaint  → ComplaintAgent.run()  → 投诉编号
    │
    ▼ 并行执行，收集 AgentResult.data 列表
    │
    ▼
Beautifier.beautify() ── 注入人设 Prompt + 结构化参数 → LLM 生成自然回复
    │
    ▼
SSE 流式推送 / 一次性返回 → 用户看到高情商口语化回复
```

## 系统架构

```mermaid
flowchart TD
    U[用户] --> VUE["Vue3 前端<br/>智能客服 :8000"]
    U --> ST["Streamlit 前端<br/>高情商助手 :8501"]
    VUE --> API[FastAPI 后端<br/>api/app.py:8000]
    ST --> API

    subgraph 多Agent协同[Orchestrator 编排器<br/>Vue3 智能客服链路]
        INTENT[意图识别<br/>classify_intent]
        ROUTE[Agent 路由<br/>_pick_agents]
        GATHER[并行执行<br/>_gather]
    end

    API --> INTENT --> ROUTE --> GATHER

    subgraph 干活Agent群
        OA[OrderAgent]
        ASA[AfterSalesAgent]
        KA[KBAgent]
        HA[HumanAgent]
        CA[CouponAgent]
        FA[FAQAgent]
        CTA[ComplaintAgent]
    end

    GATHER --> OA & ASA & KA & HA & CA & FA & CTA

    subgraph 知识库[RAG 混合检索]
        ING[文件上传入库]
        EMB[智能分块 + 去重]
        VDB[(ChromaDB<br/>向量数据库)]
        RET[Embedding + BM25<br/>+ RRF 融合检索]
    end

    KA --> RET --> VDB
    ING --> EMB --> VDB

    subgraph LLM网关
        DS[DeepSeek V4 Pro]
        OAI[OpenAI]
        QW[通义千问]
    end

    OA & ASA & KA & HA & CA & FA & CTA --> BEAUTY[Beautifier 美化Agent]
    BEAUTY --> DS
    BEAUTY --> API

    ST -.->|独立聊天链路 + Function Calling| DS

    SESS[(会话存储<br/>JSON + DB 双写)]
    DB[(SQLAlchemy ORM<br/>SQLite/SQL Server)]
    API --> SESS
    API --> DB
```

### 核心设计取舍

- **为什么多 Agent 而不是单 Agent + 工具调用**：客服场景涉及订单、售后、优惠券等多个独立业务域，每个域有独立的查询逻辑和数据结构。多 Agent 分工让每个 Agent 职责单一、可独立测试和替换，新增业务只需新增 Agent 并注册，不影响现有功能。
- **为什么意图识别用正则而不是 LLM**：正则关键词匹配速度快（<1ms）、确定性高、无 LLM 调用成本。客服场景意图模式相对固定，正则足够覆盖。复杂场景可升级为 LLM 分类。
- **为什么混合检索**：纯向量擅长"同义改写"但不懂专有名词精确命中；纯 BM25 擅长术语精确命中但不懂语义。两者取长补短，用 RRF 无参数融合，中文场景更稳。
- **为什么 RRF 而不是加权求和**：向量分数与 BM25 分数量纲不同、不可直接相加；RRF 只用"名次"融合，天然规避量纲问题，且只有一个超参 K（=60）。

## 快速开始

### 环境要求

- Python 3.9+
- DeepSeek API 密钥（或其他 LLM Provider）

### 1. 克隆项目

```bash
git clone <repo-url>
cd AI_Chat_bot
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置 API 密钥

在项目根目录创建 `.env` 文件：

```
DEEPSEEK_API_KEY=你的DeepSeek密钥
# 可选：数据库连接
DATABASE_URL=sqlite:///./data/chat.db
```

### 4. 启动应用

**方式一：Vue3 智能客服 + FastAPI 后端（推荐）**

```bash
uvicorn api.app:app --host 0.0.0.0 --port 8000
```

浏览器访问：
- 智能客服（Vue3）：`http://localhost:8000`
- Swagger 文档：`http://localhost:8000/docs`

**方式二：Streamlit 高情商聊天助手（独立启动）**

```bash
streamlit run frontend/main.py --server.port 8501
```

浏览器访问 `http://localhost:8501`。

> **说明**：两个前端定位不同——Vue3 走多 Agent 协同链路，适合业务客服场景；Streamlit 侧重角色扮演和高情商人设，适合日常聊天。两者共用同一后端（FastAPI），可同时运行。

### 5. Docker 部署（可选）

**前置要求**：已安装 Docker 与 Docker Compose。

**首次构建并启动**（自动使用项目根 `.env`）：

```bash
docker compose up -d --build
```

**停止 / 查看日志 / 重新启动**：

```bash
docker compose down        # 停止并移除容器（数据卷保留）
docker compose logs -f     # 实时查看日志
docker compose restart     # 重启服务
```

**持久化说明**：
- `./data`（知识库向量库 + 上传文件 + 数据库）与 `./session`（会话记录）通过 volume 挂载到宿主机，容器删除后数据不丢失。
- `.env`（含 API 密钥等敏感信息）由 `env_file` 注入容器；`.env` 已被 `.dockerignore` 排除，不会打入镜像，避免密钥泄露。

**访问地址**：
- Vue3 前端：`http://localhost:8000`
- Swagger 文档：`http://localhost:8000/docs`
- Streamlit：`http://localhost:8501`

> 提示：Docker 镜像基于 `python:3.11-slim`，若你的宿主机未安装 Docker，请先安装后重试。

## API 端点

### 聊天

| 端点 | 方法 | 说明 | 请求体 |
|------|------|------|--------|
| `/api/chat` | POST | 非流式聊天 | `{"message": "...", "session_id": "..."}` |
| `/api/chat/stream` | POST | SSE 流式聊天 | `{"message": "...", "session_id": "..."}` |

### Agent 独立端点（可直接调用单个 Agent）

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/agents/order` | POST | 订单操作（查/物流/催单/改地址/取消） |
| `/api/agents/ticket` | POST | 售后工单（查/建） |
| `/api/agents/kb` | POST | 知识库检索 |
| `/api/agents/human` | POST | 转人工 |
| `/api/agents/coupon` | POST | 优惠券/促销 |
| `/api/agents/faq` | POST | 常见问题匹配 |
| `/api/agents/complaint` | POST | 投诉建议 |

### 会话管理

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/sessions` | GET | 会话列表 |
| `/api/sessions` | POST | 新建会话 |
| `/api/sessions/{name}` | GET | 加载会话 |
| `/api/sessions/{name}` | PUT | 更新会话 |
| `/api/sessions/{name}` | DELETE | 删除会话 |
| `/api/sessions/{name}/rename` | POST | 重命名会话 |

### 其他

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/health` | GET | 健康检查 |
| `/api/auth` | POST | 注册/登录 |

## 使用指南

### Vue3 智能客服（`:8000`）

1. **开始聊天**：在输入框键入消息，Enter 发送，系统自动识别意图并路由到对应 Agent
2. **快捷操作**：点击空状态下的快捷按钮，快速体验查订单/查物流/退货/优惠券/FAQ/投诉/转人工
3. **会话管理**：侧边栏支持搜索、加载、重命名、删除会话
4. **模型切换**：侧边栏下拉选择 DeepSeek 模型
5. **流式控制**：回复中可点击「停止」按钮中断生成

### Streamlit 高情商助手（`:8501`）

1. **设置角色**：在侧边栏「角色设置」填写 AI 扮演角色和你的身份，未设置时默认为亲切的朋友
2. **开始聊天**：在底部输入框键入消息，Enter 发送
3. **工具模式**：侧边栏「模型与工具」中可开关 Agent 工具（时间/计算器/天气/知识库/联网搜索）
4. **会话管理**：侧边栏支持搜索、加载、重命名、删除、新建会话
5. **知识库**：侧边栏「知识库」中上传 txt/md/csv 文件，支持检索范围筛选、删除文档、清空知识库

### API 调用

可通过 API 端点直接调用单个 Agent（如 `/api/agents/order`），适合集成到其他系统。详见 [API 端点](#api-端点) 章节。

## 检索评测

对比「纯向量 / 纯 BM25 / 混合检索(RRF)」三者的命中率与耗时。

### 评测设计

- **6 个来源文档**（25 个文本块），覆盖 AI、数据科学、Python、烹饪、理财、运动领域
- **12 个评测用例**，分三类：
  - **语义改写**（4 例）：query 与文档措辞不同，考验向量语义能力
  - **术语精确**（4 例）：query 含专有名词（GIL / CNN / 协同过滤 / 42.195），考验 BM25 精确命中
  - **泛化**（4 例）：常规提问，各路应都能命中
- top_k=3，按 hit@3 统计命中率

### 运行评测

```bash
python tests/benchmark_retrieval.py        # 默认跑完自动清理评测语料
python tests/benchmark_retrieval.py --keep # 保留评测语料供进一步查看
```

### 评测结果（本机样例）

| 检索方式 | 命中率 hit@3 | 平均耗时 (ms) |
|----------|:------------:|:-------------:|
| 纯向量 | 83.3% | ~163 |
| 纯 BM25 | 91.7% | ~81 |
| 混合 (RRF) | 91.7% | ~213 |

**按用例类型细分命中率：**

| 用例类型 | 纯向量 | 纯 BM25 | 混合 (RRF) |
|----------|:------:|:-------:|:----------:|
| 语义改写 | 75% | 75% | 75% |
| 术语精确 | 100% | 100% | 100% |
| 泛化 | 75% | 100% | 100% |

### 关键观察

- **术语精确类**：三类方法都能全中——专有名词（GIL / CNN / 协同过滤 / 42.195）在 BM25 与向量下都足够强，混合无额外增益。
- **混合的价值在"互补兜底"**：例如 `"想做饭不知道从哪下手"` 向量命中但 BM25 漏，`"红烧肉怎么做才好吃"` BM25 命中但向量漏——混合通过 RRF 融合两路，避免单路偏科。这正是混合理念的核心卖点。
- **性能 trade-off**：混合检索因叠加向量 + BM25 两路查询，耗时为单路之和（~213ms vs 向量 ~163ms / BM25 ~81ms）。纯 BM25 最快，因它只做全量遍历打分；这是"效果稳健 vs 延迟"的权衡，语料更大时可用倒排索引 / 分片优化。

## 测试

项目使用 pytest，已覆盖核心逻辑：

```bash
# 运行全部测试
python -m pytest tests -q

# 运行指定模块
python -m pytest tests/ -q -k "agent"
```

| 测试文件 | 覆盖内容 |
|----------|----------|
| `test_hybrid_retrieve.py` | 中文分词、停用词过滤、BM25 打分、RRF 融合 |
| `test_embed.py` | 文本分块、文件内精确去重 + Jaccard 近似去重 |
| `test_agent_tools.py` | 计算器、当前时间、倒计时、工具调度 |
| `test_orchestrator.py` | 意图识别、Agent 路由、并行执行 |
| `benchmark_retrieval.py` | 向量 vs BM25 vs 混合检索效果对比 |

## 技术栈

| 组件 | 技术 |
|------|------|
| 前端 | Vue3 + Streamlit |
| 后端 | FastAPI + Uvicorn |
| 大模型 | DeepSeek V4 Pro（多模型网关：OpenAI / 通义千问） |
| Agent 框架 | 自研多 Agent 协同（8 Agent + Orchestrator + Registry） |
| 文本分块 | LangChain RecursiveCharacterTextSplitter |
| 向量数据库 | ChromaDB（PersistentClient 本地持久化） |
| 混合检索 | Embedding 向量语义 + jieba BM25 关键词 + RRF 融合 |
| 中文分词 | jieba |
| 数据库 | SQLAlchemy ORM（SQLite 开发 / SQL Server 生产）+ Alembic 迁移 |
| 会话存储 | JSON 文件 + DB 双写 |
| 日志 | structlog |
| 配置管理 | python-dotenv |
| 部署 | Docker + docker-compose |

## License

MIT
