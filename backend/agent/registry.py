"""Agent 状态注册表：内存缓存 + 落库（支持水平扩容），替换全局单例"""

from backend.agent.state import AgentState
from backend.agent.tool_spec import ToolRegistry
from backend.db.engine import get_session_local
from backend.db.repo import AgentStateRepo
from backend.observability import logger


class AgentStateRegistry:
    """每会话状态注册表：优先内存缓存，未命中则从 DB 加载"""

    def __init__(self, repo_factory=None, persist: bool = True):
        self._cache: dict[str, AgentState] = {}
        self._persist = persist
        # repo_factory: () -> AgentStateRepo；默认走 get_session_local
        self._repo_factory = repo_factory or (lambda: AgentStateRepo(get_session_local()()))

    def get_or_create(self, session_id: str) -> AgentState:
        state = self._cache.get(session_id)
        if state is None:
            state = self._load(session_id) or AgentState(session_id)
            self._cache[session_id] = state
        return state

    def _load(self, session_id: str) -> AgentState | None:
        try:
            repo = self._repo_factory()
            data = repo.load(session_id)
            if data:
                logger.info("agent_state_loaded", session_id=session_id)
                return AgentState.from_json(session_id, data)
        except Exception as e:
            logger.warning("agent_state_load_error", session_id=session_id, error=str(e))
        return None

    def save(self, session_id: str, state: AgentState):
        if not self._persist:
            return
        try:
            repo = self._repo_factory()
            repo.save(session_id, state.to_json())
            # commit
            self._commit(repo)
        except Exception as e:
            logger.warning("agent_state_save_error", session_id=session_id, error=str(e))

    def _commit(self, repo):
        # repo 内部持有了 session，这里关闭并提交
        session = getattr(repo, "session", None)
        if session is not None:
            try:
                session.commit()
                session.close()
            except Exception:
                try:
                    session.rollback()
                    session.close()
                except Exception:
                    pass

    def drop(self, session_id: str):
        self._cache.pop(session_id, None)
        if self._persist:
            try:
                repo = self._repo_factory()
                repo.delete(session_id)
                self._commit(repo)
            except Exception as e:
                logger.warning("agent_state_delete_error", session_id=session_id, error=str(e))

    def clear_cache(self):
        self._cache.clear()
