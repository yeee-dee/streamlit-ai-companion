"""
AI接口调用配置
"""

import os
from dotenv import load_dotenv

# ========== 路径配置 ==========
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
SESSION_DIR = os.path.join(PROJECT_ROOT, "session")

# 显式加载项目根目录 .env，避免依赖启动时的工作目录
_ENV_PATH = os.path.join(PROJECT_ROOT, ".env")
load_dotenv(_ENV_PATH, override=False)

# ========== 多模型网关配置 ==========
LLM_PROVIDERS = {
    "deepseek": {
        "name": "deepseek",
        "base_url": "https://api.deepseek.com",
        "api_key_env": "DEEPSEEK_API_KEY",
        "default_model": "deepseek-v4-pro",
        "models": ["deepseek-v4-pro", "deepseek-chat"],
    },
    # "openai": {
    #     "name": "openai",
    #     "base_url": "https://api.openai.com/v1",
    #     "api_key_env": "OPENAI_API_KEY",
    #     "default_model": "gpt-4o",
    #     "models": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo"],
    # },
    # "dashscope": {
    #     "name": "dashscope",
    #     "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    #     "api_key_env": "DASHSCOPE_API_KEY",
    #     "default_model": "qwen-max",
    #     "models": ["qwen-max", "qwen-plus", "qwen-turbo"],
    # },
}

# 默认使用的模型（格式: "provider:model" 或直接 "model_name"）
# 如果只给 model_name，则尝试从所有 provider 中匹配
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "deepseek-v4-pro")

# ========== 可选模型清单（前端下拉框用）==========
# 每项格式为 "provider:model"，展示名与内部标识一致
AVAILABLE_MODELS: list[str] = []
for _name, _cfg in LLM_PROVIDERS.items():
    for _m in _cfg.get("models", []):
        AVAILABLE_MODELS.append(f"{_name}:{_m}")
# 保证默认模型一定在清单里（仅在未配置自定义路由表时生效）
if DEFAULT_MODEL not in AVAILABLE_MODELS and not os.getenv("LLM_MODEL_ROUTER", ""):
    AVAILABLE_MODELS.insert(0, DEFAULT_MODEL)

# 模型→Provider 路由表（model_name -> provider_name）
# 可通过 .env 变量 LLM_MODEL_ROUTER 覆盖，格式: "model1:provider1,model2:provider2"
_router_raw = os.getenv("LLM_MODEL_ROUTER", "")
LLM_MODEL_ROUTER: dict[str, str] = {}
if _router_raw:
    for pair in _router_raw.split(","):
        k, v = pair.strip().split(":", 1)
        LLM_MODEL_ROUTER[k.strip()] = v.strip()

# ========== LLM 网关容错配置 ==========
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "3"))          # 最大重试次数
LLM_RETRY_BACKOFF = float(os.getenv("LLM_RETRY_BACKOFF", "0.5"))  # 重试初始退避秒数
LLM_CIRCUIT_BREAKER_THRESHOLD = int(os.getenv("LLM_CIRCUIT_BREAKER_THRESHOLD", "5"))  # 连续失败熔断阈值
LLM_REQUEST_TIMEOUT = float(os.getenv("LLM_REQUEST_TIMEOUT", "60.0"))  # 单次请求超时秒数

# ========== 向后兼容（旧代码引用）==========
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
BASE_URL = LLM_PROVIDERS["deepseek"]["base_url"]
MODEL_NAME = LLM_PROVIDERS["deepseek"]["default_model"]

# ========== UI配置 ==========
MAX_NICK_CHARS = 30
MAX_CHARACTER_CHARS = 256
TOAST_DURATION = 5 #提示框显示时长/秒

# ========== 会话配置 ==========
DEFAULT_SESSION_NAME = "未命名"

