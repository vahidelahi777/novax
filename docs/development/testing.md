# Testing Guide for Novax V2

## Quick Test Commands

### Run Phase 1 Tests
```bash
# From project root
/Users/vahidelahi/git/novax/venv/bin/python v2/test_core.py
```

Or with activated environment:
```bash
cd /Users/vahidelahi/git/novax
source venv/bin/activate
python v2/test_core.py
```

## What Phase 1 Tests Cover

### ✅ Configuration System
- YAML configuration loading
- Environment variable support
- Config validation
- Settings display

### ✅ Market Structure Detection
- Swing High/Low detection
- Trend classification (HH/HL, LH/LL)
- Break of Structure (BOS) detection
- Change of Character (CHoCH) detection
- Full structure analysis

### ✅ Order Block Detection
- Bullish OB identification
- Bearish OB identification
- OB lifecycle management
- Mitigation tracking
- Quality metrics calculation

## Test Results

All Phase 1 components are **working correctly**:

```
============================================================
✅ ALL TESTS COMPLETED SUCCESSFULLY
============================================================

📊 Summary:
   - Configuration: ✅ Loaded
   - Structure Detection: ✅ Working
   - Order Block Detection: ✅ Working

🎯 Ready for Phase 2: Signal Generation
```

## Manual Testing

### Test with Custom Data

You can modify `v2/test_core.py` to test with your own data:

```python
# Replace the generate_sample_data() call with your data
df = pd.read_csv('your_data.csv')  # Must have: timestamp, open, high, low, close, volume

# Then run the detectors
from v2.core.structure import StructureDetector
from v2.core.ob import OrderBlockDetector
from v2.core.types import Timeframe

detector = StructureDetector(config.smc)
structure = detector.analyze_full_structure(df, Timeframe.M5)

ob_detector = OrderBlockDetector(config.smc)
order_blocks = ob_detector.detect_all_obs(df, structure, Timeframe.M5)
```

### Test Configuration Changes

Edit `config_v2.yml` to test different parameters:

```yaml
smc:
  swing_lookback: 10  # Change swing detection sensitivity
  bos_impulse_threshold: 30.0  # Change BOS requirements
  ob_max_age_candles: 200  # Change OB expiration
  ob_max_touches: 3  # Change OB validation
```

Then run the tests again to see the impact.

## Next Steps

Phase 1 is complete and tested. You can now:

1. **Proceed to Phase 2**: Build the Signal Generator
2. **Run more tests**: Test with real historical data
3. **Adjust parameters**: Fine-tune SMC parameters in config
4. **Integration**: Connect to your data sources

## Troubleshooting

### Import Errors
Make sure you're using the venv Python interpreter:
```bash
/Users/vahidelahi/git/novax/venv/bin/python v2/test_core.py
```

### Missing Dependencies
Install requirements if needed:
```bash
source venv/bin/activate
pip install -r requirements.txt
```

### Config Not Found
Ensure `config_v2.yml` exists in the project root:
```bash
ls -la /Users/vahidelahi/git/novax/config_v2.yml
```
