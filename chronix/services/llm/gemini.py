import time

from google import genai
from google.genai.types import GenerateContentConfig

from .llm_service import LLMService, LLMServiceType, LLMUsage

gemini_models_content_window_map = {
    "gemini-2.0-flash": 1000000,
    "gemini-2.0-flash-lite-preview-02-05": 1000000,
    "gemini-2.0-flash-thinking-exp": 1000000,
}


class GeminiService(LLMService):

    def __init__(self,
                 api_key: str,
                 model: str,
                 max_tokens: int | None = None):
        if max_tokens is None:
            max_tokens = gemini_models_content_window_map.get(model)
            assert max_tokens is not None, f"Unknown model max_token: {model}"
        super().__init__(max_tokens=max_tokens)
        self.client = genai.Client(api_key=api_key)
        self.model = model

    async def get_encode(self, text: str) -> list[int]:
        """Get tokens using Gemini's tokenizer."""
        result = await self.client.aio.models.compute_tokens(model=self.model,
                                                             contents=text)

        return [t.tokens for t in result.tokens_info if t.tokens]

    async def get_encode_length(self, text: str) -> int:
        """Override get_encode_length to handle integer return type."""
        result = await self.client.aio.models.count_tokens(model=self.model,
                                                           contents=text)
        return result.total_tokens

    async def ask(self,
                  system_msg: str,
                  user_msgs: str | list[str],
                  temperature: float = 0) -> tuple[str, LLMUsage]:
        """Ask Gemini a question and return response + token usage."""
        if isinstance(user_msgs, str):
            user_msgs = [user_msgs]

        timer_start = time.time()

        messages = "\n".join(user_msgs)

        response = await self.client.aio.models.generate_content(
            model=self.model,
            contents=messages,
            config=GenerateContentConfig(system_instruction=system_msg),
        )

        output_text = response.text if response.candidates else ""

        # Extract token usage from response metadata
        usage_metadata = response.usage_metadata
        prompt_token_count = usage_metadata.prompt_token_count
        candidates_token_count = usage_metadata.candidates_token_count
        total_token_count = usage_metadata.total_token_count
        user_token_count = sum(
            [await self.get_encode_length(msg) for msg in user_msgs])
        system_token_count = await self.get_encode_length(system_msg)

        timer_end = time.time()

        usages = LLMUsage(
            system_token=system_token_count,
            user_token=user_token_count,
            output_token=candidates_token_count,
            total_input_token=prompt_token_count,
            total_token=total_token_count,
            latency=int(timer_end - timer_start),
            llm=self.get_type(),
            remaining_token=self.max_tokens - total_token_count,
        )

        return output_text, usages

    def get_type(self) -> LLMServiceType:
        return LLMServiceType.GEMINI
