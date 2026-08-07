"""pytest 公共配置：用 SQLite 内存库隔离数据库测试"""
import sys
import os

import pytest


# 必须在导入任何 db 模块前设置测试库 URL
os.environ["DB_URL"] = "sqlite:///:memory:"


@pytest.fixture()
def db_session():
    """提供一个隔离的数据库会话（内存 SQLite）"""
    from backend.db.engine import init_db, get_session_local
    engine = init_db()
    session = get_session_local()()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
