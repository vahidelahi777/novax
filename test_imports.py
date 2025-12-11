#!/usr/bin/env python3
"""
Quick import test for novax package
"""

import sys
sys.path.insert(0, '/Users/vahidelahi/git/novax')

print("Testing imports...")

try:
    from novax.core.types import TradingSignal, OrderBlock, Timeframe
    print("✅ Core types import OK")
except ImportError as e:
    print(f"❌ Core types import FAILED: {e}")
    sys.exit(1)

try:
    from novax.config.settings import get_config
    print("✅ Config import OK")
except ImportError as e:
    print(f"❌ Config import FAILED: {e}")
    sys.exit(1)

try:
    import novax
    print(f"✅ Main novax package import OK (version: {novax.__version__})")
except ImportError as e:
    print(f"❌ Main package import FAILED: {e}")
    sys.exit(1)

print("")
print("🎉 All imports successful!")
