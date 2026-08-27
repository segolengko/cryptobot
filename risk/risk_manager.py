from typing import Tuple, Optional
from config.settings import Settings
from database.repository import Repository
from indicators.base import SignalDirection

class RiskManager:
    """
    Handles risk management logic including stop loss, take profit, and trading limits.
    """

    def __init__(self, settings: Settings, repository: Repository):
        self.settings = settings
        self.repository = repository

    async def can_open_trade(self) -> Tuple[bool, str]:
        """
        Checks if a new trade can be opened based on risk parameters.
        """
        open_trades = await self.repository.get_open_trades()
        if len(open_trades) >= self.settings.MAX_OPEN_POSITIONS:
            return False, 'MAX_OPEN_POSITIONS_REACHED'

        daily_pnl_pct = await self.repository.get_daily_pnl()
        if daily_pnl_pct <= -self.settings.DAILY_LOSS_LIMIT:
            return False, 'DAILY_LOSS_LIMIT_REACHED'

        return True, ''

    def calculate_stop_loss(self, entry_price: float, direction: SignalDirection, atr_value: float, order_block_level: Optional[float] = None) -> float:
        """
        Calculates the stop loss price based on ATR and optionally Order Block levels.
        """
        atr_offset = atr_value * self.settings.DEFAULT_STOP_LOSS_ATR_MULT

        if direction == SignalDirection.BUY:
            sl_atr = entry_price - atr_offset
            if order_block_level is not None and order_block_level > sl_atr and order_block_level < entry_price:
                return order_block_level
            return sl_atr
        else:
            sl_atr = entry_price + atr_offset
            if order_block_level is not None and order_block_level < sl_atr and order_block_level > entry_price:
                return order_block_level
            return sl_atr

    def calculate_take_profit(self, entry_price: float, stop_loss: float, direction: SignalDirection, rr_ratio: float = None) -> float:
        """
        Calculates the take profit price based on the risk-reward ratio.
        """
        if rr_ratio is None:
            rr_ratio = self.settings.DEFAULT_TAKE_PROFIT_RR

        if direction == SignalDirection.BUY:
            return entry_price + (entry_price - stop_loss) * rr_ratio
        else:
            return entry_price - (stop_loss - entry_price) * rr_ratio

    def should_trailing_stop(self, entry_price: float, current_price: float, stop_loss: float, direction: SignalDirection, atr_value: float) -> Optional[float]:
        """
        Determines if a trailing stop should be applied and returns the new stop loss.
        """
        if direction == SignalDirection.BUY:
            risk = entry_price - stop_loss
            profit = current_price - entry_price
            if risk > 0 and (profit / risk) >= self.settings.TRAILING_STOP_ACTIVATION_RR:
                new_sl = current_price - atr_value
                if new_sl > stop_loss:
                    return new_sl
        else:
            risk = stop_loss - entry_price
            profit = entry_price - current_price
            if risk > 0 and (profit / risk) >= self.settings.TRAILING_STOP_ACTIVATION_RR:
                new_sl = current_price + atr_value
                if new_sl < stop_loss:
                    return new_sl
        return None

    async def check_exit_conditions(self, trade, current_price: float) -> Tuple[bool, str]:
        """
        Checks if the trade should be closed based on current price.
        Returns (True, 'reason') or (False, '').
        """
        direction = getattr(trade, 'direction', trade.get('direction') if isinstance(trade, dict) else None)
        sl = getattr(trade, 'stop_loss', trade.get('stop_loss') if isinstance(trade, dict) else None)
        tp = getattr(trade, 'take_profit', trade.get('take_profit') if isinstance(trade, dict) else None)

        if isinstance(direction, str):
            direction = SignalDirection(direction)

        if direction == SignalDirection.BUY:
            if sl and current_price <= sl:
                return True, 'STOP_LOSS'
            if tp and current_price >= tp:
                return True, 'TAKE_PROFIT'
        else:
            if sl and current_price >= sl:
                return True, 'STOP_LOSS'
            if tp and current_price <= tp:
                return True, 'TAKE_PROFIT'

        return False, ''
