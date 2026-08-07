"""测试每会话独立 AgentState 与注册表的状态隔离"""
import json
import sys
import os


from backend.agent.state import AgentState, Plan


def test_plan_create_update():
    p = Plan()
    out = json.loads(p.create("做攻略", ["查天气", "算预算"]))
    assert out["goal"] == "做攻略"
    assert len(out["steps"]) == 2

    upd = json.loads(p.update(0, "晴天"))
    assert upd["pending_steps"] == [1]
    assert not upd["all_done"]

    upd2 = json.loads(p.update(1, "5000"))
    assert upd2["all_done"]


def test_agent_state_serialization_roundtrip():
    st = AgentState("s1")
    st.plan.create("目标", ["步骤A"])
    st.memory.add("user", "你好")
    st.tool_call_log.append({"name": "calculator"})

    data = st.to_dict()
    restored = AgentState.from_dict("s1", data)
    assert restored.session_id == "s1"
    assert restored.plan.goal == "目标"
    assert restored.memory.recent[0]["content"] == "你好"
    assert restored.tool_call_log[0]["name"] == "calculator"


def test_state_isolation_between_sessions():
    """两个 session 的 Plan 互不干扰"""
    a = AgentState("a")
    b = AgentState("b")
    a.plan.create("A的任务", ["步骤"])
    assert b.plan.active is False  # b 不受 a 影响
    assert a.plan.active is True
