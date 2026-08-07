"""健康检查路由：GET /api/health → 返回服务状态 + DB 连通性"""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health():
    status = {"status": "ok", "service": "多Agent智能客服"}
    # DB 连通性
    try:
        from backend.db.engine import get_session_local
        s = get_session_local()()
        try:
            s.execute("SELECT 1")
            status["db"] = "ok"
        finally:
            s.close()
    except Exception as e:
        status["db"] = f"error: {e}"
    return status
