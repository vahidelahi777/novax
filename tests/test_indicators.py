import pytest
import pandas as pd
from app.indicators import TechnicalIndicators

# This is a fixture that creates a sample DataFrame for testing.
# Fixtures are a powerful feature of pytest for setting up test data.
@pytest.fixture
def sample_dataframe():
    """Create a sample pandas DataFrame for testing indicators."""
    data = {
        'open': [100, 102, 101, 103, 105],
        'high': [103, 104, 103, 106, 107],
        'low': [99, 101, 100, 102, 104],
        'close': [102, 103, 102, 105, 106],
        'volume': [1000, 1500, 1200, 1800, 2000]
    }
    return pd.DataFrame(data)

# --- Test Cases for TechnicalIndicators ---

def test_calculate_ema(sample_dataframe):
    """
    Test the Exponential Moving Average (EMA) calculation.
    """
    indicators = TechnicalIndicators()
    ema_series = indicators.calculate_ema(sample_dataframe['close'], period=3)
    
    # Check that the output is a pandas Series
    assert isinstance(ema_series, pd.Series)
    # Check that the length is correct
    assert len(ema_series) == len(sample_dataframe)
    # Check for non-null values
    assert not ema_series.isnull().any()
    # You can also check specific values if you calculate them manually
    # For this example, we'll just check the type and shape.

def test_calculate_atr(sample_dataframe):
    """
    Test the Average True Range (ATR) calculation.
    """
    indicators = TechnicalIndicators()
    atr_series = indicators.calculate_atr(
        sample_dataframe['high'],
        sample_dataframe['low'],
        sample_dataframe['close'],
        period=3
    )
    
    assert isinstance(atr_series, pd.Series)
    assert len(atr_series) == len(sample_dataframe)
    assert not atr_series.isnull().any()
    # ATR should always be non-negative
    assert (atr_series >= 0).all()

def test_find_support_resistance(sample_dataframe):
    """
    Test the support and resistance detection.
    This is a more complex indicator, so we'll do a basic check.
    """
    indicators = TechnicalIndicators()
    # Add more data to have valid pivots
    data = pd.concat([sample_dataframe] * 5, ignore_index=True)
    
    support, resistance = indicators.find_support_resistance_pine_style(
        data['high'],
        data['low'],
        data['close'],
        data['volume'],
        indicators.calculate_atr(data['high'], data['low'], data['close'])
    )
    
    # Check that the results are lists
    assert isinstance(support, list)
    assert isinstance(resistance, list)

# To run these tests, you would use the command `pytest` in your terminal.
# You may need to install pytest first: `pip install pytest pytest-asyncio`