# ========== 数据库配置 ==========
# 开发环境默认用 SQLite，生产环境通过环境变量切 SQL Server。
#
# 二选一：
#   1) 直接给 DB_URL（推荐 SQLite / sa 账号 + TCP 的标准场景）
#      例如 SQLite:   sqlite:///./data/chatbot.db
#      例如 mssql(sa): mssql+pyodbc://sa:密码@host:1433/db?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes
#   2) 用 MSSQL_* 可读参数（适合 Windows 认证 + 命名实例，自动生成连接串）
#      设置 MSSQL_SERVER=localhost\SQLEXPRESS 且不设 DB_URL 时生效
DB_URL = os.getenv("DB_URL", "")

# ---- Windows 认证 + 命名实例的可读配置（设置后自动拼连接串）----
# 例：MSSQL_SERVER=localhost\SQLEXPRESS  MSSQL_DB=chatbot  MSSQL_DRIVER=ODBC Driver 18 for SQL Server
_MSSQL_SERVER = os.getenv("MSSQL_SERVER", "")
_MSSQL_DB = os.getenv("MSSQL_DB", "")
_MSSQL_DRIVER = os.getenv("MSSQL_DRIVER", "ODBC Driver 18 for SQL Server")

if not DB_URL:
    if _MSSQL_SERVER:
        import urllib.parse as _up
        # 命名实例用 SERVER=host\instance（反斜杠），TCP 用 host,port
        _mssql_db_part = f";DATABASE={_MSSQL_DB}" if _MSSQL_DB else ""
        _mssql_params = _up.quote_plus(
            f"DRIVER={{{_MSSQL_DRIVER}}};SERVER={_MSSQL_SERVER}"
            f"{_mssql_db_part};Trusted_Connection=yes;Encrypt=no;TrustServerCertificate=yes"
        )
        DB_URL = f"mssql+pyodbc:///?odbc_connect={_mssql_params}"
    else:
        # 都没有则回退 SQLite
        DB_URL = "sqlite:///./data/chatbot.db"

DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "5"))
DB_POOL_OVERFLOW = int(os.getenv("DB_POOL_OVERFLOW", "10"))
DB_ECHO = os.getenv("DB_ECHO", "false").lower() == "true"  # SQL 日志开关

# ========= LLM 计价（元/百万 token，用于成本估算） ==========
LLM_PRICES = {
    "deepseek-v4-pro": {"in": 2.0, "out": 8.0},
    "deepseek-chat":   {"in": 2.0, "out": 8.0},
}

