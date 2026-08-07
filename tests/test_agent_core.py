"""阶段一：多 Agent 框架骨架测试（不依赖真实 LLM/API）"""

from backend.agent_core.base import AgentRequest, AgentResult
from backend.agent_core.registry import AgentRegistry
from backend.agent_core.agents.order_agent import OrderAgent
from backend.agent_core.agents.after_sales_agent import AfterSalesAgent
from backend.agent_core.agents.kb_agent import KBAgent
from backend.agent_core.agents.human_agent import HumanAgent
from backend.agent_core.agents.coupon_agent import CouponAgent
from backend.agent_core.agents.faq_agent import FAQAgent
from backend.agent_core.agents.complaint_agent import ComplaintAgent
from backend.agent_core.orchestrator import Orchestrator, classify_intent
from backend.agent_core.agents.beautifier import Beautifier
from backend.llm.base import LLMResult


# ========== 假网关（不调真实 API）==========
class FakeGateway:
    def __init__(self, content="好的，帮你查到了订单信息～", tokens=None):
        self.content = content
        self.tokens = list(tokens) if tokens is not None else list(content)
        self.calls = []  # 记录收到的 messages

    def chat(self, messages, model=None, **kw):
        self.calls.append(messages)
        return LLMResult(content=self.content)

    def stream_chat(self, messages, model=None, **kw):
        self.calls.append(messages)
        for t in self.tokens:
            yield t


# ========== OrderAgent ==========
def test_order_agent_ok():
    agent = OrderAgent()
    req = AgentRequest(user_message="帮我查一下订单 DD20260801001 到哪了")
    result = agent.run(req)
    assert result.agent == "order"
    assert result.status == "ok"
    assert result.data["order_no"] == "DD20260801001"
    assert result.data["status"] == "已发货"


def test_order_agent_via_extra():
    agent = OrderAgent()
    req = AgentRequest(user_message="查下我的订单", extra={"order_no": "DD20260801002"})
    result = agent.run(req)
    assert result.status == "ok"
    assert result.data["status"] == "待发货"


def test_order_agent_not_found():
    agent = OrderAgent()
    req = AgentRequest(user_message="查一下 DD999999999")
    result = agent.run(req)
    assert result.status == "not_found"


def test_order_agent_no_order_no():
    agent = OrderAgent()
    req = AgentRequest(user_message="你好呀")
    result = agent.run(req)
    assert result.status == "error"


# ========== Registry ==========
def test_registry():
    reg = AgentRegistry()
    reg.register(OrderAgent())
    assert "order" in reg.names()
    assert len(reg.by_capability("order")) == 1
    assert reg.get("order") is not None
    assert reg.get("missing") is None


# ========== classify_intent ==========
def test_classify_intent():
    assert classify_intent("我的订单到哪了") == "order"
    assert classify_intent("随便聊聊") == "chitchat"


def test_classify_intent_negation():
    # 拒绝词：含"没有订单""查不到"应退回 chitchat
    assert classify_intent("我没有订单号怎么办") == "chitchat"
    assert classify_intent("查不到我的订单") == "chitchat"
    assert classify_intent("订单号不对") == "chitchat"
    assert classify_intent("我想下个单") == "chitchat"


# ========== Beautifier ==========
def test_beautify_injects_agent_results():
    gw = FakeGateway()
    b = Beautifier(gateway=gw)
    results = [{"order_no": "DD20260801001", "status": "已发货"}]
    b.beautify("我的订单到哪了", results, nick_name="客服小助手")
    assert gw.calls, "应调用一次 LLM"
    system = gw.calls[0][0]["content"]
    assert "DD20260801001" in system       # 参数被注入
    assert "客服小助手" in system           # 高情商人设被注入


def test_beautify_stream():
    gw = FakeGateway(tokens=["你", "好"])
    b = Beautifier(gateway=gw)
    out = list(b.beautify_stream("hi", []))
    assert out == ["你", "好"]


# ========== Orchestrator ==========
def test_orchestrator_handle_routes_order():
    gw = FakeGateway(content="订单正在派送中哦～")
    reg = AgentRegistry()
    reg.register(OrderAgent())
    orch = Orchestrator(registry=reg, beautifier=Beautifier(gateway=gw))
    reply = orch.handle("帮我查一下订单 DD20260801001")
    assert reply == "订单正在派送中哦～"
    # 断言订单 Agent 结果被传给 beautifier（system 里含订单号）
    system = gw.calls[0][0]["content"]
    assert "DD20260801001" in system


def test_orchestrator_stream():
    gw = FakeGateway(tokens=["收", "到"])
    reg = AgentRegistry()
    reg.register(OrderAgent())
    orch = Orchestrator(registry=reg, beautifier=Beautifier(gateway=gw))
    out = list(orch.handle_stream("订单 DD20260801002 呢"))
    assert out == ["收", "到"]


def test_orchestrator_chitchat_no_agent():
    # 闲聊无干活 Agent：仍走 beautifier，只是不带 agent_results
    gw = FakeGateway(content="哈哈，当然可以聊呀～")
    orch = Orchestrator(beautifier=Beautifier(gateway=gw))
    reply = orch.handle("随便聊聊")
    assert reply == "哈哈，当然可以聊呀～"
    system = gw.calls[0][0]["content"]
    assert "DD" not in system  # 闲聊不注入订单参数


