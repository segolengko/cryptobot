from dataclasses import dataclass
from typing import Dict

@dataclass
class PairConfig:
    """Configuration for a specific trading pair."""
    symbol: str
    enabled: bool
    min_order_size: float
    max_position_size: float
    spread_tolerance: float

@dataclass
class ScoringWeights:
    """Weights for the technical indicators scoring system."""
    rsi: int = 15
    macd: int = 20
    bollinger: int = 15
    harmonic: int = 30
    order_block: int = 20

DEFAULT_PAIRS: Dict[str, PairConfig] = {
    "BTC/USDT": PairConfig("BTC/USDT", True, 0.0001, 0.1, 0.001),
    "ETH/USDT": PairConfig("ETH/USDT", True, 0.001, 1.0, 0.001),
    "SOL/USDT": PairConfig("SOL/USDT", True, 0.1, 50.0, 0.002),
    "BNB/USDT": PairConfig("BNB/USDT", True, 0.01, 10.0, 0.002),
    "XRP/USDT": PairConfig("XRP/USDT", True, 10.0, 5000.0, 0.003),
}

def get_active_pairs() -> Dict[str, PairConfig]:
    """Return a dictionary of only the active trading pairs."""
    return {symbol: config for symbol, config in DEFAULT_PAIRS.items() if config.enabled}

def get_scoring_weights() -> ScoringWeights:
    """Return the configured scoring weights."""
    return ScoringWeights()
