# 文本分块（向量化由 ChromaDB 内置完成，此处只做切分）

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import RAG_CHUNK_SIZE, RAG_CHUNK_OVERLAP


def split_text(text: str, chunk_size: int = RAG_CHUNK_SIZE, overlap: int = RAG_CHUNK_OVERLAP) -> list[str]:
    """
    将长文本按固定窗口 + 重叠切分为块列表
    """
    text = text.strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start = end - overlap  # 下一块向前重叠
    return chunks

def dedup_chunks(chunks: list[str], similarity_threshold: float = 0.85) -> list[str]:
    """
    文件内去重：
    1. 精确去重（完全相同的块）
    2. 近似去重（Jaccard相似度 > 阈值的块，保留先出现的）
    """
    if not chunks:
        return []

    # 第一步：精确去重
    seen = set()
    unique = []
    for c in chunks:
        key = c.strip()
        if key and key not in seen:
            seen.add(key)
            unique.append(c)

    # 第二步：近似去重（基于字符级 Jaccard）
    result = []
    for chunk in unique:
        is_dup = False
        chunk_set = set(chunk)
        for kept in result:
            kept_set = set(kept)
            intersection = len(chunk_set & kept_set)
            union = len(chunk_set | kept_set)
            if union > 0 and intersection / union >= similarity_threshold:
                is_dup = True
                break
        if not is_dup:
            result.append(chunk)

    return result
