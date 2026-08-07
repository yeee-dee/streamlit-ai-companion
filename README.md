# 多 Agent 智能客服

其他 Agent 负责查询订单/售后/知识库/优惠券/FAQ 并返回结构化参数，当前项目（Beautifier）专职美化回复——用高情商人设把参数说成人话。

## 架构

```
用户 → Vue3/Streamlit 前端 → FastAPI(8000) → Orchestrator
       → 意图路由 → Agent 干活(返回参数) → Beautifier 美化 → 流式返回
```

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 配置 API 密钥（.env）
DEEPSEEK_API_KEY=你的密钥

# 启动（前端+后端一体）
uvicorn api.app:app --host 0.0.0.0 --port 8000

# 可选：Streamlit 前端
streamlit run frontend/main.py --server.port 8501
```

- Vue3 前端：http://localhost:8000/
- Swagger 文档：http://localhost:8000/docs
- Streamlit：http://localhost:8501

## API 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/chat` | POST | 非流式聊天 |
| `/api/chat/stream` | POST | SSE 流式聊天 |
| `/api/agents/order` | POST | 订单（查/物流/催单/改地址/取消） |
| `/api/agents/ticket` | POST | 售后工单（查/建） |
| `/api/agents/kb` | POST | 知识库检索 |
| `/api/agents/human` | POST | 转人工 |
| `/api/agents/coupon` | POST | 优惠券/促销 |
| `/api/agents/faq` | POST | 常见问题匹配 |
| `/api/agents/complaint` | POST | 投诉建议 |
| `/api/sessions` | CRUD | 会话管理 |
| `/api/health` | GET | 健康检查 |
| `/api/auth` | POST | 注册/登录 |

## 项目结构

```
├── backend/
│   ├── agent/              # Agent 引擎（状态/记忆/工具循环）
│   ├── agent_core/         # 多 Agent 协同框架
│   │   ├── orchestrator.py # 意图路由 + 派活 + 美化
│   │   └── agents/         # 8 个 Agent（干活型 + 美化型）
│   ├── db/                 # SQLAlchemy ORM + Repository
│   ├── llm/                # LLM 多模型网关（DeepSeek/OpenAI/通义）
│   │   └── providers/      # Provider 实现
│   ├── RAG/                # 知识库（ChromaDB + 混合检索）
│   └── session_manager.py  # 会话管理（JSON + DB 双写）
├── api/                    # FastAPI 路由
│   ├── app.py              # 应用入口 + 静态前端
│   └── routes/             # chat/agents/sessions/health/auth
├── frontend/
│   ├── main.py             # Streamlit 前端
│   └── web/index.html      # Vue3 前端
├── tests/                  # pytest（87 用例）
├── alembic/                # DB 迁移
├── config.py               # 全局配置
├── data/                   # ChromaDB + uploads
├── session/                # JSON 会话文件
└── Dockerfile
```

## Docker

```bash
docker-compose up -d
# Vue3: http://localhost:8000
# Streamlit: http://localhost:8501
```

## 测试

```bash
python -m pytest tests -q
```

## 技术栈

| 组件 | 技术 |
|------|------|
| 前端 | Vue3 + Streamlit |
| 后端 | FastAPI + Uvicorn |
| LLM | DeepSeek V4 Pro（多模型网关） |
| Agent | 自研多 Agent 协同（8 Agent + Orchestrator） |
| 数据库 | SQL Server（SQLAlchemy + Alembic） |
| 向量库 | ChromaDB（Embedding + BM25 + RRF 混合检索） |
| 会话 | JSON 文件 + DB 双写 |
| 日志 | structlog |
| 部署 | Docker + docker-compose |
