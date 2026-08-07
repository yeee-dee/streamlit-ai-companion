"""认证路由：POST /api/auth/register（注册） + POST /api/auth/login（登录）
JWT 签发 + bcrypt 密码哈希，token 有效期 24 小时
"""

import uuid
from datetime import datetime, timedelta

import bcrypt
import jwt
from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel

from backend.db.engine import get_session_local
from backend.db.repo import UserRepo

router = APIRouter(prefix="/api/auth", tags=["auth"])

# JWT 配置
_JWT_SECRET = str(uuid.uuid4())  # 每次重启重置，生产应固定
_JWT_EXPIRE_HOURS = 24
bearer = HTTPBearer(auto_error=False)


def create_token(user_id: str, username: str) -> str:
    payload = {
        "user_id": user_id,
        "username": username,
        "exp": datetime.utcnow() + timedelta(hours=_JWT_EXPIRE_HOURS),
    }
    return jwt.encode(payload, _JWT_SECRET, algorithm="HS256")


def verify_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, _JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    """FastAPI 依赖注入：校验 token，返回 user 信息"""
    if credentials is None:
        return None
    payload = verify_token(credentials.credentials)
    if payload is None:
        raise HTTPException(status_code=401, detail="Token 无效或已过期")
    return payload


class AuthRequest(BaseModel):
    username: str
    password: str


@router.post("/register")
def register(req: AuthRequest):
    """注册"""
    s = get_session_local()()
    try:
        repo = UserRepo(s)
        if repo.get_by_username(req.username):
            raise HTTPException(status_code=409, detail="用户名已存在")
        password_hash = bcrypt.hashpw(req.password.encode(), bcrypt.gensalt()).decode()
        user = repo.create(req.username, password_hash)
        s.commit()
        token = create_token(user.id, user.username)
        return {"ok": True, "token": token, "user_id": user.id}
    finally:
        s.close()


@router.post("/login")
def login(req: AuthRequest):
    """登录"""
    s = get_session_local()()
    try:
        repo = UserRepo(s)
        user = repo.get_by_username(req.username)
        if not user or not bcrypt.checkpw(req.password.encode(), user.password_hash.encode()):
            raise HTTPException(status_code=401, detail="用户名或密码错误")
        token = create_token(user.id, user.username)
        return {"ok": True, "token": token, "user_id": user.id, "username": user.username}
    finally:
        s.close()
