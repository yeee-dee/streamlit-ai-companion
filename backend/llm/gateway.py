"""LLM 网关：统一入口，负责模型路由 / 指数退避重试 / 熔断 / 日志埋点"""

import time
from typing import Callable

from config import (
    DEFAULT_MODEL, LLM_MAX_RETRIES, LLM_RETRY_BACKOFF,
    LLM_CIRCUIT_BREAKER_THRESHOLD, LLM_REQUEST_TIMEOUT,
)
from backend.llm.base import LLMProvider, LLMResult
from backend.observability import logger


class LLMCircuitOpenError(RuntimeError):
    """熔断器打开，服务暂不可用"""


class LLMUnavailableError(RuntimeError):
    """所有重试均失败，LLM 不可用"""


class LLMGateway:
    """多模型统一网关"""

    def __init__(self, providers: dict[str, LLMProvider], default_model: str = None,
                 max_retries: int = None, backoff: float = None,
                 circuit_threshold: int = None, timeout: float = None,
                 router: dict[str, str] | None = None):
        self._providers = providers
        self._default_model = default_model or DEFAULT_MODEL
        self._max_retries = max_retries if max_retries is not None else LLM_MAX_RETRIES
        self._backoff = backoff if backoff is not None else LLM_RETRY_BACKOFF
        self._circuit_threshold = circuit_threshold or LLM_CIRCUIT_BREAKER_THRESHOLD
        self._timeout = timeout or LLM_REQUEST_TIMEOUT
        self._router = router or {}

        # 熔断状态：provider/model -> 连续失败次数
        self._fail_counts: dict[str, int] = {}
        self._circuit_open_until: dict[str, float] = {}

    # ---------- 路由 ----------
    def _route(self, model: str | None) -> tuple[str, LLMProvider]:
        """把 model 解析成 (实际模型名, provider)。model 可带 "provider:model" 前缀"""
        if not model:
            model = self._default_model

        provider_name = None
        if ":" in model:
            provider_name, model = model.split(":", 1)
        elif model in self._router:
            provider_name = self._router[model]
        else:
            # 尝试在 providers 的默认模型里匹配
            for name, prov in self._providers.items():
                if getattr(prov, "_default_model", None) == model:
                    provider_name = name
                    break
            if provider_name is None:
                provider_name = next(iter(self._providers))

        if provider_name not in self._providers:
            raise LLMUnavailableError(f"未知 provider: {provider_name}")
        return model, self._providers[provider_name]

    # ---------- 熔断辅助 ----------
    def _key(self, provider: str, model: str) -> str:
        return f"{provider}:{model}"

    def _check_circuit(self, key: str):
        if key in self._circuit_open_until and time.time() < self._circuit_open_until[key]:
            raise LLMCircuitOpenError(f"熔断打开，请稍后再试: {key}")

    def _record_failure(self, key: str):
        self._fail_counts[key] = self._fail_counts.get(key, 0) + 1
        if self._fail_counts[key] >= self._circuit_threshold:
            self._circuit_open_until[key] = time.time() + 30  # 熔断 30 秒
            logger.warning("circuit_open", key=key,
                           failures=self._fail_counts[key])

    def _record_success(self, key: str):
        self._fail_counts.pop(key, None)
        self._circuit_open_until.pop(key, None)

    # ---------- 对外调用 ----------
    def chat(self, messages: list, tools: list | None = None,
             model: str | None = None, tool_choice: str = "auto",
             **kwargs) -> LLMResult:
        model, provider = self._route(model)
        key = self._key(provider.name, model)
        self._check_circuit(key)

        last_exc = None
        for attempt in range(self._max_retries):
            try:
                start = time.time()
                result = provider.chat(
                    messages, tools=tools, tool_choice=tool_choice,
                    model=model, **kwargs,
                )
                latency = time.time() - start
                self._record_success(key)
                logger.info("llm_chat_ok", model=model, provider=provider.name,
                            latency_ms=round(latency * 1000, 2),
                            usage=result.usage)
                # 用量落库
                self._log_usage(provider.name, model, result.usage, kwargs)
                return result
            except (LLMCircuitOpenError,):
                raise
            except Exception as e:
                last_exc = e
                self._record_failure(key)
                logger.warning("llm_chat_retry", model=model, provider=provider.name,
                               attempt=attempt + 1, error=str(e))
                if attempt < self._max_retries - 1:
                    time.sleep(self._backoff * (2 ** attempt))

        raise LLMUnavailableError(f"LLM 请求失败（已重试 {self._max_retries} 次）：{last_exc}")

    # ---------- 用量落库 ----------
    def _log_usage(self, provider: str, model: str, usage: dict | None, kwargs: dict):
        if not usage:
            return
        try:
            from config import LLM_PRICES
            from backend.db.engine import get_session_local
            from backend.db.repo import UsageRepo
            price = LLM_PRICES.get(model, {"in": 0.0, "out": 0.0})
            cost = (
                usage.get("prompt_tokens", 0) / 1e6 * price["in"]
                + usage.get("completion_tokens", 0) / 1e6 * price["out"]
            )
            session_id = kwargs.get("session_id")
            user_id = kwargs.get("user_id")
            s = get_session_local()()
            try:
                UsageRepo(s).add(
                    user_id=user_id, conversation_id=session_id,
                    model=model, provider=provider,
                    tokens_in=usage.get("prompt_tokens", 0),
                    tokens_out=usage.get("completion_tokens", 0),
                    cost=cost,
                )
                s.commit()
            except Exception:
                s.rollback()
            finally:
                s.close()
        except Exception:
            pass  # DB 不可用不影响对话

    # ---------- 流式（不做重试，因流式不可重放） ----------
    def stream_chat(self, messages: list, model: str | None = None, **kwargs):
        model, provider = self._route(model)
        yield from provider.stream_chat(messages, model=model, **kwargs)


# 便捷：构建默认网关（按 config 装配）
def build_default_gateway() -> LLMGateway:
    from config import LLM_PROVIDERS
    from backend.llm.providers import DeepSeekProvider, OpenAIProvider, DashScopeProvider

    providers: dict[str, LLMProvider] = {}
    for name, cfg in LLM_PROVIDERS.items():
        if name == "deepseek":
            providers[name] = DeepSeekProvider(
                base_url=cfg["base_url"], api_key_env=cfg["api_key_env"],
                default_model=cfg["default_model"],
            )
        elif name == "openai":
            providers[name] = OpenAIProvider(
                base_url=cfg["base_url"], api_key_env=cfg["api_key_env"],
                default_model=cfg["default_model"],
            )
        elif name == "dashscope":
            providers[name] = DashScopeProvider(
                base_url=cfg["base_url"], api_key_env=cfg["api_key_env"],
                default_model=cfg["default_model"],
            )
    from config import LLM_MODEL_ROUTER
    return LLMGateway(providers, default_model=DEFAULT_MODEL, router=LLM_MODEL_ROUTER)
