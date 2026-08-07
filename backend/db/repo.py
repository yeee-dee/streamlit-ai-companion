"""Repository：封装各实体的增删改查（所有方法注入 session）"""

import json

from sqlalchemy.orm import Session

from backend.db.models import User, Conversation, Message, UsageLog, AgentStateRecord


# ==================== 用户 ====================

class UserRepo:
    def __init__(self, session: Session):
        self.session = session

    def get_by_username(self, username: str) -> User | None:
        return self.session.query(User).filter(User.username == username).first()

    def get(self, user_id: str) -> User | None:
        return self.session.get(User, user_id)

    def create(self, username: str, password_hash: str = "") -> User:
        u = User(username=username, password_hash=password_hash)
        self.session.add(u)
        self.session.flush()
        return u


# ==================== 会话 ====================

class ConversationRepo:
    def __init__(self, session: Session):
        self.session = session

    def get_by_name(self, name: str, user_id: str = None) -> Conversation | None:
        q = self.session.query(Conversation).filter(Conversation.name == name)
        if user_id:
            q = q.filter(Conversation.user_id == user_id)
        return q.first()

    def list(self, user_id: str = None) -> list[Conversation]:
        q = self.session.query(Conversation)
        if user_id:
            q = q.filter(Conversation.user_id == user_id)
        return q.order_by(Conversation.updated_at.desc()).all()

    def create(self, name: str, nick_name: str = "", character: str = "",
               title: str = "", user_id: str = None, settings: dict | None = None) -> Conversation:
        c = Conversation(
            name=name, nick_name=nick_name, character=character,
            title=title, user_id=user_id,
            settings=json.dumps(settings, ensure_ascii=False) if settings else None,
        )
        self.session.add(c)
        self.session.flush()
        return c

    def update(self, conv: Conversation, nick_name: str = None, character: str = None,
               settings: dict | None = None):
        if nick_name is not None:
            conv.nick_name = nick_name
        if character is not None:
            conv.character = character
        if settings is not None:
            conv.settings = json.dumps(settings, ensure_ascii=False)
        self.session.flush()
        return conv

    def delete(self, conv: Conversation):
        # 级联删除消息
        self.session.query(Message).filter(Message.conversation_id == conv.id).delete()
        self.session.delete(conv)
        self.session.flush()

    def get_settings(self, conv: Conversation) -> dict:
        if conv.settings:
            try:
                return json.loads(conv.settings)
            except Exception:
                return {}
        return {}


# ==================== 消息 ====================

class MessageRepo:
    def __init__(self, session: Session):
        self.session = session

    def list_by_conversation(self, conversation_id: str) -> list[Message]:
        return (self.session.query(Message)
                .filter(Message.conversation_id == conversation_id)
                .order_by(Message.created_at.asc())
                .all())

    def add(self, conversation_id: str, role: str, content: str,
            tool_calls: list | None = None,
            tokens_in: int = 0, tokens_out: int = 0) -> Message:
        m = Message(
            conversation_id=conversation_id, role=role, content=content,
            tool_calls=json.dumps(tool_calls, ensure_ascii=False) if tool_calls else None,
            tokens_in=tokens_in, tokens_out=tokens_out,
        )
        self.session.add(m)
        self.session.flush()
        return m

    def clear(self, conversation_id: str):
        self.session.query(Message).filter(Message.conversation_id == conversation_id).delete()
        self.session.flush()


# ==================== 用量 ====================

class UsageRepo:
    def __init__(self, session: Session):
        self.session = session

    def add(self, user_id: str, conversation_id: str, model: str, provider: str,
            tokens_in: int, tokens_out: int, cost: float = 0):
        self.session.add(UsageLog(
            user_id=user_id, conversation_id=conversation_id, model=model,
            provider=provider, tokens_in=tokens_in, tokens_out=tokens_out,
            cost=cost,
        ))
        self.session.flush()

    def stats(self, user_id: str = None) -> dict:
        q = self.session.query(UsageLog)
        if user_id:
            q = q.filter(UsageLog.user_id == user_id)
        logs = q.all()
        return {
            "calls": len(logs),
            "tokens_in": sum(l.tokens_in or 0 for l in logs),
            "tokens_out": sum(l.tokens_out or 0 for l in logs),
            "cost": float(sum(l.cost or 0 for l in logs)),
        }


# ==================== Agent 状态 ====================

class AgentStateRepo:
    def __init__(self, session: Session):
        self.session = session

    def load(self, session_id: str) -> str | None:
        rec = self.session.get(AgentStateRecord, session_id)
        return rec.state_json if rec else None

    def save(self, session_id: str, state_json: str):
        rec = self.session.get(AgentStateRecord, session_id)
        if rec is None:
            self.session.add(AgentStateRecord(session_id=session_id, state_json=state_json))
        else:
            rec.state_json = state_json
        self.session.flush()

    def delete(self, session_id: str):
        self.session.query(AgentStateRecord).filter(
            AgentStateRecord.session_id == session_id).delete()
        self.session.flush()
