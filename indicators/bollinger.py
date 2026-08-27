import pandas as pd
import ta
from .base import BaseIndicator, IndicatorSignal, SignalDirection

class BollingerIndicator(BaseIndicator):
    """
    Bollinger Bands Indicator for volatility and breakout detection.
    """
    def __init__(self, window: int = 20, window_dev: float = 2.0, max_score: float = 15.0):
        super().__init__(name="Bollinger", max_score=max_score)
        self.window = window
        self.window_dev = window_dev

    def calculate(self, df: pd.DataFrame) -> IndicatorSignal:
        """
        Calculate Bollinger Bands and determine signal based on price interactions.
        """
        self._validate_dataframe(df, self.window)
        
        bb = ta.volatility.BollingerBands(
            close=df['close'], 
            window=self.window, 
            window_dev=self.window_dev
        )
        
        upper = bb.bollinger_hband().iloc[-1]
        lower = bb.bollinger_lband().iloc[-1]
        middle = bb.bollinger_mavg().iloc[-1]
        
        if pd.isna(upper) or pd.isna(lower):
            return IndicatorSignal(SignalDirection.NEUTRAL, 0, self.max_score, 0, self.name, {})
            
        close_price = df['close'].iloc[-1]
        open_price = df['open'].iloc[-1]
        low_price = df['low'].iloc[-1]
        high_price = df['high'].iloc[-1]
        
        bandwidth = (upper - lower) / middle
        percent_b = (close_price - lower) / (upper - lower) if upper != lower else 0
        
        # Squeeze threshold
        is_squeeze = bandwidth < 0.05
        
        direction = SignalDirection.NEUTRAL
        score = 0.0
        
        # BUY Logic: touch/break lower band and bounce
        if low_price <= lower:
            if close_price > open_price: # Bounce
                direction = SignalDirection.BUY
                if close_price > lower:
                    score = 12.0 # Touch + bounce
                else:
                    score = 15.0 # Break + bounce
                    
        # SELL Logic: touch/break upper band and reject
        elif high_price >= upper:
            if close_price < open_price: # Reject
                direction = SignalDirection.SELL
                if close_price < upper:
                    score = 12.0 # Touch + reject
                else:
                    score = 15.0 # Break + reject
                    
        if direction != SignalDirection.NEUTRAL and is_squeeze:
            score = min(score + 3, self.max_score)
            
        if score == 0:
            direction = SignalDirection.NEUTRAL

        return IndicatorSignal(
            direction=direction,
            score=score,
            max_score=self.max_score,
            confidence=score / self.max_score if self.max_score else 0,
            name=self.name,
            metadata={
                'upper_band': upper,
                'middle_band': middle,
                'lower_band': lower,
                'bandwidth': bandwidth,
                'percent_b': percent_b,
                'is_squeeze': is_squeeze
            }
        )
