# -*- coding: utf-8 -*-
"""
单元测试：文本分块（split_text）与文件内去重（dedup_chunks）
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.RAG.embed import split_text, dedup_chunks


# ============ 文本分块 ============

def test_split_short_text_no_split():
    """短文本（<= chunk_size）不切分，原样返回"""
    text = "这是一段很短的文本。"
    chunks = split_text(text, chunk_size=500)
    assert chunks == [text]


def test_split_long_text_into_chunks():
    """长文本被切成多块，且所有块拼接回原文（不丢内容）"""
    text = "。" * 1200  # 1200 个句号，远超 chunk_size
    chunks = split_text(text, chunk_size=500, overlap=50)
    assert len(chunks) >= 2
    # 内容不丢失：所有块首尾相接长度应覆盖原文
    assert sum(len(c) for c in chunks) >= len(text)


def test_split_empty_text():
    """空文本返回空列表"""
    assert split_text("") == []
    assert split_text("   ") == []


def test_split_chunk_max_length():
    """每块长度不应超过 chunk_size（近似，重叠区可能略超）"""
    text = "这是一段用于测试分块的长文本。" * 50
    chunks = split_text(text, chunk_size=100, overlap=20)
    # 允许少量因保留分隔符造成的超出，但不应超过 chunk_size + 分隔符长度
    for c in chunks:
        assert len(c) <= 100 + 10


# ============ 文件内去重 ============

def test_dedup_exact_duplicates():
    """完全相同的块只保留一个"""
    chunks = ["你好", "你好", "你好"]
    result = dedup_chunks(chunks)
    assert len(result) == 1


def test_dedup_similar_chunks():
    """高度相似的块（超过阈值 0.85）被去重，只保留先出现的"""
    a = "人工智能正在改变世界，深度学习是热门方向，很多人都在研究。"
    b = "人工智能正在改变世界，深度学习是热门方向，很多人在研究。"  # 与 a 高度相似
    result = dedup_chunks([a, b], similarity_threshold=0.85)
    assert len(result) == 1
    assert result[0] == a  # 保留先出现的


def test_dedup_distinct_chunks_kept():
    """完全不同（或相似度低）的块全部保留"""
    a = "今天天气不错，适合出去走走。"
    b = "Python 是一种强大的编程语言。"
    result = dedup_chunks([a, b])
    assert len(result) == 2


def test_dedup_empty():
    """空列表返回空列表"""
    assert dedup_chunks([]) == []
