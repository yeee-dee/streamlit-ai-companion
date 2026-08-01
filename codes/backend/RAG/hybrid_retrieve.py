# 混合检索：向量语义检索 + BM25 关键词检索 + RRF 融合排序
#
# 背景：纯向量检索擅长"语义相似"（换个说法也能找到），但关键词命中能力弱；
#       纯关键词检索（BM25）擅长"术语精确命中"，但不懂同义改写。
# 混合检索把两者结合，用 RRF（Reciprocal Rank Fusion）做结果融合，
# 兼顾语义与关键词，中文场景下效果更稳。
#
# 依赖：jieba（已安装，用于中文分词）
#       手写轻量 BM25（零第三方依赖）

import sys
import os
import math
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import RAG_TOP_K
from backend.RAG.vector_db import get_collection

# RRF 常量：标准做法，防止除零并压低长尾
_RRF_K = 60

# 融合时各自的权重（总和不必为 1，会被归一化）
VECTOR_WEIGHT = 1.0
BM25_WEIGHT = 1.0


# ==================== 中文分词 ====================

def _tokenize(text: str) -> list[str]:
    """jieba 分词，过滤空白与无意义词，返回词列表"""
    if not text:
        return []
    import jieba  # 懒加载：jieba 初始化词典较慢，仅在真正检索时才导入
    # 兼容新旧版 jieba：新版有 lcut（返回 list），旧版只有 cut（返回生成器）
    cut = getattr(jieba, "lcut", None) or jieba.cut
    words = cut(text)
    if not isinstance(words, list):
        words = list(words)
    stopwords = {"的", "了", "是", "在", "和", "与", "及", "或", "也", "就", "都",
                 "而", "及", "等", "有", "我", "你", "他", "她", "它", "我们", "你们",
                 "这", "那", "一个", "什么", "怎么", "为", "对", "把", "被", "从",
                 "到", "向", "以", "让", "吗", "呢", "啊", "吧", " ", "\n", "\t"}
    tokens = []
    for w in words:
        w = w.strip()
        if not w:
            continue
        if w in stopwords:
            continue
        tokens.append(w)
    return tokens


# ==================== 轻量 BM25 ====================

class _BM25:
    """
    轻量 BM25 实现（基于常见的 BM25L 平滑公式），面向语料做关键词打分。
    不依赖 rank_bm25，避免新增依赖。
    """

    def __init__(self, corpus: list[str]):
        # 分词并统计
        self._tokenized = [_tokenize(doc) for doc in corpus]
        self._n_docs = len(self._tokenized)
        self._avgdl = 0.0
        self._df = Counter()          # 每个词出现在多少篇文档
        self._doc_len = []
        total_len = 0
        for tokens in self._tokenized:
            self._doc_len.append(len(tokens))
            total_len += len(tokens)
            for w in set(tokens):
                self._df[w] += 1
        self._avgdl = (total_len / self._n_docs) if self._n_docs else 0.0

        # 常数
        self._k1 = 1.5
        self._b = 0.75
        self._idf = {}
        for w, df in self._df.items():
            # 平滑 IDF，避免除零
            self._idf[w] = math.log((self._n_docs - df + 0.5) / (df + 0.5) + 1.0)

    def score(self, query: str, doc_idx: int) -> float:
        q_tokens = _tokenize(query)
        if not q_tokens:
            return 0.0
        tokens = self._tokenized[doc_idx]
        tf = Counter(tokens)
        doc_len = self._doc_len[doc_idx]
        score = 0.0
        for w in set(q_tokens):
            if w not in self._idf or w not in tf:
                continue
            idf = self._idf[w]
            freq = tf[w]
            denom = freq + self._k1 * (1 - self._b + self._b * doc_len / (self._avgdl if self._avgdl else 1))
            score += idf * (freq * (self._k1 + 1)) / denom
        return score

    def search(self, query: str, top_k: int) -> list[tuple[int, float]]:
        """返回 (doc_index, score) 按分数降序"""
        scored = [(i, self.score(query, i)) for i in range(self._n_docs)]
        scored = [(i, s) for i, s in scored if s > 0]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]


# ==================== 向量检索（带排名信息） ====================

def _vector_search(query: str, top_k: int, source: str = None) -> list[tuple[str, float]]:
    """
    向量语义检索，返回 [(doc_id, rank_score), ...]
    rank_score 用 -distance 表示（距离越小越相关）
    source: 指定则只在该来源文档内检索
    """
    collection = get_collection()
    if collection.count() == 0:
        return []
    kwargs = {}
    if source:
        kwargs["where"] = {"source": source}
    results = collection.query(
        query_texts=[query],
        n_results=top_k,
        include=["documents", "distances", "metadatas"],
        **kwargs,
    )
    ids = results["ids"][0] if results["ids"] else []
    distances = results["distances"][0] if results["distances"] else []
    scored = []
    for i, doc_id in enumerate(ids):
        dist = distances[i] if i < len(distances) else 0.0
        # 距离越小越相关 → 转成越大越好
        scored.append((doc_id, -dist))
    return scored


