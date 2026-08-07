"""FastAPI 应用入口：多 Agent 智能客服 API + 静态前端

数据流：用户 → Vue3 前端 → /api/chat/stream(SSE) → Orchestrator
       → 意图路由 → 各 Agent 干活 → Beautifier 美化 → 流式返回

路由清单：
  /api/chat        POST  非流式聊天
  /api/chat/stream POST  SSE 流式聊天
  /api/agents/*    POST  各 Agent 独立端点
  /api/sessions    CRUD  会话管理
  /api/health      GET   健康检查
  /api/auth        POST  注册/登录
  /                 GET   Vue3 前端
"""
import sys, os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

app = FastAPI(
    title="多 Agent 智能客服 API",
    description="其他 Agent 干活 → 当前项目美化回复",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态前端（Vue3）—— 在路由之前注册，确保 / 优先返回前端
_web_dir = os.path.join(PROJECT_ROOT, "frontend", "web")


@app.get("/")
def root():
    """默认跳转前端"""
    _idx = os.path.join(_web_dir, "index.html")
    if os.path.isfile(_idx):
        return FileResponse(_idx)
    return {"message": "API 服务正常，前端未部署"}


# 注册路由
from api.routes import chat, agents, sessions, health, auth
app.include_router(chat.router)
app.include_router(agents.router)
app.include_router(sessions.router)
app.include_router(health.router)
app.include_router(auth.router)

if os.path.isdir(_web_dir):
    app.mount("/web", StaticFiles(directory=_web_dir, html=True), name="web")

