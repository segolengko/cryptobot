import pytest
from unittest.mock import Mock, AsyncMock
from risk.position_sizer import PositionSizer
from risk.risk_manager import RiskManager
from indicators.base import SignalDirection

@pytest.fixture
def mock_settings():
    settings = Mock()
    settings.MAX_RISK_PER_TRADE = 0.02
    settings.DEFAULT_STOP_LOSS_ATR_MULT = 1.5
    settings.HIGH_CONFIDENCE_THRESHOLD = 80
    settings.MAX_OPEN_POSITIONS = 3
    settings.DAILY_LOSS_LIMIT = 5.0
    settings.DEFAULT_TAKE_PROFIT_RR = 2.0
    settings.TRAILING_STOP_ACTIVATION_RR = 1.0
    return settings

@pytest.fixture
def mock_repository():
    repo = AsyncMock()
    repo.get_open_trades.return_value = []
    repo.get_daily_pnl.return_value = 0.0
    return repo

def test_position_sizer_fixed_mode(mock_settings):
    sizer = PositionSizer(mock_settings)
    size = sizer.calculate_position_size(equity=1000, entry_price=100, stop_loss=90, atr_value=5, mode='fixed')
    assert size == 2.0

def test_position_sizer_atr_mode(mock_settings):
    sizer = PositionSizer(mock_settings)
    size = sizer.calculate_position_size(equity=1000, entry_price=100, stop_loss=90, atr_value=5, mode='atr')
    assert pytest.approx(size, 0.01) == 2.66

def test_position_sizer_hybrid_mode(mock_settings):
    sizer = PositionSizer(mock_settings)
    size = sizer.calculate_position_size(equity=1000, entry_price=100, stop_loss=90, atr_value=5, mode='hybrid')
    assert pytest.approx(size, 0.01) == 2.33

def test_position_sizer_confidence_adjustment(mock_settings):
    sizer = PositionSizer(mock_settings)
    size_high = sizer.adjust_for_confidence(10.0, 0.85)
    assert size_high == 12.0
    
    size_low = sizer.adjust_for_confidence(10.0, 0.5)
    assert size_low == 8.0
    
    size_mid = sizer.adjust_for_confidence(10.0, 0.7)
    assert size_mid == 10.0

def test_risk_manager_stop_loss_buy(mock_settings, mock_repository):
    rm = RiskManager(mock_settings, mock_repository)
    sl = rm.calculate_stop_loss(entry_price=100, direction=SignalDirection.BUY, atr_value=5)
    assert sl == 92.5

def test_risk_manager_stop_loss_sell(mock_settings, mock_repository):
    rm = RiskManager(mock_settings, mock_repository)
    sl = rm.calculate_stop_loss(entry_price=100, direction=SignalDirection.SELL, atr_value=5)
    assert sl == 107.5

def test_risk_manager_take_profit(mock_settings, mock_repository):
    rm = RiskManager(mock_settings, mock_repository)
    tp_buy = rm.calculate_take_profit(entry_price=100, stop_loss=90, direction=SignalDirection.BUY)
    assert tp_buy == 120
    
    tp_sell = rm.calculate_take_profit(entry_price=100, stop_loss=110, direction=SignalDirection.SELL)
    assert tp_sell == 80

def test_risk_manager_trailing_stop(mock_settings, mock_repository):
    rm = RiskManager(mock_settings, mock_repository)
    new_sl = rm.should_trailing_stop(entry_price=100, current_price=115, stop_loss=90, direction=SignalDirection.BUY, atr_value=5)
    assert new_sl == 110
