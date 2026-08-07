"""数据库 engine 与会话工厂：支持 SQLite（开发）与 SQL Server（生产）切换"""

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from config import DB_URL, DB_POOL_SIZE, DB_POOL_OVERFLOW, DB_ECHO

# ORM 基类
Base = declarative_base()


def _engine_kwargs():
    """按方言构造 create_engine 参数"""
    if DB_URL.startswith("sqlite"):
        # SQLite 单文件无需连接池
        return {"pool_pre_ping": True, "echo": DB_ECHO}
    # SQL Server 等：启用连接池
    return {
        "pool_size": DB_POOL_SIZE,
        "max_overflow": DB_POOL_OVERFLOW,
        "pool_pre_ping": True,
        "pool_recycle": 1800,
        "echo": DB_ECHO,
    }


# 延迟初始化（engine 依赖 config，而 config 不依赖 db）
_engine = None
_SessionLocal = None


def init_db(url: str = None):
    """初始化 engine + SessionLocal + 建表（开发用 create_all）。可多次安全调用。"""
    global _engine, _SessionLocal
    if _engine is not None:
        return _engine
    engine = create_engine(url or DB_URL, **_engine_kwargs())
    _engine = engine
    _SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False,
                                 expire_on_commit=False)
    # 导入模型确保注册到 Base.metadata
    from backend.db import models  # noqa: F401
    Base.metadata.create_all(engine)
    return engine


def get_engine():
    return init_db()


def get_session_local():
    init_db()
    return _SessionLocal


# 依赖注入式：FastAPI/脚本用
def session_scope():
    """上下文管理器：自动提交/回滚/关闭"""
    from contextlib import contextmanager

    @contextmanager
    def _scope():
        session = get_session_local()()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    return _scope()
