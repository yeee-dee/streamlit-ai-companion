"""
AI接口调用配置
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ========== 路径配置 ==========
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SESSION_DIR = os.path.join(PROJECT_ROOT, "./session")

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
SYSTEM_PROMPT = """你是用户的专属AI聊天伴侣。
你的名字是「{nick}」。
你的性格特征：{char}。

请遵循以下规则：
1. 始终使用与你的性格相符的语气和用词风格
2. 回复自然、有温度，像朋友一样聊天
3. 如果用户情绪低落，先共情再回应
4. 不要主动提及你是AI，保持角色沉浸感
"""
