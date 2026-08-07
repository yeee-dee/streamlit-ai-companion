"""OpenAI Provider（OpenAI 兼容协议）"""

from backend.llm.providers.openai_compat import OpenAICompatProvider


class OpenAIProvider(OpenAICompatProvider):
    name = "openai"

    def __init__(self, base_url: str = None, api_key_env: str = "OPENAI_API_KEY",
                 default_model: str = "gpt-4o"):
        super().__init__(
            base_url=base_url or "https://api.openai.com/v1",
            api_key_env=api_key_env,
            default_model=default_model,
            name=self.name,
        )
