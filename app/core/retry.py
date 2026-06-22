import asyncio
import random
import logging
from functools import wraps
from typing import Callable, Type

logger = logging.getLogger(__name__)


def async_retry_with_backoff(
    max_attempts: int = 4,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exceptions: tuple[Type[Exception], ...] = (Exception,),
):
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    if attempt == max_attempts - 1:
                        logger.error("%s failed after %d attempts: %s", func.__name__, max_attempts, e)
                        raise
                    cap = min(max_delay, base_delay * (2 ** attempt))
                    delay = random.uniform(0, cap)
                    logger.warning(
                        "%s attempt %d/%d failed: %s. Retrying in %.2fs...",
                        func.__name__, attempt + 1, max_attempts, e, delay,
                    )
                    await asyncio.sleep(delay)
        return wrapper
    return decorator
