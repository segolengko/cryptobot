import pytest
from unittest.mock import Mock
from strategy.signal_scorer import SignalScorer, TradeSignal
from indicators.base import SignalDirection
from tests.test_indicators import create_sample_df

@pytest.fixture
def mock_weights():
    weights = Mock()
    weights.rsi = 20
    weights.macd = 20
    weights.bollinger = 20
    weights.harmonic = 20
    weights.order_block = 20
    return weights

@pytest.fixture
def mock_settings():
    settings = Mock()
    settings.DEFAULT_STOP_LOSS_ATR_MULT = 1.5
    settings.DEFAULT_TAKE_PROFIT_RR = 2.0
    return settings

def test_scorer_returns_trade_signal(mock_weights, mock_settings):
    df = create_sample_df(rows=100)
    scorer = SignalScorer(mock_weights, mock_settings)
    signal = scorer.calculate_score(df)
    assert isinstance(signal, TradeSignal)

def test_scorer_score_in_range(mock_weights, mock_settings):
    df = create_sample_df(rows=100)
    scorer = SignalScorer(mock_weights, mock_settings)
    signal = scorer.calculate_score(df)
    assert 0 <= signal.total_score <= 100

def test_scorer_direction_is_valid(mock_weights, mock_settings):
    df = create_sample_df(rows=100)
    scorer = SignalScorer(mock_weights, mock_settings)
    signal = scorer.calculate_score(df)
    assert signal.direction in [SignalDirection.BUY, SignalDirection.SELL, SignalDirection.NEUTRAL]

def test_scorer_has_individual_scores(mock_weights, mock_settings):
    df = create_sample_df(rows=100)
    scorer = SignalScorer(mock_weights, mock_settings)
    signal = scorer.calculate_score(df)
    expected_indicators = ['rsi', 'macd', 'bollinger', 'atr', 'harmonic', 'order_block']
    for name in expected_indicators:
        assert name in signal.individual_scores

def test_scorer_sl_tp_calculation(mock_weights, mock_settings):
    # Use higher volatility to ensure ATR > 0
    df = create_sample_df(rows=100, volatility=2000)
    scorer = SignalScorer(mock_weights, mock_settings)
    signal = scorer.calculate_score(df)
    
    atr_meta = signal.individual_scores.get('atr')
    atr_val = atr_meta.metadata.get('atr_value', 0) if atr_meta else 0
    
    if signal.direction == SignalDirection.BUY and atr_val > 0:
        assert signal.suggested_sl < signal.entry_price
        assert signal.suggested_tp > signal.entry_price
    elif signal.direction == SignalDirection.SELL and atr_val > 0:
        assert signal.suggested_tp < signal.entry_price
        assert signal.suggested_sl > signal.entry_price
    elif signal.direction == SignalDirection.NEUTRAL:
        assert signal.suggested_sl == 0.0
        assert signal.suggested_tp == 0.0
