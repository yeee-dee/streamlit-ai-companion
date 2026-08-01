# RAG 流水线：上传入库 + 检索增强

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from config import RAG_UPLOAD_DIR
from backend.RAG.embed import split_text, dedup_chunks
from backend.RAG.vector_db import add_texts, delete_by_source, count, find_similar, list_sources, clear_all
from backend.RAG.hybrid_retrieve import hybrid_retrieve


def ingest_file(file_name: str, file_content: str) -> dict:
    """
    上传入库：分块 → 文件内去重 → 跨文件去重 → 写入向量库
    返回 {"ok": bool, "msg": str, "chunks": int, "skipped": int}
    """
    try:
        # 保存原始文件到 uploads 目录
        os.makedirs(RAG_UPLOAD_DIR, exist_ok=True)
        save_path = os.path.join(RAG_UPLOAD_DIR, file_name)
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(file_content)

        # 分块
        chunks = split_text(file_content)
        if not chunks:
            return {"ok": False, "msg": "文件内容为空", "chunks": 0, "skipped": 0}

        # 文件内去重
        chunks = dedup_chunks(chunks)

        # 同名文件先删旧数据
        delete_by_source(file_name)

        # 跨文件去重：逐块检查是否已存在
        new_chunks = []
        skipped = 0
        for chunk in chunks:
            if find_similar(chunk):
                skipped += 1
            else:
                new_chunks.append(chunk)

        # 写入向量库
        n = add_texts(new_chunks, source=file_name) if new_chunks else 0

        msg = f"「{file_name}」已入库 {n} 块"
        if skipped:
            msg += f"，跳过 {skipped} 块重复内容"

        return {"ok": True, "msg": msg, "chunks": n, "skipped": skipped}
    except Exception as e:
        return {"ok": False, "msg": f"入库失败：{e}", "chunks": 0, "skipped": 0}



def build_rag_context(user_query: str) -> str:
    """
    检索增强：根据用户问题召回知识片段，拼为上下文字符串
    无召回内容时返回空字符串
    """
    docs = hybrid_retrieve(user_query)
    if not docs:
        return ""
    context = "\n\n".join(f"【参考{i+1}】{doc}" for i, doc in enumerate(docs))
    return f"\n\n以下是与用户问题相关的参考资料，请结合参考内容回答：\n{context}"


def get_kb_stats() -> dict:
    """知识库统计"""
    return {"total_chunks": count()}


def get_kb_documents() -> list[dict]:
    """列出知识库中所有已上传文档及其块数"""
    return list_sources()


def delete_document(source: str) -> dict:
    """删除指定文档，返回结果"""
    try:
        delete_by_source(source)
        return {"ok": True, "msg": f"已删除文档「{source}」"}
    except Exception as e:
        return {"ok": False, "msg": f"删除失败：{e}"}


def clear_knowledge_base() -> dict:
    """清空整个知识库，返回结果"""
    try:
        n = clear_all()
        return {"ok": True, "msg": f"已清空知识库，删除 {n} 个块"}
    except Exception as e:
        return {"ok": False, "msg": f"清空失败：{e}"}
