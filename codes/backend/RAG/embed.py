# 文本分块（向量化由 ChromaDB 内置完成，此处只做切分）

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import RAG_CHUNK_SIZE, RAG_CHUNK_OVERLAP

try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    _HAS_LANGCHAIN_SPLITTER = True
except ImportError:
    _HAS_LANGCHAIN_SPLITTER = False


def split_text(text: str, chunk_size: int = RAG_CHUNK_SIZE, overlap: int = RAG_CHUNK_OVERLAP) -> list[str]:
    """
    智能分块：LangChain 递归字符分割
    优先在段落 -> 换行 -> 中文标点 -> 空格 的语义边界切分，最大限度保持语义完整。
    若未安装 langchain-text-splitters，则退化为固定窗口 + 重叠切分。
    """
    text = text.strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    if _HAS_LANGCHAIN_SPLITTER:
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=overlap,
            length_function=len,          # 按字符数计算，对中文准确
            keep_separator=True,          # 保留分隔符（如句号），避免丢失标点
            separators=[                  # 分隔符优先级：由粗到细
                "\n\n",                   # 1. 段落
                "\n",                     # 2. 换行
                "。", "！", "？", "；",     # 3. 中文句末标点
                "，", "、",                # 4. 中文句中标点
                " ",                      # 5. 空格
                "",                       # 6. 退化为字符级切分
            ],
        )
        return splitter.split_text(text)

    # 回退：固定窗口 + 重叠（保持原有行为）
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        chunks.append(text[start:end])
        if end == n:
            break
        start = end - overlap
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
