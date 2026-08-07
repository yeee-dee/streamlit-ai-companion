"""知识库 Agent（干活型）：封装现有 RAG 检索，返回匹配片段。

复用 backend.RAG 的混合检索能力，以 Agent 协议返回结构化结果。
"""

from backend.agent_core.base import AgentRequest, AgentResult, BaseAgent


class KBAgent(BaseAgent):
    name = "kb"
    description = "知识库检索：从已上传的文档中查找相关信息"
    capabilities = ["kb", "knowledge"]

    def run(self, request: AgentRequest) -> AgentResult:
        query = request.user_message.strip()
        if not query:
            return AgentResult(agent=self.name, status="error",
                               message="检索内容为空")

        try:
            from backend.RAG import hybrid_retrieve
            results = hybrid_retrieve.hybrid_search(query, top_k=5)
        except Exception:
            return AgentResult(agent=self.name, status="error",
                               message="知识库未就绪，请先上传文档")

        if not results:
            return AgentResult(agent=self.name, status="not_found",
                               data={"query": query},
                               message="知识库中未找到相关内容")

        # 格式化检索结果给 beautifier
        snippets = [
            {
                "source": r.get("source", "未知文档"),
                "score": round(r.get("score", 0), 3),
                "content": r.get("content", "")[:500],
            }
            for r in results
        ]
        return AgentResult(agent=self.name, status="ok",
                           data={"query": query, "snippets": snippets},
                           message=f"找到 {len(snippets)} 条相关内容")
