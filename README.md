# 多 Agent 智能客服 — 高情商聊天助手

基于 FastAPI + Vue3/Streamlit 的多 Agent 协同智能客服系统，对接 DeepSeek / OpenAI / 通义千问等大模型，支持意图识别、多 Agent 分工协作、RAG 混合检索知识库、会话管理。

核心设计理念：「干活 Agent」负责查询真实数据并返回结构化参数，「Beautifier（高情商助手）」负责把参数说成人话——全程口语化、隐藏幕后机制。

## 功能特性

### 双前端定位

| 前端 | 地址 | 定位 | 链路 |
|------|------|------|------|
| Vue3 | `:8000` | **智能客服** — 自动识别意图，多 Agent 协同 | Orchestrator → 干活 Agent → Beautifier |
| Streamlit | `:8501` | **高情商聊天助手** — 角色扮演 + 工具调用 | AgentEngine（带 Function Calling） |

### 多 Agent 协同（智能客服核心）

```
用户消息 → Orchestrator 意图识别 → 按意图路由干活 Agent（并行）
→ 干活 Agent 返回结构化参数 → Beautifier 高情商美化 → 流式返回
```

| Agent | 类型 | 能力 |
|-------|------|------|
| `OrderAgent` | 干活 | 订单查询、物流跟踪、催单、修改地址、取消订单 |
| `AfterSalesAgent` | 干活 | 售后工单查询与创建 |
| `KBAgent` | 干活 | 知识库混合检索（Embedding + BM25 + RRF） |
| `HumanAgent` | 干活 | 生成转人工工单 |
| `CouponAgent` | 干活 | 查询优惠券与促销活动 |
| `FAQAgent` | 干活 | 常见问题关键词匹配 |
| `ComplaintAgent` | 干活 | 记录投诉与建议 |
| `Beautifier` | 美化 | 高情商回复（底层为 AgentEngine，自带时间/天气/计算等工具） |

> **数据源状态**：当前未接入真实业务 API，订单/物流/优惠券等查询返回「暂无查询结果」提示。后续接入 API 时填充数据源即可。

### 意图识别（正则关键词，7 种意图）

| 意图 | 触发关键词 |
|------|-----------|
| `order` | 订单、物流、快递、发货、DD 开头编号、催单、改地址、取消订单 |
| `after_sales` | 售后、退款、退货、换货、维修、工单、TK 开头编号 |
| `kb` | 查/找/搜 + 文档/资料/知识库/说明/手册 |
| `human` | 转人工、人工客服、人工坐席 |
| `coupon` | 优惠券、折扣、促销、活动、满减 |
| `faq` | 退换货政策、发货时间、支付方式、会员权益 |
| `complaint` | 投诉、建议、反馈、不满、差评 |

### RAG 知识库

- **文件上传**：支持 txt / md / csv
- **智能分块**：LangChain 递归分割（段落/换行/中文标点优先，500 字/块，重叠 50 字）
- **混合检索**：Embedding 语义 + jieba BM25 关键词，RRF 融合排序
- **三级去重**：精确去重 → Jaccard 近似去重（0.85）→ 跨文件向量去重（0.92）
- **来源引用**：回答时标注「（参考自：文件名）」

### LLM 多模型网关

- 统一接口支持 DeepSeek / OpenAI / 通义千问，可切换模型
- 流式/非流式统一支持，Token 用量统计

### 会话管理

- 多会话支持，JSON + DB 双写持久化
- 自动保存、智能命名

## 项目结构

