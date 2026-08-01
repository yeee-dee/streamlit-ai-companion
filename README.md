# AI Chat Bot — 高情商聊天助手

基于 Streamlit 开发的高情商聊天助手，对接 DeepSeek V4 Pro 大模型，支持角色扮演、多会话管理、Function Calling Agent 工具调用（含知识库混合检索与联网搜索）、RAG 知识库检索增强。核心定位是「先体贴地回应人，再准确回答问题」，全程口语化、隐藏幕后机制、贴合角色身份。

## 功能特性

### 核心聊天
- **角色化聊天**：自定义 AI 昵称（扮演角色）与对方身份（你希望 AI 视你为何人），AI 按设定语气与关系回复；未设置时默认扮演一位亲切的朋友，绝不暴露 AI/知识库身份
- **流式输出**：打字机效果实时渲染，逐 token 显示 AI 回复
- **思考增强**：启用 DeepSeek `reasoning_effort="high"` + `thinking` 模式，生成更深度的回复
- **高情商回答策略**：无论事实、资料还是闲聊，先以口语化的方式自然开场再给结论；带情绪的问题先共情安抚；检索不到资料时用自然的话如实告知，绝不编造、也绝不暴露「知识库/检索」等幕后机制
- **口语化人设**：像朋友发微信一样说话，多用「诶、呢、哈、嘛」等口语词，句子简短自然，避免书面/汇报腔

### 会话管理
- **多会话支持**：对话本地 JSON 文件持久化，支持新建 / 加载 / 删除会话
- **自动保存**：每次 AI 回复后自动保存，切换/加载会话前自动保存当前对话，防止数据丢失
- **智能命名**：根据 AI 角色名自动命名会话文件，重名时自动编号

### Agent 工具调用（可选开关）
对话中可开启工具模式，AI 作为高情商聊天助手，自主判断并调用以下工具获取真实信息，再用人话讲出来：

| 工具 | 功能 | 数据来源 |
|------|------|----------|
| `get_current_time` | 获取当前日期、时间、星期，支持时区 | Python datetime |
| `calculator` | 安全数学计算（加减乘除、sqrt/sin/cos/log 等 18 个函数） | Python math |
| `get_weather` | 查询城市实时天气（温度、体感、湿度、风速） | wttr.in API |
| `countdown` | 计算距离目标日期的天数 | Python datetime |
| `search_knowledge_base` | 知识库混合检索（Embedding 向量 + BM25 + RRF 融合），返回带来源的知识片段 | ChromaDB |
| `web_search` | 联网搜索互联网实时信息，返回标题/链接/摘要 | DuckDuckGo |

- Agent 循环最多 5 轮，模型可连续调用多个工具后再给出最终回复
- **联网搜索开关**：可在侧边栏「Agent 设置」关闭，或通过 `.env` 的 `ENABLE_WEB_SEARCH=false` 全局关闭
- **检索自主决策**：Agent 不每问必查，优先查知识库，知识库无法覆盖时才联网补充
- **工具调用不外泄**：工具调用仅通过后台 Function Calling 机制触发，正文绝不出现 `search_knowledge_base(...)` 等函数调用文本；工具结果会转化成自然、贴合身份的语言再展示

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

