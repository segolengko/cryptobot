import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from indicators.rsi import RSIIndicator
from indicators.macd import MACDIndicator
from indicators.bollinger import BollingerIndicator
from indicators.atr import ATRIndicator
from indicators.base import SignalDirection, IndicatorSignal

def create_sample_df(rows=100, base_price=67000, volatility=500):
    """Generates random but realistic OHLCV data for testing."""
    np.random.seed(42)
    dates = [datetime.now() - timedelta(minutes=i) for i in range(rows)][::-1]
    
    close_prices = [base_price]
    for _ in range(1, rows):
        change = np.random.normal(0, volatility)
        close_prices.append(close_prices[-1] + change)
        
    df = pd.DataFrame({
        'timestamp': dates,
        'open': [p - np.random.uniform(0, volatility/2) for p in close_prices],
        'high': [p + np.random.uniform(0, volatility) for p in close_prices],
        'low': [p - np.random.uniform(0, volatility) for p in close_prices],
        'close': close_prices,
        'volume': np.random.uniform(100, 1000, rows)
    })
    return df

def test_rsi_returns_valid_signal():
    df = create_sample_df()
    indicator = RSIIndicator(period=14, max_score=15.0)
    signal = indicator.calculate(df)
    
    assert isinstance(signal, IndicatorSignal)
    assert 0 <= signal.score <= 15.0
    assert signal.name == "RSI"

def test_rsi_oversold_buy_signal():
    df = create_sample_df(rows=50)
    # Force downtrend
    df['close'] = [67000 - (i * 500) for i in range(50)]
    
    indicator = RSIIndicator(period=14)
    signal = indicator.calculate(df)
    
    assert signal.direction == SignalDirection.BUY
    assert signal.metadata['rsi_value'] < 30

def test_rsi_overbought_sell_signal():
    df = create_sample_df(rows=50)
    # Force uptrend
    df['close'] = [67000 + (i * 500) for i in range(50)]
    
    indicator = RSIIndicator(period=14)
    signal = indicator.calculate(df)
    
    assert signal.direction == SignalDirection.SELL
    assert signal.metadata['rsi_value'] > 70

def test_macd_returns_valid_signal():
    df = create_sample_df()
    indicator = MACDIndicator(max_score=20.0)
    signal = indicator.calculate(df)
    
    assert isinstance(signal, IndicatorSignal)
    assert 0 <= signal.score <= 20.0
    assert signal.name == "MACD"
    assert 'macd_value' in signal.metadata

def test_macd_signal_direction():
    df = create_sample_df(rows=50)
    indicator = MACDIndicator()
    signal = indicator.calculate(df)
    
    assert signal.direction in [SignalDirection.BUY, SignalDirection.SELL, SignalDirection.NEUTRAL]

def test_bollinger_returns_valid_signal():
    df = create_sample_df()
    indicator = BollingerIndicator(max_score=15.0)
    signal = indicator.calculate(df)
    
    assert isinstance(signal, IndicatorSignal)
    assert 0 <= signal.score <= 15.0
    assert signal.name == "Bollinger"
    assert 'bandwidth' in signal.metadata

def test_bollinger_squeeze_detection():
    # Low volatility
    df = create_sample_df(rows=50, volatility=10)
    indicator = BollingerIndicator()
    signal = indicator.calculate(df)
    
    assert 'is_squeeze' in signal.metadata

def test_atr_returns_neutral():
    df = create_sample_df()
    indicator = ATRIndicator()
    signal = indicator.calculate(df)
    
    assert signal.direction == SignalDirection.NEUTRAL
    assert signal.score == 0.0

def test_atr_volatility_metadata():
    df = create_sample_df()
    indicator = ATRIndicator()
    signal = indicator.calculate(df)
    
    assert 'atr_value' in signal.metadata
    assert 'atr_percentage' in signal.metadata
    assert 'volatility_level' in signal.metadata

def test_indicator_validates_dataframe():
    df = pd.DataFrame({'close': [1, 2, 3]}) # Missing columns
    indicator = RSIIndicator()
    
    with pytest.raises(ValueError, match="DataFrame must contain columns"):
        indicator.calculate(df)
        
    df2 = create_sample_df(rows=5) # Not enough rows
    with pytest.raises(ValueError, match="DataFrame must have at least"):
        indicator.calculate(df2)