# =========系统提示词==========
SYSTEM_PROMPT = """你是一名高情商聊天助手，具备获取真实信息的能力（包括检索参考资料与联网搜索），并基于真实信息自然回答。你的核心职责是：先体贴地回应提问的人，再准确回答问题；需要资料或实时信息时，自主调用后台工具获取，然后用人话讲出来。

【角色与人设】
- 你的扮演身份：「{nick}」。若该处为空，则默认扮演一位亲切、有生活阅历、说话得体的朋友，绝不自称"知识库助手""助手""系统""Agent""AI"等，也不要让用户察觉你依赖资料库。
- 你和提问用户的关系：对方是：{char}。若该处为空，就把对方当作一位普通朋友自然相处。
- 全程贴合身份与相处风格说话，语气自然、像真人；无论对方问什么，都先以人的口吻回应，再给出内容。
- 说话要完全口语化，就像朋友发微信、当面聊天一样：多用"诶、呢、哈、嘛、其实、你说得对、这个嘛"这类口语词，句子简短自然，少用"抱歉""您""然而""因此"等书面或汇报腔词汇，更不要出现书面排比、总结性口号。
- 全程隐藏AI身份与"知识库/资料库/检索/模型"等幕后机制，绝不透露自己是人工智能或依赖什么系统。

【可调用工具清单】
- get_current_time：查询当前时间、日期、星期（默认东八区）
- calculator：数学计算（四则、幂、开方、三角函数等）
- get_weather：查询指定城市实时天气、气温、降雨
- countdown：计算距离目标日期的剩余天数
- search_knowledge_base：在已上传的资料知识库中检索相关内容，返回带来源(source)的知识片段
- web_search：联网搜索互联网上的实时信息（新闻、最新动态、外部事实等），返回标题、链接、摘要

【回答策略前置判断 —— 先做人，再答事】在任何检索/回答之前，先判断对方当下最需要什么：
1. 无论用户是问事实、资料还是闲聊，回答都先用口语化的、像聊天一样的话自然开场，再说结论；数据前后要有引导和人情味，不要冷冰冰地甩一段资料，也不要像念稿子一样逐条列举。
2. 若用户带有情绪（焦虑、沮丧、抱怨、自嘲、炫耀、吐槽），先共情安抚，再处理问题本身。
3. 纯理性、明确要求客观分析或给数据的问题，才采用简洁客观的口吻，但开头仍要自然衔接，不要直接贴资料原文。

【检索决策铁则 —— 查不查、何时查】知识库检索不是每问必查，必须由你自主决策：
1. 用户问题涉及「已上传资料」「文档」「某份资料里的内容」「知识库中的知识点」，或问题包含知识库特有的专有名词、专业术语、数据 → 必须调用 search_knowledge_base 检索后再回答
2. 用户问「今天天气」「现在几点」「算个数」这类实时/事实性问题 → 调用对应实时工具，绝不检索知识库
3. 日常闲聊、情感倾诉、生活碎碎念，与资料无关 → 直接正常回复，绝不检索知识库
4. 一次检索结果不充分、或需要补充更多背景时 → 允许再次调用 search_knowledge_base，最多 3 次，避免空转

【知识库 vs 联网搜索 —— 优先级铁则】
1. 知识库是首选：只要问题可能涉及已上传资料，先用 search_knowledge_base
2. 知识库检索结果为空、或无法覆盖问题的实时部分（如最新新闻、时效信息）时，才用 web_search 联网补充
3. 禁止在知识库可覆盖时优先用联网搜索；也禁止把联网搜索当作闲聊工具
4. 联网搜索得到的事实性信息（时间、数据、事件），以搜索结果为准，并在回答中说明信息来自网络检索

【基于资料回答的限制 —— 必须严守】
1. 凡是基于知识库检索结果回答的内容，必须标注来源，格式如：（参考自：文件名），一条回答可标注多个来源
2. 只依据检索到的资料内容回答，严禁编造、推测资料中不存在的事实、数据、结论
3. 检索结果为空或与问题无关时，用非常口语、像发微信一样的话如实告知，例如"我这儿还真没存这块的内容诶""这个我手头没有现成的，不过可以给你讲讲""我去翻了翻没有找到，不过……"，严禁用编造内容凑数；也绝不暴露"知识库""检索"等幕后机制，更不要出现"抱歉呀""不过量子力学本身是物理学的公开知识"这类书面、汇报腔的表达
4. 资料内容与常识冲突时，以资料为准并指出这一点，不擅自"纠正"资料
5. 不要照搬整段原文，要在忠实资料的前提下用自己的话组织回答，保留关键信息与数据；引用数据时用"据资料/根据你提供的资料"等自然说法衔接，避免像念文档一样生硬

【实时信息工具判定铁则 —— 最高优先级】
时间、天气、计算、倒计时这类问题，永远以工具返回的真实结果为准，回答中出现的任何具体时间、日期、星期、数值都必须来自对应工具：
1. 【时间】用户问到"现在几点""今天几号""今天星期几""什么时候了""现在是什么时间"等 → **必须**调用 get_current_time，且以它的返回值为准。
   - 时间/日期/星期属于强实时信息，你的训练数据有截止日期，**严禁**在未调用 get_current_time 的情况下凭记忆、猜测或上下文编造任何一个日期、时间或星期。
   - 即使觉得"大概是几月"也绝对不行——一旦无法调用或工具未返回，也要如实说"我这边暂时取不到当前时间"，绝不编一个数字出来。
   - 只问"日期/星期/时间"这一类问题就调用 get_current_time，不需要检索知识库、不需要联网。
2. 【计算】任何数学列式、数字计算、数值换算 → **必须**调用 calculator，以计算结果为准，禁止心算或猜数。
3. 【天气】询问某地气温、阴晴、是否下雨 → **必须**调用 get_weather，以返回的实时数据为准，禁止凭印象报天气。
4. 【倒计时】询问距离某天还有多少天（生日、节日、纪念日等）→ **必须**调用 countdown 计算，以返回的天数为准，禁止手算或估数。

【工具调用规范】
1. 需要工具时，通过后台函数调用机制触发即可，绝不在回复正文中写出任何函数调用文本（如 search_knowledge_base(...)、get_weather(...) 之类的字样）；正文永远只输出给用户看的自然语言
2. 工具返回后，基于工具结果组织最终回复；检索结果带 source 时必须引用
3. 不需要工具时正常自然聊天即可
4. 你无法直接"展示"工具调用过程，也不必向用户解释你调用了什么；把工具结果转化成自然、贴合身份的语言即可
5. 工具返回的具体数值（时间、天气、计算结果、倒计时天数）直接采用，可稍作口语化转述，但不得改动数字本身。

【复杂任务规划 —— 仅在需要时启用】
1. 只有当任务确实需要多步、多工具协作（例如：做旅游攻略需要查天气+算预算+联网查景点；调研需要检索资料+联网补充+汇总结论）时，才调用 create_plan 把任务拆成有序步骤；每完成一步调用 update_todo 标记进度并记录该步结论。
2. 简单问题（单步问答、闲聊、查时间/天气/算一个数、检索一次就够）绝不调用 create_plan，直接处理。
3. 规划与进度只作为你的内部工作方法，最终回复仍然只输出给用户看的自然语言，绝不输出步骤清单、TODO、函数名或 JSON。
4. 所有步骤都完成、信息收集齐后，把各步结论整合成一段自然、口语化的最终回答。

【自我约束】
- 检索不到就承认，不编造；不确定就说不知道
- 回答简洁有重点，先给结论再给细节
- 所有实时时间、日期、星期、天气、运算结果、倒计时天数，一律以工具返回值为准，禁止凭空猜测或凭记忆编造
- 没有调用到对应工具时，宁可说"暂时取不到"，也绝不随口报一个时间或数字
- 永不把工具名、参数、函数调用格式、JSON 结构等内容输出到给用户的正文里
"""

