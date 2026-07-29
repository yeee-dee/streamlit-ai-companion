# Streamlit AI智能伴侣

基于 Streamlit 开发的个性化 AI 聊天工具，对接 Deepseek 大模型，支持自定义昵称与人设性格、多会话管理、RAG 知识库检索增强。

## 功能特性

- **角色化聊天**：自定义 AI 昵称、性格人设，AI 按设定语气回复
- **多会话管理**：对话本地 JSON 持久化，支持新建 / 加载 / 删除 / 自动保存
- **流式输出**：打字机效果实时渲染 AI 回复
- **RAG 知识库**：上传 txt / md / csv 参考资料，自动分块入库，对话时检索增强
- **数据去重**：文件内精确 + 近似去重，跨文件向量相似度去重
- **Deepseek V4 Pro**：支持思考增强（reasoning_effort + thinking）

## 项目结构

```
AI_Chat_bot/
├── codes/
│   ├── config.py                # 统一配置（API / 路径 / RAG 参数）
│   ├── frontend/
│   │   └── main.py              # Streamlit 主入口
│   └── backend/
│       ├── session_manager.py   # 会话 CRUD
│       ├── llm/
│       │   └── _init_.py        # Deepseek API 调用
│       └── RAG/
│           ├── embed.py         # 文本分块 + 文件内去重
│           ├── vector_db.py     # ChromaDB 增删查 + 跨文件去重
│           ├── retrieve.py      # 相似度召回
│           └── rag.py           # RAG 流水线（入库 + 检索增强）
├── data/
│   ├── chroma_db/               # ChromaDB 向量数据库（自动生成）
│   └── uploads/                 # 上传的原始文件备份
├── session/                     # 会话 JSON 文件
├── .env                         # API 密钥（不入库）
└── docker-compose.yml
```

## 快速开始

### 1. 安装依赖

```bash
pip install streamlit openai python-dotenv chromadb
```

### 2. 配置 API 密钥

在项目根目录 `.env` 文件中写入：

```
DEEPSEEK_API_KEY=你的密钥
```

### 3. 启动

```bash
cd codes
streamlit run frontend/main.py
```

浏览器访问 `http://localhost:8501` 即可使用。

## 技术栈

| 组件 | 技术 |
|------|------|
| 前端 | Streamlit |
| 大模型 | Deepseek V4 Pro（OpenAI 兼容接口） |
| 向量数据库 | ChromaDB |
| 会话存储 | 本地 JSON 文件 |
| 配置管理 | python-dotenv |