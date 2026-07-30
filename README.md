# AI Chat Bot — 高情商聊天助手

基于 Streamlit 开发的个性化 AI 聊天工具，对接 DeepSeek V4 Pro 大模型，支持角色扮演、多会话管理、Function Calling Agent 工具调用、RAG 知识库检索增强。

## 功能特性

### 核心聊天
- **角色化聊天**：自定义 AI 昵称（扮演角色）与对方身份（你希望 AI 视你为何人），AI 按设定语气与关系回复
- **流式输出**：打字机效果实时渲染，逐 token 显示 AI 回复
- **思考增强**：启用 DeepSeek `reasoning_effort="high"` + `thinking` 模式，生成更深度的回复

### 会话管理
- **多会话支持**：对话本地 JSON 文件持久化，支持新建 / 加载 / 删除会话
- **自动保存**：每次 AI 回复后自动保存，切换/加载会话前自动保存当前对话，防止数据丢失
- **智能命名**：根据 AI 角色名自动命名会话文件，重名时自动编号

### Agent 工具调用（可选开关）
对话中可开启工具模式，AI 自主判断并调用以下工具：

| 工具 | 功能 | 数据来源 |
|------|------|----------|
| `get_current_time` | 获取当前日期、时间、星期，支持时区 | Python datetime |
| `calculator` | 安全数学计算（加减乘除、sqrt/sin/cos/log 等 18 个函数） | Python math |
| `get_weather` | 查询城市实时天气（温度、体感、湿度、风速） | wttr.in API |
| `countdown` | 计算距离目标日期的天数 | Python datetime |

Agent 循环最多 5 轮，模型可连续调用多个工具后再给出最终回复。

### RAG 知识库
- **文件上传**：支持 txt / md / csv 格式文件
- **自动分块**：固定窗口 + 重叠滑动切分（默认 500 字/块，重叠 50 字）
- **三级去重**：
  1. 文件内精确去重（set）
  2. 文件内近似去重（字符级 Jaccard 相似度，阈值 0.85）
  3. 跨文件向量相似度去重（L2 → 余弦相似度，阈值 0.92）
- **检索增强**：用户提问时自动召回 Top-K 条相关知识片段，注入 system prompt
- **同名覆盖**：上传同名文件时自动清除旧数据再入库

### 界面功能
- 侧边栏配置 AI 角色与人设，实时生效
- 会话历史列表，一键加载/删除（带确认弹窗）
- 知识库统计（当前知识块数量）
- 宽屏布局，响应式设计

## 项目结构

```
AI_Chat_bot/
├── codes/
│   ├── config.py                     # 全局配置（API / 路径 / RAG / 工具 Schema / 提示词模板）
│   ├── frontend/
│   │   └── main.py                   # Streamlit UI 主入口
│   └── backend/
│       ├── session_manager.py        # 会话文件 CRUD（JSON 持久化）
│       ├── llm/
│       │   ├── _init_.py             # LLM 客户端 + 基础聊天补全
│       │   └── agent_tools.py        # 4 个工具实现 + 调度 + Agent 循环
│       └── RAG/
│           ├── _init_.py             # 包标记（空文件）
│           ├── rag.py                # RAG 流水线主入口（入库 + 检索增强）
│           ├── embed.py              # 文本分块 + 文件内去重
│           ├── vector_db.py          # ChromaDB 增删查 + 跨文件去重
│           └── retrieve.py           # 相似度召回封装
├── data/
│   ├── chroma_db/                    # ChromaDB 向量数据库（自动生成）
│   └── uploads/                      # 上传的原始文件备份
├── session/                          # 会话 JSON 文件存储
├── .env                              # API 密钥（不入库）
├── docker-compose.yml                # Docker 部署配置
└── README.md
```

## 数据流

```
用户输入 → main.py 构建 system_prompt
    ├── 注入角色设定（昵称 + 人设）
    ├── 注入 RAG 检索上下文（知识库召回片段）
    └── 分流：
        ├── 工具模式 → Agent 循环（自动调用工具，最多 5 轮）
        └── 普通模式 → 流式回复（逐 token 打字机效果）
→ AI 回复完成 → auto_save_current_session() 自动持久化
```

## 快速开始

### 环境要求

- Python 3.9+
- DeepSeek API 密钥

### 1. 克隆项目

```bash
git clone <repo-url>
cd AI_Chat_bot
```

### 2. 安装依赖

```bash
pip install streamlit openai python-dotenv chromadb
```

### 3. 配置 API 密钥

在项目根目录创建 `.env` 文件：

```
DEEPSEEK_API_KEY=你的DeepSeek密钥
```

### 4. 启动应用

```bash
cd codes
streamlit run frontend/main.py
```

浏览器访问 `http://localhost:8501` 即可使用。

### 5. Docker 部署（可选）

```bash
docker-compose up -d
```

## 使用指南

1. **设置角色**：在侧边栏填写 AI 扮演角色（如"一位温柔贴心的伴侣"）和你的身份（如"男朋友"）
2. **开始聊天**：在底部输入框键入消息，Enter 发送
3. **切换会话**：点击历史会话的「加载」按钮，自动保存当前对话后切换
4. **删除会话**：点击「删除」按钮，在确认面板二次确认后删除
5. **上传知识**：在知识库区选择 txt/md/csv 文件上传，对话时自动检索增强
6. **工具模式**：勾选侧边栏「启用工具」开关，AI 可调用时间/计算器/天气/倒计时工具

## 技术栈

| 组件 | 技术 |
|------|------|
| 前端 | Streamlit |
| 大模型 | DeepSeek V4 Pro（OpenAI 兼容接口） |
| 向量数据库 | ChromaDB（PersistentClient 本地持久化） |
| 会话存储 | 本地 JSON 文件 |
| 工具调用 | OpenAI Function Calling |
| 配置管理 | python-dotenv |
| 部署 | Docker (docker-compose) |