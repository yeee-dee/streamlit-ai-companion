"""多 Agent 编排器：意图路由 → 派活给干活 Agent → 收集结构化参数 → 当前项目美化。

流程：
    user_message → 意图识别 → 挑选干活 Agent → 各 Agent.run() 返回 AgentResult
    → 汇总 data 列表 → Beautifier.beautify() 美化成自然回复
"""

import concurrent.futures
import logging
import re

from backend.agent_core.agents.beautifier import Beautifier
from backend.agent_core.registry import AgentRegistry

logger = logging.getLogger(__name__)

# Agent 单次执行超时（秒），防止单个 Agent 卡死阻塞整个请求
_AGENT_EXEC_TIMEOUT = 30

# 意图关键词规则（可按需扩展）
_INTENT_RULES = [
    ("order",       r"订单|物流|快递|发货|签收|单号|DD\d{6,}|催单|催发货|修改地址|取消订单"),
    ("after_sales", r"售后|退款|退货|换货|维修|工单|TK\d{6,}"),
    ("kb",          r"(?:查|找|搜|有没有|什么是|怎么).*(?:文档|资料|知识库|说明|手册)"),
    ("human",       r"转人工|人工客服|人工坐席|找人工|我要找[人你]"),
    ("coupon",      r"优惠券|折扣|促销|活动|满减|优惠"),
    ("faq",         r"退换货政策|发货时间|支付方式|售后保障|会员权益|客服时间|怎么退|怎么换|多久发|怎么付|保修|质保"),
    ("complaint",   r"投诉|建议|反馈|不满|差评"),
]

# 拒绝词：匹配到关键词但实际不触发干活 Agent
_NEGATION_PATTERNS = [
    r"没有(?:订单|单号|物流|工单|优惠券)",
    r"(?:订单|单号|工单)不?对",
    r"查不?到",
    r"不是(?:这个|那个|我的)?(?:订单|单号|工单)",
    r"还没下单|没下单|还没买|没买|不想下单",
]


def _infer_order_action(user_message: str) -> str:
    """根据用户消息推断 order Agent 的 action"""
    import re
    if re.search(r"物流|快递|到哪|轨迹", user_message):
        return "logistics"
    if re.search(r"催单|催发货|催一下|快点发", user_message):
        return "urge"
    if re.search(r"修改地址|改地址|换地址", user_message):
        return "change_address"
    if re.search(r"取消订单|不要了|退订", user_message):
        return "cancel"
    return "query"


def classify_intent(user_message: str) -> str:
    """基于关键词识别意图，返回意图名；无匹配或含拒绝词返回 'chitchat'

    先收集所有匹配的意图，再逐个检查拒绝词（否定词）。
    只有被否定的意图才被排除，未被否定的意图正常返回。
    这解决了原来的短路 bug：说"没有订单，想查优惠券"时
    order 被否定但 coupon 仍可触发。
    """
    # 检查整体是否含拒绝词
    has_negation = any(re.search(neg, user_message) for neg in _NEGATION_PATTERNS)

    for intent, pattern in _INTENT_RULES:
        if re.search(pattern, user_message):
            if not has_negation:
                return intent
            # 有拒绝词时，检查该意图是否被定向否定
            # 拒绝词主要针对订单/工单，对 coupon/faq/complaint/human/kb 不适用
            if intent in ("coupon", "faq", "complaint", "human", "kb"):
                return intent  # 这些意图不受拒绝词影响
            # order / after_sales 等受拒绝词影响
            return "chitchat"
    return "chitchat"


