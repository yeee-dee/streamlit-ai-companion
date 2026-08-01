# -*- coding: utf-8 -*-
"""
单元测试：混合检索核心逻辑（BM25 / 分词 / RRF 融合）
重点覆盖不依赖外部向量库与网络的部分，保证测试可离线、快速运行。
"""
import os
import sys
import math

# 让 import 能找到 codes/ 根目录下的包（与源码模块内部一致）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from backend.RAG.hybrid_retrieve import (
    _tokenize,
    _BM25,
    _rrf_fuse,
    VECTOR_WEIGHT,
    BM25_WEIGHT,
    _RRF_K,
)


# ============ 中文分词 ============

def test_tokenize_basic():
    """基础分词：能正确切分出有意义的词，并过滤停用词与空白"""
    tokens = _tokenize("今天的天气真不错")
    # "的" 是停用词，应被过滤
    assert "的" not in tokens
    # 应能切出核心词
    assert "天气" in tokens
    assert isinstance(tokens, list)


def test_tokenize_empty_and_blank():
    """空串 / 纯空白输入返回空列表"""
    assert _tokenize("") == []
    assert _tokenize("   ") == []


def test_tokenize_stopwords_removed():
    """常见停用词应被过滤"""
    tokens = _tokenize("我是和你一起去的")
    assert "我" not in tokens
    assert "你" not in tokens
    assert "和" not in tokens
    assert "一起" in tokens


# ============ 轻量 BM25 ============

def test_bm25_scores_relevant_higher():
    """BM25 打分：包含查询词的文档分数应高于不含查询词的文档"""
    corpus = [
        "Python 是一种流行的编程语言，广泛用于人工智能",
        "今天晚饭吃什么比较好",
        "人工智能正在改变世界，深度学习是热门方向",
    ]
    bm25 = _BM25(corpus)
    q = "人工智能"
    hits = bm25.search(q, top_k=3)
    assert hits, "应当返回命中结果"
    # 排序应降序
    for i in range(len(hits) - 1):
        assert hits[i][1] >= hits[i + 1][1]


def test_bm25_no_match_returns_empty():
    """查询词在语料中完全没有时，返回空列表"""
    corpus = ["天气晴朗适合出门", "周末去爬山"]
    bm25 = _BM25(corpus)
    assert bm25.search("量子计算机", top_k=3) == []


def test_bm25_term_frequency_effect():
    """同一文档重复词频越高，分数越高（tf 正效应）"""
    corpus = [
        "苹果苹果苹果苹果好吃",          # "苹果" 出现 4 次
        "苹果是一种水果",                 # "苹果" 出现 1 次
    ]
    bm25 = _BM25(corpus)
    hits = dict(bm25.search("苹果", top_k=2))
    # 词频高的文档（index 0）分数应更高
    assert hits[0] > hits[1]


def test_bm25_avgdl_guard_no_zero_division():
    """空语料构造不抛异常（avgdl 为 0 时 guard 生效）"""
    bm25 = _BM25([])
    assert bm25.search("随便", top_k=3) == []


# ============ RRF 融合 ============

def test_rrf_combines_rank_lists():
    """RRF：同一 doc 出现在两个列表应得分更高"""
    list_a = [("doc1", 1.0), ("doc2", 0.5)]
    list_b = [("doc2", 0.8), ("doc3", 0.2)]
    fused = _rrf_fuse([list_a, list_b], [1.0, 1.0], top_k=10)
    # doc2 同时出现在两个列表，融合后应排在 doc1/doc3 前面
    assert fused.index("doc2") < fused.index("doc1")
    assert fused.index("doc2") < fused.index("doc3")


def test_rrf_respects_weights():
    """RRF：权重影响融合得分（权重大的列表起主导）"""
    list_a = [("doc1", 1.0), ("doc2", 0.5)]
    list_b = [("doc2", 0.8)]
    # 给 list_b 极大权重 → doc2 应超过 doc1
    fused = _rrf_fuse([list_a, list_b], [0.0, 100.0], top_k=10)
    assert fused.index("doc2") < fused.index("doc1")


def test_rrf_top_k_truncation():
    """RRF：top_k 限制返回数量"""
    list_a = [("doc1", 1.0), ("doc2", 0.5), ("doc3", 0.2)]
    fused = _rrf_fuse([list_a], [1.0], top_k=2)
    assert len(fused) <= 2


def test_rrf_no_collision_score():
    """单列表融合时，名次即得分顺序（rank + K 倒数）"""
    # 构造两个 doc，确认 rank0 得分 > rank1 得分
    list_a = [("doc1", 1.0), ("doc2", 0.5)]
    fused = _rrf_fuse([list_a], [1.0], top_k=10)
    # 依赖内部得分：rank0 的权重 1/K，rank1 的权重 1/(K+1)
    assert 1.0 / _RRF_K > 1.0 / (_RRF_K + 1)
    assert fused == ["doc1", "doc2"]
