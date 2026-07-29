# 相似度召回

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import RAG_TOP_K
from backend.RAG.vector_db import query_texts


def retrieve(query: str, top_k: int = RAG_TOP_K) -> list[str]:
    """
    根据用户问题召回最相关的 top_k 条知识片段
    返回空列表表示知识库无内容
    """
    return query_texts(query, n_results=top_k)
