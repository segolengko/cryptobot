import pytest
from tests.test_indicators import create_sample_df
from patterns.harmonic import HarmonicPatternDetector
from patterns.order_block import OrderBlockDetector
from indicators.base import SignalDirection, IndicatorSignal

def test_harmonic_returns_valid_signal():
    df = create_sample_df(rows=150)
    detector = HarmonicPatternDetector()
    signal = detector.calculate(df)
    
    assert isinstance(signal, IndicatorSignal)
    assert 0 <= signal.score <= 30.0

def test_harmonic_no_pattern():
    # Random data will likely have no pattern or neutral score
    df = create_sample_df(rows=100)
    detector = HarmonicPatternDetector()
    signal = detector.calculate(df)
    
    if signal.score == 0:
        assert signal.direction == SignalDirection.NEUTRAL

def test_order_block_returns_valid_signal():
    df = create_sample_df(rows=100)
    detector = OrderBlockDetector()
    signal = detector.calculate(df)
    
    assert isinstance(signal, IndicatorSignal)
    assert 0 <= signal.score <= 20.0

def test_order_block_metadata_structure():
    df = create_sample_df(rows=100)
    detector = OrderBlockDetector()
    signal = detector.calculate(df)
    
    assert 'order_blocks' in signal.metadata
    assert 'structure' in signal.metadata
    assert 'fvg_zones' in signal.metadata
    assert 'proximity_to_ob' in signal.metadata