### 界面功能
- 侧边栏配置 AI 角色与人设，实时生效
- 会话历史列表，一键加载/删除（带确认弹窗）
- 知识库统计（当前知识块数量）
- 「Agent 设置」：允许/禁止联网搜索开关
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
│       │   ├── __init__.py           # LLM 客户端 + 基础聊天补全
│       │   └── agent_tools.py        # 6 个工具实现 + 调度 + Agent 循环（含联网搜索开关）
│       └── RAG/
│           ├── __init__.py           # 包标记（空文件）
│           ├── rag.py                # RAG 流水线主入口（入库 + 检索增强）
│           ├── embed.py              # LangChain 智能分块 + 文件内去重
│           ├── vector_db.py          # ChromaDB 增删查 + 跨文件去重
│           ├── hybrid_retrieve.py    # 混合检索（Embedding 向量 + BM25 + RRF 融合，带来源）
│           └── retrieve.py           # 相似度召回封装
│   └── tests/                        # pytest 单元测试 + 检索评测脚本
│       ├── test_hybrid_retrieve.py   # BM25 / 分词 / RRF 融合单测
│       ├── test_embed.py             # 分块 / 文件内去重单测
│       ├── test_agent_tools.py       # 计算器 / 时间 / 倒计时 / 调度单测
│       └── benchmark_retrieval.py    # 向量 vs BM25 vs 混合检索效果对比
├── data/
│   ├── chroma_db/                    # ChromaDB 向量数据库（自动生成）
│   └── uploads/                      # 上传的原始文件备份
├── session/                          # 会话 JSON 文件存储
├── .env                              # API 密钥（不入库）
├── .gitignore                        # Git 忽略规则
├── .dockerignore                     # Docker 构建排除规则
├── requirements.txt                  # Python 依赖清单
├── Dockerfile                        # Docker 镜像构建文件
├── docker-compose.yml                # Docker 编排部署配置
└── README.md
```

## 数据流

```
用户输入 → main.py 构建 system_prompt（角色设定 + 高情商策略 + Agent 规则）
    └── 先做人再答事：判断情绪 → 口语化开场 → 再处理问题本身
    └── 分流：
        ├── 工具模式 → Agent 循环（最多 5 轮，自主决策）
        │        ├── 判断是否检索 → search_knowledge_base（知识库混合检索）
        │        ├── 知识库不足 → web_search（联网搜索）
        │        ├── 实时问题 → get_current_time / get_weather / calculator / countdown
        │        └── 工具结果 → 转成自然口语后展示（绝不在正文输出函数调用代码）
        └── 普通模式 → 直接流式回复
→ AI 回复完成 → auto_save_current_session() 自动持久化
```

## 系统架构

```mermaid
flowchart TD
    U[用户] --> UI[Streamlit 前端<br/>frontend/main.py]
    UI --> SESS[会话管理<br/>session_manager.py<br/>JSON 持久化]
    UI --> LLM[LLM 客户端<br/>DeepSeek V4 Pro<br/>backend/llm/__init__.py]

    subgraph Agent 工具调度[Function Calling Agent<br/>backend/llm/agent_tools.py]
        T1[get_current_time]
        T2[calculator]
        T3[get_weather]
        T4[countdown]
        T5[search_knowledge_base]
        T6[web_search<br/>DuckDuckGo]
    end

    LLM <--> AGT[工具调度器<br/>dispatch_tool_call]
    AGT --> T1 & T2 & T3 & T4 & T5 & T6

    subgraph RAG 知识库[RAG 混合检索知识库]
        ING[上传入库<br/>rag.py: ingest_file]
        EMB[智能分块 + 文件内去重<br/>embed.py]
        VDB[(ChromaDB<br/>vector_db.py)]
        RET[混合检索<br/>hybrid_retrieve.py]
    end

    T5 --> RET
    ING --> EMB --> VDB
    RET --> VDB

    RET --> FUSE[RRF 融合排序<br/>向量 + BM25]
    RET --> KB[知识片段 + 来源标注]
    KB --> AGT
```

### 核心检索流程（设计取舍）

```mermaid
flowchart LR
    Q[用户问题] --> VEC[向量语义检索<br/>Embedding, top_k*2]
    Q --> BM[关键词检索<br/>jieba + BM25, top_k*2]
    VEC --> RRF[RRF 融合<br/>score += w / (rank + 60)]
    BM --> RRF
    RRF --> TOP[取 top_k 并回查原文]
    TOP --> SRC[带 source 结果]
