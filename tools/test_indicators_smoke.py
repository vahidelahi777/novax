"""Smoke test for app.indicators
Runs a small synthetic dataset through core functions to catch runtime errors.
"""
import numpy as np
import pandas as pd
from app.indicators import TechnicalIndicators, SentimentAnalyzer

np.random.seed(42)
dates = pd.date_range('2023-01-01', periods=120, freq='D')
close = pd.Series(100 + np.cumsum(np.random.randn(120) * 2), index=dates)
high = close + np.random.rand(120) * 5
low = close - np.random.rand(120) * 5
volume = pd.Series(np.random.randint(1000, 10000, 120), index=dates)

print('Creating indicators and running smoke tests...')

# EMA/ATR
ema50 = TechnicalIndicators.calculate_ema(close, 50)
atr = TechnicalIndicators.calculate_atr(high, low, close)
print('EMA50 length:', len(ema50), 'ATR length:', len(atr))

# S/R zones
sup, res = TechnicalIndicators.find_support_resistance_pine_style(high, low, close, volume, atr)
print('Support zones found:', len(sup), 'Resistance zones found:', len(res))

# Volume profile
vp = TechnicalIndicators.calculate_volume_profile_pine_style(close, high, low, volume, lookback=100, bins=24)
print('VP POC:', vp.get('poc'), 'Total Volume:', vp.get('total_volume'))

# SL%
sl_pct = TechnicalIndicators.calculate_sl_percentage(close, high, low)
print('SL% (approx):', sl_pct)

# Sentiment
an = SentimentAnalyzer()
sent = an.overall_sentiment(close, ema50, volume, high, low)
print('Sentiment:', sent.get('sentiment'), 'Score:', sent.get('score'))

# Entry detection helper
entries = an.detect_pine_style_entries(pd.DataFrame({'close': close, 'high': high, 'low': low}), sup, res, ema50)
print('Entry signals:', entries)

print('Smoke test completed successfully.')
