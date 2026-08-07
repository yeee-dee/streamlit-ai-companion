# 会话管理：JSON 文件为主存储 + 自动同步到数据库（备份/查询）
# 设计：读/写都走 JSON 文件，保存成功后异步同步到 SQL Server
# 对外函数签名保持不变（前端 main.py 无需改动）

import sys
import os

import json
import threading
from config import SESSION_DIR, DEFAULT_SESSION_NAME


def build_session_data(nick_name: str, character: str, message_history: list) -> dict:
    """组装会话数据字典"""
    return {
        "nick_name": nick_name.strip(),
        "character": character.strip(),
        "message_history": message_history
    }


def _sync_to_db(file_name: str, session_data: dict) -> None:
    """异步同步到数据库：JSON 保存成功后调用，失败不阻塞主流程"""
    def _do():
        try:
            from backend.db.engine import get_session_local
            from backend.db.repo import ConversationRepo, MessageRepo
            name = os.path.basename(file_name)
            s = get_session_local()()
            try:
                c_repo = ConversationRepo(s)
                m_repo = MessageRepo(s)
                conv = c_repo.get_by_name(name)
                if conv is None:
                    conv = c_repo.create(
                        name=name,
                        nick_name=session_data.get("nick_name", ""),
                        character=session_data.get("character", ""),
                        title=session_data.get("nick_name", "") or name,
                    )
                else:
                    c_repo.update(conv,
                                  nick_name=session_data.get("nick_name", ""),
                                  character=session_data.get("character", ""))
                # 全量覆盖消息
                m_repo.clear(conv.id)
                for m in session_data.get("message_history", []):
                    m_repo.add(conv.id, m.get("role", "user"), m.get("content", ""))
                s.commit()
            except Exception:
                s.rollback()
            finally:
                s.close()
        except Exception:
            pass  # DB 不可用时静默跳过，不影响 JSON 主存储

    t = threading.Thread(target=_do, daemon=True)
    t.start()


def _sync_delete_from_db(session_name: str) -> None:
    """异步从数据库删除会话"""
    def _do():
        try:
            from backend.db.engine import get_session_local
            from backend.db.repo import ConversationRepo
            s = get_session_local()()
            try:
                c_repo = ConversationRepo(s)
                conv = c_repo.get_by_name(session_name)
                if conv:
                    c_repo.delete(conv)
                    s.commit()
            except Exception:
                s.rollback()
            finally:
                s.close()
        except Exception:
            pass
    t = threading.Thread(target=_do, daemon=True)
    t.start()


