# خلاصه معماری NOVAX Trading Bot

## 📋 نمای کلی

**NOVAX** یک موتور معاملاتی حرفه‌ای مبتنی بر Smart Money Concepts (SMC) است که با Python نوشته شده و برای معاملات Forex طراحی شده است.

---

## 🏗️ معماری فعلی (قبل از Refactoring)

```
novax/
├── data/           # دریافت داده از TwelveData API + WebSocket
├── monitoring/     # runner.py (585 خط - Monolithic)
├── config/         # تنظیمات Environment
└── tools/          # اسکریپت‌های تحلیل و مانیتورینگ
```

### مشکلات معماری فعلی:
- ❌ `runner.py` خیلی بزرگ است (585 خط)
- ❌ منطق SMC پراکنده در چند فایل
- ❌ تست نویسی سخت است
- ❌ افزودن Strategy جدید دشوار است

---

## 🎯 معماری هدف (بعد از Refactoring)

### معماری 7 لایه:

```
┌─────────────────────────────────────┐
│  1. Presentation (Telegram Bot)     │
├─────────────────────────────────────┤
│  2. Application (Workers)           │
├─────────────────────────────────────┤
│  3. Domain (SMC + Signals)          │
├─────────────────────────────────────┤
│  4. Business Logic (Strategy)       │
├─────────────────────────────────────┤
│  5. Data Access (Repositories)      │
├─────────────────────────────────────┤
│  6. Infrastructure (Cache, DB)      │
├─────────────────────────────────────┤
│  7. External Services (TwelveData)  │
└─────────────────────────────────────┘
```

### ساختار دایرکتوری جدید:

```
novax/
├── data/              # 📊 Data Providers (TwelveData, WebSocket)
├── structure/         # 🏗️ Market Structure (Swings, Trends)
├── smc/               # 💎 SMC Detectors (OB, FVG, Liquidity)
├── signals/           # 🚦 Signal Engine (Entry/Exit Rules)
├── execution/         # ⚡ Trade Execution (Paper/Live)
├── db/                # 💾 Database Repositories
├── analytics/         # 📈 Performance Analytics
├── workers/           # 🔄 Background Workers
├── config/            # ⚙️ Configuration
└── utils/             # 🛠️ Shared Utilities
```

---

## 🔄 Strategy Loop کانونیک (41 مرحله در 7 فاز)

### Phase 1: Data Acquisition
1. دریافت آخرین قیمت از WebSocket (FREE)
2. بررسی نیاز به Historical Data
3. Fetch کندل‌های جدید (اگر لازم باشد)

### Phase 2: Structure Update
4. تشخیص Swing Highs/Lows جدید
5. به‌روزرسانی Trend Direction
6. شناسایی Structure Breaks

### Phase 3: SMC Analysis
7. اسکن Order Blocks جدید
8. شناسایی Fair Value Gaps
9. تشخیص Liquidity Zones
10. محاسبه Imbalance

### Phase 4: Signal Generation
11. بررسی شرایط Entry
12. محاسبه Stop Loss & Take Profit
13. محاسبه Position Size (Risk Management)
14. تولید Signal

### Phase 5: Execution
15. ارسال Order به Market (Paper/Live)
16. تأیید Execution
17. ذخیره Trade در Database

### Phase 6: Monitoring
18. Track کردن Open Positions
19. بررسی شرایط Exit
20. به‌روزرسانی P&L

### Phase 7: Analytics
21. محاسبه Win Rate
22. محاسبه Sharpe Ratio
23. ثبت Performance Metrics

---

## 🧩 ماژول‌های کلیدی

### 1️⃣ Data Module
```python
class DataProvider(Protocol):
    def get_current_price(self, symbol: str) -> float
    def get_historical_data(self, symbol: str, interval: str, size: int) -> pd.DataFrame
    def subscribe_price(self, symbol: str, callback: Callable)
```

**مسئولیت:** دریافت داده‌های Market از API/WebSocket

---

### 2️⃣ Structure Module
```python
class StructureDetector:
    def detect_swings(self, candles: pd.DataFrame) -> List[Swing]
    def identify_trend(self, swings: List[Swing]) -> Trend
    def detect_structure_break(self, price: float) -> Optional[StructureBreak]
```

**مسئولیت:** تحلیل ساختار بازار (Swings, Trends, Breaks)

---

### 3️⃣ SMC Module
```python
# smc/detectors/order_block_detector.py
class OrderBlockDetector:
    def scan_order_blocks(self, candles: pd.DataFrame) -> List[OrderBlock]
    
# smc/detectors/fvg_detector.py
class FVGDetector:
    def detect_fvgs(self, candles: pd.DataFrame) -> List[FVG]
    
# smc/detectors/liquidity_detector.py
class LiquidityDetector:
    def identify_liquidity_zones(self, swings: List[Swing]) -> List[LiquidityZone]
```

