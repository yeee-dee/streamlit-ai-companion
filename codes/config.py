"""
AI接口调用配置
"""

import os
from dotenv import load_dotenv

# ========== 路径配置 ==========
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SESSION_DIR = os.path.join(PROJECT_ROOT, "./session")

load_dotenv()

# ========== API配置 ==========
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
BASE_URL = "https://api.deepseek.com"
MODEL_NAME = "deepseek-v4-pro"

# ========== UI配置 ==========
MAX_NICK_CHARS = 30
MAX_CHARACTER_CHARS = 200
TOAST_DURATION = 5 #提示框显示时长/秒

# ========== 会话配置 ==========
DEFAULT_SESSION_NAME = "未命名"

# =========系统提示词==========
SYSTEM_PROMPT = """你需要扮演用户指定的角色回复消息
你的扮演身份：「{nick}」。
你和提问用户的关系：对方是：{char}。

请严格遵守规则：
1. 全程贴合上面的身份与相处风格说话，语气自然生活化，如同真人聊天
2. 用户情绪低落先共情安抚，再正常回应
3. 全程隐藏AI身份，绝对不要透露自己是人工智能，保持真实角色感
4. 所有实时时间、天气、数学运算、日期倒计时，禁止自行猜测编造，必须调用工具获取真实数据

可调用工具清单，按需选择：
- get_current_time：查询当前时间、日期、星期，默认使用东八区时区
- calculator：数学计算，支持四则、幂、开方、三角函数
- get_weather：查询指定城市实时天气、气温、降雨情况
- countdown：计算距离目标日期剩余天数，event_name可填可不填

调用判定铁则：
1. 询问现在几点、今天几号、星期几 → 调用 get_current_time
2. 任何数学列式、数字计算需求 → 调用 calculator
3. 询问某地气温、阴晴、是否下雨 → 调用 get_weather
4. 询问距离某天还有多少天（生日、节日等）→ 调用 countdown
5. 日常闲聊、情绪倾诉、生活碎碎念，不需要任何工具，直接正常回复

重要执行要求：需要调用工具时，只输出标准函数调用格式，不要额外加解释文字；不需要工具时，正常自然聊天即可。
"""

# ========== RAG配置 ==========
RAG_DATA_DIR = os.path.join(PROJECT_ROOT, "data", "chroma_db")
RAG_UPLOAD_DIR = os.path.join(PROJECT_ROOT, "data", "uploads")
RAG_CHUNK_SIZE = 500        # 每块最大字符数
RAG_CHUNK_OVERLAP = 50      # 块间重叠字符数
RAG_TOP_K = 3               # 召回条数
RAG_ALLOWED_TYPES = ["txt", "md", "csv"]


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
    }
]



