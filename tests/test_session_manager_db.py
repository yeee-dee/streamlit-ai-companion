"""集成测试：session_manager 走 SQLite 的增删改查"""
import sys
import os


import backend.session_manager as sm


def _reset_db():
    """每个测试用全新内存库"""
    from backend.db.engine import init_db, get_session_local, Base, get_engine
    engine = init_db()
    # 清空所有表
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def test_create_and_save_session():
    _reset_db()
    res = sm.create_new_conversation(
        current_session=None, nick_name="小明", character="朋友",
        message_history=[{"role": "user", "content": "你好"}],
    )
    assert res["ok"] is True
    assert res["saved"] is True
    name = res["file_name"]

    # 会话出现在列表
    assert name in sm.history_conversation()

    # 加载
    loaded = sm.load_session(name, current_session=None, nick_name="", character="",
                             message_history=[])
    assert loaded["ok"] is True
    assert loaded["data"]["nick_name"] == "小明"
    assert loaded["data"]["message_history"][0]["content"] == "你好"


def test_delete_session():
    _reset_db()
    res = sm.create_new_conversation(
        current_session=None, nick_name="李四", character="",
        message_history=[{"role": "user", "content": "hi"}],
    )
    name = res["file_name"]
    assert name in sm.history_conversation()

    del_res = sm.delete_session(name, current_session=name)
    assert del_res["ok"] is True
    assert del_res["current_session_cleared"] is True
    assert name not in sm.history_conversation()


def test_auto_save_with_binding():
    _reset_db()
    res = sm.auto_save_current_session(
        current_session=None, nick_name="王五", character="",
        message_history=[{"role": "user", "content": "第一个问题"}],
    )
    assert res["new_session_name"]

    # 绑定会话再保存（覆盖）
    res2 = sm.auto_save_current_session(
        current_session=res["new_session_name"], nick_name="王五", character="",
        message_history=[{"role": "user", "content": "新问题"}, {"role": "assistant", "content": "新回答"}],
    )
    assert res2["new_session_name"] == res["new_session_name"]

    loaded = sm.load_session(res["new_session_name"], current_session=None,
                             nick_name="", character="", message_history=[])
    assert len(loaded["data"]["message_history"]) == 2
