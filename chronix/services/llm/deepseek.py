# import time

# from azure.ai.inference.aio import ChatCompletionsClient
# from azure.ai.inference.models import UserMessage
# from azure.core.credentials import AzureKeyCredential
# from deepseek_tokenizer import ds_token

# from chronix.config import DEEPSEEK_ENDPOINT

# from .llm_service import LLMService, LLMServiceType, LLMUsage


# class DeepseekService(LLMService):

#   def __init__(self, api_key: str, model: str, max_tokens: int = 4096):
#     super().__init__(max_tokens=max_tokens)
#     self.client = ChatCompletionsClient(endpoint=DEEPSEEK_ENDPOINT,
#                                         credential=AzureKeyCredential(api_key))
#     self.model = model

#   async def get_encode(self, text: str) -> list[int]:
#     return ds_token.encode(text)

#   async def ask(self,
#                 system_msg: str,
#                 user_msgs: str | list[str],
#                 temperature: float = 0) -> tuple[str, LLMUsage]:
#     if isinstance(user_msgs, str):
#       user_msgs = [user_msgs]

#     timer_start = time.time()
#     message = await self.client.complete(
#       messages=[UserMessage(content=system_msg), *[UserMessage(content=msg) for msg in user_msgs]],
#       temperature=temperature,
#       top_p=1,
#       model=self.model,
#       max_tokens=2048,
#       stream=True,
#     )

#     inside_think = False
#     response = ''
#     async for update in message:
#       if update.choices and update.choices[0].delta:
#         content = update.choices[0].delta.content
#         if content == "<think>":
#           inside_think = True
#           continue
#         elif content == "</think>":
#           inside_think = False
#           continue

#         if not inside_think:
#           response += content

#       if hasattr(update, "usage"):
#         usage = update.usage
#     timer_end = time.time()

#     system_token = len(await self.get_encode(system_msg))
#     user_token = sum([len(await self.get_encode(msg)) for msg in user_msgs])
#     input_token = usage.prompt_tokens
#     output_token = usage.completion_tokens
#     total_token = input_token + output_token

#     usages = LLMUsage(
#       system_token=system_token,
#       user_token=user_token,
#       output_token=output_token,
#       total_input_token=system_token + user_token,
#       total_token=total_token,
#       latency=int(timer_end - timer_start),
#       llm=self.get_type(),
#     )
#     return response, usages

#   def get_type(self) -> LLMServiceType:
#     return LLMServiceType.DEEPSEEK
