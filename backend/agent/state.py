"""每会话独立的 Agent 状态（替代原全局 _plan_state 单例）"""

import asyncio
import json

from backend.agent.memory import ConversationMemory


class Plan:
    """跨轮维持复杂任务的计划与进度（原 PlanState）"""

    def __init__(self):
        self.goal = ""
        self.steps: list = []           # [{"desc", "done", "result"}]
        self.active = False

    def reset(self):
        self.goal = ""
        self.steps = []
        self.active = False

    def create(self, goal: str, steps: list) -> str:
        self.reset()
        self.goal = goal
        for s in steps:
            self.steps.append({"desc": s, "done": False, "result": ""})
        self.active = True
        return json.dumps({
            "goal": goal,
            "steps": [{"index": i, "description": s} for i, s in enumerate(steps)],
            "message": "计划已建立，请逐步执行并更新进度",
        }, ensure_ascii=False)

    def update(self, step_index: int, result_summary: str) -> str:
        if not self.active:
            return json.dumps({"error": "尚未创建计划"}, ensure_ascii=False)
        if not (0 <= step_index < len(self.steps)):
            return json.dumps({"error": f"步骤下标越界：{step_index}，共{len(self.steps)}步"},
                              ensure_ascii=False)
        self.steps[step_index]["done"] = True
        self.steps[step_index]["result"] = result_summary
        pending = [i for i, s in enumerate(self.steps) if not s["done"]]
        return json.dumps({
            "updated_step": step_index,
            "pending_steps": pending,
            "all_done": not pending,
            "message": "进度已更新",
        }, ensure_ascii=False)

    def progress_text(self) -> str:
        lines = []
        for i, s in enumerate(self.steps):
            mark = "[x]" if s["done"] else "[ ]"
            lines.append(f"{mark} 步骤{i}: {s['desc']}")
            if s["done"] and s["result"]:
                lines.append(f"    → {s['result']}")
        return "\n".join(lines)

    # 序列化
    def to_dict(self) -> dict:
        return {"goal": self.goal, "steps": self.steps, "active": self.active}

    @classmethod
    def from_dict(cls, data: dict) -> "Plan":
        p = cls()
        p.goal = data.get("goal", "")
        p.steps = data.get("steps", [])
        p.active = data.get("active", False)
        return p


class AgentState:
    """每会话独立运行状态，可持久化到 DB"""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.plan: Plan = Plan()
        self.memory: ConversationMemory = ConversationMemory()
        self.tool_call_log: list = []
        self.lock = asyncio.Lock()

    # ---------- 持久化 ----------
    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "plan": self.plan.to_dict(),
            "memory": self.memory.to_dict(),
            "tool_call_log": self.tool_call_log,
        }

    @classmethod
    def from_dict(cls, session_id: str, data: dict) -> "AgentState":
        st = cls(session_id)
        if data.get("plan"):
            st.plan = Plan.from_dict(data["plan"])
        if data.get("memory"):
            st.memory = ConversationMemory.from_dict(data["memory"])
        st.tool_call_log = data.get("tool_call_log", [])
        return st

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, session_id: str, json_str: str) -> "AgentState":
        return cls.from_dict(session_id, json.loads(json_str))
