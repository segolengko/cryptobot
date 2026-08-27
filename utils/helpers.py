import math
from datetime import datetime
from typing import Union

def timestamp_to_datetime(ts: Union[int, float]) -> datetime:
    """Convert a unix timestamp (in milliseconds) to a datetime object."""
    return datetime.fromtimestamp(ts / 1000.0)

def datetime_to_timestamp(dt: datetime) -> int:
    """Convert a datetime object to a unix timestamp (in milliseconds)."""
    return int(dt.timestamp() * 1000)

def round_price(price: float, tick_size: float) -> float:
    """Round a price down to the nearest valid tick size."""
    if tick_size <= 0:
        return price
    precision = int(round(-math.log10(tick_size)))
    rounded = math.floor(price / tick_size) * tick_size
    return round(rounded, precision)

def round_quantity(qty: float, step_size: float) -> float:
    """Round a quantity down to the nearest valid step size."""
    if step_size <= 0:
        return qty
    precision = int(round(-math.log10(step_size)))
    rounded = math.floor(qty / step_size) * step_size
    return round(rounded, precision)

def calculate_pnl(entry: float, exit_price: float, qty: float, side: str) -> float:
    """Calculate the Profit and Loss (PnL)."""
    if side.upper() == 'BUY':
        return (exit_price - entry) * qty
    elif side.upper() == 'SELL':
        return (entry - exit_price) * qty
    return 0.0

def calculate_pnl_pct(entry: float, exit_price: float, side: str) -> float:
    """Calculate the Profit and Loss (PnL) as a percentage."""
    if entry <= 0:
        return 0.0
    if side.upper() == 'BUY':
        return (exit_price - entry) / entry
    elif side.upper() == 'SELL':
        return (entry - exit_price) / entry
    return 0.0

def format_currency(amount: float) -> str:
    """Format a float value as a currency string."""
    return f"${amount:,.2f}"