**مسئولیت:** شناسایی الگوهای SMC (OB, FVG, Liquidity)

---

### 4️⃣ Signals Module
```python
class SignalEngine:
    def __init__(self, structure: StructureDetector, smc: SMCDetector):
        self.structure = structure
        self.smc = smc
        
    def generate_signals(self, symbol: str) -> List[Signal]:
        # 1. Check Structure
        trend = self.structure.identify_trend()
        
        # 2. Check SMC
        obs = self.smc.scan_order_blocks()
        
        # 3. Generate Signal
        if trend == "BULLISH" and obs:
            return Signal(type="BUY", ...)
```

**مسئولیت:** تولید سیگنال‌های خرید/فروش

---

### 5️⃣ Execution Module
```python
class Executor(Protocol):
    def execute_order(self, signal: Signal) -> Trade
    def close_position(self, trade_id: int) -> Trade
    
class PaperTrader(Executor):
    """Simulated execution برای بک‌تست"""
    
class LiveTrader(Executor):
    """Real execution با Broker API"""
```

**مسئولیت:** اجرای معاملات (Paper/Live)

---

### 6️⃣ Workers Module
```python
class StrategyWorker:
    """Worker اصلی که Strategy Loop را اجرا می‌کند"""
    
    def __init__(self, data_provider, strategy, executor, repo):
        self.data = data_provider
        self.strategy = strategy
        self.executor = executor
        self.repo = repo
        
    async def run(self):
        while True:
            # 1. Get Data
            price = await self.data.get_current_price("EUR/USD")
            
            # 2. Generate Signals
            signals = self.strategy.generate_signals("EUR/USD")
            
            # 3. Execute
            for signal in signals:
                trade = await self.executor.execute_order(signal)
                await self.repo.save_trade(trade)
            
            await asyncio.sleep(300)  # 5 دقیقه
```

---

## 📊 وضعیت فعلی سیستم

### ✅ کارهای انجام شده:
1. **مدیریت Credit API:** کاهش از 800+ به 40-50 کردیت در روز
2. **Multi-Key Fallback:** جابه‌جایی خودکار بین API Keys
3. **WebSocket Caching:** استفاده از WebSocket برای قیمت‌ها (رایگان)
4. **Docker Deployment:** تست موفق در Production
5. **Database Analysis Tools:** اسکریپت‌های گزارش‌گیری

### 🔄 کارهای در دست اقدام:
1. **Refactoring معماری** (12 هفته)
2. **استخراج ماژول‌ها** (Structure → SMC → Execution → Workers)
3. **نوشتن تست‌ها** (Unit + Integration)
4. **بهبود Database Schema**

---

## 🚀 مسیر Migration (12 هفته)

| هفته | کار اصلی |
|------|---------|
| 1-2 | استخراج Structure Module + تست‌ها |
| 3-4 | استخراج SMC Module (OB, FVG, Liquidity) |
| 5-6 | ساخت Execution Module (PaperTrader) |
| 7-8 | ساخت Analytics Module |
| 9-10 | Refactoring Runner → Workers |
| 11-12 | بک‌تست + مستندسازی + بهینه‌سازی |

---

## 🎓 اصول کد نویسی

### SOLID Principles:
- **S**ingle Responsibility: هر کلاس یک مسئولیت
- **O**pen/Closed: باز برای توسعه، بسته برای تغییر
- **L**iskov Substitution: استفاده از Protocols
- **I**nterface Segregation: Interface‌های کوچک
- **D**ependency Inversion: Injection از طریق Constructor

### Clean Architecture:
- Separation of Concerns (لایه‌بندی واضح)
- Dependency Rule (وابستگی به سمت داخل)
- Testability (قابلیت تست‌نویسی بالا)

---

## 📝 توصیه‌های کلیدی

1. **شروع از Structure Module** (مهم‌ترین)
2. **نوشتن تست قبل از Refactoring** (Safety Net)
3. **Migration تدریجی** (نه یکباره)
4. **مستندسازی Interfaces** (برای توسعه آینده)
5. **کد Review منظم** (کیفیت کد)

---

## 🔗 مستندات مرتبط

- [API_OPTIMIZATION.md](API_OPTIMIZATION.md) - بهینه‌سازی API Credits
- [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md) - راهنمای Deploy
- [DEPLOY_PRODUCTION.md](../DEPLOY_PRODUCTION.md) - دستورات سریع
- [Database Analysis Tools](../tools/) - اسکریپت‌های تحلیل

---

## 📞 مرحله بعد

**سوال:** از کجا شروع کنیم؟

**گزینه‌ها:**
1. ✅ استخراج Structure Module (توصیه می‌شود)
2. ⚡ ساخت SMC Module
3. 🔄 Refactoring Workers
4. 🧪 نوشتن تست‌ها

**دستور بعدی شما چیست؟** 🚀
