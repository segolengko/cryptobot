import pandas as pd
import numpy as np
from typing import List, Dict, Any, Optional
from loguru import logger
from dataclasses import dataclass

from indicators.base import BaseIndicator, IndicatorSignal, SignalDirection

@dataclass
class MarketStructure:
    type: str  # 'BOS' or 'CHoCH'
    direction: str  # 'Bullish' or 'Bearish'
    index: int
    price: float

@dataclass
class OrderBlock:
    zone: List[float]  # [low, high]
    type: str  # 'Bullish' or 'Bearish'
    index: int
    fresh: bool = True

@dataclass
class FVG:
    zone: List[float]  # [low, high]
    type: str  # 'Bullish' or 'Bearish'
    index: int
    filled: bool = False

class OrderBlockDetector(BaseIndicator):
    """
    Order Block & SMC (Smart Money Concepts) Detector.
    
    Identifies institutional order blocks, fair value gaps (FVG), and market structure 
    shifts like Break of Structure (BOS) and Change of Character (CHoCH).
    """
    def __init__(self, swing_length: int = 5, proximity_threshold: float = 0.01):
        """
        Args:
            swing_length (int): Period to identify local highs/lows.
            proximity_threshold (float): Threshold to consider price "near" an OB.
        """
        super().__init__(name='order_block', max_score=20.0)
        self.swing_length = swing_length
        self.proximity_threshold = proximity_threshold

    def _identify_swings(self, df: pd.DataFrame) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        highs = []
        lows = []
        
        for i in range(self.swing_length, len(df) - self.swing_length):
            window_high = df['high'].iloc[i-self.swing_length:i+self.swing_length+1]
            window_low = df['low'].iloc[i-self.swing_length:i+self.swing_length+1]
            
            if df['high'].iloc[i] == window_high.max():
                highs.append({'index': df.index[i], 'idx_num': i, 'price': df['high'].iloc[i]})
            if df['low'].iloc[i] == window_low.min():
                lows.append({'index': df.index[i], 'idx_num': i, 'price': df['low'].iloc[i]})
                
        return highs, lows

    def _detect_structure_and_obs(self, df: pd.DataFrame, highs: List[Dict], lows: List[Dict]) -> Tuple[List[MarketStructure], List[OrderBlock]]:
        structures = []
        obs = []
        
        if not highs or not lows:
            return structures, obs

        # A simplistic approach to detect BOS and CHoCH from recent swings
        # Real SMC logic is highly complex, this approximates BOS and corresponding OBs.
        last_high = highs[0]['price']
        last_low = lows[0]['price']
        
        trend = 'Neutral' # 'Bullish', 'Bearish'
        
        for i in range(1, len(df)):
            current_close = df['close'].iloc[i]
            
            # Check for bullish break of previous high
            if current_close > last_high:
                struct_type = 'BOS' if trend == 'Bullish' else 'CHoCH'
                trend = 'Bullish'
                structures.append(MarketStructure(type=struct_type, direction='Bullish', index=df.index[i], price=current_close))
                
                # Identify bullish order block (last bearish candle before the impulse)
                # Walk backward to find the last bearish candle
                for j in range(i-1, max(-1, i-10), -1):
                    if df['close'].iloc[j] < df['open'].iloc[j]:
                        obs.append(OrderBlock(zone=[df['low'].iloc[j], df['high'].iloc[j]], type='Bullish', index=df.index[j]))
                        break
                        
                # Update last high to search for next breaks (simplified)
                future_highs = [h['price'] for h in highs if h['idx_num'] > i]
                if future_highs:
                    last_high = future_highs[0]
                else:
                    last_high = float('inf')
                    
            # Check for bearish break of previous low
            elif current_close < last_low:
                struct_type = 'BOS' if trend == 'Bearish' else 'CHoCH'
                trend = 'Bearish'
                structures.append(MarketStructure(type=struct_type, direction='Bearish', index=df.index[i], price=current_close))
                
                # Identify bearish order block (last bullish candle before impulse)
                for j in range(i-1, max(-1, i-10), -1):
                    if df['close'].iloc[j] > df['open'].iloc[j]:
                        obs.append(OrderBlock(zone=[df['low'].iloc[j], df['high'].iloc[j]], type='Bearish', index=df.index[j]))
                        break
                        
                future_lows = [l['price'] for l in lows if l['idx_num'] > i]
                if future_lows:
                    last_low = future_lows[0]
                else:
                    last_low = -float('inf')

        # Evaluate OB freshness (if price revisited the zone)
        for ob in obs:
            start_idx = df.index.get_loc(ob.index) + 1
            for j in range(start_idx, len(df)):
                curr_low = df['low'].iloc[j]
                curr_high = df['high'].iloc[j]
                
                if ob.type == 'Bullish':
                    if curr_low <= ob.zone[1]: # Price dipped into the bullish OB
                        ob.fresh = False
                        break
                else:
                    if curr_high >= ob.zone[0]: # Price rallied into bearish OB
                        ob.fresh = False
                        break

        return structures, obs

    def _detect_fvgs(self, df: pd.DataFrame) -> List[FVG]:
        fvgs = []
        for i in range(2, len(df)):
            # Bullish FVG: Candle 1 High < Candle 3 Low
            c1_high = df['high'].iloc[i-2]
            c3_low = df['low'].iloc[i]
            
            if c1_high < c3_low:
                fvgs.append(FVG(zone=[c1_high, c3_low], type='Bullish', index=df.index[i-1]))
                
            # Bearish FVG: Candle 1 Low > Candle 3 High
            c1_low = df['low'].iloc[i-2]
            c3_high = df['high'].iloc[i]
            
            if c1_low > c3_high:
                fvgs.append(FVG(zone=[c3_high, c1_low], type='Bearish', index=df.index[i-1]))
                
        # Check if filled
        for fvg in fvgs:
            start_idx = df.index.get_loc(fvg.index) + 1
            for j in range(start_idx, len(df)):
                if fvg.type == 'Bullish' and df['low'].iloc[j] <= fvg.zone[0]:
                    fvg.filled = True
                    break
                elif fvg.type == 'Bearish' and df['high'].iloc[j] >= fvg.zone[1]:
                    fvg.filled = True
                    break
        return [f for f in fvgs if not f.filled]

    def calculate(self, df: pd.DataFrame) -> IndicatorSignal:
        if df.empty or len(df) < self.swing_length * 2:
            return IndicatorSignal(direction=SignalDirection.NEUTRAL, score=0.0, max_score=self.max_score, confidence=0.0, name=self.name, metadata={})
            
        from typing import Tuple # Re-importing to ensure no scope issues from above
        highs, lows = self._identify_swings(df)
        structures, obs = self._detect_structure_and_obs(df, highs, lows)
        fvgs = self._detect_fvgs(df)
        
        current_price = df['close'].iloc[-1]
        
        score = 0.0
        direction = SignalDirection.NEUTRAL
        
        # Check proximity to Order Blocks
        active_ob = None
        for ob in reversed(obs):
            ob_mid = (ob.zone[0] + ob.zone[1]) / 2.0
            dist = abs(current_price - ob_mid) / ob_mid
            
            if dist <= self.proximity_threshold:
                active_ob = ob
                direction = SignalDirection.BUY if ob.type == 'Bullish' else SignalDirection.SELL
                score += 15.0 if ob.fresh else 8.0
                break
                
        if active_ob:
            # Check recent structure
            recent_struct = structures[-1] if structures else None
            if recent_struct and recent_struct.direction == active_ob.type:
                score += 5.0
                
            # Check for FVG confluence
            for fvg in fvgs:
                if fvg.type == active_ob.type and (active_ob.zone[0] <= fvg.zone[1] and active_ob.zone[1] >= fvg.zone[0]):
                    score += 3.0
                    break
                    
        score = min(score, self.max_score)
        
        metadata = {
            'order_blocks': [{'zone': ob.zone, 'type': ob.type, 'fresh': ob.fresh, 'index': str(ob.index)} for ob in obs[-5:]],
            'structure': [{'type': s.type, 'direction': s.direction, 'price': s.price} for s in structures[-3:]],
            'fvg_zones': [{'zone': f.zone, 'type': f.type} for f in fvgs[-5:]],
            'proximity_to_ob': active_ob is not None
        }
        
        return IndicatorSignal(
            direction=direction if score > 0 else SignalDirection.NEUTRAL,
            score=score,
            max_score=self.max_score,
            confidence=score / self.max_score if self.max_score > 0 else 0.0,
            name=self.name,
            metadata=metadata
        )
