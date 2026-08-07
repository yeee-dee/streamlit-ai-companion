"""通义千问（DashScope）Provider —— 使用 OpenAI 兼容模式"""

from backend.llm.providers.openai_compat import OpenAICompatProvider


class DashScopeProvider(OpenAICompatProvider):
    name = "dashscope"

    def __init__(self, base_url: str = None, api_key_env: str = "DASHSCOPE_API_KEY",
                 default_model: str = "qwen-max"):
        super().__init__(
            base_url=base_url or "https://dashscope.aliyuncs.com/compatible-mode/v1",
            api_key_env=api_key_env,
            default_model=default_model,
            name=self.name,
        )
