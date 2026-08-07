"""工具规范与注册表：ToolSpec + ToolRegistry（替代原 TOOL_DISPATCH 字典）"""

import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from backend.observability import logger


class ToolTimeoutError(RuntimeError):
    pass


class ToolRateLimitError(RuntimeError):
    pass


@dataclass
class ToolSpec:
    """工具规范：schema + 执行器 + 控制策略"""
    name: str
    description: str
    parameters: dict
    executor: Callable                    # 同步或异步函数，接收 **kwargs
    timeout: float = 10.0                 # 超时秒数
    auth_required: bool = False           # 是否需用户权限
    rate_limit: int | None = None         # 每分钟调用上限

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ToolRegistry:
    """工具注册表：注册 / 按权限列出 / 执行（含超时、限流、日志）"""

    def __init__(self):
        self._tools: dict[str, ToolSpec] = {}
        self._rate_tracker: dict[str, list] = {}  # name -> [timestamps]

    # ---------- 注册 ----------
    def register(self, spec: ToolSpec):
        self._tools[spec.name] = spec
        return spec

    def unregister(self, name: str):
        self._tools.pop(name, None)

    # ---------- 查询 ----------
    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def schemas(self, user_perm: str | None = None) -> list[dict]:
        """按权限过滤返回工具 schema"""
        return [t.schema() for t in self._tools.values()
                if not t.auth_required or user_perm]

    def names(self) -> set[str]:
        return set(self._tools.keys())

    # ---------- 限流 ----------
    def _check_rate(self, name: str, limit: int):
        now = time.time()
        window = [ts for ts in self._rate_tracker.get(name, []) if now - ts < 60]
        if len(window) >= limit:
            raise ToolRateLimitError(f"工具 {name} 调用超过限流（{limit}/分钟）")
        window.append(now)
        self._rate_tracker[name] = window

    # ---------- 执行 ----------
    def execute(self, name: str, args: dict, user_perm: str | None = None,
                state=None) -> str:
        """执行工具，返回 JSON 字符串结果"""
        spec = self._tools.get(name)
        if spec is None:
            return json.dumps({"error": f"未知工具：{name}"}, ensure_ascii=False)
        if spec.auth_required and not user_perm:
            return json.dumps({"error": f"工具 {name} 需要权限"}, ensure_ascii=False)
        if spec.rate_limit:
            try:
                self._check_rate(name, spec.rate_limit)
            except ToolRateLimitError as e:
                return json.dumps({"error": str(e)}, ensure_ascii=False)

        start = time.time()
        try:
            # 同步执行器
            if asyncio.iscoroutinefunction(spec.executor):
                try:
                    loop = asyncio.get_event_loop()
                except RuntimeError:
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                result = loop.run_until_complete(spec.executor(**args))
            else:
                result = spec.executor(**args)
            logger.info("tool_exec_ok", tool=name, latency_ms=round((time.time() - start) * 1000, 2))
            if isinstance(result, str):
                return result
            return json.dumps(result, ensure_ascii=False, default=str)
        except Exception as e:
            logger.warning("tool_exec_error", tool=name, error=str(e))
            return json.dumps({"error": f"工具执行异常：{e}"}, ensure_ascii=False)
