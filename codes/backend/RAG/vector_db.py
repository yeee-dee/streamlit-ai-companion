# 向量数据库增删改查（ChromaDB）

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import RAG_DATA_DIR

_client = None


def _get_client():
    """单例：获取 ChromaDB 持久化客户端（懒加载，首次调用才导入重模块）"""
    global _client
    if _client is None:
        import chromadb  # 懒加载：chromadb 很重，仅在真正使用知识库时加载
        os.makedirs(RAG_DATA_DIR, exist_ok=True)
        _client = chromadb.PersistentClient(path=RAG_DATA_DIR)
    return _client


def get_collection(name: str = "knowledge_base"):
    """获取或创建集合"""
    client = _get_client()
    return client.get_or_create_collection(name)


def add_texts(texts: list[str], source: str = "unknown") -> int:
    """
    写入文本块，返回写入条数
    source: 来源文件名，存入 metadata 便于溯源
    """
    collection = get_collection()
    ids = [f"{source}_{i}" for i in range(len(texts))]
    metadatas = [{"source": source} for _ in texts]
    collection.add(documents=texts, ids=ids, metadatas=metadatas)
    return len(texts)


def query_texts(query: str, n_results: int = 3) -> list[str]:
    """相似度检索，返回最相关的文本块列表"""
    collection = get_collection()
    if collection.count() == 0:
        return []
    results = collection.query(query_texts=[query], n_results=n_results)
    return results["documents"][0] if results["documents"] else []


def query_texts_by_source(query: str, source: str, n_results: int = 3) -> list[str]:
    """
    按来源文档过滤的相似度检索（多知识库隔离）
    只在该 source 对应的文档块中检索
    """
    collection = get_collection()
    if collection.count() == 0:
        return []
    results = collection.query(
        query_texts=[query],
        n_results=n_results,
        where={"source": source},
    )
    return results["documents"][0] if results["documents"] else []


def delete_by_source(source: str) -> None:
    """按来源文件名删除所有相关块"""
    collection = get_collection()
    collection.delete(where={"source": source})


def list_sources() -> list[dict]:
    """
    列出知识库中所有文档来源及块数
    返回 [{source: str, count: int}, ...]，按块数降序
    """
    collection = get_collection()
    if collection.count() == 0:
        return []
    # 用 where_document 无法直接聚合，这里按 metadata 的 source 分组统计
    all_meta = collection.get(include=["metadatas"])["metadatas"]
    counter: dict[str, int] = {}
    for meta in all_meta:
        src = (meta or {}).get("source", "unknown")
        counter[src] = counter.get(src, 0) + 1
    return [{"source": src, "count": cnt} for src, cnt in
            sorted(counter.items(), key=lambda x: x[1], reverse=True)]


def clear_all() -> int:
    """清空整个知识库，返回删除的块数"""
    # 采用删除并重建集合的方式，彻底绕开 ChromaDB delete 的参数限制
    # （新版本 delete 必须带 ids/where/where_document，无参或全匹配均易报错）
    client = _get_client()
    collection = get_collection()
    total = collection.count()
    if total > 0:
        client.delete_collection(collection.name)
        # 重建空集合，保证后续写入仍能正常使用
        client.get_or_create_collection(collection.name)
    return total


def count() -> int:
    """当前知识库总块数"""
    return get_collection().count()


def find_similar(text: str, threshold: float = 0.92) -> bool:
    """
    跨文件去重：检查向量库中是否已存在高度相似的块
    返回 True 表示已存在（应跳过），False 表示不重复
    """
    collection = get_collection()
    if collection.count() == 0:
        return False
    results = collection.query(
        query_texts=[text],
        n_results=1,
        include=["distances"]
    )
    if not results["distances"] or not results["distances"][0]:
        return False
    # ChromaDB 默认用 L2 距离，越小越相似
    # 对于归一化向量：distance ≈ 2*(1-cosine_sim)
    # threshold 0.92 对应 distance ≈ 0.16
    distance = results["distances"][0][0]
    return distance < (2 * (1 - threshold))
