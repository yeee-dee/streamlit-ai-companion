"""DeepSeek Provider（OpenAI 兼容协议）"""

from backend.llm.providers.openai_compat import OpenAICompatProvider


class DeepSeekProvider(OpenAICompatProvider):
    name = "deepseek"

    def __init__(self, base_url: str = None, api_key_env: str = "DEEPSEEK_API_KEY",
                 default_model: str = "deepseek-v4-pro"):
        super().__init__(
            base_url=base_url or "https://api.deepseek.com",
            api_key_env=api_key_env,
            default_model=default_model,
            name=self.name,
        )
