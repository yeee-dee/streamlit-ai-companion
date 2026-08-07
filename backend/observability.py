"""结构化日志：基于 structlog，JSON 输出 + 请求级上下文"""

import logging
import os

import structlog


def _setup():
    level = getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO)

    # 普通 logging 也走格式化，避免漏打
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s %(message)s")

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,   # 合并绑定上下文（session_id 等）
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(ensure_ascii=False),  # JSON 输出
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


_setup()

# 项目统一 logger
logger = structlog.get_logger()


def bind_request(**kv):
    """为当前请求/任务绑定结构化上下文（如 session_id、user_id、model）"""
    structlog.contextvars.bind_contextvars(**kv)


def clear_request():
    """清除请求级上下文（避免污染下一个请求）"""
    structlog.contextvars.clear_contextvars()
