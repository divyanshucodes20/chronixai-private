# import time

# import tiktoken
# from openai import APIError as OpenAIAPIError
# from openai import AsyncOpenAI
# from openai.types import CompletionUsage as OpenAICompletionUsage

# from .llm_service import LLMService, LLMServiceType, LLMUsage

# openai_models_content_window_map = {
#   "o3-mini": 200000,
#   "o4-mini": 200000,
#   "gpt-4o": 128000,
#   "gpt-4o-mini": 128000,
#   "gpt-4.1": 1047576,
#   "gpt-4.1-mini": 1047576,
#   "gpt-4-turbo": 128000,
#   "gpt-4": 8192,
#   "gpt-3.5-turbo": 16385,
# }

# tempurature_supported_models = [
#   "gpt-4o",
#   "gpt-4o-mini",
#   "gpt-4.1",
#   "gpt-4.1-mini",
#   "gpt-4-turbo",
#   "gpt-4",
#   "gpt-3.5-turbo",
# ]

# class OpenAIService(LLMService):

#   def __init__(self, api_key: str, model: str, max_tokens: int | None = None):
#     if max_tokens is None:
#       max_tokens = openai_models_content_window_map.get(model)
#       assert max_tokens is not None, f"Unknown model max_token: {model}"
#     super().__init__(max_tokens=max_tokens)
#     self.openai = AsyncOpenAI(api_key=api_key)
#     self.model = model
#     # https://github.com/openai/tiktoken/issues/374
#     o200k_base = [
#       "o3-mini",
#       "o4-mini",
#       "gpt-4o",
#       "gpt-4o-mini",
#       "gpt-4.1",
#       "gpt-4.1-mini",
#     ]
#     if model in o200k_base:
#       self.encoder = tiktoken.get_encoding('o200k_base')
#     else:
#       self.encoder = tiktoken.encoding_for_model(model if not model.startswith("o") else 'gpt-4o')

#   async def get_encode(self, text: str) -> list[int]:
#     return self.encoder.encode(text)

#   async def ask(self,
#                 system_msg: str,
#                 user_msgs: str | list[str],
#                 temperature: float = 0) -> tuple[str, LLMUsage]:
#     if isinstance(user_msgs, str):
#       user_msgs = [user_msgs]

#     timer_start = time.time()

#     messages = [{
#       "role": "system",
#       "content": system_msg,
#     }, *[{
#       "role": "user",
#       "content": msg,
#     } for msg in user_msgs]]

#     response = ""
#     try:
#       dynamic_params = {}

#       if self.model in tempurature_supported_models:
#         dynamic_params["temperature"] = temperature

#       openai_usage: OpenAICompletionUsage | None = None
#       stream = await self.openai.chat.completions.create(
#         model=self.model,
#         messages=messages,  # type: ignore
#         stream=True,
#         stream_options={"include_usage": True},
#         **dynamic_params,
#       )
#       async for chunk in stream:
#         if chunk.choices and chunk.choices[0].delta.content is not None:  # type: ignore
#           response += chunk.choices[0].delta.content  # type: ignore
#         if chunk.usage:
#           openai_usage = chunk.usage  # type: ignore
#     except OpenAIAPIError:
#       raise

#     system_token = len(await self.get_encode(system_msg))
#     user_token = sum([len(await self.get_encode(msg)) for msg in user_msgs])
#     output_token = openai_usage.completion_tokens if openai_usage else len(
#       await self.get_encode(response))
#     total_input_token = openai_usage.prompt_tokens if openai_usage else (system_token + user_token)
#     total_token = total_input_token + output_token

#     timer_end = time.time()
#     usages = LLMUsage(
#       system_token=system_token,
#       user_token=user_token,
#       output_token=output_token,
#       total_input_token=total_input_token,
#       total_token=total_token,
#       latency=int(timer_end - timer_start),
#       llm=self.get_type(),
#       remaining_token=self.max_tokens - total_token,
#     )

#     return response, usages

#   def get_type(self) -> LLMServiceType:
#     return LLMServiceType.OPENAI