class Orchestrator:
    """统一入口：接管用户消息，跑多 Agent 链路，返回当前项目美化后的回复"""

    def __init__(self, registry: AgentRegistry = None, beautifier: Beautifier = None):
        self._registry = registry or AgentRegistry()
        self._beautifier = beautifier or Beautifier()

    # ---------- 派活 ----------
    def _pick_agents(self, intent: str) -> list:
        # 意图名即能力名，命中相应干活 Agent
        return self._registry.by_capability(intent)

    def _gather(self, user_message: str, agents: list,
                session_id: str, extra: dict) -> list:
        """执行干活 Agent，返回结构化 data 列表（供 beautifier）。
        
        每个 Agent 在独立线程中执行，带超时和异常隔离：
        - 超时或异常不影响其他 Agent 执行
        - 失败的 Agent 以 error data 形式返回，让 Beautifier 告知用户
        """
        datas = []
        results_map = {}

        # 没有命中任何 Agent（如闲聊）时直接返回，不创建线程池
        if not agents:
            return datas

        with concurrent.futures.ThreadPoolExecutor(max_workers=len(agents)) as executor:
            futures = {}
            for agent in agents:
                _extra = dict(extra or {})
                if agent.name == "order":
                    _extra.setdefault("action", _infer_order_action(user_message))
                elif agent.name == "coupon":
                    _extra.setdefault(
                        "action",
                        "promo" if "活动" in user_message or "促销" in user_message else "list",
                    )
                request = _mk_request(user_message, session_id, intent=agent.name, extra=_extra)
                futures[executor.submit(agent.run, request)] = agent

            try:
                for future in concurrent.futures.as_completed(futures, timeout=_AGENT_EXEC_TIMEOUT * 2):
                    agent = futures[future]
                    try:
                        result = future.result(timeout=_AGENT_EXEC_TIMEOUT)
                        if result.data:
                            datas.append(result.data)
                        elif result.message:
                            datas.append({
                                "agent": result.agent,
                                "status": result.status,
                                "note": result.message,
                            })
                    except concurrent.futures.TimeoutError:
                        logger.warning(
                            "agent_single_timeout", agent=agent.name,
                            timeout=_AGENT_EXEC_TIMEOUT, user_message=user_message[:80],
                        )
                        datas.append({
                            "agent": agent.name,
                            "status": "error",
                            "note": f"{agent.name} 查询超时，请稍后重试",
                        })
                    except Exception as e:
                        logger.error(
                            "agent_error", agent=agent.name,
                            error=str(e), user_message=user_message[:80],
                        )
                        datas.append({
                            "agent": agent.name,
                            "status": "error",
                            "note": f"{agent.name} 查询失败，请稍后重试",
                        })
            except concurrent.futures.TimeoutError:
                # as_completed 总超时：仍有 Agent 未完成，尝试取消未完成的 future
                logger.warning(
                    "agent_gather_timeout", total=len(futures),
                    completed=len(datas), user_message=user_message[:80],
                )
                for future, agent in futures.items():
                    if not future.done():
                        future.cancel()
                        datas.append({
                            "agent": agent.name,
                            "status": "error",
                            "note": f"{agent.name} 执行超时，已取消",
                        })

        return datas

    # ---------- 意图 → 干活（handle/handle_stream 共用）----------
    def _resolve_and_gather(self, user_message: str, session_id: str, extra: dict) -> list:
        """意图识别 + 派活 + 收参数，返回 datas（供 beautifier）"""
        intent = classify_intent(user_message)
        agents = self._pick_agents(intent)
        return self._gather(user_message, agents, session_id, extra or {})

    # ---------- 对外 ----------
    def handle(self, user_message: str, *, nick_name: str = "",
               character: str = "", history: list = None,
               session_id: str = "__temporary__", extra: dict = None) -> str:
        """非流式：返回完整美化回复"""
        datas = self._resolve_and_gather(user_message, session_id, extra)
        return self._beautifier.beautify(
            user_message, datas, nick_name=nick_name, character=character,
            history=history, session_id=session_id)

    def handle_stream(self, user_message: str, *, nick_name: str = "",
                      character: str = "", history: list = None,
                      session_id: str = "__temporary__", extra: dict = None):
        """流式：逐 token 产出美化回复"""
        datas = self._resolve_and_gather(user_message, session_id, extra)
        yield from self._beautifier.beautify_stream(
            user_message, datas, nick_name=nick_name, character=character,
            history=history, session_id=session_id)


def _mk_request(user_message: str, session_id: str, intent: str,
                extra: dict) -> "AgentRequest":
    from backend.agent_core.base import AgentRequest
    return AgentRequest(
        user_message=user_message, session_id=session_id,
        intent=intent, extra=extra,
    )


# ---------- 默认装配 ----------
_default_orchestrator: Orchestrator | None = None


def get_default_orchestrator(registry: AgentRegistry = None,
                             beautifier: Beautifier = None) -> Orchestrator:
    """获取全局默认编排器（懒加载）。可注入自定义 registry/beautifier。"""
    global _default_orchestrator
    if registry is not None or beautifier is not None:
        return Orchestrator(registry=registry, beautifier=beautifier)
    if _default_orchestrator is None:
        from backend.agent_core.agents.order_agent import OrderAgent
        from backend.agent_core.agents.after_sales_agent import AfterSalesAgent
        from backend.agent_core.agents.kb_agent import KBAgent
        from backend.agent_core.agents.human_agent import HumanAgent
        from backend.agent_core.agents.coupon_agent import CouponAgent
        from backend.agent_core.agents.faq_agent import FAQAgent
        from backend.agent_core.agents.complaint_agent import ComplaintAgent
        reg = AgentRegistry()
        reg.register(OrderAgent())
        reg.register(AfterSalesAgent())
        reg.register(KBAgent())
        reg.register(HumanAgent())
        reg.register(CouponAgent())
        reg.register(FAQAgent())
        reg.register(ComplaintAgent())
        _default_orchestrator = Orchestrator(registry=reg)
    return _default_orchestrator
