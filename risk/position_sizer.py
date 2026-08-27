from config.settings import Settings

class PositionSizer:
    """
    Calculates position sizes based on equity, risk limits, and volatility.
    """

    def __init__(self, settings: Settings):
        self.settings = settings

    def calculate_position_size(self, equity: float, entry_price: float, stop_loss: float, atr_value: float, mode: str = 'hybrid') -> float:
        """
        Calculates position size using the specified mode.
        Supported modes: 'fixed', 'atr', 'hybrid'
        """
        risk_amount = equity * self.settings.MAX_RISK_PER_TRADE

        size_fixed = 0.0
        price_diff = abs(entry_price - stop_loss)
        if price_diff > 0:
            size_fixed = risk_amount / price_diff

        size_atr = 0.0
        if atr_value > 0:
            size_atr = risk_amount / (atr_value * self.settings.DEFAULT_STOP_LOSS_ATR_MULT)

        if mode == 'fixed':
            size = size_fixed
        elif mode == 'atr':
            size = size_atr
        elif mode == 'hybrid':
            if size_fixed > 0 and size_atr > 0:
                size = (size_fixed + size_atr) / 2
            else:
                size = size_fixed or size_atr
        else:
            size = size_fixed

        return size

    def adjust_for_confidence(self, size: float, confidence: float) -> float:
        """
        Adjusts position size based on signal confidence.
        """
        if confidence >= (self.settings.HIGH_CONFIDENCE_THRESHOLD / 100.0):
            return size * 1.2
        elif confidence < 0.6:
            return size * 0.8
        return size
