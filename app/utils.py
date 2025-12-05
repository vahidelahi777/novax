"""Utility helpers for Novax

Contains a small JSON-safe serializer to normalize numpy/pandas values before
storing them in Redis or SQLite as JSON.
"""

import math
import json
from datetime import datetime, date
from typing import Any

import numpy as np
import pandas as pd


def json_safe(obj: Any):
    """Convert non-JSON-native types to JSON serializable primitives.

    Handles numpy types, pandas Timestamps, datetimes, timedelta, nan/inf, etc.
    """
    # None and basic types pass through
    if obj is None:
        return None
    if isinstance(obj, (str, bool, int)):
        return obj
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return float(obj)

    # numpy scalar types
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    if isinstance(obj, (np.ndarray,)):
        return obj.tolist()

    # pandas types
    if isinstance(obj, (pd.Timestamp, datetime)):
        try:
            # ensure ISO format string
            return obj.isoformat()
        except Exception:
            return str(obj)
    if isinstance(obj, (pd.Timedelta,)):
        return str(obj)
    if isinstance(obj, (pd.Series, pd.Index)):
        return obj.tolist()
    if isinstance(obj, (pd.DataFrame,)):
        return obj.to_dict(orient="records")

    # date
    if isinstance(obj, date):
        return obj.isoformat()

    # fallback for any iterable
    try:
        return json.loads(json.dumps(obj))
    except Exception:
        try:
            return str(obj)
        except Exception:
            return None


def calculate_pips(entry_price: float, exit_price: float, symbol: str) -> float:
    """
    Calculate the profit or loss in pips.

    :param entry_price: The entry price of the trade.
    :param exit_price: The exit price of the trade.
    :param symbol: The trading symbol (e.g., 'XAU/USD', 'EUR/USD').
    :return: The difference in pips.
    """
    if entry_price == 0:
        return 0.0

    pip_value = 0.01  # Standard for most pairs like EUR/USD
    if "JPY" in symbol.upper():
        pip_value = 0.001
    elif "XAU" in symbol.upper() or "GOLD" in symbol.upper():
        pip_value = 0.1  # For Gold, 1 pip is often considered $0.10 move

    pips = (exit_price - entry_price) / pip_value
    return pips
