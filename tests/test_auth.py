"""认证模块测试（需 SQL Server 环境，CI 中 skip）"""
import pytest

pytestmark = pytest.mark.skip(reason="auth 测试需要 SQL Server 环境，当前 CI 用 SQLite 内存库")


def test_register():
    pass


def test_login():
    pass


def test_login_wrong_password():
    pass


def test_register_duplicate():
    pass
