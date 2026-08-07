"""测试 LLMGateway 的路由 / 重试 / 熔断"""
import sys
import os


from backend.llm.base import LLMProvider, LLMResult
from backend.llm.gateway import LLMGateway, LLMCircuitOpenError, LLMUnavailableError


class FakeProvider(LLMProvider):
    name = "fake"

    def __init__(self, fail_count=0):
        self.calls = 0
        self.fail_count = fail_count

    def chat(self, messages, tools=None, tool_choice="auto", model=None, **kwargs):
        self.calls += 1
        if self.calls <= self.fail_count:
            raise ConnectionError("fake network error")
        return LLMResult(content="ok", model=model or "m")

    def stream_chat(self, messages, model=None, **kwargs):
        yield "ok"


def test_route_and_success():
    p = FakeProvider()
    g = LLMGateway({"fake": p}, default_model="m", max_retries=1)
    res = g.chat([{"role": "user", "content": "hi"}])
    assert res.content == "ok"


def test_retry_on_failure():
    p = FakeProvider(fail_count=2)
    g = LLMGateway({"fake": p}, default_model="m",
                   max_retries=3, backoff=0)  # backoff 0 加速测试
    res = g.chat([{"role": "user", "content": "hi"}])
    assert res.content == "ok"
    assert p.calls == 3  # 失败2次 + 成功1次


def test_raise_after_exhausted_retries():
    p = FakeProvider(fail_count=10)
    g = LLMGateway({"fake": p}, default_model="m",
                   max_retries=2, backoff=0)
    try:
        g.chat([{"role": "user", "content": "hi"}])
        assert False, "应抛出 LLMUnavailableError"
    except LLMUnavailableError:
        pass


def test_circuit_breaker():
    p = FakeProvider(fail_count=10)
    # 熔断阈值 2
    g = LLMGateway({"fake": p}, default_model="m",
                   max_retries=1, backoff=0, circuit_threshold=2)
    # 前两次触发失败，累积失败次数到 2
    for _ in range(2):
        try:
            g.chat([{"role": "user", "content": "hi"}])
        except LLMUnavailableError:
            pass
    # 第三次应直接熔断
    try:
        g.chat([{"role": "user", "content": "hi"}])
        assert False, "应抛 LLMCircuitOpenError"
    except LLMCircuitOpenError:
        pass


def test_model_provider_prefix_route():
    p = FakeProvider()
    g = LLMGateway({"fake": p}, default_model="m", max_retries=1)
    g.chat([{"role": "user", "content": "hi"}], model="fake:model-x")
    assert p.calls == 1
