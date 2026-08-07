"""会话向量记忆：独立 ChromaDB collection，按 session_id 隔离检索历史关键信息

- 用与知识库相同的 ChromaDB 持久化客户端（复用已下载的 embedding 模型）
- 独立 collection `session_memory`，与 `knowledge_base` 完全隔离
- 每轮对话落库前分块写入；检索时仅返回当前会话相关的历史片段
- 带容量上限：超过上限自动淘汰最旧的块，避免无限膨胀
"""

import hashlib
import sys
import os

from config import RAG_DATA_DIR, RAG_CHUNK_SIZE, RAG_CHUNK_OVERLAP, RAG_TOP_K
from backend.RAG.embed import split_text

_COLLECTION_NAME = "session_memory"
# 会话记忆总量上限（块数）。超过后按写入顺序淘汰最旧的块。
SESSION_MEMORY_MAX_CHUNKS = int(os.getenv("SESSION_MEMORY_MAX_CHUNKS", "2000"))

_client = None
# 全局单调递增序号，作为写入时间戳（ChromaDB 不保证 get 顺序）
_clock = 0


def _get_client():
    """单例：ChromaDB 持久化客户端（懒加载）

    首次调用可能联网下载默认 embedding 模型（onnx all-MiniLM-L6-v2），
    下载后会缓存在本地，后续离线可用。
    """
    global _client
    if _client is None:
        import chromadb  # 懒加载
        os.makedirs(RAG_DATA_DIR, exist_ok=True)
        _client = chromadb.PersistentClient(path=RAG_DATA_DIR)
    return _client


def _collection():
    """独立会话记忆集合（与 knowledge_base 隔离）"""
    return _get_client().get_or_create_collection(_COLLECTION_NAME)


def _next_seq() -> int:
    global _clock
    _clock += 1
    return _clock


def _evict_oldest(collection, keep_under: int) -> int:
    """当集合超过上限时，按 seq 升序删除最旧块，返回删除块数"""
    total = collection.count()
    if total <= keep_under:
        return 0
    to_remove = total - keep_under
    got = collection.get(include=["metadatas"], limit=to_remove)
    ids = got.get("ids", [])
    metas = got.get("metadatas", [])
    # 按 seq 排序，删最旧的
    indexed = [(metas[i].get("seq", 0), ids[i]) for i in range(len(ids))
               if metas[i] and ids[i]]
    indexed.sort()
    victim_ids = [i for _, i in indexed[:to_remove]]
    if victim_ids:
        collection.delete(ids=victim_ids)
    return len(victim_ids)


def add_message(session_id: str, role: str, content: str) -> int:
    """把一条消息写入会话向量记忆（内部按 chunk 分块），返回写入块数。

    为避免重复写入，用稳定 id：session + role + 内容哈希。
    写入后若总量超过上限，自动淘汰最旧的块。
    """
    content = (content or "").strip()
    if not content:
        return 0
    chunks = split_text(content, chunk_size=RAG_CHUNK_SIZE, overlap=RAG_CHUNK_OVERLAP)
    if not chunks:
        return 0
    collection = _collection()
    seq = _next_seq()
    ids, docs, metas = [], [], []
    for i, chunk in enumerate(chunks):
        key = f"{session_id}_{role}_{i}_{hashlib.md5(chunk.encode('utf-8')).hexdigest()[:8]}"
        ids.append(key)
        docs.append(chunk)
        metas.append({"session_id": session_id, "role": role, "seq": seq})
    # 对已存在 id 用 upsert（幂等，重复内容不叠加）
    collection.upsert(ids=ids, documents=docs, metadatas=metas)
    _evict_oldest(collection, SESSION_MEMORY_MAX_CHUNKS)
    return len(chunks)


def query_relevant(session_id: str, query: str, n_results: int = None) -> list[str]:
    """按会话检索与该 query 最相关的历史片段，返回文本列表。

    只检索当前 session 的块（where 过滤），保证会话间隔离。
    """
    query = (query or "").strip()
    if not query:
        return []
    collection = _collection()
    if collection.count() == 0:
        return []
    n = n_results or RAG_TOP_K
    results = collection.query(
        query_texts=[query],
        n_results=n,
        where={"session_id": session_id},
    )
    docs = results["documents"][0] if results.get("documents") else []
    return [d for d in docs if d]


def clear_session(session_id: str) -> int:
    """删除某会话的全部向量记忆，返回删除块数"""
    collection = _collection()
    if collection.count() == 0:
        return 0
    # 需先取出 id 再删（ChromaDB 新版 delete 需带 where）
    got = collection.get(where={"session_id": session_id}, include=[])
    ids = got.get("ids", [])
    if ids:
        collection.delete(ids=ids)
    return len(ids)


def count(session_id: str = None) -> int:
    """块数统计；传 session_id 时统计该会话的块数，否则统计全部"""
    collection = _collection()
    if collection.count() == 0:
        return 0
    if session_id:
        return len(collection.get(where={"session_id": session_id}, include=[])["ids"])
    return collection.count()
