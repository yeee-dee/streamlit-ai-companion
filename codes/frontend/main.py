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
from backend.llm import chat_completion, build_system_prompt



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
if "enable_web_search" not in st.session_state:
    st.session_state.enable_web_search = True


# ========== 懒加载辅助函数（重型模块仅在真正用到时才导入，加速首屏） ==========
def _get_rag_module():
    from backend.RAG import rag  # 懒加载：避免首屏加载 chromadb
    return rag


def _get_agent_tools():
    from backend.llm import agent_tools  # 懒加载：避免首屏加载 ddgs
    return agent_tools


@st.cache_data(ttl=10, show_spinner=False)
def _cached_kb_documents():
    """缓存知识库文档列表，避免每次 rerun 全量查询 ChromaDB"""
    return _get_rag_module().get_kb_documents()


@st.cache_data(ttl=10, show_spinner=False)
def _cached_kb_stats():
    """缓存知识库统计，避免每次 rerun 全量查询 ChromaDB"""
    return _get_rag_module().get_kb_stats()


def _invalidate_kb_cache():
    """知识库数据变更后手动清空缓存"""
    _cached_kb_documents.clear()
    _cached_kb_stats.clear()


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
    result = _get_rag_module().ingest_file(uploaded_file.name, content)
    # 先记录已上传标记，避免重复触发
    st.session_state.kb_last_uploaded = f"{uploaded_file.name}_{uploaded_file.size}"
    _invalidate_kb_cache()
    if result["ok"]:
        st.toast(result["msg"], icon="📚", duration=TOAST_DURATION)
    else:
        st.toast(result["msg"], icon="❌", duration=TOAST_DURATION)
    # 重新执行脚本，让侧边栏文档列表在入库后刷新
    st.rerun()


def on_delete_document(source: str):
    """删除单个文档回调"""
    result = _get_rag_module().delete_document(source)
    _invalidate_kb_cache()
    st.toast(result["msg"], icon="✅" if result["ok"] else "❌", duration=TOAST_DURATION)


def on_clear_knowledge_base():
    """清空整个知识库回调"""
    result = _get_rag_module().clear_knowledge_base()
    _invalidate_kb_cache()
    st.toast(result["msg"], icon="✅" if result["ok"] else "❌", duration=TOAST_DURATION)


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
        kb = _cached_kb_stats()
        st.caption(f"当前知识块：{kb['total_chunks']} 条")
    except Exception:
        st.caption("知识库未就绪")

    # 已上传文档列表（方案4：只查询一次，结果复用于上方列表和下方检索范围）
    try:
        docs = _cached_kb_documents()
        if docs:
            st.markdown("**已上传文档**")
            for doc in docs:
                c1, c2 = st.columns([4, 1])
                with c1:
                    st.caption(f"📄 {doc['source']}（{doc['count']}块）")
                with c2:
                    st.button(
                        "❌",
                        key=f"del_{doc['source']}",
                        on_click=on_delete_document,
                        args=(doc["source"],),
                    )
            if st.button("🗑️ 清空知识库", use_container_width=True):
                on_clear_knowledge_base()
    except Exception:
        st.caption("文档列表加载失败")

    # 检索范围选择（多知识库隔离：可选只检索某文档）
    try:
        if docs:
            all_sources = [doc["source"] for doc in docs]
            st.markdown("**检索范围**")
            st.multiselect(
                "选择要检索的文档（留空检索全部）",
                options=all_sources,
                default=all_sources,
                key="kb_search_sources",
                help="只检索选中的文档；不选则检索全部",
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

# ========== 渲染聊天历史记录 ==========
for msg in st.session_state.message_history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ========== 聊天交互逻辑 ==========
# 联网搜索开关：用 fixed 定位固定在输入框上方，始终贴近底部
st.markdown("""
<style>
/* 将开关固定在页面底部、chat_input 上方 */
div[data-testid="stCheckbox"] {
    position: fixed;
    bottom: 104px;
    right: 16px;
    z-index: 999;
    background: var(--background-color);
    padding: 4px 10px;
    border-radius: 8px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.15);
    border: 1px solid var(--border-color, rgba(128,128,128,0.25));
}
div[data-testid="stCheckbox"] label p {
    color: var(--text-color, inherit);
}
</style>
""", unsafe_allow_html=True)

st.checkbox(
    "允许联网搜索",
    value=st.session_state.enable_web_search,
    key="enable_web_search",
    help="开启后，当知识库无法覆盖问题时，Agent 可联网搜索实时信息",
)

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

        # 注入检索范围：告知 Agent 当前启用/可检索的文档（多知识库隔离）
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
            # 用户清空了选择（不选=检索全部），不加限制
            pass

        messages = [{"role": "system", "content": system_prompt}] + st.session_state.message_history

        try:
            use_tools = st.session_state.enable_tools
            with st.chat_message("assistant"):
                full_response = ""
                response_placeholder = st.empty()

                if use_tools:
                    # 工具模式 + 流式输出（懒加载 agent_tools）
                    for token in _get_agent_tools().chat_with_tools_stream(
                        messages,
                        enable_web_search=st.session_state.enable_web_search,
                    ):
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