```

**设计取舍（trade-off）说明**：

- **为什么混合检索**：纯向量擅长"同义改写"但不懂专有名词精确命中；纯 BM25 擅长术语精确命中但不懂语义。两者取长补短，用 RRF 无参数融合，中文场景更稳。
- **为什么手写 BM25**：`rank_bm25` 未进入依赖，用约 40 行实现 BM25L 平滑打分，零第三方依赖，面试可直接讲清原理。
- **为什么 RRF 而不是加权求和**：向量分数与 BM25 分数量纲不同、不可直接相加；RRF 只用"名次"融合，天然规避量纲问题，且只有一个超参 K（=60）。
- **性能 trade-off**：BM25 是全量遍历 O(n) 打分，语料越大越慢（见下方评测）；混合检索额外叠加向量查询，总耗时高于单路。这是"效果 vs 延迟"的权衡，可用分片/倒排索引优化。

## 测试与检索评测

### 单元测试（pytest）

已覆盖核心逻辑，**不依赖外部 API / 网络，可离线运行**：

```bash
cd codes
pip install pytest          # 若未安装
python -m pytest tests -q   # 35 个用例
```

| 测试文件 | 覆盖内容 |
|----------|----------|
| `test_hybrid_retrieve.py` | 中文分词、停用词过滤、BM25 打分（tf/idf/无匹配）、RRF 融合（多表/权重/截断） |
| `test_embed.py` | 文本分块（长/短/空/块长上限）、文件内精确去重 + Jaccard 近似去重 |
| `test_agent_tools.py` | 计算器（含安全沙箱）、当前时间（时区）、倒计时、工具调度、联网结果清洗去重 |

### 检索效果评测

对比「纯向量 / 纯 BM25 / 混合（RRF）」三者的命中率与耗时，需本地知识库：

```bash
cd codes
python tests/benchmark_retrieval.py   # 自动注入评测语料 → 评测 → 清理
```

> 脚本默认会清理评测语料，`--keep` 可保留。评测数据写入真实 ChromaDB，故首次运行需已安装依赖。

**评测设计**：6 个来源文档（25 个文本块）、12 个用例，分三类：`语义改写`（query 与文档措辞不同，考验向量语义）、`术语精确`（query 含文档特有专有名词，考验 BM25 精确命中）、`泛化`（常规提问）。

本机一组样例结果（12 个用例，top_k=3）：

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

**关键观察（面试可直接讲）**：

- **术语精确类**：三类方法都能全中——专有名词（GIL / CNN / 协同过滤 / 42.195）在 BM25 与向量下都足够强，混合无额外增益。
- **混合的价值在"互补兜底"**：例如 `"想做饭不知道从哪下手"` 向量命中但 BM25 漏，`"红烧肉怎么做才好吃"` BM25 命中但向量漏——混合通过 RRF 融合两路，避免单路偏科。这正是混合理念的核心卖点。
- **性能 trade-off**：混合检索因叠加向量 + BM25 两路查询，耗时为单路之和（~213ms vs 向量 ~163ms / BM25 ~81ms）。纯 BM25 最快，因它只做全量遍历打分；这是"效果稳健 vs 延迟"的权衡，语料更大时可用倒排索引 / 分片优化。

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
pip install -r requirements.txt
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
- `./data`（知识库向量库 + 上传文件）与 `./session`（会话记录）通过 volume 挂载到宿主机，容器删除后数据不丢失。
- `.env`（含 `DEEPSEEK_API_KEY`、`ENABLE_WEB_SEARCH`）由 `env_file` 注入容器；`.env` 已被 `.dockerignore` 排除，不会打入镜像，避免密钥泄露。

**访问地址**：浏览器打开 `http://localhost:8501`。

> 提示：Docker 镜像基于 `python:3.11-slim`，若你的宿主机未安装 Docker，请先安装后重试。

## 使用指南

1. **设置角色**：在侧边栏填写 AI 扮演角色（如"一位温柔贴心的伴侣"）和你的身份（如"男朋友"）
2. **开始聊天**：在底部输入框键入消息，Enter 发送
3. **切换会话**：点击历史会话的「加载」按钮，自动保存当前对话后切换
4. **删除会话**：点击「删除」按钮，在确认面板二次确认后删除
5. **上传知识**：在知识库区选择 txt/md/csv 文件上传，之后 Agent 可检索这些资料并标注来源
6. **工具模式**：勾选侧边栏「启用工具」开关，AI 可自主调用时间/计算器/天气/倒计时/知识库检索/联网搜索工具
7. **联网搜索**：默认开启，可选择关闭

## 技术栈

| 组件 | 技术 |
|------|------|
| 前端 | Streamlit |
| 大模型 | DeepSeek V4 Pro（OpenAI 兼容接口） |
| 文本分块 | LangChain RecursiveCharacterTextSplitter |
| 向量数据库 | ChromaDB（PersistentClient 本地持久化） |
| 混合检索 | Embedding 向量语义 + jieba BM25 关键词 + RRF 融合 |
| 中文分词 | jieba |
| 联网搜索 | DuckDuckGo（ddgs） |
| 会话存储 | 本地 JSON 文件 |
| 工具调用 | OpenAI Function Calling |
| 配置管理 | python-dotenv |
| 部署 | Docker (docker-compose) |