import os
from dataclasses import dataclass, field
from typing import List
from dotenv import load_dotenv

load_dotenv()

@dataclass
class Settings:
    """Application settings for the trading bot."""
    
    EXCHANGE_API_KEY: str = os.getenv("EXCHANGE_API_KEY", "")
    EXCHANGE_API_SECRET: str = os.getenv("EXCHANGE_API_SECRET", "")
    
    TRADING_MODE: str = os.getenv("TRADING_MODE", "PAPER")
    
    TIMEFRAMES: List[str] = field(default_factory=lambda: ["5m", "15m"])
    
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///data/trading_bot.db")
    
    DASHBOARD_HOST: str = os.getenv("DASHBOARD_HOST", "0.0.0.0")
    DASHBOARD_PORT: int = int(os.getenv("PORT", os.getenv("DASHBOARD_PORT", "8080")))
    DASHBOARD_SECRET_KEY: str = os.getenv("DASHBOARD_SECRET_KEY", "secret")
    DASHBOARD_PIN: str = os.getenv("DASHBOARD_PIN", "1234")
    
    MAX_RISK_PER_TRADE: float = 0.02
    MAX_DRAWDOWN: float = 0.10
    MAX_OPEN_POSITIONS: int = 5
    DAILY_LOSS_LIMIT: float = 0.05
    
    DEFAULT_STOP_LOSS_ATR_MULT: float = 1.5
    DEFAULT_TAKE_PROFIT_RR: float = 1.5
    TRAILING_STOP_ACTIVATION_RR: float = 1.0
    
    ENTRY_SCORE_THRESHOLD: int = 60
    HIGH_CONFIDENCE_THRESHOLD: int = 80
    
    TRADE_COOLDOWN_SECONDS: int = 300
    
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")


_settings = None

def get_settings() -> Settings:
    """Return the singleton instance of Settings."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