def save_session(file_path: str, session_data: dict) -> dict:
    """
    写入会话 JSON 文件，成功后异步同步到数据库
    返回：{"ok": bool, "msg": str}
    """
    result = {"ok": False, "msg": ""}
    try:
        d = os.path.dirname(file_path)
        os.makedirs(d, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(session_data, f, ensure_ascii=False, indent=2)
        result["ok"] = True
        result["msg"] = "保存成功"
        # 异步同步到数据库（不阻塞主流程）
        _sync_to_db(file_path, session_data)
    except Exception as e:
        result["msg"] = f"保存失败：{e}"
    return result


def auto_save_current_session(current_session: str, nick_name: str, character: str, message_history: list, user_id: str = "") -> dict:
    """
    自动保存：
    1. 已有绑定会话：直接覆盖保存
    2. 无绑定会话：自动创建新会话文件并返回新会话名
    返回：{"ok": bool, "msg": str, "new_session_name": str}
    """
    result = {"ok": False, "msg": "", "new_session_name": current_session}
    session_data = build_session_data(nick_name, character, message_history)
    has_content = bool(message_history or nick_name.strip() or character.strip())

    if not has_content:
        result["ok"] = True
        result["msg"] = "无有效对话内容，无需保存"
        return result

    if current_session:
        path = _session_path(current_session, user_id)
        save_res = save_session(path, session_data)
        result["ok"] = save_res["ok"]
        result["msg"] = save_res["msg"]
    else:
        base_name = session_data["nick_name"] or DEFAULT_SESSION_NAME
        file_name = f"{base_name}.json"
        counter = 1
        full_path = _session_path(file_name, user_id)
        while os.path.exists(full_path):
            file_name = f"{base_name}({counter}).json"
            full_path = _session_path(file_name, user_id)
            counter += 1
        save_res = save_session(full_path, session_data)
        result["ok"] = save_res["ok"]
        result["msg"] = save_res["msg"]
        result["new_session_name"] = file_name
    return result


def _user_dir(user_id: str = "") -> str:
    """获取用户会话目录（多用户隔离），user_id 为空时用默认目录"""
    uid = user_id.strip() if user_id else "__default__"
    d = os.path.join(SESSION_DIR, uid)
    return d


def _session_path(session_name: str, user_id: str = "") -> str:
    return os.path.join(_user_dir(user_id), session_name)


def history_conversation(user_id: str = "") -> list:
    """
    获取会话列表，按文件名字典序固定排列（按 user_id 隔离）
    返回：会话文件名列表
    """
    session_list = []
    d = _user_dir(user_id)
    if not os.path.exists(d):
        return session_list
    for fname in os.listdir(d):
        if fname.endswith(".json"):
            full_path = os.path.join(d, fname)
            try:
                with open(full_path, "r", encoding="utf-8") as f:
                    tmp = json.load(f)
                if "nick_name" in tmp and "character" in tmp and "message_history" in tmp:
                    session_list.append(fname)
            except Exception:
                continue
    session_list.sort()
    return session_list


def load_session(session_name: str, current_session: str, nick_name: str, character: str, message_history: list, user_id: str = "") -> dict:
    """
    加载会话
    返回：{"ok": bool, "msg": str, "data": {nick_name, character, message_history, current_session}}
    """
    result = {"ok": False, "msg": "", "data": None}
    save_tip = ""

    # 切换前自动保存正在使用的会话
    if current_session:
        save_res = auto_save_current_session(current_session, nick_name, character, message_history)
        if save_res["ok"]:
            save_tip = "已保存当前对话，"

    path = _session_path(session_name, user_id)
    try:
        if not os.path.exists(path):
            result["msg"] = f"{save_tip}目标会话文件不存在"
            return result

        with open(path, "r", encoding="utf-8") as f:
            session_data = json.load(f)

        result["ok"] = True
        result["msg"] = f"{save_tip}成功加载会话：{session_name}"
        result["data"] = {
            "message_history": session_data["message_history"],
            "nick_name": session_data["nick_name"],
            "character": session_data["character"],
            "current_session": session_name
        }

    except json.JSONDecodeError:
        result["msg"] = "会话文件损坏，JSON格式错误，无法加载"
    except Exception as e:
        result["msg"] = f"加载会话失败：{e}"

    return result


def delete_session(session_name: str, current_session: str, user_id: str = "") -> dict:
    """
    删除会话文件（按 user_id 隔离）
    返回：{"ok": bool, "msg": str, "current_session_cleared": bool}
    """
    result = {"ok": False, "msg": "", "current_session_cleared": False}
    path = _session_path(session_name, user_id)

    if not os.path.exists(path):
        result["msg"] = f"会话 {session_name} 不存在"
        return result

    try:
        os.remove(path)
        result["ok"] = True
        result["msg"] = f"已删除会话：{session_name}"
        # 删除的是当前正在使用的会话
        if current_session == session_name:
            result["current_session_cleared"] = True
        # 同步清理数据库中的会话（异步）
        _sync_delete_from_db(session_name)
        # 同步清理该会话的向量记忆，避免孤儿数据
        try:
            from backend.agent import memory_db
            memory_db.clear_session(session_name)
        except Exception:
            pass  # 向量记忆清理失败不影响会话删除
    except Exception as e:
        result["msg"] = f"删除失败：{e}"

    return result


def create_new_conversation(current_session: str, nick_name: str, character: str, message_history: list, user_id: str = "") -> dict:
    """
    新建会话：保存当前内容并清空，空白则仅清空不生成文件
    返回：{"ok": bool, "msg": str, "saved": bool, "file_name": str}
    """
    result = {"ok": True, "msg": "", "saved": False, "file_name": ""}
    has_content = bool(message_history or nick_name.strip() or character.strip())

    # 无内容，直接清空，不生成文件
    if not has_content:
        result["msg"] = "当前无内容，已清空临时对话"
        return result

    # 有内容，保存文件
    session_data = build_session_data(nick_name, character, message_history)
    d = _user_dir(user_id)
    os.makedirs(d, exist_ok=True)
    file_path = ""

    if current_session:
        file_path = _session_path(current_session, user_id)
        result["file_name"] = current_session
    else:
        base_name = session_data["nick_name"] or DEFAULT_SESSION_NAME
        file_path = _session_path(f"{base_name}.json", user_id)
        counter = 1
        while os.path.exists(file_path):
            file_path = _session_path(f"{base_name}({counter}).json", user_id)
            counter += 1
        result["file_name"] = os.path.basename(file_path)

    save_res = save_session(file_path, session_data)
    if not save_res["ok"]:
        result["ok"] = False
        result["msg"] = save_res["msg"]
        return result

    result["saved"] = True
    result["msg"] = "会话保存成功，开启全新对话"
    return result
