"""Entry point for running the bot."""

import asyncio
import sys

from algerian_rag_bot.bot.telegram_bot import run_bot
from algerian_rag_bot.api.main import app
from algerian_rag_bot.config import get_settings
from algerian_rag_bot.utils.logger import configure_logging

settings = get_settings()


def main():
    """Main entry point."""
    configure_logging(settings.DEBUG)
    
    if len(sys.argv) > 1 and sys.argv[1] == "api":
        # Run API server
        import uvicorn
        uvicorn.run(
            "algerian_rag_bot.api.main:app",
            host=settings.API_HOST,
            port=settings.API_PORT,
            reload=settings.DEBUG
        )
    else:
        # Run Telegram bot
        asyncio.run(run_bot())


if __name__ == "__main__":
    main()