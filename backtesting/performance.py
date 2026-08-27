import pandas as pd
import numpy as np
from typing import List, Tuple, Dict, Any
import matplotlib.pyplot as plt
from dataclasses import dataclass
from loguru import logger

class PerformanceAnalyzer:
    """
    Performance Analyzer for backtest results.
    """
    def __init__(self, result: Any):
        self.result = result
        self.trades = result.trades
        self.equity_curve = result.equity_curve

    def calculate_sharpe_ratio(self, risk_free_rate: float = 0.0) -> float:
        """Calculate annualized Sharpe ratio."""
        if not self.equity_curve or len(self.equity_curve) < 2:
            return 0.0
            
        returns = pd.Series(self.equity_curve).pct_change().dropna()
        if returns.std() == 0:
            return 0.0
            
        mean_return = returns.mean()
        std_return = returns.std()
        
        # Approximate annualization (assuming hourly roughly)
        return (mean_return - risk_free_rate) / std_return * np.sqrt(365 * 24)

    def calculate_sortino_ratio(self, risk_free_rate: float = 0.0) -> float:
        """Calculate annualized Sortino ratio."""
        if not self.equity_curve or len(self.equity_curve) < 2:
            return 0.0
            
        returns = pd.Series(self.equity_curve).pct_change().dropna()
        downside_returns = returns[returns < 0]
        
        if downside_returns.empty or downside_returns.std() == 0:
            return 0.0
            
        mean_return = returns.mean()
        downside_std = downside_returns.std()
        
        return (mean_return - risk_free_rate) / downside_std * np.sqrt(365 * 24)

    def calculate_max_drawdown(self, equity_curve: List[float]) -> Tuple[float, float]:
        """Calculate maximum absolute and percentage drawdown."""
        if not equity_curve:
            return 0.0, 0.0
            
        peak = equity_curve[0]
        max_dd = 0.0
        max_dd_pct = 0.0
        
        for value in equity_curve:
            if value > peak:
                peak = value
            dd = peak - value
            dd_pct = dd / peak if peak > 0 else 0.0
            
            if dd > max_dd:
                max_dd = dd
            if dd_pct > max_dd_pct:
                max_dd_pct = dd_pct
                
        return max_dd, max_dd_pct

    def calculate_profit_factor(self, trades: list) -> float:
        """Calculate profit factor (gross profit / gross loss)."""
        gross_profit = sum([t['pnl'] for t in trades if t['pnl'] > 0])
        gross_loss = abs(sum([t['pnl'] for t in trades if t['pnl'] < 0]))
        
        if gross_loss == 0:
            return float('inf') if gross_profit > 0 else 0.0
            
        return gross_profit / gross_loss

    def calculate_expectancy(self, trades: list) -> float:
        """Calculate expectancy per trade."""
        if not trades:
            return 0.0
            
        wins = [t['pnl'] for t in trades if t['pnl'] > 0]
        losses = [abs(t['pnl']) for t in trades if t['pnl'] < 0]
        
        win_rate = len(wins) / len(trades)
        loss_rate = 1.0 - win_rate
        
        avg_win = sum(wins) / len(wins) if wins else 0.0
        avg_loss = sum(losses) / len(losses) if losses else 0.0
        
        return (win_rate * avg_win) - (loss_rate * avg_loss)

    def generate_summary(self) -> Dict[str, Any]:
        """Generate a complete dictionary of performance metrics."""
        total_trades = len(self.trades)
        if total_trades == 0:
            return {}
            
        wins = len([t for t in self.trades if t['pnl'] > 0])
        
        max_dd, max_dd_pct = self.calculate_max_drawdown(self.equity_curve)
        
        durations = [t.get('duration', 0) for t in self.trades]
        avg_duration = sum(durations) / len(durations) if durations else 0.0
        
        return {
            'total_trades': total_trades,
            'win_rate': wins / total_trades if total_trades > 0 else 0.0,
            'profit_factor': self.calculate_profit_factor(self.trades),
            'expectancy': self.calculate_expectancy(self.trades),
            'sharpe_ratio': self.calculate_sharpe_ratio(),
            'sortino_ratio': self.calculate_sortino_ratio(),
            'max_drawdown': max_dd,
            'max_drawdown_pct': max_dd_pct,
            'avg_trade_duration': avg_duration
        }

    def plot_equity_curve(self, save_path: str = None):
        """Plot the equity curve."""
        if not self.equity_curve:
            logger.warning("No equity curve to plot.")
            return
            
        plt.figure(figsize=(12, 6))
        plt.plot(self.equity_curve, label='Equity', color='blue')
        plt.title('Backtest Equity Curve')
        plt.xlabel('Candles')
        plt.ylabel('Balance')
        plt.grid(True)
        plt.legend()
        
        if save_path:
            plt.savefig(save_path)
            logger.info(f"Equity curve saved to {save_path}")
        else:
            plt.show()
            
        plt.close()

    def plot_trade_distribution(self, save_path: str = None):
        """Plot a histogram of trade PnLs."""
        if not self.trades:
            logger.warning("No trades to plot.")
            return
            
        pnls = [t['pnl'] for t in self.trades]
        
        plt.figure(figsize=(10, 6))
        plt.hist(pnls, bins=50, color='green', alpha=0.7)
        plt.axvline(0, color='red', linestyle='dashed', linewidth=1)
        plt.title('Trade PnL Distribution')
        plt.xlabel('PnL')
        plt.ylabel('Frequency')
        
        if save_path:
            plt.savefig(save_path)
            logger.info(f"Trade distribution saved to {save_path}")
        else:
            plt.show()
            
        plt.close()

    def to_dataframe(self) -> pd.DataFrame:
        """Convert trades to a pandas DataFrame."""
        if not self.trades:
            return pd.DataFrame()
        return pd.DataFrame(self.trades)
