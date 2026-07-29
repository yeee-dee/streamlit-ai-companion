# 会话文件管理

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
from config import SESSION_DIR, DEFAULT_SESSION_NAME


def build_session_data(nick_name: str, character: str, message_history: list) -> dict:
    """组装会话数据字典"""
    return {
        "nick_name": nick_name.strip(),
        "character": character.strip(),
        "message_history": message_history
    }


def save_session(file_path: str, session_data: dict) -> dict:
    """
    写入会话json文件
    返回：{"ok": bool, "msg": str}
    """
    result = {"ok": False, "msg": ""}
    try:
        os.makedirs(SESSION_DIR, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(session_data, f, ensure_ascii=False, indent=2)
        result["ok"] = True
        result["msg"] = "保存成功"
    except Exception as e:
        result["msg"] = f"保存失败：{e}"
    return result


def auto_save_current_session(current_session: str, nick_name: str, character: str, message_history: list) -> dict:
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
        path = os.path.join(SESSION_DIR, current_session)
        save_res = save_session(path, session_data)
        result["ok"] = save_res["ok"]
        result["msg"] = save_res["msg"]
    else:
        base_name = session_data["nick_name"] or DEFAULT_SESSION_NAME
        file_name = f"{base_name}.json"
        counter = 1
        full_path = os.path.join(SESSION_DIR, file_name)
        while os.path.exists(full_path):
            file_name = f"{base_name}({counter}).json"
            full_path = os.path.join(SESSION_DIR, file_name)
            counter += 1
        save_res = save_session(full_path, session_data)
        result["ok"] = save_res["ok"]
        result["msg"] = save_res["msg"]
        result["new_session_name"] = file_name
    return result

def history_conversation() -> list:
    """
    获取会话列表，按文件修改时间倒序排序
    返回：会话文件名列表
    """
    session_list = []
    if not os.path.exists(SESSION_DIR):
        return session_list

    file_list = os.listdir(SESSION_DIR)
    json_files = []
    for fname in file_list:
        if fname.endswith(".json"):
            full_path = os.path.join(SESSION_DIR, fname)
            try:
                with open(full_path, "r", encoding="utf-8") as f:
                    tmp = json.load(f)
                # 校验必填字段存在即可，允许消息为空、性格为空
                if "nick_name" in tmp and "character" in tmp and "message_history" in tmp:
                    json_files.append((fname, os.path.getmtime(full_path)))
            except Exception:
                continue
    # 按修改时间倒序，最新在前
    json_files.sort(key=lambda x: x[1], reverse=True)
    session_list = [item[0] for item in json_files]
    return session_list


def load_session(session_name: str, current_session: str, nick_name: str, character: str, message_history: list) -> dict:
    """
    加载会话
    返回：{"ok": bool, "msg": str, "data": {nick_name, character, message_history}}
    """
    result = {"ok": False, "msg": "", "data": None}
    save_tip = ""

    # 切换前自动保存正在使用的会话
    if current_session:
        save_res = auto_save_current_session(current_session, nick_name, character, message_history)
        if save_res["ok"]:
            save_tip = "已保存当前对话，"

    path = os.path.join(SESSION_DIR, session_name)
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


def delete_session(session_name: str, current_session: str) -> dict:
    """
    删除会话文件
    返回：{"ok": bool, "msg": str, "current_session_cleared": bool}
    """
    result = {"ok": False, "msg": "", "current_session_cleared": False}
    path = os.path.join(SESSION_DIR, session_name)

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
    except Exception as e:
        result["msg"] = f"删除失败：{e}"

    return result


def create_new_conversation(current_session: str, nick_name: str, character: str, message_history: list) -> dict:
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
    os.makedirs(SESSION_DIR, exist_ok=True)
    file_path = ""

    if current_session:
        # 有绑定旧会话直接覆盖
        file_path = os.path.join(SESSION_DIR, current_session)
        result["file_name"] = current_session
    else:
        # 全新会话自动编号防重名
        base_name = session_data["nick_name"] or DEFAULT_SESSION_NAME
        file_path = os.path.join(SESSION_DIR, f"{base_name}.json")
        counter = 1
        while os.path.exists(file_path):
            file_path = os.path.join(SESSION_DIR, f"{base_name}({counter}).json")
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

# def uploader_file(file):
#