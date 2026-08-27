import pandas as pd
import ta
from .base import BaseIndicator, IndicatorSignal, SignalDirection

class MACDIndicator(BaseIndicator):
    """
    MACD Indicator for calculating trend momentum.
    """
    def __init__(self, window_fast: int = 12, window_slow: int = 26, window_sign: int = 9, max_score: float = 20.0):
        super().__init__(name="MACD", max_score=max_score)
        self.window_fast = window_fast
        self.window_slow = window_slow
        self.window_sign = window_sign

    def calculate(self, df: pd.DataFrame) -> IndicatorSignal:
        """
        Calculate MACD and evaluate signal strength based on crossovers and momentum.
        """
        self._validate_dataframe(df, self.window_slow + self.window_sign)
        
        macd_indicator = ta.trend.MACD(
            close=df['close'], 
            window_slow=self.window_slow, 
            window_fast=self.window_fast, 
            window_sign=self.window_sign
        )
        
        macd_line = macd_indicator.macd()
        signal_line = macd_indicator.macd_signal()
        histogram = macd_indicator.macd_diff()
        
        curr_macd = macd_line.iloc[-1]
        curr_signal = signal_line.iloc[-1]
        curr_hist = histogram.iloc[-1]
        prev_hist = histogram.iloc[-2] if len(histogram) > 1 else 0
        
        if pd.isna(curr_macd) or pd.isna(curr_signal):
            return IndicatorSignal(SignalDirection.NEUTRAL, 0, self.max_score, 0, self.name, {})
            
        crossover_detected = False
        bars_since_cross = -1
        
        # Check last 3 candles for cross
        for i in range(1, 4):
            if len(macd_line) > i:
                if (macd_line.iloc[-i-1] <= signal_line.iloc[-i-1] and macd_line.iloc[-i] > signal_line.iloc[-i]) or \
                   (macd_line.iloc[-i-1] >= signal_line.iloc[-i-1] and macd_line.iloc[-i] < signal_line.iloc[-i]):
                    crossover_detected = True
                    bars_since_cross = i - 1
                    break
        
        direction = SignalDirection.NEUTRAL
        score = 0.0
        
        # BUY Logic
        if curr_macd > curr_signal:
            direction = SignalDirection.BUY
            if crossover_detected:
                score += 10
            if curr_hist > prev_hist and curr_hist > 0:
                score += 5
            if curr_macd > 0:
                score += 5
        # SELL Logic
        elif curr_macd < curr_signal:
            direction = SignalDirection.SELL
            if crossover_detected:
                score += 10
            if curr_hist < prev_hist and curr_hist < 0:
                score += 5
            if curr_macd < 0:
                score += 5
                
        if score == 0:
            direction = SignalDirection.NEUTRAL

        return IndicatorSignal(
            direction=direction,
            score=min(score, self.max_score),
            max_score=self.max_score,
            confidence=score / self.max_score if self.max_score else 0,
            name=self.name,
            metadata={
                'macd_value': curr_macd,
                'signal_value': curr_signal,
                'histogram': curr_hist,
                'crossover_detected': crossover_detected,
                'bars_since_cross': bars_since_cross
            }
        )
