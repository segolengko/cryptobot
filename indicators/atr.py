import pandas as pd
import ta
from .base import BaseIndicator, IndicatorSignal, SignalDirection

class ATRIndicator(BaseIndicator):
    """
    ATR Indicator for evaluating asset volatility.
    """
    def __init__(self, window: int = 14):
        super().__init__(name="ATR", max_score=0.0)
        self.window = window

    def calculate(self, df: pd.DataFrame) -> IndicatorSignal:
        """
        Calculate Average True Range and characterize the volatility state.
        """
        self._validate_dataframe(df, self.window)
        
        atr_indicator = ta.volatility.AverageTrueRange(
            high=df['high'], 
            low=df['low'], 
            close=df['close'], 
            window=self.window
        )
        
        atr = atr_indicator.average_true_range().iloc[-1]
        
        if pd.isna(atr):
            return IndicatorSignal(SignalDirection.NEUTRAL, 0, 0, 0, self.name, {})
            
        close_price = df['close'].iloc[-1]
        atr_percentage = (atr / close_price) * 100
        
        if atr_percentage < 1:
            vol_level = "LOW"
        elif atr_percentage > 3:
            vol_level = "HIGH"
        else:
            vol_level = "MEDIUM"

        return IndicatorSignal(
            direction=SignalDirection.NEUTRAL,
            score=0.0,
            max_score=0.0,
            confidence=0.0,
            name=self.name,
            metadata={
                'atr_value': atr,
                'atr_percentage': atr_percentage,
                'volatility_level': vol_level,
                'suggested_sl_distance': atr * 1.5
            }
        )
