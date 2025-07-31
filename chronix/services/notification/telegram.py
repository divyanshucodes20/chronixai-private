import aiohttp

from chronix.logger import log
from chronix.services.llm.llm_service import LLMUsage
from chronix.services.notification.notification import NotificationService


class TelegramNotificationService(NotificationService):

    def __init__(self,
                 bot_token: str,
                 chat_id: str,
                 error_chat_id: str | None = None) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.error_chat_id = error_chat_id or chat_id

    async def _emit(self, msg: str, chat_id: str | None = None):
        chat_id = chat_id or self.chat_id
        try:
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
            payload = {"chat_id": chat_id, "text": msg}
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload) as res:
                    if res.status != 200:
                        log.error(
                            f"Error while sending message to telegram: {await res.text()}"
                        )
                        res.raise_for_status()
        except Exception as e:
            log.error(f"Error while sending message to telegram: {str(e)}")

    async def emit(self, msg: str):
        await self._emit(msg)

    async def emit_error(self, msg: str):
        await self._emit(msg, self.error_chat_id)

    async def emit_pr_open(self, repo_url: str, pr_no: str | int):
        msg = f"New PR Opened ✌🏻 \nRepo: {repo_url}\nPR URL: {pr_no}"
        await self._emit(msg)

    async def emit_pr_fullfilled(self, repo_url: str, pr_no: str | int,
                                 fullfilled_type: str):
        msg = f"PR Fullfilled. \nRepo: {repo_url}\nPR URL: {pr_no}\nFullfilled Type: {fullfilled_type}"
        await self._emit(msg)

    async def emit_new_installation(self, user: str, whitelisted: str,
                                    installation_type: str):
        msg = f"New installation 🎉 \n\nUser: {user}\nWhitelisted: {whitelisted}\nInstallation_type: {installation_type}"  # noqa
        await self._emit(msg, chat_id=self.error_chat_id)

    async def emit_installation_removed(self, user: str):
        msg = f"Installation Removed 🚨 \nUser: {user}"
        await self._emit(msg, chat_id=self.error_chat_id)

    async def emit_installation_suspend(self, user: str):
        msg = f"Installation Suspended 🚨 \nUser: {user}"
        await self._emit(msg, chat_id=self.error_chat_id)

    async def emit_installation_unsuspend(self, user: str):
        msg = f"Installation Unsuspended 🎉 \nUser: {user}"
        await self._emit(msg, chat_id=self.error_chat_id)

    async def emit_new_pr_review_request(self, repo_url: str,
                                         pr_no: str | int):
        msg = f"New PR Review Request✌🏻 \nUser: {repo_url}\nPR URL: {pr_no}"
        await self._emit(msg)

    async def emit_not_whitelisted_request(self, repo_url: str):
        msg = f"PR Review Request from non-whitelisted repo 👀 \nUser: {repo_url}"
        await self._emit(msg, chat_id=self.error_chat_id)

    async def llm_error(self, error_msg: str | None = None):
        msg = "🚨llm error."
        if error_msg:
            msg += f"\nError: {error_msg}"
        await self._emit(msg, chat_id=self.error_chat_id)

    async def emit_usages(self,
                          user_id: str,
                          usages: LLMUsage,
                          user_name: str | None = None,
                          purpose: str | None = None):
        msg = (f"📊 Usages:\n"
               f"System Token: {usages.system_token}\n"
               f"User Token: {usages.user_token}\n"
               f"Output Token: {usages.output_token}\n"
               f"Total Token: {usages.total_token}\n"
               f"Max Token: {usages.max_token}\n"
               f"Remaining Token: {usages.remaining_token}\n"
               f"Latency: {usages.latency}s\n\n"
               f"User ID: {user_id}")
        if user_name:
            msg += f"\nUser Name: {user_name}"
        if purpose:
            msg += f"\nPurpose: {purpose}"
        await self._emit(msg)

    async def emit_suggestions_generated(self,
                                         repo_url: str,
                                         inital_count: int,
                                         final_count: int,
                                         level2_count: int,
                                         tools_count: int,
                                         tools_latency: int | float,
                                         request_id: str | None = None):
        msg = (f"📝 Suggestions Generated:"
               f"\nInitial Count: {inital_count}"
               f"\nFinal Count: {final_count}"
               f"\nLevel2 Count: {level2_count}"
               f"\nTools Count: {tools_count}"
               f"\nTools Latency: {int(tools_latency)}s"
               f"\nRepo: {repo_url}")
        if request_id:
            msg += f"\nRequest ID: {request_id}"
        await self._emit(msg)
