import os

from dotenv import load_dotenv

load_dotenv(dotenv_path='.envrc')

GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID")
GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET")
REDIRECT_URI = os.getenv("REDIRECT_URI", "http://localhost:5000/callback")
GITHUB_API_URL = "https://api.github.com"
DEFAULT_LLM_SRV = os.getenv("DEFAULT_LLM_SRV", "GEMINI")
DEFAULT_NOTIFICATION_SRV = os.getenv("DEFAULT_NOTIFICATION_SRV", "TELEGRAM")
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
GEMINI_MODEL = os.getenv('GEMINI_MODEL', "gemini-2.0-flash")
GEMINI_REASONING_MODEL = os.getenv('GEMINI_REASONING_MODEL')
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-3-haiku-20240307")

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-coder")
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
JWT_SECRET = os.getenv("JWT_SECRET", "supersecretkey")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRATION_MINUTES = os.getenv("JWT_EXPIRATION_MINUTES",
                                   60 * 24 * 365)  # 365 days
TOKEN_KEY = "chronix-auth-token"
DB_URI = os.getenv("DB_URI")
DB_URI_ASYNC = os.getenv("DB_URI_ASYNC")
CLIENT_URL = os.getenv("CLIENT_URL", "http://localhost:8080")
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")
SLACK_CHANNEL_WEBHOOK = os.getenv("SLACK_CHANNEL_WEBHOOK", "")
SLACK_ERROR_CHANNEL_WEBHOOK = os.getenv("SLACK_ERROR_CHANNEL_WEBHOOK", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
TELEGRAM_ERROR_CHAT_ID = os.getenv("TELEGRAM_ERROR_CHAT_ID", "")
CRON_JOB_TRIGGER_PASSWORD = os.getenv("CRON_JOB_TRIGGER_PASSWORD", "")
IS_DEV = os.getenv("IS_DEV", "false").lower() in ("true", "1", "yes")

# Redis configuration
REDIS_URI = os.getenv("REDIS_URI", "redis://localhost:6379/0")
RESEND_API_KEY = os.getenv("RESEND_API_KEY")
CSV_DIR = os.getenv("CSV_DIR", "csv")
FROM_EMAIL = os.getenv("FROM_EMAIL", "noreply@chronixai.dev")
LOW_TOKEN_THRESHOLD = int(os.getenv("LOW_TOKEN_THRESHOLD") or 10000)
REDIS_TTL = int(os.getenv("REDIS_TTL") or 86400)  # IT IS 1 DAY
