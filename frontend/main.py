"""Streamlit 前端：高情商聊天助手 + 智能客服
启动方式：streamlit run frontend/main.py --server.port 8501
"""
# 启动文件——前端设置

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from config import (
    MAX_NICK_CHARS, MAX_CHARACTER_CHARS, TOAST_DURATION,
    DEFAULT_MODEL, AVAILABLE_MODELS,
)
from backend.session_manager import (
    history_conversation,
    load_session,
    delete_session,
    create_new_conversation,
    auto_save_current_session,
)
from backend.llm import chat_completion, build_system_prompt



st.set_page_config(
    page_title="高情商聊天助手",
    page_icon="😃",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ========== 会话状态初始化 ==========
if "kb_last_uploaded" not in st.session_state:
    st.session_state.kb_last_uploaded = None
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
if "enable_web_search" not in st.session_state:
    st.session_state.enable_web_search = True
if "selected_model" not in st.session_state:
    st.session_state.selected_model = DEFAULT_MODEL
if "stop_generation" not in st.session_state:
    st.session_state.stop_generation = False
if "edit_session_name" not in st.session_state:
    st.session_state.edit_session_name = None
if "session_search" not in st.session_state:
    st.session_state.session_search = ""


# ========== 懒加载辅助函数（重型模块仅在真正用到时才导入，加速首屏） ==========
def _get_rag_module():
    from backend.RAG import rag
    return rag


# 多 Agent 链路已改为 HTTP API 调用，不再需要进程内 Orchestrator


@st.cache_data(ttl=10, show_spinner=False)
def _cached_kb_documents():
    return _get_rag_module().get_kb_documents()


@st.cache_data(ttl=10, show_spinner=False)
def _cached_kb_stats():
    return _get_rag_module().get_kb_stats()


def _invalidate_kb_cache():
    _cached_kb_documents.clear()
    _cached_kb_stats.clear()


# ========== UI回调函数 ==========
def on_load_session(session_name: str):
    result = load_session(
        session_name=session_name,
        current_session=st.session_state.current_session,
        nick_name=st.session_state.nick_name,
        character=st.session_state.character,
        message_history=st.session_state.message_history,
        user_id="streamlit",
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
    result = delete_session(
        session_name=session_name,
        current_session=st.session_state.current_session,
        user_id="streamlit",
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
    st.session_state.delete_panel_map.pop(session_name, None)


def on_open_delete_panel(session_name: str):
    st.session_state.delete_panel_map.clear()
    st.session_state.delete_panel_map[session_name] = True


def on_rename_session(old_name: str):
    """开始重命名"""
    st.session_state.edit_session_name = old_name


def on_save_rename(old_name: str, new_name: str):
    """保存重命名"""
    import os
    from config import SESSION_DIR
    old_path = os.path.join(SESSION_DIR, old_name)
    new_path = os.path.join(SESSION_DIR, new_name)
    if not new_name.endswith(".json"):
        new_name += ".json"
        new_path = os.path.join(SESSION_DIR, new_name)
    if old_name != new_name and os.path.exists(old_path):
        os.rename(old_path, new_path)
    st.session_state.edit_session_name = None
    if st.session_state.current_session == old_name:
        st.session_state.current_session = new_name
    st.rerun()


def on_cancel_rename():
    st.session_state.edit_session_name = None


def on_create_new_conversation():
    result = create_new_conversation(
        current_session=st.session_state.current_session,
        nick_name=st.session_state.nick_name,
        character=st.session_state.character,
        message_history=st.session_state.message_history,
        user_id="streamlit",
    )
    if result["ok"]:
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
    if uploaded_file is None:
        return
    content = uploaded_file.read().decode("utf-8")
    result = _get_rag_module().ingest_file(uploaded_file.name, content)
    st.session_state.kb_last_uploaded = f"{uploaded_file.name}_{uploaded_file.size}"
    _invalidate_kb_cache()
    if result["ok"]:
        st.toast(result["msg"], icon="📚", duration=TOAST_DURATION)
    else:
        st.toast(result["msg"], icon="❌", duration=TOAST_DURATION)
    st.rerun()


def on_delete_document(source: str):
    result = _get_rag_module().delete_document(source)
    _invalidate_kb_cache()
    st.toast(result["msg"], icon="✅" if result["ok"] else "❌", duration=TOAST_DURATION)


def on_clear_knowledge_base():
    result = _get_rag_module().clear_knowledge_base()
    _invalidate_kb_cache()
    st.toast(result["msg"], icon="✅" if result["ok"] else "❌", duration=TOAST_DURATION)


# # ========== 顶部状态栏 ==========
# if st.session_state.current_session:
#     st.info(f"📌 当前会话：**{st.session_state.current_session}**（自动实时保存）")
# else:
#     st.info("💡 当前为临时对话，AI 回复会自动保存为会话文件")

# ========== 侧边栏控制面板（expander 分组） ==========
with st.sidebar:
    st.title("控制面板")

    # ---- 角色设置 ----
    with st.expander("🎭 角色设置", expanded=False):
        st.text_area(
            "AI 扮演角色",
            placeholder="如：一位温柔贴心的客服",
            key="nick_name",
            max_chars=MAX_NICK_CHARS,
            height=80,
        )
        st.text_area(
            "对方身份",
            placeholder="如：客户",
            key="character",
            max_chars=MAX_CHARACTER_CHARS,
            height=80,
        )

    # ---- 模型与工具 ----
    with st.expander("⚙️ 模型与工具", expanded=False):
        _model_index = AVAILABLE_MODELS.index(st.session_state.selected_model) \
            if st.session_state.selected_model in AVAILABLE_MODELS else 0
        st.selectbox(
            "调用的大模型",
            options=AVAILABLE_MODELS,
            index=_model_index,
            key="selected_model",
            help="provider:model",
        )
        st.checkbox(
            "启用工具（Agent）",
            value=st.session_state.enable_tools,
            key="enable_tools",
            help="开启后 AI 可自主调用时间/计算器/天气/知识库/联网搜索",
        )
        st.checkbox(
            "允许联网搜索",
            value=st.session_state.enable_web_search,
            key="enable_web_search",
            help="知识库无法覆盖时联网补充实时信息",
        )

    # ---- 会话管理 ----
    with st.expander("💬 会话管理", expanded=True):
        # 搜索框
        st.text_input(
            "搜索会话",
            placeholder="输入关键词过滤...",
            key="session_search",
            label_visibility="collapsed",
        )
        session_list = history_conversation(user_id="streamlit")
        # 过滤
        _search = st.session_state.session_search.strip()
        if _search:
            session_list = [n for n in session_list if _search.lower() in n.lower()]

        if not session_list:
            st.info("暂无匹配的会话")
        else:
            for session_name in session_list:
                # 重命名模式
                if st.session_state.edit_session_name == session_name:
                    _new_name = st.text_input(
                        "新名称", value=session_name.replace(".json", ""),
                        key=f"rename_input_{session_name}",
                        label_visibility="collapsed",
                    )
                    c1, c2 = st.columns(2)
                    with c1:
                        st.button("保存", key=f"save_rename_{session_name}",
                                  on_click=on_save_rename,
                                  args=(session_name, _new_name))
                    with c2:
                        st.button("取消", key=f"cancel_rename_{session_name}",
                                  on_click=on_cancel_rename)
                else:
                    col1, col2, col3 = st.columns([4, 1, 1])
                    with col1:
                        st.button(
                            session_name,
                            use_container_width=True,
                            on_click=on_load_session,
                            args=(session_name,),
                            key=f"load_{session_name}",
                        )
                    with col2:
                        st.button(
                            "✏️",
                            use_container_width=True,
                            on_click=on_rename_session,
                            args=(session_name,),
                            key=f"edit_{session_name}",
                            help="重命名",
                        )
                    with col3:
                        st.button(
                            "🗑️",
                            use_container_width=True,
                            on_click=on_open_delete_panel,
                            args=(session_name,),
                            key=f"cross_{session_name}",
                        )
                # 删除确认
                if st.session_state.delete_panel_map.get(session_name, False):
                    st.warning(f"删除 {session_name} 不可恢复")
                    b1, b2 = st.columns(2)
                    with b1:
                        st.button("确认删除", type="primary",
                                  on_click=on_delete_session,
                                  args=(session_name,),
                                  key=f"yes_{session_name}")
                    with b2:
                        st.button("取消",
                                  on_click=on_cancel_delete,
                                  args=(session_name,),
                                  key=f"no_{session_name}")
        st.button("➕ 新建会话", use_container_width=True, type="primary",
                  on_click=on_create_new_conversation)

    # ---- 知识库 ----
    with st.expander("📚 知识库", expanded=False):
        try:
            kb = _cached_kb_stats()
            st.caption(f"当前知识块：{kb['total_chunks']} 条")
        except Exception:
            st.caption("知识库未就绪")

        try:
            docs = _cached_kb_documents()
            if docs:
                st.markdown("**已上传文档**")
                for doc in docs:
                    c1, c2 = st.columns([4, 1])
                    with c1:
                        st.caption(f"📄 {doc['source']}（{doc['count']}块）")
                    with c2:
                        st.button("❌", key=f"del_{doc['source']}",
                                  on_click=on_delete_document,
                                  args=(doc["source"],))
                if st.button("🗑️ 清空知识库", use_container_width=True):
                    on_clear_knowledge_base()
        except Exception:
            st.caption("文档列表加载失败")

        try:
            if docs:
                all_sources = [doc["source"] for doc in docs]
                st.markdown("**检索范围**")
                st.multiselect(
                    "选择要检索的文档（留空检索全部）",
                    options=all_sources,
                    default=all_sources,
                    key="kb_search_sources",
                    help="只检索选中的文档",
                )
        except Exception:
            pass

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


# ========== 空状态引导 ==========
if not st.session_state.message_history:
    st.markdown("""
    ### 👋 欢迎使用高情商聊天助手

    我可以帮你：
    - 💬 **日常聊天**：陪你聊天、倾听你的故事
    - 📦 **查订单**：输入订单号（如 DD20260801001）查询物流状态
    - 📚 **知识问答**：上传资料后，基于资料准确回答
    - 🌤️ **实时查询**：查天气、算时间、做计算

    在侧边栏设置角色，开始聊天吧！
    """)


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
        st.session_state.stop_generation = False
        with st.chat_message("user"):
            st.markdown(user_input)
        st.session_state.message_history.append({"role": "user", "content": user_input})

        system_prompt = build_system_prompt(
            st.session_state.nick_name,
            st.session_state.character
        )

        search_sources = st.session_state.get("kb_search_sources", [])
        if search_sources:
            source_list = "、".join(search_sources)
            system_prompt += (
                "\n\n【当前知识库可用文档】\n"
                f"用户当前启用了以下文档供检索：{source_list}。"
                "调用 search_knowledge_base 时，优先只在上述文档范围内检索；"
                "如果检索到来源不属于上述文档，忽略之。"
            )
        elif st.session_state.get("kb_search_sources", None) == []:
            pass

        RECENT_TURNS = 8
        history = st.session_state.message_history
        recent = history[-(RECENT_TURNS * 2):] if len(history) > RECENT_TURNS * 2 else history
        messages = [{"role": "system", "content": system_prompt}] + recent

        try:
            use_tools = st.session_state.enable_tools
            with st.chat_message("assistant"):
                full_response = ""
                response_placeholder = st.empty()

                if use_tools:
                    import requests, json as _json
                    session_id = st.session_state.current_session or "__temporary__"
                    with st.status("🤔 AI 正在思考...", expanded=False) as status:
                        try:
                            resp = requests.post(
                                "http://localhost:8000/api/chat/stream",
                                json={
                                    "message": user_input,
                                    "nick_name": st.session_state.nick_name,
                                    "character": st.session_state.character,
                                    "history": recent,
                                    "session_id": session_id,
                                },
                                stream=True,
                                timeout=120,
                            )
                            for line in resp.iter_lines(decode_unicode=True):
                                if st.session_state.stop_generation:
                                    status.update(label="已停止", state="error", expanded=False)
                                    break
                                if line and line.startswith("data: "):
                                    data = line[6:]
                                    if data == "[DONE]":
                                        break
                                    try:
                                        token = _json.loads(data).get("token", "")
                                        full_response += token
                                        response_placeholder.markdown(full_response)
                                    except Exception:
                                        pass
                        except Exception as e:
                            status.update(label=f"请求失败: {e}", state="error", expanded=False)
                            full_response = f"API 请求失败：{e}"
                else:
                    with st.status("🤔 AI 正在思考...", expanded=False) as status:
                        response = chat_completion(
                            messages, model=st.session_state.selected_model
                        )
                        for chunk in response:
                            if st.session_state.stop_generation:
                                status.update(label="已停止", state="error", expanded=False)
                                break
                            if chunk.choices[0].delta.content is not None:
                                full_response += chunk.choices[0].delta.content
                                response_placeholder.markdown(full_response)

            st.session_state.message_history.append({"role": "assistant", "content": full_response})
            save_result = auto_save_current_session(
                current_session=st.session_state.current_session,
                nick_name=st.session_state.nick_name,
                character=st.session_state.character,
                message_history=st.session_state.message_history,
                user_id="streamlit",
            )
            if save_result["new_session_name"] != st.session_state.current_session:
                st.session_state.current_session = save_result["new_session_name"]
                st.rerun()

        except Exception as e:
            st.toast(f"AI接口调用失败：{e}", icon="❌", duration=TOAST_DURATION)
