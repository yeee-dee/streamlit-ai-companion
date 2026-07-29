import streamlit as st
import os
import json
from openai import OpenAI

# 全局路径常量
SESSION_DIR = "session"

client = OpenAI(
    api_key=os.environ.get('DEEPSEEK_API_KEY'),
    base_url="https://api.deepseek.com"
)

st.set_page_config(
    page_title="AI智能伴侣",
    page_icon="😃",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("AI智能伴侣")
st.logo("😃")

# ========== 会话状态初始化 ==========
if "message_history" not in st.session_state:
    st.session_state.message_history = []
if "nick_name" not in st.session_state:
    st.session_state.nick_name = ""
if "character" not in st.session_state:
    st.session_state.character = ""
if "current_session" not in st.session_state:
    st.session_state.current_session = None
# 新增：删除弹窗状态统一管理，防止残留
if "delete_panel_map" not in st.session_state:
    st.session_state.delete_panel_map = {}

# ========== 公共工具函数 ==========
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

# ========== 会话操作函数 ==========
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
    # 删除完毕强制清空弹窗标记，杜绝残留
    st.session_state.delete_panel_map.pop(session_name, None)

def cancel_delete(session_name):
    # 取消直接清空标记，彻底关闭面板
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

# ========== 顶部常驻状态栏 ==========
if st.session_state.current_session:
    st.info(f"✅ 当前会话：{st.session_state.current_session}（聊天自动实时保存）")
else:
    st.info("💡 当前为临时对话，聊天不会自动保存，需要点击侧边「新建会话」存档")

# ========== 侧边栏控制面板 ==========
with st.sidebar:
    st.title("控制面板")
    st.text_input(
        "昵称",
        placeholder="请输入昵称",
        key="nick_name",
        max_chars=30
    )
    st.text_area(
        "性格设定",
        placeholder="请输入性格描述",
        key="character",
        max_chars=200,
        height=120
    )

    st.divider()
    st.subheader("会话历史")
    session_list = history_conversation()

    if not session_list:
        st.info("暂无可用历史会话")
    else:
        for session_name in session_list:
            col1, col2 = st.columns([4, 1])
            with col1:
                st.button(
                    session_name,
                    use_container_width=True,
                    on_click=load_session,
                    args=(session_name,),
                    key=f"load_{session_name}"
                )
            with col2:
                def open_del_panel(name):
                    # 打开前先清空所有其他弹窗，只保留当前
                    st.session_state.delete_panel_map.clear()
                    st.session_state.delete_panel_map[name] = True
                st.button(
                    "❌",
                    use_container_width=True,
                    on_click=open_del_panel,
                    args=(session_name,),
                    key=f"cross_{session_name}"
                )
            # 仅当前标记为True才展示删除确认
            if st.session_state.delete_panel_map.get(session_name, False):
                st.warning(f"删除 {session_name} 不可恢复")
                b1, b2 = st.columns(2)
                with b1:
                    st.button("确认删除", type="primary", on_click=delete_session, args=(session_name,), key=f"yes_{session_name}")
                with b2:
                    st.button("取消", on_click=cancel_delete, args=(session_name,), key=f"no_{session_name}")

    st.divider()
    st.button(
        "新建会话",
        use_container_width=True,
        type="primary",
        on_click=create_new_conversation
    )

# ========== 渲染聊天历史记录 ==========
for msg in st.session_state.message_history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ========== 聊天交互逻辑 ==========
prompt = st.chat_input("请输入文本...")
if prompt:
    user_input = prompt.strip()
    if not user_input:
        st.toast("不能发送空内容", icon="⚠️", duration=3000)
    else:
        with st.chat_message("user"):
            st.markdown(user_input)
        st.session_state.message_history.append({"role": "user", "content": user_input})

        system_prompt = f"""
            你是一个陪用户聊天的AI助手，
            你的名字叫{st.session_state.nick_name.strip()}，
            你的性格是{st.session_state.character.strip()}，
            请你使用和性格相符的语气词回答用户的问题
            """
        messages = [{"role": "system", "content": system_prompt}] + st.session_state.message_history

        try:
            response = client.chat.completions.create(
                model="deepseek-v4-pro",
                messages=messages,
                stream=True,
                reasoning_effort="high",
                extra_body={"thinking": {"type": "enabled"}}
            )

            with st.chat_message("assistant"):
                full_response = ""
                response_placeholder = st.empty()
                for chunk in response:
                    if chunk.choices[0].delta.content is not None:
                        full_response += chunk.choices[0].delta.content
                        response_placeholder.markdown(full_response)

            st.session_state.message_history.append({"role": "assistant", "content": full_response})
            auto_save_current_session()

        except Exception as e:
            st.toast(f"AI接口调用失败：{e}", icon="❌", duration=3000)