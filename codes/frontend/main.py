# 启动文件——前端设置

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from config import MAX_NICK_CHARS, MAX_CHARACTER_CHARS, TOAST_DURATION
from backend.session_manager import (
    history_conversation,
    load_session,
    delete_session,
    create_new_conversation,
    auto_save_current_session,
)
from backend.llm._init_ import chat_completion, build_system_prompt
from backend.llm.agent_tools import chat_with_tools_stream
from backend.RAG.rag import ingest_file, build_rag_context, get_kb_stats



st.set_page_config(
    page_title="高情商聊天助手",
    page_icon="😃",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("高情商聊天助手")
st.logo("😃")

if "kb_last_uploaded" not in st.session_state:
    st.session_state.kb_last_uploaded = None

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
if "enable_tools" not in st.session_state:
    st.session_state.enable_tools = True


# ========== UI回调函数（状态更新全部集中在这里）==========
def on_load_session(session_name: str):
    """加载会话回调"""
    result = load_session(
        session_name=session_name,
        current_session=st.session_state.current_session,
        nick_name=st.session_state.nick_name,
        character=st.session_state.character,
        message_history=st.session_state.message_history
    )
    if result["ok"]:
        data = result["data"]
        st.session_state.message_history = data["message_history"]
        st.session_state.nick_name = data["nick_name"]
        st.session_state.character = data["character"]
        st.session_state.current_session = data["current_session"]
        st.toast(result["msg"], icon="✅", duration=TOAST_DURATION)
    else:
        st.toast(result["msg"], icon="❌", duration=TOAST_DURATION)


def on_delete_session(session_name: str):
    """删除会话回调"""
    result = delete_session(
        session_name=session_name,
        current_session=st.session_state.current_session
    )
    if result["ok"]:
        st.session_state.delete_panel_map.pop(session_name, None)
        if result["current_session_cleared"]:
            st.session_state.current_session = None
            st.session_state.message_history = []
            st.session_state.nick_name = ""
            st.session_state.character = ""
        st.toast(result["msg"], icon="✅", duration=TOAST_DURATION)
    else:
        st.toast(result["msg"], icon="❌", duration=TOAST_DURATION)


def on_cancel_delete(session_name: str):
    """取消删除回调"""
    st.session_state.delete_panel_map.pop(session_name, None)


def on_open_delete_panel(session_name: str):
    """打开删除确认面板"""
    st.session_state.delete_panel_map.clear()
    st.session_state.delete_panel_map[session_name] = True


def on_create_new_conversation():
    """新建会话回调"""
    result = create_new_conversation(
        current_session=st.session_state.current_session,
        nick_name=st.session_state.nick_name,
        character=st.session_state.character,
        message_history=st.session_state.message_history
    )
    if result["ok"]:
        # 清空所有会话状态
        st.session_state.message_history = []
        st.session_state.nick_name = ""
        st.session_state.character = ""
        st.session_state.current_session = None
        if result["saved"]:
            st.toast(result["msg"], icon="✅", duration=TOAST_DURATION)
        else:
            st.toast(result["msg"], icon="ℹ️", duration=TOAST_DURATION)
    else:
        st.toast(result["msg"], icon="❌", duration=TOAST_DURATION)

def on_upload_knowledge_base(uploaded_file):
    """知识库上传回调"""
    if uploaded_file is None:
        return
    content = uploaded_file.read().decode("utf-8")
    result = ingest_file(uploaded_file.name, content)
    if result["ok"]:
        st.toast(result["msg"], icon="📚", duration=TOAST_DURATION)
    else:
        st.toast(result["msg"], icon="❌", duration=TOAST_DURATION)


# # ========== 顶部常驻状态栏 ==========
# if st.session_state.current_session:
#     st.toast(f"✅ 当前会话：{st.session_state.current_session}（聊天自动实时保存）",duration=TOAST_DURATION)
# else:
#     st.toast("💡 当前为临时对话，AI回复会自动生成会话文件保存；也可手动点侧边「新建会话」",duration=TOAST_DURATION)

# ========== 侧边栏控制面板 ==========
with st.sidebar:
    st.title("控制面板")
    st.text_area(
        "AI扮演角色",
        placeholder="请输入身份信息",
        key="nick_name",
        max_chars=MAX_NICK_CHARS,
        height=120
    )
    st.text_area(
        "对方身份",
        placeholder="请输入对方身份",
        key="character",
        max_chars=MAX_CHARACTER_CHARS,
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
                    on_click=on_load_session,
                    args=(session_name,),
                    key=f"load_{session_name}"
                )
            with col2:
                st.button(
                    "❌",
                    use_container_width=True,
                    on_click=on_open_delete_panel,
                    args=(session_name,),
                    key=f"cross_{session_name}"
                )
            # 删除确认面板
            if st.session_state.delete_panel_map.get(session_name, False):
                st.warning(f"删除 {session_name} 不可恢复")
                b1, b2 = st.columns(2)
                with b1:
                    st.button(
                        "确认删除",
                        type="primary",
                        on_click=on_delete_session,
                        args=(session_name,),
                        key=f"yes_{session_name}"
                    )
                    # st.rerun()
                with b2:
                    st.button(
                        "取消",
                        on_click=on_cancel_delete,
                        args=(session_name,),
                        key=f"no_{session_name}"
                    )

    st.divider()
    st.button(
        "新建会话",
        use_container_width=True,
        type="primary",
        on_click=on_create_new_conversation
    )

    st.divider()
    st.subheader("知识库")
    try:
        kb = get_kb_stats()
        st.caption(f"当前知识块：{kb['total_chunks']} 条")
    except Exception:
        st.caption("知识库未就绪")

    uploaded = st.file_uploader(
        "上传参考资料",
        type=["txt", "md", "csv"],
        accept_multiple_files=False,
        key="kb_uploader",
    )
    if uploaded:
        file_key = f"{uploaded.name}_{uploaded.size}"
        if st.session_state.get("kb_last_uploaded") != file_key:
            on_upload_knowledge_base(uploaded)
            st.session_state.kb_last_uploaded = file_key

# ========== 渲染聊天历史记录 ==========
for msg in st.session_state.message_history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ========== 聊天交互逻辑 ==========
prompt = st.chat_input("请输入文本...")
if prompt:
    user_input = prompt.strip()
    if not user_input:
        st.toast("不能发送空内容", icon="⚠️", duration=TOAST_DURATION)
    else:
        with st.chat_message("user"):
            st.markdown(user_input)
        st.session_state.message_history.append({"role": "user", "content": user_input})

        system_prompt = build_system_prompt(
            st.session_state.nick_name,
            st.session_state.character
        )
        # RAG：检索增强
        rag_context = build_rag_context(user_input)
        if rag_context:
            system_prompt += rag_context

        messages = [{"role": "system", "content": system_prompt}] + st.session_state.message_history

        try:
            use_tools = st.session_state.enable_tools
            with st.chat_message("assistant"):
                full_response = ""
                response_placeholder = st.empty()

                if use_tools:
                    # 工具模式 + 流式输出
                    for token in chat_with_tools_stream(messages):
                        full_response += token
                        response_placeholder.markdown(full_response)
                else:
                    # 普通流式模式
                    response = chat_completion(messages)
                    for chunk in response:
                        if chunk.choices[0].delta.content is not None:
                            full_response += chunk.choices[0].delta.content
                            response_placeholder.markdown(full_response)

            st.session_state.message_history.append({"role": "assistant", "content": full_response})
            # AI回复完成自动保存绑定会话
            save_result = auto_save_current_session(
                current_session=st.session_state.current_session,
                nick_name=st.session_state.nick_name,
                character=st.session_state.character,
                message_history=st.session_state.message_history
            )
            if save_result["new_session_name"] != st.session_state.current_session:
                st.session_state.current_session = save_result["new_session_name"]
                st.rerun()

        except Exception as e:
            st.toast(f"AI接口调用失败：{e}", icon="❌", duration=TOAST_DURATION)