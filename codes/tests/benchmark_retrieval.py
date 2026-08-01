# -*- coding: utf-8 -*-
"""
检索效果评测脚本：对比「纯向量 / 纯 BM25 / 混合检索(RRF)」三者的召回效果与耗时。

作用：为面试 / README 提供可量化的检索效果数据。
运行前提：本机已安装依赖，且可在 codes/ 目录下执行（会向知识库注入一份评测语料）。

用法（在 codes/ 目录下）：
    python tests/benchmark_retrieval.py

说明：
- 脚本会写入一份临时评测语料到知识库，跑完默认会清理。
- 评估指标：
    * 命中率（hit@k）：目标文档是否出现在召回的 top_k 里
    * 平均耗时：每种检索方式对一组 query 的平均耗时（秒）
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.RAG import vector_db
from backend.RAG.hybrid_retrieve import (
    _vector_search,
    _keyword_search,
    hybrid_retrieve_with_source,
)


# ============ 评测语料 ============
# 每条：(source, [该 source 下的若干文本块])。query 的"正确答案"来源见 _EVAL_CASES。
# 语料刻意加入"相近主题"的干扰文档（如 ai_intro 与 data_science 都谈深度学习），
# 并让部分 query 使用与文档措辞不同的说法，从而区分开三种检索方式的优劣。
_EVAL_CORPUS = {
    "ai_intro.txt": [
        "人工智能是研究如何让计算机模拟人类智能行为的学科。",
        "机器学习是人工智能的一个分支，通过数据训练模型来完成预测或决策。",
        "深度学习是机器学习的一个子集，基于多层神经网络，近年来在图像识别中取得巨大成功。",
        "自然语言处理让计算机能够理解和生成人类语言，是聊天机器人的核心技术。",
        "强化学习通过奖励机制训练智能体，让机器在与环境交互中学会最优策略。",
    ],
    "data_science.txt": [
        "数据科学融合统计学与编程，从海量数据中挖掘规律并辅助决策。",
        "机器学习工程师需要掌握特征工程、模型评估与调参等核心技能。",
        "图像识别常用的卷积神经网络 CNN 是一种典型的深度学习模型。",
        "推荐系统根据用户历史行为预测其偏好，常见算法有协同过滤。",
    ],
    "python_guide.txt": [
        "Python 是一门解释型、面向对象的编程语言，语法简洁，适合快速开发。",
        "Python 的标准库非常丰富，涵盖文件操作、网络编程、数据处理等。",
        "使用 pip 可以方便地安装和管理 Python 第三方库。",
        "Python 的 GIL 会影响多线程性能，因此 CPU 密集型任务常使用多进程。",
    ],
    "cooking.txt": [
        "西红柿炒鸡蛋是一道家常菜，制作简单，营养丰富。",
        "红烧肉的关键在于炒糖色和慢炖，火候掌握得好味道才香。",
        "煮饺子时水开后再下锅，点三次凉水，饺子皮更筋道。",
        "凉拌黄瓜时先放盐腌制出水，口感更脆。",
    ],
    "finance.txt": [
        "复利是指利息再产生利息，长期投资是积累财富的重要方式。",
        "股票是一种高风险高回报的投资品种，受市场情绪影响较大。",
        "分散投资能降低单一资产波动带来的风险，是稳健理财的基本原则。",
        "通货膨胀会降低货币购买力，理财目标往往是跑赢通胀。",
    ],
    "sports.txt": [
        "马拉松是一项超长距离的跑步运动，标准距离为 42.195 公里。",
        "游泳时自由泳速度最快，而蛙泳最省力、适合长距离。",
        "篮球比赛每队五人，目标是把球投入对方篮筐得分。",
        "瑜伽注重呼吸与身体平衡，能改善柔韧性并缓解压力。",
    ],
}

# 评测用例：(query, 期望命中的 source, 用例类型)
# 用例类型说明：
#   - "semantic"：query 用与文档不同措辞表达同一含义 → 考验向量语义（BM25 易漏）
#   - "keyword" ：query 含文档特有的专有名词 / 术语 → 考验 BM25 精确命中（向量易漏）
#   - "general" ：常规提问，各路应都能命中
_EVAL_CASES = [
    # --- 语义改写类（向量优势）---
    ("计算机怎么学会像人一样思考", "ai_intro.txt", "semantic"),
    ("怎么让机器自己从例子中总结规律做判断", "ai_intro.txt", "semantic"),
    ("用户想学编程语言有什么推荐", "python_guide.txt", "semantic"),
    ("想做饭不知道从哪下手", "cooking.txt", "semantic"),
    # --- 专有名词 / 术语精确命中类（BM25 优势）---
    ("GIL 是什么，对多线程有什么影响", "python_guide.txt", "keyword"),
    ("CNN 卷积神经网络用在哪", "data_science.txt", "keyword"),
    ("协同过滤是什么意思", "data_science.txt", "keyword"),
    ("42.195 公里是什么概念", "sports.txt", "keyword"),
    # --- 泛化类（各路都应命中）---
    ("深度学习是什么技术", "ai_intro.txt", "general"),
    ("怎么用 pip 安装第三方库", "python_guide.txt", "general"),
    ("红烧肉怎么做才好吃", "cooking.txt", "general"),
    ("复利是什么，有什么好处", "finance.txt", "general"),
]

_TOP_K = 3


def _collect_all_ids() -> dict:
    """构建 doc_id -> source 的映射，用于命中判断"""
    collection = vector_db.get_collection()
    data = collection.get(include=["metadatas"])
    id2src = {}
    for did, meta in zip(data["ids"], data["metadatas"]):
        id2src[did] = (meta or {}).get("source", "unknown")
    return id2src


def _hit_source(ids_or_results, id2src: dict, target_source: str) -> bool:
    """
    判断召回结果是否包含目标 source 的文档。
    兼容两种输入：
      - list[str] 的 doc_id 列表（向量 / BM25）
      - list[dict] 带 source 的结果列表（混合检索）
    """
    if not ids_or_results:
        return False
    if isinstance(ids_or_results[0], dict):
        # 混合检索返回 [{source, content}, ...]
        return any(r.get("source") == target_source for r in ids_or_results)
    # doc_id 列表
    return any(id2src.get(did) == target_source for did in ids_or_results)


def _run_single_retrieve(fn, top_k):
    """运行一次检索，返回 (results, elapsed)"""
    start = time.perf_counter()
    results = fn(top_k)
    elapsed = time.perf_counter() - start
    return results, elapsed


def main():
    print("=" * 70)
    print("检索效果评测（向量 / BM25 / 混合）")
    print("=" * 70)

    # 1. 注入评测语料
    print("\n[1/3] 注入评测语料到知识库 ...")
    # 先清理这些来源的旧数据，避免历史残留干扰统计
    for source in _EVAL_CORPUS:
        vector_db.delete_by_source(source)
    for source, texts in _EVAL_CORPUS.items():
        vector_db.add_texts(texts, source=source)
    print("      语料已注入：", ", ".join(_EVAL_CORPUS.keys()))
    print(f"      本次注入块数：{sum(len(v) for v in _EVAL_CORPUS.values())}  |  知识库总块数：{vector_db.count()}")

    collection = vector_db.get_collection()
    id2src = _collect_all_ids()

    # 2. 跑三种检索
    print("\n[2/3] 执行三种检索 ...")
    # 总量统计 + 按用例类型分组统计
    stats = {"vector": {"hit": 0, "total": 0, "time": 0.0},
             "bm25": {"hit": 0, "total": 0, "time": 0.0},
             "hybrid": {"hit": 0, "total": 0, "time": 0.0}}
    by_type = {t: {"vector": {"hit": 0, "total": 0},
                   "bm25": {"hit": 0, "total": 0},
                   "hybrid": {"hit": 0, "total": 0}}
               for t in ("semantic", "keyword", "general")}
    type_label = {"semantic": "语义改写", "keyword": "术语精确", "general": "泛化"}

    print("\n逐用例明细（V=向量命中  K=BM25命中  H=混合命中）：")
    print("-" * 70)
    for query, target_src, ctype in _EVAL_CASES:
        # 纯向量
        vec_ids, t1 = _run_single_retrieve(
            lambda k=2: [d for d, _ in _vector_search(query, _TOP_K * 2)], _TOP_K)
        # 纯 BM25
        kw_ids, t2 = _run_single_retrieve(
            lambda k=2: [d for d, _ in _keyword_search(collection, query, _TOP_K * 2)], _TOP_K)
        # 混合（返回带 source 的结果，便于命中判断）
        fused_results, t3 = _run_single_retrieve(
            lambda k=2: hybrid_retrieve_with_source(query, top_k=_TOP_K), _TOP_K)

        h_vec = _hit_source(vec_ids, id2src, target_src)
        h_kw = _hit_source(kw_ids, id2src, target_src)
        h_hyb = _hit_source(fused_results, id2src, target_src)

        # 更新统计
        for name, hit in (("vector", h_vec), ("bm25", h_kw), ("hybrid", h_hyb)):
            stats[name]["total"] += 1
            stats[name]["hit"] += 1 if hit else 0
            by_type[ctype][name]["total"] += 1
            by_type[ctype][name]["hit"] += 1 if hit else 0
        stats["vector"]["time"] += t1
        stats["bm25"]["time"] += t2
        stats["hybrid"]["time"] += t3

        mark = lambda hit: "Y" if hit else "N"
        print(f"  [{type_label[ctype]:<4}] {query[:22]:<24}"
              f"V:{mark(h_vec)} K:{mark(h_kw)} H:{mark(h_hyb)}")

    # 3. 汇总（总量 + 分类型）
    print("\n[3/3] 评测结果")
    print("=" * 70)
    print(f"{'检索方式':<12}{'命中率 hit@3':<16}{'平均耗时(ms)':<16}")
    print("-" * 70)
    for name in ["vector", "bm25", "hybrid"]:
        s = stats[name]
        hit_rate = s["hit"] / s["total"] if s["total"] else 0
        avg_ms = s["time"] / s["total"] * 1000 if s["total"] else 0
        label = {"vector": "纯向量", "bm25": "纯BM25", "hybrid": "混合(RRF)"}[name]
        print(f"{label:<12}{hit_rate*100:<16.1f}{avg_ms:<16.2f}")

    print("=" * 70)
    print("按用例类型细分命中率（%）:")
    print(f"{'用例类型':<10}{'纯向量':<12}{'纯BM25':<12}{'混合(RRF)':<12}")
    print("-" * 46)
    for t in ("semantic", "keyword", "general"):
        row = []
        for name in ("vector", "bm25", "hybrid"):
            d = by_type[t][name]
            rate = d["hit"] / d["total"] * 100 if d["total"] else 0
            row.append(f"{rate:<12.1f}")
        print(f"{type_label[t]:<10}" + "".join(row))

    print("-" * 46)
    print(f"评测用例数：{len(_EVAL_CASES)}  |  top_k：{_TOP_K}  |  语料来源：{len(_EVAL_CORPUS)} 个")

    # 清理评测语料（默认清理，可用 --keep 保留）
    if "--keep" not in sys.argv:
        print("\n清理评测语料 ...")
        for source in _EVAL_CORPUS:
            vector_db.delete_by_source(source)
        print("已清理。加 --keep 可保留语料供进一步查看。")
    else:
        print("\n（--keep：评测语料已保留在知识库）")


if __name__ == "__main__":
    main()
