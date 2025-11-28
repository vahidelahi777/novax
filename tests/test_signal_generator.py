import pytest
import pandas as pd
import numpy as np
from unittest.mock import Mock, patch

from app.signal_generator import SignalGenerator, RiskConfig


class TestSignalGenerator:
    """Test cases for SignalGenerator class"""

    @pytest.fixture
    def sample_df(self):
        """Create sample DataFrame for testing"""
        dates = pd.date_range('2023-01-01', periods=100, freq='5min')
        np.random.seed(42)

        # Generate realistic price data
        base_price = 4185.0
        prices = []
        for i in range(100):
            change = np.random.normal(0, 0.5)
            base_price += change
            high = base_price + abs(np.random.normal(0, 0.2))
            low = base_price - abs(np.random.normal(0, 0.2))
            open_price = prices[-1][3] if prices else base_price
            close = base_price + np.random.normal(0, 0.1)
            volume = np.random.randint(100000, 1000000)
            prices.append([open_price, high, low, close, volume])

        df = pd.DataFrame(prices, columns=['open', 'high', 'low', 'close', 'volume'], index=dates)
        return df

    @pytest.fixture
    def signal_generator(self):
        """Create SignalGenerator instance with test config"""
        config = RiskConfig(
            min_rr=1.2,
            ema_pullback_atr_factor=1.1,
            liquidity_lookback=50
        )
        return SignalGenerator(config)

    def test_initialization(self, signal_generator):
        """Test SignalGenerator initialization"""
        assert signal_generator.risk_config.min_rr == 1.2
        assert signal_generator.risk_config.ema_pullback_atr_factor == 1.1

    def test_trend_analysis_long(self, signal_generator, sample_df):
        """Test trend analysis for long trend"""
        # Mock EMA calculation
        with patch.object(signal_generator.indicators, 'calculate_ema') as mock_ema:
            mock_ema.return_value = pd.Series([4184.0] * len(sample_df), index=sample_df.index)

            trend = signal_generator._trend_bias(sample_df)
            assert trend in ['LONG', 'SHORT', 'SIDEWAYS']

    def test_liquidity_sweep_detection(self, signal_generator, sample_df):
        """Test liquidity sweep detection"""
        result = signal_generator._detect_liquidity_swings(sample_df)

        assert isinstance(result, dict)
        assert 'sweep' in result
        assert 'level' in result
        assert 'index' in result
        assert 'type' in result

    @patch('app.signal_generator.logger')
    def test_analyze_method(self, mock_logger, signal_generator, sample_df):
        """Test the main analyze method"""
        # Mock all dependencies
        with patch.object(signal_generator, '_trend_bias', return_value='LONG'), \
             patch.object(signal_generator, '_detect_liquidity_swings', return_value={
                 'sweep': True, 'level': 4180.0, 'index': sample_df.index[-10], 'type': 'bullish'
             }), \
             patch.object(signal_generator, '_check_ema_pullback', return_value={
                 'valid': True, 'rejection_idx': sample_df.index[-1]
             }), \
             patch.object(signal_generator, '_detect_bos', return_value=True), \
             patch.object(signal_generator, '_detect_ssl_flip', return_value=True), \
             patch.object(signal_generator.indicators, 'calculate_ema'), \
             patch.object(signal_generator.indicators, 'calculate_atr'):

            result = signal_generator.analyze(sample_df, 'XAU/USD')

            assert isinstance(result, dict)
            assert 'signal' in result
            assert 'confidence' in result
            assert 'symbol' in result

    def test_risk_config_validation(self):
        """Test RiskConfig parameter validation"""
        config = RiskConfig()

        assert config.min_rr > 0
        assert config.ema_pullback_atr_factor > 0
        assert config.liquidity_lookback > 0
        assert config.min_bars > 0


if __name__ == "__main__":
    pytest.main([__file__])