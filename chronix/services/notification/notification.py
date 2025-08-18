import abc
import enum

from chronix.config import (DEFAULT_NOTIFICATION_SRV, SLACK_CHANNEL_WEBHOOK,
                            SLACK_ERROR_CHANNEL_WEBHOOK, TELEGRAM_BOT_TOKEN,
                            TELEGRAM_CHAT_ID, TELEGRAM_ERROR_CHAT_ID)
from chronix.services.llm.llm_service import LLMUsage


class NotificationService(abc.ABC):

    @abc.abstractmethod
    async def emit_new_installation(self, user: str, whitelisted: str,
                                    installation_type: str):
        pass

    @abc.abstractmethod
    async def emit_pr_open(self, repo_url: str, pr_no: str | int):
        pass

    @abc.abstractmethod
    async def emit_pr_fullfilled(self, repo_url: str, pr_no: str | int,
                                 fullfilled_type: str):
        pass

    @abc.abstractmethod
    async def emit(self, msg: str):
        pass

    async def emit_error(self, msg: str):
        pass

    @abc.abstractmethod
    async def emit_installation_removed(self, user: str):
        pass

    @abc.abstractmethod
    async def emit_installation_suspend(self, user: str):
        pass

    @abc.abstractmethod
    async def emit_installation_unsuspend(self, user: str):
        pass

    @abc.abstractmethod
    async def emit_new_pr_review_request(self, repo_url: str,
                                         pr_no: str | int):
        pass

    @abc.abstractmethod
    async def emit_not_whitelisted_request(self, repo_url: str):
        pass

    @abc.abstractmethod
    async def llm_error(self, error_msg: str | None = None):
        pass

    @abc.abstractmethod
    async def emit_usages(self,
                          user_id: str,
                          usages: LLMUsage,
                          remaining_tokens: int,
                          user_name: str | None = None,
                          purpose: str | None = None):
        pass

    @abc.abstractmethod
    async def emit_suggestions_generated(self,
                                         repo_url: str,
                                         inital_count: int,
                                         final_count: int,
                                         level2_count: int,
                                         tools_count: int,
                                         tools_latency: int | float,
                                         request_id: str | None = None):
        pass


class NotificationServiceType(str, enum.Enum):
    TELEGRAM = "TELEGRAM"
    NOOP = "NOOP"
    SLACK = "SLACK"


def create_notification_service(type: NotificationServiceType | None = None,
                                **kwargs) -> NotificationService:

    if not type:
        type = NotificationServiceType(DEFAULT_NOTIFICATION_SRV)

    if isinstance(type, str):
        type = NotificationServiceType(type)

    if type == NotificationServiceType.NOOP:
        from .noop import NoopNotificationService
        return NoopNotificationService()

    if type == NotificationServiceType.TELEGRAM:
        from .telegram import TelegramNotificationService
        assert TELEGRAM_BOT_TOKEN, "TELEGRAM_BOT_TOKEN is not set"
        chat_id = kwargs.get("chat_id") or TELEGRAM_CHAT_ID
        error_chat_id = kwargs.get("error_chat_id") or TELEGRAM_ERROR_CHAT_ID
        assert chat_id, "TELEGRAM_CHAT_ID is not set"
        return TelegramNotificationService(bot_token=TELEGRAM_BOT_TOKEN,
                                           chat_id=chat_id,
                                           error_chat_id=error_chat_id)

    if type == NotificationServiceType.SLACK:
        from .slack import SlackNotificationService
        channel_webhook = kwargs.get(
            'channel_webhook') or SLACK_CHANNEL_WEBHOOK
        error_channel_webhook = kwargs.get(
            'error_channel_webhook') or SLACK_ERROR_CHANNEL_WEBHOOK
        assert channel_webhook, "SLACK_CHANNEL_WEBHOOK is not set"

        return SlackNotificationService(
            channel_webhook=channel_webhook,
            error_channel_webhook=error_channel_webhook)

    raise ValueError(f"Unknown notification service type: {type}")
