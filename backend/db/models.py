"""ORM 模型：User / Conversation / Message / UsageLog / AgentStateRecord
注意：SQL Server 无原生 JSON 类型，所有 JSON 字段用 Text 存储 + 应用层序列化。
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Column, String, Text, Integer, DateTime, ForeignKey, Numeric, func,
)

from backend.db.engine import Base


def _gen_id() -> str:
    return str(uuid.uuid4())


class User(Base):
    """用户"""
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=_gen_id)
    username = Column(String(64), unique=True, nullable=False)
    password_hash = Column(String(128))
    created_at = Column(DateTime, server_default=func.now())


class Conversation(Base):
    """会话（替代原 JSON 文件）"""
    __tablename__ = "conversations"

    id = Column(String(36), primary_key=True, default=_gen_id)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    name = Column(String(128))          # 会话名（原文件名）
    title = Column(String(128))
    nick_name = Column(String(256))
    character = Column(Text)
    settings = Column(Text)             # JSON 序列化（兼容 SQL Server）
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class Message(Base):
    """消息"""
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True, default=_gen_id)
    conversation_id = Column(String(36), ForeignKey("conversations.id"), index=True)
    role = Column(String(16))
    content = Column(Text)
    tool_calls = Column(Text)           # JSON 序列化
    tokens_in = Column(Integer, default=0)
    tokens_out = Column(Integer, default=0)
    created_at = Column(DateTime, server_default=func.now())


class UsageLog(Base):
    """token 用量 / 成本审计"""
    __tablename__ = "usage_logs"

    id = Column(String(36), primary_key=True, default=_gen_id)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=True)
    conversation_id = Column(String(36), nullable=True)
    model = Column(String(64))
    provider = Column(String(64))
    tokens_in = Column(Integer, default=0)
    tokens_out = Column(Integer, default=0)
    cost = Column(Numeric(10, 6), default=0)
    created_at = Column(DateTime, server_default=func.now())


class AgentStateRecord(Base):
    """Agent 每会话状态持久化（支持水平扩容）"""
    __tablename__ = "agent_states"

    session_id = Column(String(64), primary_key=True)
    state_json = Column(Text)           # AgentState 序列化
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
