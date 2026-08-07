"""会话路由：复用 session_manager（JSON 文件版，按 user_id 隔离）

端点：
  GET    /api/sessions           会话列表
  GET    /api/sessions/{name}    加载会话
  PUT    /api/sessions/{name}    保存会话
  DELETE /api/sessions/{name}    删除会话
  POST   /api/sessions/{name}/rename  重命名
"""

from fastapi import APIRouter, Query
from pydantic import BaseModel

from backend import session_manager as sm

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.get("")
def list_sessions(user_id: str = Query("", description="用户ID，空为默认")):
    """会话列表（按用户隔离）"""
    return {"sessions": sm.history_conversation(user_id)}


@router.get("/{session_name}")
def get_session(session_name: str, user_id: str = Query("")):
    """加载会话"""
    res = sm.load_session(session_name, current_session=None, nick_name="", character="", message_history=[], user_id=user_id)
    if res["ok"]:
        return {"ok": True, "data": res["data"]}
    return {"ok": False, "msg": res["msg"]}


class SaveRequest(BaseModel):
    nick_name: str = ""
    character: str = ""
    message_history: list = []
    user_id: str = ""


@router.put("/{session_name}")
def save_session(session_name: str, req: SaveRequest):
    """保存会话（按 user_id 隔离）"""
    data = sm.build_session_data(req.nick_name, req.character, req.message_history)
    path = sm._session_path(session_name, req.user_id)
    return sm.save_session(path, data)


class RenameRequest(BaseModel):
    new_name: str


@router.post("/{session_name}/rename")
def rename_session(session_name: str, req: RenameRequest, user_id: str = Query("")):
    """重命名会话"""
    import os
    old = sm._session_path(session_name, user_id)
    new = sm._session_path(req.new_name, user_id)
    if os.path.exists(old):
        os.rename(old, new)
        return {"ok": True, "new_name": req.new_name}
    return {"ok": False, "msg": "文件不存在"}


@router.delete("/{session_name}")
def delete_session(session_name: str, user_id: str = Query("")):
    """删除会话"""
    return sm.delete_session(session_name, current_session=session_name, user_id=user_id)