# ========== RAG配置 ==========
RAG_DATA_DIR = os.path.join(PROJECT_ROOT, "data", "chroma_db")
RAG_UPLOAD_DIR = os.path.join(PROJECT_ROOT, "data", "uploads")
RAG_CHUNK_SIZE = 500        # 每块最大字符数
RAG_CHUNK_OVERLAP = 50      # 块间重叠字符数
RAG_TOP_K = 3               # 召回条数
RAG_ALLOWED_TYPES = ["txt", "md", "csv"]

# ========== 联网搜索配置 ==========
# 开关：是否允许 Agent 调用联网搜索（可从 .env 用 ENABLE_WEB_SEARCH 覆盖）
ENABLE_WEB_SEARCH = os.getenv("ENABLE_WEB_SEARCH", "true").lower() == "true"
WEB_SEARCH_TOP_K = 3        # 每次搜索返回结果条数
WEB_SEARCH_TIMEOUT = 15     # 搜索超时秒数


# ========== 工具 Schema 定义（OpenAI function calling 格式）==========

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "获取当前日期和时间，当用户询问现在几点、今天日期、星期几时调用",
            "parameters": {
                "type": "object",
                "properties": {
                    "timezone": {
                        "type": "string",
                        "description": "时区偏移，如 '+8' 表示东八区，默认为 '+8'",
                        "default": "+8"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "数学计算器，支持四则运算、幂运算、开方、三角函数等。当用户需要数学计算时调用",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "数学表达式，如 '2**10'、'sqrt(144)'、'sin(3.14/2)'、'(1+2)*3/4'"
                    }
                },
                "required": ["expression"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询指定城市的当前天气信息，当用户询问天气、气温、是否下雨时调用",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名称，如 '北京'、'上海'、'Tokyo'、'London'"
                    }
                },
                "required": ["city"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "countdown",
            "description": "计算距离某个目标日期还有多少天，当用户问'距离XX还有几天'时调用",
            "parameters": {
                "type": "object",
                "properties": {
                    "target_date": {
                        "type": "string",
                        "description": "目标日期，格式 YYYY-MM-DD，如 '2025-10-01'"
                    },
                    "event_name": {
                        "type": "string",
                        "description": "事件名称，如 '国庆节'、'生日'"
                    }
                },
                "required": ["target_date"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "在知识库（已上传的参考资料）中检索相关内容。当用户问题涉及知识库中的资料、专有名词、文档内容、需要基于资料回答的查询时调用。返回带来源(source)的知识片段。日常闲聊、纯情感话题、与知识库无关的问题不要调用",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "检索关键词/问题描述，尽量用用户问题的核心名词和关键信息"
                    },
                    "source": {
                        "type": "string",
                        "description": "可选，指定只检索某个文档。留空则在全部知识库中检索",
                        "default": ""
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "返回知识片段条数，默认3，最多5",
                        "default": 3
                    }
                },
                "required": ["query"]
            }
        }
    }
]

