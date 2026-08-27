import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from loguru import logger

from indicators.base import BaseIndicator, IndicatorSignal, SignalDirection

@dataclass
class SwingPoint:
    """Represents a swing point (high or low) in the chart."""
    index: int
    price: float
    type: str  # 'HIGH' or 'LOW'

class HarmonicPatternDetector(BaseIndicator):
    """
    Detects advanced harmonic patterns such as Gartley, Butterfly, Bat, Crab, and Shark.
    
    Harmonic patterns are 5-point chart patterns (X, A, B, C, D) that follow specific
    Fibonacci ratio alignments to predict potential reversal zones.
    """
    
    def __init__(self, min_change_pct: float = 0.5, tolerance: float = 0.03, scan_candles: int = 100):
        """
        Initializes the HarmonicPatternDetector.
        
        Args:
            min_change_pct (float): Minimum percentage change to register a swing (default: 0.5%).
            tolerance (float): Fibonacci ratio matching tolerance (default: 0.03, i.e., 3%).
            scan_candles (int): Number of recent candles to scan for patterns (default: 100).
        """
        super().__init__(name='harmonic', max_score=30.0)
        self.min_change_pct = min_change_pct / 100.0
        self.tolerance = tolerance
        self.scan_candles = scan_candles

    def _get_swing_points(self, df: pd.DataFrame) -> List[SwingPoint]:
        """
        Identifies swing highs and swing lows using a Zigzag-like algorithm.
        
        Args:
            df (pd.DataFrame): DataFrame containing at least 'high' and 'low' columns.
            
        Returns:
            List[SwingPoint]: List of detected swing points.
        """
        swing_points = []
        if len(df) < 2:
            return swing_points

        last_high = df['high'].iloc[0]
        last_low = df['low'].iloc[0]
        last_high_idx = df.index[0]
        last_low_idx = df.index[0]
        
        # 1 = looking for low, -1 = looking for high
        trend = 0 
        
        for i in range(1, len(df)):
            high = df['high'].iloc[i]
            low = df['low'].iloc[i]
            
            if trend == 0:
                if high >= last_low * (1 + self.min_change_pct):
                    trend = -1
                    swing_points.append(SwingPoint(index=last_low_idx, price=last_low, type='LOW'))
                    last_high = high
                    last_high_idx = df.index[i]
                elif low <= last_high * (1 - self.min_change_pct):
                    trend = 1
                    swing_points.append(SwingPoint(index=last_high_idx, price=last_high, type='HIGH'))
                    last_low = low
                    last_low_idx = df.index[i]
            elif trend == 1: # Looking for low
                if low < last_low:
                    last_low = low
                    last_low_idx = df.index[i]
                elif high >= last_low * (1 + self.min_change_pct):
                    swing_points.append(SwingPoint(index=last_low_idx, price=last_low, type='LOW'))
                    trend = -1
                    last_high = high
                    last_high_idx = df.index[i]
            elif trend == -1: # Looking for high
                if high > last_high:
                    last_high = high
                    last_high_idx = df.index[i]
                elif low <= last_high * (1 - self.min_change_pct):
                    swing_points.append(SwingPoint(index=last_high_idx, price=last_high, type='HIGH'))
                    trend = 1
                    last_low = low
                    last_low_idx = df.index[i]
                    
        # Add the last pending point
        if trend == 1:
            swing_points.append(SwingPoint(index=last_low_idx, price=last_low, type='LOW'))
        elif trend == -1:
            swing_points.append(SwingPoint(index=last_high_idx, price=last_high, type='HIGH'))

        return swing_points

    def _match_pattern(self, points: List[SwingPoint]) -> Optional[Dict[str, Any]]:
        """
        Attempts to match a 5-point sequence to known harmonic patterns.
        
        Args:
            points (List[SwingPoint]): Sequence of 5 swing points (X, A, B, C, D).
            
        Returns:
            Optional[Dict[str, Any]]: Pattern details if a match is found, else None.
        """
        if len(points) != 5:
            return None
            
        X, A, B, C, D = [p.price for p in points]
        
        # Calculate retracement ratios
        xa = abs(A - X)
        ab = abs(B - A)
        bc = abs(C - B)
        cd = abs(D - C)
        
        if xa == 0 or ab == 0 or bc == 0:
            return None
            
        xb_ratio = ab / xa
        ac_ratio = bc / ab
        bd_ratio = cd / bc
        xd_ratio = abs(D - X) / xa
        
        is_bullish = points[0].type == 'HIGH' and points[1].type == 'LOW' and points[2].type == 'HIGH' and points[3].type == 'LOW' and points[4].type == 'HIGH'
        is_bearish = points[0].type == 'LOW' and points[1].type == 'HIGH' and points[2].type == 'LOW' and points[3].type == 'HIGH' and points[4].type == 'LOW'
        
        # The pattern usually requires specific types sequence: HIGH-LOW-HIGH-LOW-HIGH etc.
        # But for reversals, if D is LOW -> Bullish reversal.
        if points[4].type == 'LOW':
            variant = 'Bullish'
        elif points[4].type == 'HIGH':
            variant = 'Bearish'
        else:
            return None

        patterns = {
            'Gartley': {'xb': [0.618, 0.618], 'ac': [0.382, 0.886], 'bd': [1.272, 1.618], 'xd': [0.786, 0.786]},
            'Butterfly': {'xb': [0.786, 0.786], 'ac': [0.382, 0.886], 'bd': [1.618, 2.618], 'xd': [1.27, 1.27]},
            'Bat': {'xb': [0.382, 0.500], 'ac': [0.382, 0.886], 'bd': [1.618, 2.618], 'xd': [0.886, 0.886]},
            'Crab': {'xb': [0.382, 0.618], 'ac': [0.382, 0.886], 'bd': [2.240, 3.618], 'xd': [1.618, 1.618]},
            'Shark': {'xb': [0.446, 0.618], 'ac': [1.130, 1.618], 'bd': [0.886, 1.130], 'xd': [0.886, 1.130]}
        }

        best_match = None
        best_error = float('inf')
        
        for name, reqs in patterns.items():
            err_xb = self._check_ratio(xb_ratio, reqs['xb'][0], reqs['xb'][1])
            err_ac = self._check_ratio(ac_ratio, reqs['ac'][0], reqs['ac'][1])
            err_bd = self._check_ratio(bd_ratio, reqs['bd'][0], reqs['bd'][1])
            
            if err_xb <= self.tolerance and err_ac <= self.tolerance and err_bd <= self.tolerance:
                total_error = err_xb + err_ac + err_bd
                if total_error < best_error:
                    best_error = total_error
                    best_match = name
                    
        if best_match:
            # Calculate accuracy based on how close to ideal
            accuracy_pct = 1.0 - (best_error / (3 * self.tolerance))
            
            return {
                'pattern_type': best_match,
                'pattern_variant': variant,
                'points': [X, A, B, C, D],
                'fibonacci_ratios': {'xb': xb_ratio, 'ac': ac_ratio, 'bd': bd_ratio, 'xd': xd_ratio},
                'completion_pct': accuracy_pct,
                'total_error': best_error
            }
            
        return None
        
    def _check_ratio(self, value: float, min_val: float, max_val: float) -> float:
        """Helper to check if a ratio falls within range, returning the error."""
        if min_val <= value <= max_val:
            return 0.0
        return min(abs(value - min_val), abs(value - max_val))

    def calculate(self, df: pd.DataFrame) -> IndicatorSignal:
        """
        Calculates harmonic patterns over the provided DataFrame.
        
        Args:
            df (pd.DataFrame): OHLCV data.
            
        Returns:
            IndicatorSignal: Signal containing direction, score, and metadata.
        """
        if df.empty or len(df) < 5:
            return IndicatorSignal(direction=SignalDirection.NEUTRAL, score=0.0, metadata={})
            
        recent_df = df.tail(self.scan_candles)
        swing_points = self._get_swing_points(recent_df)
        
        if len(swing_points) < 5:
            return IndicatorSignal(direction=SignalDirection.NEUTRAL, score=0.0, metadata={})
            
        # Look at the most recent 5 swing points
        recent_points = swing_points[-5:]
        pattern_data = self._match_pattern(recent_points)
        
        if pattern_data:
            variant = pattern_data['pattern_variant']
            direction = SignalDirection.BUY if variant == 'Bullish' else SignalDirection.SELL
            
            avg_error = pattern_data['total_error'] / 3.0
            if avg_error <= 0.01:
                score = 25.0 + (5.0 * (1.0 - avg_error / 0.01)) # 25-30
            elif avg_error <= 0.02:
                score = 18.0 + (7.0 * (1.0 - (avg_error - 0.01) / 0.01)) # 18-25
            else:
                score = 10.0 + (8.0 * (1.0 - (avg_error - 0.02) / 0.01)) # 10-18
                
            score = min(max(score, 10.0), self.max_score)
            
            # Additional PRZ (Potential Reversal Zone) simple estimate
            D_price = pattern_data['points'][4]
            prz = [D_price * 0.99, D_price * 1.01]
            pattern_data['potential_reversal_zone'] = prz

            return IndicatorSignal(
                direction=direction,
                score=score,
                max_score=self.max_score,
                confidence=score / self.max_score,
                name=self.name,
                metadata=pattern_data
            )
            
        return IndicatorSignal(direction=SignalDirection.NEUTRAL, score=0.0, max_score=self.max_score, confidence=0.0, name=self.name, metadata={})
