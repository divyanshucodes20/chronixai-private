import redis

from chronix.config import REDIS_URI
from chronix.logger import log

try:
    redis_client = redis.Redis.from_url(REDIS_URI, decode_responses=True)
except Exception as e:
    log.error(f"Error connecting to Redis: {e}")
