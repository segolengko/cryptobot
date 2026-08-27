import pandas as pd
import ta
from .base import BaseIndicator, IndicatorSignal, SignalDirection

class RSIIndicator(BaseIndicator):
    """
    RSI Indicator for calculating Relative Strength Index.
    """
    def __init__(self, period: int = 14, max_score: float = 15.0):
        super().__init__(name="RSI", max_score=max_score)
        self.period = period

    def calculate(self, df: pd.DataFrame) -> IndicatorSignal:
        """
        Calculate RSI and generate a BUY/SELL/NEUTRAL signal.
        """
        self._validate_dataframe(df, self.period)
        
        rsi_series = ta.momentum.RSIIndicator(close=df['close'], window=self.period).rsi()
        rsi = rsi_series.iloc[-1]
        
        if pd.isna(rsi):
            return IndicatorSignal(SignalDirection.NEUTRAL, 0, self.max_score, 0, self.name, {})

        direction = SignalDirection.NEUTRAL
        score = 0.0
        
        if rsi < 30:
            direction = SignalDirection.BUY
            if rsi < 20:
                score = 15.0
            else:
                score = 8 + (7 * ((30 - rsi) / 10))
        elif rsi > 70:
            direction = SignalDirection.SELL
            if rsi > 80:
                score = 15.0
            else:
                score = 8 + (7 * ((rsi - 70) / 10))
        
        is_divergence = False
        divergence_type = "none"
        
        if len(df) > 5 and not pd.isna(rsi_series.iloc[-5]):
            prev_price = df['close'].iloc[-5]
            curr_price = df['close'].iloc[-1]
            prev_rsi = rsi_series.iloc[-5]
            curr_rsi = rsi
            
            if curr_price < prev_price and curr_rsi > prev_rsi and rsi < 40:
                is_divergence = True
                divergence_type = "bullish"
                if direction == SignalDirection.BUY:
                    score = min(score + 3, self.max_score)
            elif curr_price > prev_price and curr_rsi < prev_rsi and rsi > 60:
                is_divergence = True
                divergence_type = "bearish"
                if direction == SignalDirection.SELL:
                    score = min(score + 3, self.max_score)

        return IndicatorSignal(
            direction=direction,
            score=score,
            max_score=self.max_score,
            confidence=score / self.max_score if self.max_score else 0,
            name=self.name,
            metadata={
                'rsi_value': rsi,
                'is_divergence': is_divergence,
                'divergence_type': divergence_type
            }
        )