def test_orchestrator_passes_error_message():
    # 找不到订单时，order_agent.message 应作为 note 传给 beautifier
    gw = FakeGateway(content="抱歉，没找到这个订单哦")
    reg = AgentRegistry()
    reg.register(OrderAgent())
    orch = Orchestrator(registry=reg, beautifier=Beautifier(gateway=gw))
    orch.handle("查一下 DD999999999")
    system = gw.calls[0][0]["content"]
    assert "note" in system.lower() or "DD999999999" in system


def test_beautify_truncates_long_results():
    gw = FakeGateway()
    b = Beautifier(gateway=gw)
    huge = [{"data": "x" * 3000}]
    b.beautify("hi", huge)
    system = gw.calls[0][0]["content"]
    # 应被截断（不会完整包含 3000 个 x）
    assert len(system) < 5000


def test_beautify_truncates_history():
    gw = FakeGateway()
    b = Beautifier(gateway=gw)
    long_history = [{"role": "user", "content": f"msg{i}"} for i in range(30)]
    b.beautify("hi", [], history=long_history)
    # system + 截断后的 history（最多 16） + 1 条 user
    assert len(gw.calls[0]) <= 1 + 16 + 1 + 1


# ========== AfterSalesAgent ==========
def test_after_sales_query_ok():
    agent = AfterSalesAgent()
    req = AgentRequest(user_message="查工单 TK20260801001")
    result = agent.run(req)
    assert result.status == "ok"
    assert result.data["ticket_no"] == "TK20260801001"


def test_after_sales_create():
    agent = AfterSalesAgent()
    req = AgentRequest(user_message="我要退货", extra={"action": "create"})
    result = agent.run(req)
    assert result.status == "ok"
    assert result.data["type"] == "退货"
    assert "TK" in result.data["ticket_no"]


def test_after_sales_not_found():
    agent = AfterSalesAgent()
    req = AgentRequest(user_message="查工单 TK999999999")
    result = agent.run(req)
    assert result.status == "not_found"


# ========== KBAgent ==========
def test_kb_agent():
    agent = KBAgent()
    req = AgentRequest(user_message="知识库里有没有产品说明")
    result = agent.run(req)
    # KB 可能未就绪，返回 error 或 not_found 均可
    assert result.status in ("ok", "error", "not_found")


# ========== HumanAgent ==========
def test_human_agent():
    agent = HumanAgent()
    req = AgentRequest(user_message="我要转人工")
    result = agent.run(req)
    assert result.status == "ok"
    assert "HUMAN" in result.data["transfer_no"]


# ========== 意图路由（阶段三扩展） ==========
def test_classify_after_sales():
    assert classify_intent("我要退货怎么操作") == "after_sales"
    assert classify_intent("工单 TK20260801001 处理好了吗") == "after_sales"


def test_classify_human():
    assert classify_intent("转人工") == "human"
    assert classify_intent("我要找人工客服") == "human"


# ========== Orchestrator 多 Agent 集成 ==========
def test_orchestrator_routes_after_sales():
    gw = FakeGateway(content="工单正在处理中～")
    reg = AgentRegistry()
    reg.register(AfterSalesAgent())
    orch = Orchestrator(registry=reg, beautifier=Beautifier(gateway=gw))
    reply = orch.handle("查一下工单 TK20260801001")
    assert reply == "工单正在处理中～"
    system = gw.calls[0][0]["content"]
    assert "TK20260801001" in system


def test_orchestrator_routes_human():
    gw = FakeGateway(content="正在为您转接人工坐席，请稍候")
    reg = AgentRegistry()
    reg.register(HumanAgent())
    orch = Orchestrator(registry=reg, beautifier=Beautifier(gateway=gw))
    reply = orch.handle("转人工")
    assert reply == "正在为您转接人工坐席，请稍候"


# ========== 新 Agent 测试 ==========
def test_order_logistics():
    agent = OrderAgent()
    req = AgentRequest(user_message="查物流 DD20260801001", extra={"action": "logistics"})
    result = agent.run(req)
    assert result.status == "ok"
    assert "traces" in result.data


def test_order_urge():
    agent = OrderAgent()
    req = AgentRequest(user_message="催单 DD20260801002", extra={"action": "urge"})
    result = agent.run(req)
    assert result.status == "ok"
    assert result.data["urge"] is True


def test_order_cancel():
    agent = OrderAgent()
    req = AgentRequest(user_message="取消 DD20260801002", extra={"action": "cancel"})
    result = agent.run(req)
    assert result.status == "ok"
    assert result.data["cancelled"] is True


def test_coupon_agent():
    agent = CouponAgent()
    req = AgentRequest(user_message="我有多少优惠券")
    result = agent.run(req)
    assert result.status == "ok"
    assert "coupons" in result.data


def test_faq_agent():
    agent = FAQAgent()
    req = AgentRequest(user_message="怎么退货")
    result = agent.run(req)
    assert result.status == "ok"
    assert "退换货政策" in result.data.get("question", "")


def test_faq_not_found():
    agent = FAQAgent()
    req = AgentRequest(user_message="火星天气怎么样")
    result = agent.run(req)
    assert result.status == "not_found"


def test_complaint_agent():
    agent = ComplaintAgent()
    req = AgentRequest(user_message="你们服务太差了")
    result = agent.run(req)
    assert result.status == "ok"
    assert "CMP" in result.data["complaint_id"]


def test_classify_coupon():
    assert classify_intent("有没有优惠券") == "coupon"


def test_classify_complaint():
    assert classify_intent("我要投诉") == "complaint"