```
AI_Chat_bot/
├── backend/
│   ├── agent/                    # Agent 引擎层（Function Calling）
│   │   ├── engine.py             # 执行引擎（工具循环 + 记忆管理）
│   │   ├── factory.py            # Agent 工厂
│   │   ├── state.py              # 状态管理
│   │   ├── memory.py / memory_db.py  # 对话记忆
│   │   └── tool_spec.py          # 工具定义规范
│   ├── agent_core/               # 多 Agent 协同框架
│   │   ├── base.py               # Agent 抽象基类 + AgentRequest/AgentResult
│   │   ├── registry.py           # Agent 注册中心
│   │   ├── orchestrator.py       # 编排器（意图识别 → 路由 → 并行执行 → 美化）
│   │   └── agents/               # 8 个 Agent 实现
│   │       ├── order_agent.py / after_sales_agent.py / kb_agent.py
│   │       ├── human_agent.py / coupon_agent.py / faq_agent.py
│   │       ├── complaint_agent.py / beautifier.py
│   ├── llm/
│   │   ├── gateway.py            # 多模型网关
│   │   ├── agent_tools.py        # 工具实现（计算器/时间/天气/倒计时/搜索/知识库）
│   │   └── providers/            # DeepSeek / OpenAI / 通义千问
│   ├── RAG/                      # RAG 知识库（分块/向量库/混合检索）
│   ├── db/                       # SQLAlchemy ORM + Repository
│   ├── session_manager.py        # 会话管理
│   └── observability.py          # 日志
├── api/
│   ├── app.py                    # FastAPI 入口
│   └── routes/                   # chat / agents / sessions / health / auth
├── frontend/
│   ├── main.py                   # Streamlit 前端
│   └── web/index.html            # Vue3 SPA
├── tests/                        # pytest 测试（97 用例）
├── alembic/                      # 数据库迁移
├── config.py                     # 全局配置
├── docker-compose.yml / Dockerfile
└── requirements.txt
```

## 核心工作流

```
1. 意图识别 → Orchestrator.classify_intent()，正则关键词匹配
2. Agent 路由 → _pick_agents()，按 capability 匹配
3. 并行执行 → _gather()，ThreadPoolExecutor 并行调用 Agent.run()
4. Beautifier 美化 → 注入高情商人设 + 结构化参数，LLM 生成自然回复
5. 返回用户 → SSE 流式推送或一次性返回
```

## 快速开始

### 环境要求

- Python 3.9+
- DeepSeek API 密钥（或其他 LLM Provider）

### 安装

```bash
git clone <repo-url> && cd AI_Chat_bot
pip install -r requirements.txt
```

在项目根目录创建 `.env`：

```
DEEPSEEK_API_KEY=你的密钥
DATABASE_URL=sqlite:///./data/chat.db
```

### 启动

```bash
# Vue3 智能客服（:8000）
uvicorn api.app:app --host 0.0.0.0 --port 8000

# Streamlit 高情商助手（:8501）
streamlit run frontend/main.py --server.port 8501
```

两个前端可同时运行，共用同一后端。

### Docker

```bash
docker compose up -d --build   # 构建并启动
docker compose logs -f          # 查看日志
docker compose down             # 停止
```

数据卷挂载 `./data` 和 `./session`，容器删除后数据不丢失。

## API 端点

### 聊天

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/chat` | POST | 非流式聊天 |
| `/api/chat/stream` | POST | SSE 流式聊天 |

### Agent 独立端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/agents/order` | POST | 订单（查/物流/催单/改地址/取消） |
| `/api/agents/ticket` | POST | 售后工单（查/建） |
| `/api/agents/kb` | POST | 知识库检索 |
| `/api/agents/human` | POST | 转人工 |
| `/api/agents/coupon` | POST | 优惠券/促销 |
| `/api/agents/faq` | POST | 常见问题匹配 |
| `/api/agents/complaint` | POST | 投诉建议 |

### 会话 & 其他

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/sessions` | GET/POST | 列表/新建 |
| `/api/sessions/{name}` | GET/PUT/DELETE | 加载/更新/删除 |
| `/api/health` | GET | 健康检查 |
| `/api/auth` | POST | 注册/登录 |

## 测试

```bash
python -m pytest tests -q          # 全部（97 用例）
python -m pytest tests -q -k "agent"   # 按关键词筛选
```

## 技术栈

| 组件 | 技术 |
|------|------|
| 前端 | Vue3 + Streamlit |
| 后端 | FastAPI + Uvicorn |
| 大模型 | DeepSeek / OpenAI / 通义千问（多模型网关） |
| Agent 框架 | 自研多 Agent 协同（Orchestrator + Registry + 8 Agent） |
| 高情商引擎 | AgentEngine（Function Calling + 记忆管理 + 工具注册） |
| 文本分块 | LangChain RecursiveCharacterTextSplitter |
| 向量数据库 | ChromaDB（本地持久化） |
| 混合检索 | Embedding 语义 + jieba BM25 + RRF 融合 |
| 中文分词 | jieba |
| 数据库 | SQLAlchemy ORM + Alembic 迁移 |
| 会话存储 | JSON + DB 双写 |
| 日志 | structlog |
| 部署 | Docker + docker-compose |

## License

MIT
