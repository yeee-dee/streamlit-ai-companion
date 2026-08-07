"""分层记忆：近期对话 + 滚动摘要 + 关键实体（为 Agent 提供上下文）"""

import json
from collections import deque


class ConversationMemory:
    """轻量分层记忆（P0 版）：近期轮次 + 简单摘要。后续可接 LLM 摘要与实体抽取。"""

    def __init__(self, max_turns: int = 10):
        self.max_turns = max_turns
        self.recent: deque = deque(maxlen=max_turns)  # [{role, content}]
        self.summary: str = ""

    def add(self, role: str, content: str):
        # 追加前 recent 已满，说明本次会挤出最旧消息 → 把最旧消息滚进滚动摘要
        evicted = None
        if len(self.recent) == self.max_turns and self.recent:
            evicted = self.recent[0]["content"]
        self.recent.append({"role": role, "content": content})
        if evicted:
            # 滚动摘要：用最旧消息的尾部做轻量拼接，控制总长
            self.summary = (self.summary + " | " + evicted)[-1500:]

    def build_system_block(self) -> str:
        """组装给 LLM 的记忆块（P0 只提供摘要占位）"""
        parts = []
        if self.summary:
            parts.append(f"【历史摘要】{self.summary}")
        return "\n".join(parts)

    # 序列化
    def to_dict(self) -> dict:
        return {"recent": list(self.recent), "summary": self.summary}

    @classmethod
    def from_dict(cls, data: dict) -> "ConversationMemory":
        m = cls(max_turns=data.get("max_turns", 10))
        m.recent = deque(data.get("recent", []), maxlen=m.max_turns)
        m.summary = data.get("summary", "")
        return m