# ==================== 关键词检索（BM25） ====================

def _keyword_search(collection, query: str, top_k: int, source: str = None) -> list[tuple[str, float]]:
    """
    对知识库全量块做 BM25 关键词检索，返回 [(doc_id, bm25_score), ...]
    直接遍历 collection.get() 拿到全量块构建 BM25 语料。
    source: 指定则只在该来源文档内检索
    """
    if collection.count() == 0:
        return []

    all_data = collection.get(include=["documents", "metadatas"])
    ids = all_data["ids"]
    docs = all_data["documents"]
    metas = all_data["metadatas"]
    if not ids or not docs:
        return []

    if source:
        # 过滤出指定来源的块
        filtered_ids, filtered_docs = [], []
        for i, doc_id in enumerate(ids):
            meta = metas[i] or {}
            if meta.get("source") == source:
                filtered_ids.append(doc_id)
                filtered_docs.append(docs[i])
        if not filtered_docs:
            return []
        ids, docs = filtered_ids, filtered_docs

    bm25 = _BM25(docs)
    hits = bm25.search(query, top_k)
    # doc_index -> doc_id
    return [(ids[idx], score) for idx, score in hits]


# ==================== RRF 融合 ====================

def _rrf_fuse(ranked_lists: list[list[tuple[str, float]]], weights: list[float], top_k: int) -> list[str]:
    """
    Reciprocal Rank Fusion：
    对每个排名列表，doc 的得分 += weight / (rank + K)
    最后按总分降序返回 top_k 个 doc_id
    """
    scores: dict[str, float] = {}
    for rl, w in zip(ranked_lists, weights):
        for rank, (doc_id, _) in enumerate(rl):
            scores[doc_id] = scores.get(doc_id, 0.0) + w / (_RRF_K + rank)
    # 按融合分数降序
    ordered = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [doc_id for doc_id, _ in ordered[:top_k]]


# ==================== 对外主函数 ====================

def hybrid_retrieve(query: str, top_k: int = RAG_TOP_K, source: str = None) -> list[str]:
    """
    混合检索入口：向量 + BM25 + RRF 融合
    返回最相关的 top_k 条文本块列表
    source: 指定则只在该来源文档内检索（多知识库隔离）
    """
    collection = get_collection()
    if collection.count() == 0:
        return []

    # 1. 向量语义检索
    vec_results = _vector_search(query, top_k * 2, source=source)

    # 2. BM25 关键词检索
    kw_results = _keyword_search(collection, query, top_k * 2, source=source)

    # 3. 融合
    fused_ids = _rrf_fuse(
        [vec_results, kw_results],
        [VECTOR_WEIGHT, BM25_WEIGHT],
        top_k,
    )

    # 4. 取回对应文档内容（保持融合后的顺序）
    if not fused_ids:
        return []
    got = collection.get(ids=fused_ids, include=["documents"])
    id2doc = dict(zip(got["ids"], got["documents"]))
    return [id2doc[did] for did in fused_ids if did in id2doc]


def hybrid_retrieve_with_source(query: str, top_k: int = RAG_TOP_K, source: str = None) -> list[dict]:
    """
    混合检索入口（带来源信息）：
    返回 [{ "source": ..., "content": ... }, ...]，按融合相关性排序。
    供 Agent 工具 search_knowledge_base 使用，以支持回答时的来源引用。
    source: 指定则只在该来源文档内检索（多知识库隔离）
    """
    collection = get_collection()
    if collection.count() == 0:
        return []

    vec_results = _vector_search(query, top_k * 2, source=source)
    kw_results = _keyword_search(collection, query, top_k * 2, source=source)
    fused_ids = _rrf_fuse([vec_results, kw_results], [VECTOR_WEIGHT, BM25_WEIGHT], top_k)

    if not fused_ids:
        return []

    got = collection.get(ids=fused_ids, include=["documents", "metadatas"])
    id2doc = dict(zip(got["ids"], got["documents"]))
    id2meta = dict(zip(got["ids"], got["metadatas"]))
    results = []
    for did in fused_ids:
        if did not in id2doc:
            continue
        meta = id2meta.get(did) or {}
        results.append({
            "source": meta.get("source", "<unknown>"),
            "content": id2doc[did],
        })
    return results


# 便捷别名，方便 replace 现有 retrieve 时无缝切换
retrieve = hybrid_retrieve


if __name__ == "__main__":
    # 简单自测：需要知识库有数据
    print("知识库块数:", get_collection().count())
    q = input("输入测试问题：")
    if q.strip():
        for i, doc in enumerate(hybrid_retrieve(q), 1):
            print(f"\n--- 结果{i} ---\n{doc}")
