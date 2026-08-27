import asyncio
from typing import Optional, List, Dict
from datetime import datetime
from loguru import logger

from strategy.signal_scorer import SignalScorer, TradeSignal
from indicators.base import SignalDirection
from core.data_feed import DataFeedManager
from config.settings import Settings


class StrategyManager:
    """
    Manages trading strategies, evaluates multiple timeframes, and handles pair cooldowns.
    """

    def __init__(self, data_feed: DataFeedManager, scorer: SignalScorer, settings: Settings):
        self.data_feed = data_feed
        self.scorer = scorer
        self.settings = settings
        self.last_signal_time: Dict[str, datetime] = {}

    async def analyze_pair(self, pair: str) -> Optional[TradeSignal]:
        """
        Analyzes a single trading pair using multi-timeframe analysis.
        """
        # Check cooldown
        last_time = self.last_signal_time.get(pair)
        if last_time:
            elapsed = (datetime.now() - last_time).total_seconds()
            if elapsed < self.settings.TRADE_COOLDOWN_SECONDS:
                return None

        try:
            mtf_data = await self.data_feed.get_multi_timeframe_data(pair, timeframes=['5m', '15m'])
            if '5m' not in mtf_data or '15m' not in mtf_data:
                return None

            df_5m = mtf_data['5m']
            df_15m = mtf_data['15m']

            signal_5m = self.scorer.calculate_score(df_5m)
            signal_15m = self.scorer.calculate_score(df_15m)

            if signal_5m.direction == SignalDirection.NEUTRAL or signal_15m.direction == SignalDirection.NEUTRAL:
                return None

            # Both timeframes must agree on direction
            if signal_5m.direction != signal_15m.direction:
                return None

            # Check if 5m signal meets the entry threshold
            if signal_5m.total_score >= self.settings.ENTRY_SCORE_THRESHOLD:
                # Update cooldown
                self.last_signal_time[pair] = datetime.now()
                return signal_5m

        except Exception as e:
            logger.error(f"Error analyzing pair {pair}: {e}")

        return None

    async def analyze_all_pairs(self, pairs: List[str]) -> List[TradeSignal]:
        """
        Analyzes multiple pairs concurrently and returns actionable signals.
        """
        tasks = [self.analyze_pair(pair) for pair in pairs]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        actionable_signals = []
        for pair, result in zip(pairs, results):
            if isinstance(result, Exception):
                logger.error(f"Failed to analyze {pair}: {result}")
            elif result is not None:
                actionable_signals.append(result)

        return actionable_signals
