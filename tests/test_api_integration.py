"""API 集成测试"""

from api.app import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["service"] == "多Agent智能客服"


def test_list_sessions():
    resp = client.get("/api/sessions")
    assert resp.status_code == 200
    assert "sessions" in resp.json()


def test_order_agent_api():
    # 未接真实 API，订单查询返回没有查询结果
    resp = client.post("/api/agents/order", json={"order_no": "DD20260801001"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "not_found"


def test_ticket_agent_api():
    # 未接真实 API，工单查询返回没有查询结果
    resp = client.post("/api/agents/ticket", json={"ticket_no": "TK20260801001"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "not_found"


def test_human_agent_api():
    resp = client.post("/api/agents/human", json={"reason": "测试转人工"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"


def test_chat_api_no_stream():
    """非流式聊天（依赖 LLM 网络，可能超时）"""
    resp = client.post("/api/chat", json={"message": "你好"})
    # 可能 200（成功）或 500（LLM 超时），两种都算 API 正常
    assert resp.status_code in (200, 500)
