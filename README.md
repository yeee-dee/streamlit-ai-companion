# 多 Agent 智能客服 — 高情商聊天助手

基于 FastAPI + Vue3/Streamlit 的多 Agent 协同智能客服系统，对接 DeepSeek V4 Pro 大模型，支持意图识别、多 Agent 分工协作、RAG 混合检索知识库、会话管理。核心设计理念：「干活 Agent」负责查询真实数据并返回结构化参数，「美化 Agent（Beautifier）」负责用高情商人设把参数说成人话——全程口语化、隐藏幕后机制、绝不暴露 AI/检索身份。

## 功能特性

### 核心聊天
- **角色化聊天**：自定义 AI 昵称（扮演角色）与对方身份，AI 按设定语气与关系回复；未设置时默认扮演一位亲切的朋友，绝不暴露 AI/知识库身份
- **流式输出**：SSE 流式传输，打字机效果实时渲染
- **思考增强**：启用 DeepSeek `reasoning_effort="high"` + `thinking` 模式，生成更深度的回复
- **高情商回答策略**：无论事实、资料还是闲聊，先以口语化的方式自然开场再给结论；带情绪的问题先共情安抚；检索不到资料时用自然的话如实告知，绝不编造、也绝不暴露「知识库/检索」等幕后机制
- **口语化人设**：像朋友发微信一样说话，多用「诶、呢、哈、嘛」等口语词，句子简短自然，避免书面/汇报腔

### 多 Agent 协同（核心架构）
不同于传统的单 Agent + 工具调用模式，本系统采用**多 Agent 分工协作**架构：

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

### 界面功能
- **Vue3 前端**：现代化 Web 界面，响应式设计，支持暗色/亮色模式
- **Streamlit 前端**：快速原型界面，适合调试和演示
- **Swagger 文档**：自动生成 API 文档（`/docs`），可直接在线调试

## 项目结构

```
AI_Chat_bot/
├── backend/                          # 后端核心模块
│   ├── agent/                        # Agent 引擎（状态/记忆/工具循环）
│   │   ├── state.py                  # Agent 状态管理
│   │   └── memory.py                 # 对话记忆管理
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
│   │       └── bea

... [truncated 12143 bytes] ...
ault_orchestrator() 是全局单例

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
    U[用户] --> VUE[Vue3 前端<br/>web/index.html]
    U --> ST[Streamlit 前端<br/>frontend/main.py]
    VUE --> API[FastAPI 后端<br/>api/app.py:8000]
    ST --> API

    subgraph 多Agent协同[Orchestrator 编排器]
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

**方式一：Vue3 前端 + FastAPI 后端（推荐）**

```bash
uvicorn api.app:app --host 0.0.0.0 --port 8000
```

浏览器访问 `http://localhost:8000`或`http://127.0.0.1:8000`，Swagger 文档 `http://localhost:8000/docs`。

**方式二：Streamlit 前端（调试/演示）**

```bash
streamlit run frontend/main.py --server.port 8501
```

浏览器访问 `http://localhost:8501`。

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

1. **设置角色**：在侧边栏填写 AI 扮演角色（如"一位温柔贴心的客服小姐姐"）和你的身份（如"客户"）
2. **开始聊天**：在输入框键入消息，Enter 发送，系统自动识别意图并路由到对应 Agent
3. **切换会话**：点击历史会话的「加载」按钮，自动保存当前对话后切换
4. **删除会话**：点击「删除」按钮，确认后删除
5. **上传知识**：在知识库区选择 txt/md/csv 文件上传，之后 Agent 可检索这些资料并标注来源
6. **独立 Agent 调用**：可通过 API 端点直接调用单个 Agent（如 `/api/agents/order`），适合集成到其他系统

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
