"""Bot middleware for rate limiting and logging."""

import time
from typing import Callable, Any

from telegram import Update
from telegram.ext import ContextTypes

from algerian_rag_bot.utils.logger import get_logger

logger = get_logger(__name__)


class RateLimiter:
    """Simple in-memory rate limiter."""
    
    def __init__(self, max_requests: int = 30, window: int = 60):
        self.max_requests = max_requests
        self.window = window
        self.requests = {}
    
    def is_allowed(self, user_id: str) -> bool:
        """Check if user is within rate limit."""
        now = time.time()
        
        if user_id not in self.requests:
            self.requests[user_id] = []
        
        # Clean old requests
        self.requests[user_id] = [
            req_time for req_time in self.requests[user_id]
            if now - req_time < self.window
        ]
        
        if len(self.requests[user_id]) >= self.max_requests:
            return False
        
        self.requests[user_id].append(now)
        return True


rate_limiter = RateLimiter()


async def rate_limit_middleware(
    handler: Callable,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> Any:
    """Rate limiting middleware."""
    user_id = str(update.effective_user.id)
    
    if not rate_limiter.is_allowed(user_id):
        await update.message.reply_text(
            "⏱️ لقد تجاوزت الحد المسموح من الطلبات. يرجى الانتظار دقيقة."
        )
        return None
    
    return await handler(update, context)


async def logging_middleware(
    handler: Callable,
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> Any:
    """Logging middleware."""
    user = update.effective_user
    message = update.message.text if update.message else "callback"
    
    logger.info(f"User {user.id} ({user.username}): {message[:50]}...")
    
    return await handler(update, context)