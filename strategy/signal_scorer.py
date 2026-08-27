import pandas as pd
from datetime import datetime
from dataclasses import dataclass
from typing import Dict

from indicators.base import IndicatorSignal, SignalDirection
from config.pairs import ScoringWeights
from config.settings import Settings

from indicators.rsi import RSIIndicator
from indicators.macd import MACDIndicator
from indicators.bollinger import BollingerIndicator
from indicators.atr import ATRIndicator
from patterns.harmonic import HarmonicPatternDetector
from patterns.order_block import OrderBlockDetector


@dataclass
class TradeSignal:
    direction: SignalDirection
    total_score: float  # 0-100
    confidence: float  # 0.0-1.0
    individual_scores: Dict[str, IndicatorSignal]
    entry_price: float
    suggested_sl: float
    suggested_tp: float
    timestamp: datetime


class SignalScorer:
    """
    Evaluates market data using multiple indicators and scores the result.
    """

    def __init__(self, weights: ScoringWeights, settings: Settings):
        """
        Initializes the signal scorer with weights and indicator instances.
        """
        self.weights = weights
        self.settings = settings

        self.indicators = {
            'rsi': RSIIndicator(),
            'macd': MACDIndicator(),
            'bollinger': BollingerIndicator(),
            'atr': ATRIndicator(),
            'harmonic': HarmonicPatternDetector(),
            'order_block': OrderBlockDetector()
        }

    def calculate_score(self, df: pd.DataFrame) -> TradeSignal:
        """
        Runs all indicators on the DataFrame and calculates a final score based on weighting.
        """
        individual_scores = {}
        for name, indicator in self.indicators.items():
            individual_scores[name] = indicator.calculate(df)

        buy_score = 0.0
        sell_score = 0.0

        weights_map = {
            'rsi': self.weights.rsi,
            'macd': self.weights.macd,
            'bollinger': self.weights.bollinger,
            'harmonic': self.weights.harmonic,
            'order_block': self.weights.order_block
        }

        for name, signal in individual_scores.items():
            # ATR is a utility indicator and doesn't contribute to direction score
            if name == 'atr' or signal.max_score <= 0:
                continue
                
            weight = weights_map.get(name, 0)
            weighted_score = (signal.score / signal.max_score) * weight

            if signal.direction == SignalDirection.BUY:
                buy_score += weighted_score
            elif signal.direction == SignalDirection.SELL:
                sell_score += weighted_score

        total_score = max(buy_score, sell_score)

        if buy_score > sell_score:
            direction = SignalDirection.BUY
        elif sell_score > buy_score:
            direction = SignalDirection.SELL
        else:
            direction = SignalDirection.NEUTRAL
            total_score = 0.0

        confidence = min(total_score / 100.0, 1.0)

        entry_price = float(df['close'].iloc[-1])

        # ATR calculation for SL/TP
        atr_signal = individual_scores.get('atr')
        atr_value = 0.0
        if atr_signal and atr_signal.metadata:
            atr_value = float(atr_signal.metadata.get('atr_value', atr_signal.metadata.get('atr', 0.0)))

        atr_mult = self.settings.DEFAULT_STOP_LOSS_ATR_MULT
        rr_ratio = self.settings.DEFAULT_TAKE_PROFIT_RR

        if direction == SignalDirection.BUY:
            suggested_sl = entry_price - (atr_value * atr_mult)
            suggested_tp = entry_price + ((entry_price - suggested_sl) * rr_ratio)
        elif direction == SignalDirection.SELL:
            suggested_sl = entry_price + (atr_value * atr_mult)
            suggested_tp = entry_price - ((suggested_sl - entry_price) * rr_ratio)
        else:
            suggested_sl = 0.0
            suggested_tp = 0.0

        return TradeSignal(
            direction=direction,
            total_score=total_score,
            confidence=confidence,
            individual_scores=individual_scores,
            entry_price=entry_price,
            suggested_sl=suggested_sl,
            suggested_tp=suggested_tp,
            timestamp=datetime.now()
        )
