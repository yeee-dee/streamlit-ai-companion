import os
import json
import streamlit as st

SESSION_DIR = "session"


def build_session_data():
    return {
        "nick_name": st.session_state.nick_name.strip(),
        "character": st.session_state.character.strip(),
        "message_history": st.session_state.message_history
    }


def save_session(file_path, session_data):
    os.makedirs(SESSION_DIR, exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(session_data, f, ensure_ascii=False, indent=2)


def auto_save_current_session():
    if not st.session_state.current_session:
        return
    path = os.path.join(SESSION_DIR, st.session_state.current_session)
    save_session(path, build_session_data())


def history_conversation():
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
                if "nick_name" in tmp and "character" in tmp and "message_history" in tmp:
                    json_files.append((fname, os.path.getmtime(full_path)))
            except Exception:
                continue
    json_files.sort(key=lambda x: x[1], reverse=True)
    session_list = [item[0] for item in json_files]
    return session_list


def load_session(session_name):
    save_tip = ""
    if st.session_state.current_session:
        auto_save_current_session()
        save_tip = "已保存当前对话，"

    path = os.path.join(SESSION_DIR, session_name)
    try:
        if not os.path.exists(path):
            st.toast(f"{save_tip}目标会话文件不存在", icon="⚠️", duration=3000)
            return

        with open(path, "r", encoding="utf-8") as f:
            session_data = json.load(f)

        st.session_state.message_history = session_data["message_history"]
        st.session_state.nick_name = session_data["nick_name"]
        st.session_state.character = session_data["character"]
        st.session_state.current_session = session_name
        st.toast(f"{save_tip}成功加载会话：{session_name}", icon="✅", duration=3000)

    except json.JSONDecodeError:
        st.toast("会话文件损坏，JSON格式错误，无法加载", icon="❌", duration=3000)
    except Exception as e:
        st.toast(f"加载会话失败：{e}", icon="❌", duration=3000)


def delete_session(session_name):
    path = os.path.join(SESSION_DIR, session_name)
    if os.path.exists(path):
        os.remove(path)
        st.toast(f"已删除会话：{session_name}", icon="✅", duration=3000)
    if st.session_state.current_session == session_name:
        st.session_state.current_session = None
    st.session_state.delete_panel_map.pop(session_name, None)


def cancel_delete(session_name):
    st.session_state.delete_panel_map.pop(session_name, None)


def create_new_conversation():
    has_content = bool(st.session_state.message_history or st.session_state.nick_name.strip() or st.session_state.character.strip())
    if not has_content:
        st.session_state.message_history = []
        st.session_state.nick_name = ""
        st.session_state.character = ""
        st.session_state.current_session = None
        st.toast("当前无内容，已清空临时对话", icon="ℹ️", duration=3000)
        return

    session_data = build_session_data()
    os.makedirs(SESSION_DIR, exist_ok=True)
    file_path = ""

    if st.session_state.current_session:
        file_path = os.path.join(SESSION_DIR, st.session_state.current_session)
    else:
        base_name = session_data["nick_name"] or "未命名"
        file_path = os.path.join(SESSION_DIR, f"{base_name}.json")
        counter = 1
        while os.path.exists(file_path):
            file_path = os.path.join(SESSION_DIR, f"{base_name}({counter}).json")
            counter += 1

    save_session(file_path, session_data)
    st.toast("会话保存成功，开启全新对话", icon="✅", duration=3000)

    st.session_state.message_history = []
    st.session_state.nick_name = ""
    st.session_state.character = ""
    st.session_state.current_session = None
