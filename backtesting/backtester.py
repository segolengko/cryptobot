import pandas as pd
import numpy as np
import asyncio
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from loguru import logger

# Import necessary dependencies (assume they exist based on project structure)
from strategy.signal_scorer import SignalScorer
from indicators.base import SignalDirection
from config.settings import Settings

@dataclass
class BacktestResult:
    """Dataclass holding the results of a backtest."""
    trades: List[Dict[str, Any]]
    initial_balance: float
    final_balance: float
    equity_curve: List[float]
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    total_pnl: float
    total_pnl_pct: float
    max_drawdown: float
    max_drawdown_pct: float
    profit_factor: float
    sharpe_ratio: float
    sortino_ratio: float
    avg_trade_duration: float
    best_trade: float
    worst_trade: float
    buy_and_hold_pnl: float

class Backtester:
    """
    Backtester module for evaluating trading strategies on historical data.
    """
    def __init__(self, scorer: SignalScorer, settings: Settings, initial_balance: float = 10000.0):
        self.scorer = scorer
        self.settings = settings
        self.initial_balance = initial_balance
        self.slippage = 0.0005  # 0.05% simulated slippage
        self.fee = 0.001        # 0.1% exchange fee

    def run(self, df: pd.DataFrame, pair: str) -> BacktestResult:
        """
        Run the backtest candle-by-candle through the provided DataFrame.
        """
        logger.info(f"Starting backtest for {pair} with {len(df)} candles.")
        lookback = 100
        
        balance = self.initial_balance
        equity_curve = []
        trades = []
        
        position = None
        entry_price = 0.0
        entry_time = None
        sl = 0.0
        tp = 0.0
        position_size = 0.0
        
        for i in range(lookback, len(df)):
            current_idx = df.index[i]
            current_row = df.iloc[i]
            
            # Record equity
            if position == 'BUY':
                current_equity = balance + (current_row['close'] - entry_price) * position_size
            elif position == 'SELL':
                current_equity = balance + (entry_price - current_row['close']) * position_size
            else:
                current_equity = balance
            equity_curve.append(current_equity)

            # Check exits
            if position:
                exit_price = 0.0
                exit_reason = None
                
                if position == 'BUY':
                    if current_row['low'] <= sl:
                        exit_price = sl
                        exit_reason = 'SL'
                    elif current_row['high'] >= tp:
                        exit_price = tp
                        exit_reason = 'TP'
                elif position == 'SELL':
                    if current_row['high'] >= sl:
                        exit_price = sl
                        exit_reason = 'SL'
                    elif current_row['low'] <= tp:
                        exit_price = tp
                        exit_reason = 'TP'
                        
                if exit_reason:
                    # Apply slippage and fees
                    exit_price = exit_price * (1 - self.slippage) if position == 'BUY' else exit_price * (1 + self.slippage)
                    
                    if position == 'BUY':
                        pnl = (exit_price - entry_price) * position_size
                    else:
                        pnl = (entry_price - exit_price) * position_size
                        
                    exit_value = exit_price * position_size
                    fee_paid = exit_value * self.fee
                    pnl -= fee_paid
                    
                    pnl_pct = pnl / balance
                    balance += pnl
                    
                    timestamp_val = current_row.get('timestamp', current_idx)
                    duration = (timestamp_val - entry_time).total_seconds() / 60.0 if isinstance(timestamp_val, pd.Timestamp) and isinstance(entry_time, pd.Timestamp) else 0
                    
                    trades.append({
                        'pair': pair,
                        'side': position,
                        'entry_price': entry_price,
                        'exit_price': exit_price,
                        'entry_time': entry_time,
                        'exit_time': timestamp_val,
                        'pnl': pnl,
                        'pnl_pct': pnl_pct,
                        'exit_reason': exit_reason,
                        'duration': duration
                    })
                    
                    position = None
                    continue

            # Entry Logic
            if not position:
                window_df = df.iloc[i-lookback:i+1]
                signal = self.scorer.calculate_score(window_df)
                
                if signal.total_score >= self.settings.ENTRY_SCORE_THRESHOLD:
                    if signal.direction == SignalDirection.BUY:
                        position = 'BUY'
                        entry_price = current_row['close'] * (1 + self.slippage)
                    elif signal.direction == SignalDirection.SELL:
                        position = 'SELL'
                        entry_price = current_row['close'] * (1 - self.slippage)
                    
                    if position:
                        entry_time = current_row.get('timestamp', current_idx)
                        sl = signal.suggested_sl
                        tp = signal.suggested_tp
                        
                        risk_amount = balance * self.settings.MAX_RISK_PER_TRADE
                        risk_per_unit = abs(entry_price - sl)
                        
                        if risk_per_unit > 0:
                            position_size = risk_amount / risk_per_unit
                            entry_value = entry_price * position_size
                            balance -= entry_value * self.fee
                        else:
                            position = None

        # Close any open position at the end
        if position:
            current_row = df.iloc[-1]
            exit_price = current_row['close']
            exit_price = exit_price * (1 - self.slippage) if position == 'BUY' else exit_price * (1 + self.slippage)
            
            if position == 'BUY':
                pnl = (exit_price - entry_price) * position_size
            else:
                pnl = (entry_price - exit_price) * position_size
                
            exit_value = exit_price * position_size
            fee_paid = exit_value * self.fee
            pnl -= fee_paid
            
            pnl_pct = pnl / balance
            balance += pnl
            
            timestamp_val = current_row.get('timestamp', df.index[-1])
            duration = (timestamp_val - entry_time).total_seconds() / 60.0 if isinstance(timestamp_val, pd.Timestamp) and isinstance(entry_time, pd.Timestamp) else 0
            
            trades.append({
                'pair': pair,
                'side': position,
                'entry_price': entry_price,
                'exit_price': exit_price,
                'entry_time': entry_time,
                'exit_time': timestamp_val,
                'pnl': pnl,
                'pnl_pct': pnl_pct,
                'exit_reason': 'END_OF_DATA',
                'duration': duration
            })

        # Calculate final metrics
        from .performance import PerformanceAnalyzer
        
        result = BacktestResult(
            trades=trades,
            initial_balance=self.initial_balance,
            final_balance=balance,
            equity_curve=equity_curve,
            total_trades=len(trades),
            winning_trades=len([t for t in trades if t['pnl'] > 0]),
            losing_trades=len([t for t in trades if t['pnl'] <= 0]),
            win_rate=0.0,
            total_pnl=balance - self.initial_balance,
            total_pnl_pct=(balance - self.initial_balance) / self.initial_balance,
            max_drawdown=0.0,
            max_drawdown_pct=0.0,
            profit_factor=0.0,
            sharpe_ratio=0.0,
            sortino_ratio=0.0,
            avg_trade_duration=0.0,
            best_trade=max([t['pnl'] for t in trades]) if trades else 0.0,
            worst_trade=min([t['pnl'] for t in trades]) if trades else 0.0,
            buy_and_hold_pnl=0.0
        )
        
        analyzer = PerformanceAnalyzer(result)
        summary = analyzer.generate_summary()
        
        result.win_rate = summary.get('win_rate', 0.0)
        result.max_drawdown = summary.get('max_drawdown', 0.0)
        result.max_drawdown_pct = summary.get('max_drawdown_pct', 0.0)
        result.profit_factor = summary.get('profit_factor', 0.0)
        result.sharpe_ratio = summary.get('sharpe_ratio', 0.0)
        result.sortino_ratio = summary.get('sortino_ratio', 0.0)
        result.avg_trade_duration = summary.get('avg_trade_duration', 0.0)
        
        if len(df) > 0:
            start_price = df.iloc[0]['close']
            end_price = df.iloc[-1]['close']
            buy_hold_qty = self.initial_balance / start_price
            result.buy_and_hold_pnl = (end_price - start_price) * buy_hold_qty
        
        return result

    async def run_with_download(self, pair: str, timeframe: str, start_date: str, end_date: str, exchange_client) -> BacktestResult:
        """
        Download historical data and run backtest.
        """
        logger.info(f"Downloading historical data for {pair} {timeframe}")
        start_ts = int(pd.Timestamp(start_date).timestamp() * 1000)
        end_ts = int(pd.Timestamp(end_date).timestamp() * 1000)
        
        all_ohlcv = []
        current_ts = start_ts
        
        while current_ts < end_ts:
            try:
                ohlcv = await exchange_client.fetch_ohlcv(pair, timeframe, since=current_ts, limit=1000)
                if not ohlcv:
                    break
                all_ohlcv.extend(ohlcv)
                current_ts = ohlcv[-1][0] + 1
            except Exception as e:
                logger.error(f"Error fetching data: {e}")
                break
                
        if not all_ohlcv:
            raise ValueError("No data downloaded")
            
        df = pd.DataFrame(all_ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        
        return self.run(df, pair)
