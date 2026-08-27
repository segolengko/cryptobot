from abc import ABC, abstractmethod
from dataclasses import dataclass
import pandas as pd
from enum import Enum

class SignalDirection(str, Enum):
    BUY = 'BUY'
    SELL = 'SELL'
    NEUTRAL = 'NEUTRAL'

@dataclass
class IndicatorSignal:
    direction: SignalDirection
    score: float
    max_score: float
    confidence: float
    name: str
    metadata: dict

class BaseIndicator(ABC):
    """
    Abstract base class for all technical indicators.
    """
    def __init__(self, name: str, max_score: float):
        self.name = name
        self.max_score = max_score
    
    @abstractmethod
    def calculate(self, df: pd.DataFrame) -> IndicatorSignal:
        """
        Calculate the indicator and return a signal.
        """
        pass
    
    def _validate_dataframe(self, df: pd.DataFrame, min_periods: int):
        """
        Validate the dataframe has the correct columns and enough rows.
        """
        required_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        if not all(col in df.columns for col in required_cols):
            raise ValueError(f"DataFrame must contain columns: {required_cols}")
        if len(df) < min_periods:
            raise ValueError(f"DataFrame must have at least {min_periods} rows")
