# import time

# from anthropic import AsyncAnthropic

# from .llm_service import LLMService, LLMServiceType, LLMUsage

# anthropic_models_content_window_map = {
#   "claude-3-5-sonnet-latest": 200_000,
#   "claude-sonnet-4-20250514": 200_000,
#   "claude-opus-4-20250514": 200_000,
# }


# class AnthropicService(LLMService):

#   def __init__(self, api_key: str, model: str, max_tokens: int | None = None):
#     if max_tokens is None:
#       max_tokens = anthropic_models_content_window_map.get(model)
#       assert max_tokens is not None, f"Unknown model max_token: {model}"
#     super().__init__(max_tokens=max_tokens)
#     self.client = AsyncAnthropic(api_key=api_key, )
#     self.model = model

#   async def get_encode(self, text: str) -> list[int]:
#     # tokenizer = await self.client.get_tokenizer()
#     # encoded_text = tokenizer.encode(text)
#     # return encoded_text.ids
#     raise NotImplementedError(
#       "Anthropic does not provide a tokenizer API, please use the official client to encode text.")

#   async def get_encode_length(self, text: str) -> int:
#     res = await self.client.messages.count_tokens(model=self.model,
#                                                   messages=[
#                                                     {
#                                                       "role": "user",
#                                                       "content": text
#                                                     },
#                                                   ])
#     return res.input_tokens

#   async def ask(self,
#                 system_msg: str,
#                 user_msgs: str | list[str],
#                 temperature: float = 0) -> tuple[str, LLMUsage]:
#     if isinstance(user_msgs, str):
#       user_msgs = [user_msgs]

#     timer_start = time.time()

#     messages = [{
#       "role": "user",
#       "content": msg,
#     } for msg in user_msgs]

#     message = await self.client.messages.create(
#       model=self.model,
#       system=system_msg,
#       messages=messages,
#       temperature=temperature,
#       max_tokens=4096 * 2,
#     )
#     response = ''.join(c.text for c in message.content)

#     system_token = await self.get_encode_length(system_msg)
#     user_token = sum([await self.get_encode_length(msg) for msg in user_msgs])

#     input_tokens = message.usage.input_tokens
#     output_tokens = message.usage.output_tokens

#     total_tokens = input_tokens + output_tokens

#     timer_end = time.time()
#     usages = LLMUsage(
#       system_token=system_token,
#       user_token=user_token,
#       output_token=output_tokens,
#       total_input_token=input_tokens,
#       total_token=total_tokens,
#       latency=int(timer_end - timer_start),
#       llm=self.get_type(),
#     )

#     return response, usages

#   def get_type(self) -> LLMServiceType:
#     return LLMServiceType.ANTHROPIC
