import abc
import enum

from pydantic import BaseModel

from chronix.config import (DEFAULT_LLM_SRV, GEMINI_API_KEY, GEMINI_MODEL,
                            GEMINI_REASONING_MODEL)


class LLMServiceType(str, enum.Enum):
    OPENAI = "OPENAI"
    OPENAI_REASONING = "OPENAI_REASONING"
    ANTHROPIC = "ANTHROPIC"
    NOOP = "NOOP"
    DEEPSEEK = "DEEPSEEK"
    GEMINI = "GEMINI"
    GEMINI_REASONING = "GEMINI_REASONING"


class LLMUsage(BaseModel):
    llm: LLMServiceType = LLMServiceType.OPENAI
    system_token: int
    user_token: int
    total_input_token: int
    output_token: int
    total_token: int
    latency: int
    remaining_token: int | None = None


class LLMService(abc.ABC):

    def __init__(self, max_tokens: int = 4096):
        self.max_tokens = max_tokens

    async def get_encode_length(self, text: str) -> int:
        return len(await self.get_encode(text))

    @abc.abstractmethod
    async def get_encode(self, text: str) -> list[int]:
        pass

    @abc.abstractmethod
    async def ask(self,
                  system_msg: str,
                  user_msgs: str | list[str],
                  temperature: float = 0) -> tuple[str, LLMUsage]:
        pass

    @abc.abstractmethod
    def get_type(self) -> LLMServiceType:
        pass


async def create_llm_service_from_type(
        llm_type: LLMServiceType,
        openai_api_key: str | None = None) -> LLMService:
    # if llm_type == LLMServiceType.NOOP:
    #   from .noopgpt import NoopGPTService
    #   return NoopGPTService()

    # if llm_type == LLMServiceType.OPENAI:
    #   from .openai import OpenAIService
    #   api_key = openai_api_key or OPENAI_API_KEY
    #   assert api_key, "OPENAI_API_KEY must be set"
    #   assert OPENAI_MODEL, "OPENAI_MODEL must be set"
    #   return OpenAIService(
    #     api_key=api_key,
    #     model=OPENAI_MODEL,
    #   )

    # if llm_type == LLMServiceType.OPENAI_REASONING:
    #   from .openai import OpenAIService
    #   api_key = openai_api_key or OPENAI_API_KEY
    #   assert api_key, "OPENAI_API_KEY must be set"
    #   assert OPENAI_REASONING_MODEL, "OPENAI_REASONING_MODEL must be set"
    #   return OpenAIService(
    #     api_key=api_key,
    #     model=OPENAI_REASONING_MODEL,
    #   )

    # if llm_type == LLMServiceType.ANTHROPIC:
    #   from .anthropic import AnthropicService
    #   assert ANTHROPIC_API_KEY, "ANTHROPIC_API_KEY must be set"
    #   assert ANTHROPIC_MODEL, "ANTHROPIC_MODEL must be set"
    #   return AnthropicService(
    #     api_key=ANTHROPIC_API_KEY,
    #     model=ANTHROPIC_MODEL,
    #   )

    # if llm_type == LLMServiceType.DEEPSEEK:
    #   from .deepseek import DeepseekService
    #   assert DEEPSEEK_API_KEY, "DEEPSEEK_API_KEY must be set"
    #   assert DEEPSEEK_MODEL, "DEEPSEEK_MODEL must be set"
    #   return DeepseekService(
    #     api_key=DEEPSEEK_API_KEY,
    #     model=DEEPSEEK_MODEL,
    #   )
    if (llm_type == LLMServiceType.GEMINI_REASONING):
        from .gemini import GeminiService
        assert GEMINI_API_KEY, "GEMINI_API_KEY must be set"
        assert GEMINI_REASONING_MODEL, "GEMINI_REASONING_MODEL must be set"
        return GeminiService(
            api_key=GEMINI_API_KEY,
            model=GEMINI_REASONING_MODEL,
        )
    if (llm_type == LLMServiceType.GEMINI):
        from .gemini import GeminiService
        assert GEMINI_API_KEY, "GEMINI_API_KEY must be set"
        assert GEMINI_MODEL, "GEMINI_MODEL must be set"
        return GeminiService(
            api_key=GEMINI_API_KEY,
            model=GEMINI_MODEL,
        )
    # Add a default return to satisfy type checker
    raise ValueError(f"Unsupported LLM type: {llm_type}")


async def create_llm_service(llm_type: str | None = None) -> LLMService:
    if not llm_type:
        llm_type = DEFAULT_LLM_SRV
    llm_srv_name = LLMServiceType(llm_type)
    llmsrv = await create_llm_service_from_type(llm_srv_name)
    return llmsrv
