import sys
from loguru import logger
import os

def setup_logger(level: str = "INFO"):
    """
    Configure loguru logger with console and file handlers.
    
    Args:
        level: Minimum log level (e.g., 'DEBUG', 'INFO', 'WARNING').
    """
    logger.remove()
    
    logger.add(
        sys.stderr,
        level=level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    )
    
    os.makedirs("logs", exist_ok=True)
    logger.add(
        "logs/bot.log",
        rotation="10 MB",
        retention="30 days",
        level=level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
    )

    logger.info(f"Logger configured at level {level}")
