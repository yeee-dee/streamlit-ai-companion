"""聊天路由：POST /api/chat（非流式） + POST /api/chat/stream（SSE 流式）
核心流程：用户消息 → Orchestrator → 意图路由 → Agent 干活 → Beautifier 美化 → 回复
"""

import json
import traceback
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.agent_core.orchestrator import get_default_orchestrator

router = APIRouter(prefix="/api", tags=["chat"])


class ChatRequest(BaseModel):
    message: str
    nick_name: str = ""
    character: str = ""
    history: list = []
    session_id: str = "__temporary__"
    extra: dict = {}


@router.post("/chat")
def chat(req: ChatRequest):
    """非流式：返回完整美化回复"""
    try:
        orch = get_default_orchestrator()
        reply = orch.handle(
            req.message,
            nick_name=req.nick_name,
            character=req.character,
            history=req.history,
            session_id=req.session_id,
            extra=req.extra,
        )
        return {"reply": reply}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/chat/stream")
def chat_stream(req: ChatRequest):
    """SSE 流式：逐 token 推送美化回复"""
    orch = get_default_orchestrator()

    def generate():
        try:
            for token in orch.handle_stream(
                req.message,
                nick_name=req.nick_name,
                character=req.character,
                history=req.history,
                session_id=req.session_id,
                extra=req.extra,
            ):
                yield f"data: {json.dumps({'token': token}, ensure_ascii=False)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )
