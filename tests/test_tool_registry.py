"""测试 ToolRegistry 注册 / 执行 / 限流 / 权限"""
import json
import sys
import os


from backend.agent.tool_spec import ToolRegistry, ToolSpec
from backend.llm.agent_tools import get_default_registry


def test_register_and_schemas():
    r = ToolRegistry()
    r.register(ToolSpec(
        name="add", description="加法", executor=lambda a, b: {"sum": a + b},
        parameters={"type": "object", "properties": {"a": {"type": "number"}, "b": {"type": "number"}}},
    ))
    schemas = r.schemas()
    assert len(schemas) == 1
    assert schemas[0]["function"]["name"] == "add"


def test_execute():
    r = ToolRegistry()
    r.register(ToolSpec(name="add", description="加法",
                        executor=lambda a, b: {"sum": a + b},
                        parameters={}))
    out = json.loads(r.execute("add", {"a": 1, "b": 2}))
    assert out["sum"] == 3


def test_execute_unknown():
    r = ToolRegistry()
    out = json.loads(r.execute("nope", {}))
    assert "未知工具" in out["error"]


def test_rate_limit():
    r = ToolRegistry()
    r.register(ToolSpec(name="ping", description="ping", executor=lambda: "pong",
                        parameters={}, rate_limit=2))
    assert r.execute("ping", {})  # 第1次
    assert r.execute("ping", {})  # 第2次
    out = json.loads(r.execute("ping", {}))  # 第3次，超限
    assert "限流" in out["error"]


def test_auth_required():
    r = ToolRegistry()
    r.register(ToolSpec(name="secret", description="secret",
                        executor=lambda: "s", parameters={}, auth_required=True))
    assert "secret" not in [s["function"]["name"] for s in r.schemas()]  # 无权限不出现
    assert "secret" in [s["function"]["name"] for s in r.schemas("admin")]  # 有权限
    out = json.loads(r.execute("secret", {}, user_perm=None))
    assert "需要权限" in out["error"]


def test_default_registry_has_all_tools():
    r = get_default_registry()
    expected = {"get_current_time", "calculator", "get_weather", "countdown",
                "search_knowledge_base", "web_search", "create_plan", "update_todo"}
    assert expected <= r.names()
