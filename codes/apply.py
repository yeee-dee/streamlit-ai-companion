import streamlit as st
from session_manager import (
    auto_save_current_session,
    history_conversation,
    load_session,
    delete_session,
    cancel_delete,
    create_new_conversation,
)
from agent_tools import chat_completion, build_system_prompt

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
if "delete_panel_map" not in st.session_state:
    st.session_state.delete_panel_map = {}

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
                    st.session_state.delete_panel_map.clear()
                    st.session_state.delete_panel_map[name] = True
                st.button(
                    "❌",
                    use_container_width=True,
                    on_click=open_del_panel,
                    args=(session_name,),
                    key=f"cross_{session_name}"
                )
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

        system_prompt = build_system_prompt()
        messages = [{"role": "system", "content": system_prompt}] + st.session_state.message_history

        try:
            response = chat_completion(messages)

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