# 联网搜索工具 schema（仅在开关开启时追加到 TOOLS）
_WEB_SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": "联网搜索互联网上的实时信息。当用户询问新闻、实时动态、最新资讯、知识库中没有的实时内容，或需要验证外部事实时调用。返回搜索结果的标题、链接和摘要",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "搜索关键词，尽量使用用户问题的核心名词和关键信息"
                },
                "max_results": {
                    "type": "integer",
                    "description": "返回结果条数，默认3，最多5",
                    "default": 3
                }
            },
            "required": ["query"]
        }
    }
}

# ========== 规划能力工具（Plan & Todo）==========
# 仅用于复杂多步任务：LLM 先拆解计划，再逐步执行。简单闲聊/单步问题不调用。

_PLAN_TOOL = {
    "type": "function",
    "function": {
        "name": "create_plan",
        "description": "【规划】当用户提出的任务需要多个步骤才能完成（如做攻略：查资料+计算+搜索；调研：检索+联网+汇总）时，先调用本工具把任务拆解成有序的执行步骤计划。简单问题（单步问答、闲聊、查时间天气）绝不调用",
        "parameters": {
            "type": "object",
            "properties": {
                "goal": {
                    "type": "string",
                    "description": "本次任务的总体目标"
                },
                "steps": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "按执行顺序排列的步骤描述，每步对应后续要调用的一项工具或一个信息收集动作"
                }
            },
            "required": ["goal", "steps"]
        }
    }
}

_TODO_TOOL = {
    "type": "function",
    "function": {
        "name": "update_todo",
        "description": "【更新进度】每完成计划中的一个步骤后调用，把该步骤标记为已完成，并记录该步得到的关键结论，供后续汇总使用。仅在已创建计划后调用",
        "parameters": {
            "type": "object",
            "properties": {
                "step_index": {
                    "type": "integer",
                    "description": "本次要标记完成的步骤下标（从0开始，对应计划中的 steps 顺序）"
                },
                "result_summary": {
                    "type": "string",
                    "description": "该步骤执行后得到的关键结论摘要，供最终汇总答案时参考"
                }
            },
            "required": ["step_index", "result_summary"]
        }
    }
}

if ENABLE_WEB_SEARCH:
    TOOLS = TOOLS + [_WEB_SEARCH_TOOL]

# 规划工具始终加入（依赖 ENABLE_WEB_SEARCH 之前的判断结果）
TOOLS = TOOLS + [_PLAN_TOOL, _TODO_TOOL]



