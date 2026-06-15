# SMC/Price Action Algorithmic Trading System
## Architecture & Implementation Roadmap

---

## System Architecture Diagram

```mermaid
flowchart TD
    subgraph DATA["Data Layer"]
        A[CCXT WebSocket / REST] --> B[OHLCV Buffer\nPolars DataFrame]
        A --> C[Tick Stream]
    end

    subgraph ENGINE["Target 1 · Analysis & Prediction Engine"]
        B --> D[HTF Analyzer\n4H / Daily]
        B --> E[LTF Analyzer\n15m / 5m]
        D --> F[Structure Module\nMSB · BOS · CHoCH]
        E --> G[Pattern Module\nFVG · OB · Liquidity]
        F --> H[Confluence Scorer]
        G --> H
        H --> I{Score ≥ Threshold?}
        I -->|Yes| J[Signal Object]
        I -->|No| K[Discard]
    end

    subgraph DISPATCH["Target 2 · Telegram Dispatcher"]
        J --> L[Chart Renderer\nMatplotlib / Plotly]
        L --> M[Telegram Bot\npython-telegram-bot]
    end

    subgraph VALIDATE["Target 3 · Real-Time Validator"]
        C --> N[Heartbeat Monitor]
        J --> N
        N -->|Valid| O[Confirmed Signal]
        N -->|Invalidated| P[Cancel + Log]
    end

    subgraph EXECUTE["Target 5 · Execution Engine"]
        O --> Q[Risk Manager\nPosition Sizing]
        Q --> R[Async Order Handler\nCCXT]
        R --> S[Live Position]
        S --> T[Kill Switch\n+ Drawdown Guard]
    end

    subgraph SCORE["Target 4 · Performance Scorer"]
        S --> U[Trade Logger\nPostgreSQL]
        P --> U
        U --> V[Strategy Scorer\nWin Rate by Condition]
        V --> W[Parameter Tuner\nSL/TP Suggestions]
        W -.->|Feedback| H
    end
```

---

## Target 1 · Analysis & Prediction Engine

### Multi-Timeframe Design (Non-Blocking)

The key principle: **HTF sets the bias, LTF provides the entry trigger.** Use `asyncio` to fetch both timeframes concurrently, then pass results through a shared `SignalContext` object.

```python
# analysis/context.py
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import polars as pl

class Bias(Enum):
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"

@dataclass
class SignalContext:
    symbol: str
    htf_bias: Bias = Bias.NEUTRAL
    htf_structure_level: Optional[float] = None  # Last MSB level
    fvgs: list = field(default_factory=list)
    order_blocks: list = field(default_factory=list)
    confluence_score: float = 0.0
    reasoning: list[str] = field(default_factory=list)
```

```python
# analysis/engine.py
import asyncio
import polars as pl
from analysis.context import SignalContext, Bias
from analysis.detectors import detect_fvg, detect_order_blocks, detect_msb

async def fetch_ohlcv(exchange, symbol: str, timeframe: str, limit: int = 200) -> pl.DataFrame:
    data = await exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
    return pl.DataFrame(data, schema=["timestamp", "open", "high", "low", "close", "volume"])

async def analyze(exchange, symbol: str) -> SignalContext:
    ctx = SignalContext(symbol=symbol)

    # Fetch HTF and LTF concurrently
    htf_df, ltf_df = await asyncio.gather(
        fetch_ohlcv(exchange, symbol, "4h", limit=100),
        fetch_ohlcv(exchange, symbol, "15m", limit=200),
    )

    # HTF: determine market structure bias
    msb = detect_msb(htf_df)
    ctx.htf_bias = msb["bias"]
    ctx.htf_structure_level = msb["level"]

    # LTF: detect setups
    ctx.fvgs = detect_fvg(ltf_df)
    ctx.order_blocks = detect_order_blocks(ltf_df)

    # Score confluence
    ctx = score_confluence(ctx)
    return ctx
```

### FVG Detection

A Fair Value Gap is a 3-candle pattern where candle[i-2].high < candle[i].low (bullish) or candle[i-2].low > candle[i].high (bearish).

```python
# analysis/detectors.py
import polars as pl
from dataclasses import dataclass
from typing import Literal

@dataclass
class FVG:
    direction: Literal["bullish", "bearish"]
    top: float       # Upper boundary of the gap
    bottom: float    # Lower boundary of the gap
    timestamp: int   # Candle[i] timestamp (right side of the gap)
    filled: bool = False

def detect_fvg(df: pl.DataFrame, min_gap_pct: float = 0.001) -> list[FVG]:
    """
    Detect Fair Value Gaps on a given OHLCV DataFrame.
    min_gap_pct: minimum gap size relative to candle[i-1].close to filter noise.
    """
    fvgs = []
    highs = df["high"].to_list()
    lows  = df["low"].to_list()
    closes = df["close"].to_list()
    times  = df["timestamp"].to_list()

    for i in range(2, len(df)):
        gap_ref = closes[i - 1]

        # Bullish FVG: gap between candle[i-2].high and candle[i].low
        if lows[i] > highs[i - 2]:
            gap_size = (lows[i] - highs[i - 2]) / gap_ref
            if gap_size >= min_gap_pct:
                fvgs.append(FVG(
                    direction="bullish",
                    top=lows[i],
                    bottom=highs[i - 2],
                    timestamp=times[i],
                ))

        # Bearish FVG: gap between candle[i-2].low and candle[i].high
        elif highs[i] < lows[i - 2]:
            gap_size = (lows[i - 2] - highs[i]) / gap_ref
            if gap_size >= min_gap_pct:
                fvgs.append(FVG(
                    direction="bearish",
                    top=lows[i - 2],
                    bottom=highs[i],
                    timestamp=times[i],
                ))

    return fvgs


@dataclass
class OrderBlock:
    direction: Literal["bullish", "bearish"]
    top: float
    bottom: float
    timestamp: int
    strength: float  # Volume or body size relative to ATR

def detect_order_blocks(df: pl.DataFrame, lookback: int = 5) -> list[OrderBlock]:
    """
    An Order Block is the last opposing candle before a strong impulsive move.
    Bullish OB: last bearish candle before a strong bullish impulse (MSB up).
    """
    obs = []
    opens  = df["open"].to_list()
    closes = df["close"].to_list()
    highs  = df["high"].to_list()
    lows   = df["low"].to_list()
    vols   = df["volume"].to_list()
    times  = df["timestamp"].to_list()

    for i in range(lookback + 1, len(df)):
        # Detect impulsive move: body > 1.5× average body of last N candles
        recent_bodies = [abs(closes[j] - opens[j]) for j in range(i - lookback, i)]
        avg_body = sum(recent_bodies) / len(recent_bodies)
        current_body = abs(closes[i] - opens[i])

        if current_body < 1.5 * avg_body:
            continue

        # Bullish impulse → find last bearish candle before it
        if closes[i] > opens[i]:
            for j in range(i - 1, max(i - lookback - 1, 0), -1):
                if closes[j] < opens[j]:  # bearish candle
                    obs.append(OrderBlock(
                        direction="bullish",
                        top=max(opens[j], closes[j]),
                        bottom=min(opens[j], closes[j]),
                        timestamp=times[j],
                        strength=vols[i] / (sum(vols[i-lookback:i]) / lookback),
                    ))
                    break

        # Bearish impulse → find last bullish candle before it
        elif closes[i] < opens[i]:
            for j in range(i - 1, max(i - lookback - 1, 0), -1):
                if closes[j] > opens[j]:  # bullish candle
                    obs.append(OrderBlock(
                        direction="bearish",
                        top=max(opens[j], closes[j]),
                        bottom=min(opens[j], closes[j]),
                        timestamp=times[j],
                        strength=vols[i] / (sum(vols[i-lookback:i]) / lookback),
                    ))
                    break

    return obs


def detect_msb(df: pl.DataFrame) -> dict:
    """
    Market Structure Break: price closes above the last swing high (bullish BOS)
    or below the last swing low (bearish BOS).
    Returns bias and the broken level.
    """
    highs  = df["high"].to_list()
    lows   = df["low"].to_list()
    closes = df["close"].to_list()

    swing_high = max(highs[-20:-1])
    swing_low  = min(lows[-20:-1])
    last_close = closes[-1]

    if last_close > swing_high:
        return {"bias": "bullish", "level": swing_high}
    elif last_close < swing_low:
        return {"bias": "bearish", "level": swing_low}
    return {"bias": "neutral", "level": None}
```

### Confluence Scorer

```python
# analysis/scorer.py
from analysis.context import SignalContext, Bias

SCORE_WEIGHTS = {
    "htf_bias_match":    0.30,  # LTF direction aligns with HTF bias
    "fvg_present":       0.25,  # At least one unmitigated FVG
    "ob_present":        0.25,  # Order Block in proximity
    "fvg_ob_overlap":    0.20,  # FVG and OB zones overlap (premium confluence)
}

def score_confluence(ctx: SignalContext, current_price: float) -> SignalContext:
    score = 0.0
    proximity_pct = 0.003  # within 0.3% of current price

    relevant_fvgs = [
        f for f in ctx.fvgs
        if not f.filled and f.bottom <= current_price * (1 + proximity_pct)
        and f.top >= current_price * (1 - proximity_pct)
    ]
    relevant_obs = [
        ob for ob in ctx.order_blocks
        if ob.bottom <= current_price * (1 + proximity_pct)
        and ob.top >= current_price * (1 - proximity_pct)
    ]

    if ctx.htf_bias != Bias.NEUTRAL:
        score += SCORE_WEIGHTS["htf_bias_match"]
        ctx.reasoning.append(f"HTF bias: {ctx.htf_bias.value}")

    if relevant_fvgs:
        score += SCORE_WEIGHTS["fvg_present"]
        ctx.reasoning.append(f"FVG at {relevant_fvgs[0].bottom:.4f}–{relevant_fvgs[0].top:.4f}")

    if relevant_obs:
        score += SCORE_WEIGHTS["ob_present"]
        ctx.reasoning.append(f"Order Block at {relevant_obs[0].bottom:.4f}–{relevant_obs[0].top:.4f}")

    # Check FVG/OB overlap (premium zone)
    for fvg in relevant_fvgs:
        for ob in relevant_obs:
            overlap = min(fvg.top, ob.top) - max(fvg.bottom, ob.bottom)
            if overlap > 0:
                score += SCORE_WEIGHTS["fvg_ob_overlap"]
                ctx.reasoning.append("FVG overlaps OB → Premium Zone")
                break

    ctx.confluence_score = round(score, 2)
    return ctx
```

---

## Target 2 · Telegram Signal Dispatcher

```python
# notifications/telegram_dispatcher.py
import io
import asyncio
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from telegram import Bot
from telegram.constants import ParseMode

class TelegramDispatcher:
    def __init__(self, token: str, chat_id: str):
        self.bot = Bot(token=token)
        self.chat_id = chat_id

    def _render_chart(self, df, signal) -> io.BytesIO:
        fig, ax = plt.subplots(figsize=(12, 6), facecolor="#0d1117")
        ax.set_facecolor("#0d1117")

        # Candlestick bodies
        for _, row in df.to_pandas().iterrows():
            color = "#26a69a" if row["close"] >= row["open"] else "#ef5350"
            ax.bar(row["timestamp"], row["close"] - row["open"],
                   bottom=row["open"], color=color, width=0.6)
            ax.vlines(row["timestamp"], row["low"], row["high"],
                      color=color, linewidth=0.8)

        # Draw FVGs
        for fvg in signal.fvgs:
            color = "rgba(38,166,154,0.15)" if fvg.direction == "bullish" else "rgba(239,83,80,0.15)"
            ax.axhspan(fvg.bottom, fvg.top, alpha=0.2,
                       color="#26a69a" if fvg.direction == "bullish" else "#ef5350",
                       label="FVG")

        # Entry / SL / TP lines
        ax.axhline(signal.entry, color="#f0c040", linewidth=1.2, linestyle="--", label=f"Entry {signal.entry}")
        ax.axhline(signal.sl,    color="#ef5350", linewidth=1.0, linestyle=":",  label=f"SL {signal.sl}")
        ax.axhline(signal.tp,    color="#26a69a", linewidth=1.0, linestyle=":",  label=f"TP {signal.tp}")

        ax.legend(facecolor="#161b22", edgecolor="#30363d", labelcolor="white", fontsize=8)
        ax.tick_params(colors="gray")
        for spine in ax.spines.values():
            spine.set_edgecolor("#30363d")

        plt.tight_layout()
        buf = io.BytesIO()
        plt.savefig(buf, format="png", dpi=120, facecolor=fig.get_facecolor())
        buf.seek(0)
        plt.close(fig)
        return buf

    async def send_signal(self, signal, df) -> None:
        rr = abs(signal.tp - signal.entry) / abs(signal.entry - signal.sl)
        reasoning = "\n".join(f"  • {r}" for r in signal.reasoning)

        text = (
            f"*🎯 NEW SIGNAL · {signal.symbol}*\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"Direction: *{'🟢 LONG' if signal.direction == 'bullish' else '🔴 SHORT'}*\n"
            f"Entry:  `{signal.entry:.4f}`\n"
            f"SL:     `{signal.sl:.4f}`\n"
            f"TP:     `{signal.tp:.4f}`\n"
            f"R:R:    `1 : {rr:.2f}`\n"
            f"Score:  `{signal.confluence_score * 100:.0f}/100`\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"*Reasoning:*\n{reasoning}"
        )

        chart_buf = self._render_chart(df, signal)
        await self.bot.send_photo(
            chat_id=self.chat_id,
            photo=chart_buf,
            caption=text,
            parse_mode=ParseMode.MARKDOWN_V2,
        )
```

---

## Target 3 · Real-Time Validator (False Positive Filter)

### Invalidation Logic

| Condition | Invalidation Rule |
|-----------|-------------------|
| **Entry not reached in N candles** | Signal expires after `max_wait_candles` |
| **Price closes beyond SL before entry** | Structural invalidation |
| **Stop Hunt then reversal** | Price wicks through OB but closes back inside — keep signal, adjust entry |
| **Opposing MSB on LTF** | New market structure opposes signal direction |

```python
# validation/heartbeat.py
import asyncio
from dataclasses import dataclass
from enum import Enum
from typing import Optional

class SignalStatus(Enum):
    PENDING   = "pending"
    CONFIRMED = "confirmed"
    INVALID   = "invalid"
    EXPIRED   = "expired"
    TRIGGERED = "triggered"

@dataclass
class PendingSignal:
    signal_id: str
    symbol: str
    direction: str          # "bullish" | "bearish"
    entry: float
    sl: float
    tp: float
    ob_top: float           # Order Block boundaries for stop-hunt detection
    ob_bottom: float
    candles_elapsed: int = 0
    max_wait_candles: int = 10
    status: SignalStatus = SignalStatus.PENDING

class HeartbeatMonitor:
    def __init__(self, dispatcher, logger):
        self.pending: dict[str, PendingSignal] = {}
        self.dispatcher = dispatcher  # TelegramDispatcher
        self.logger = logger          # DB logger

    def register(self, signal: PendingSignal):
        self.pending[signal.signal_id] = signal

    async def on_new_candle(self, symbol: str, candle: dict):
        """Called on every new closed candle for a symbol."""
        to_remove = []

        for sig_id, sig in self.pending.items():
            if sig.symbol != symbol:
                continue

            price = candle["close"]
            low   = candle["low"]
            high  = candle["high"]
            sig.candles_elapsed += 1

            # 1. Expiry check
            if sig.candles_elapsed > sig.max_wait_candles:
                sig.status = SignalStatus.EXPIRED
                await self.dispatcher.send_text(f"⏱ Signal {sig_id} EXPIRED for {symbol}")
                to_remove.append(sig_id)
                continue

            # 2. SL breach before entry (structural invalidation)
            if sig.direction == "bullish" and price < sig.sl:
                sig.status = SignalStatus.INVALID
                await self._invalidate(sig, "Price closed below SL before entry")
                to_remove.append(sig_id)
                continue

            if sig.direction == "bearish" and price > sig.sl:
                sig.status = SignalStatus.INVALID
                await self._invalidate(sig, "Price closed above SL before entry")
                to_remove.append(sig_id)
                continue

            # 3. Stop hunt detection (wick through OB, close back inside)
            #    — Adjust entry rather than cancel
            if sig.direction == "bullish" and low < sig.ob_bottom and price > sig.ob_bottom:
                new_entry = sig.ob_bottom + (sig.ob_top - sig.ob_bottom) * 0.5
                sig.entry = new_entry
                await self.dispatcher.send_text(
                    f"⚠️ Stop hunt detected on {symbol}. Entry adjusted to {new_entry:.4f}"
                )
                continue

            # 4. Entry triggered
            if sig.direction == "bullish" and price >= sig.entry:
                sig.status = SignalStatus.TRIGGERED
                to_remove.append(sig_id)

            elif sig.direction == "bearish" and price <= sig.entry:
                sig.status = SignalStatus.TRIGGERED
                to_remove.append(sig_id)

        for sig_id in to_remove:
            finished = self.pending.pop(sig_id)
            await self.logger.log_signal_outcome(finished)

    async def _invalidate(self, sig: PendingSignal, reason: str):
        await self.dispatcher.send_text(f"❌ Signal {sig.signal_id} INVALIDATED: {reason}")
        await self.logger.log_invalidation(sig, reason)
```

---

## Target 4 · Performance Scoring & Strategy Auto-Correction

### Database Schema (SQLAlchemy / PostgreSQL)

```python
# db/models.py
from sqlalchemy import (
    Column, Integer, String, Float, Boolean,
    DateTime, Enum as SAEnum, ForeignKey, Text, JSON
)
from sqlalchemy.orm import declarative_base, relationship
import enum

Base = declarative_base()

class SignalDirection(str, enum.Enum):
    BULLISH = "bullish"
    BEARISH = "bearish"

class SignalResult(str, enum.Enum):
    WIN      = "win"
    LOSS     = "loss"
    BREAKEVEN = "breakeven"
    EXPIRED  = "expired"
    INVALID  = "invalid"

class Signal(Base):
    __tablename__ = "signals"

    id              = Column(Integer, primary_key=True)
    signal_uuid     = Column(String(36), unique=True, nullable=False)
    symbol          = Column(String(20), nullable=False)
    direction       = Column(SAEnum(SignalDirection), nullable=False)
    timeframe_htf   = Column(String(10))
    timeframe_ltf   = Column(String(10))
    entry           = Column(Float)
    sl              = Column(Float)
    tp              = Column(Float)
    confluence_score= Column(Float)
    reasoning       = Column(JSON)           # list of strings
    session         = Column(String(20))     # "asian" | "london" | "ny"
    volatility_tag  = Column(String(20))     # "low" | "medium" | "high"
    created_at      = Column(DateTime)
    triggered_at    = Column(DateTime, nullable=True)

    outcomes        = relationship("TradeOutcome", back_populates="signal")

class TradeOutcome(Base):
    __tablename__ = "trade_outcomes"

    id              = Column(Integer, primary_key=True)
    signal_id       = Column(Integer, ForeignKey("signals.id"))
    result          = Column(SAEnum(SignalResult))
    actual_exit     = Column(Float, nullable=True)
    pnl_pct         = Column(Float, nullable=True)     # % of account
    max_adverse     = Column(Float, nullable=True)     # max drawdown during trade (MAE)
    max_favorable   = Column(Float, nullable=True)     # max profit reached (MFE)
    duration_candles= Column(Integer, nullable=True)
    invalidation_reason = Column(Text, nullable=True)
    closed_at       = Column(DateTime, nullable=True)

    signal          = relationship("Signal", back_populates="outcomes")

class StrategyParam(Base):
    """Rolling parameter snapshots for the auto-tuner."""
    __tablename__ = "strategy_params"

    id              = Column(Integer, primary_key=True)
    param_key       = Column(String(100), nullable=False)   # e.g. "sl_atr_multiplier"
    param_value     = Column(Float, nullable=False)
    win_rate_at_change = Column(Float)
    sample_size     = Column(Integer)
    changed_at      = Column(DateTime)
    change_reason   = Column(Text)
```

### Strategy Scorer

```python
# scoring/scorer.py
import polars as pl
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

class StrategyScorer:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def win_rate_by_condition(self, min_sample: int = 30) -> pl.DataFrame:
        """Break down win rate by session, volatility, and score bucket."""
        query = text("""
            SELECT
                s.session,
                s.volatility_tag,
                ROUND(s.confluence_score::numeric, 1) AS score_bucket,
                COUNT(*)                               AS total,
                SUM(CASE WHEN t.result = 'win' THEN 1 ELSE 0 END) AS wins,
                ROUND(
                    100.0 * SUM(CASE WHEN t.result = 'win' THEN 1 ELSE 0 END) / COUNT(*), 1
                ) AS win_rate_pct,
                ROUND(AVG(t.pnl_pct)::numeric, 3)     AS avg_pnl_pct
            FROM signals s
            JOIN trade_outcomes t ON t.signal_id = s.id
            WHERE t.result IN ('win','loss')
            GROUP BY 1, 2, 3
            HAVING COUNT(*) >= :min_sample
            ORDER BY win_rate_pct DESC
        """)
        result = await self.session.execute(query, {"min_sample": min_sample})
        return pl.DataFrame(result.fetchall(), schema=result.keys())

    async def identify_false_positive_conditions(self) -> list[dict]:
        """Flag condition buckets with win rate < 40% → candidates for suppression."""
        df = await self.win_rate_by_condition()
        bad = df.filter(pl.col("win_rate_pct") < 40.0)
        return bad.to_dicts()
```

### Parameter Tuner

```python
# scoring/tuner.py
from dataclasses import dataclass
from typing import Optional

@dataclass
class TuningRecommendation:
    param: str
    current_value: float
    suggested_value: float
    rationale: str

class ParameterTuner:
    def __init__(self, scorer: StrategyScorer):
        self.scorer = scorer
        # Current live params (could be loaded from StrategyParam table)
        self.params = {
            "sl_atr_multiplier": 1.5,
            "tp_rr_ratio": 2.0,
            "min_confluence_score": 0.65,
        }

    async def suggest_adjustments(self, lookback_trades: int = 50) -> list[TuningRecommendation]:
        recs = []
        bad_conditions = await self.scorer.identify_false_positive_conditions()

        # If false positive rate high in low-confluence setups → raise threshold
        if bad_conditions:
            worst = sorted(bad_conditions, key=lambda x: x["win_rate_pct"])[0]
            if worst["score_bucket"] < self.params["min_confluence_score"] + 0.1:
                recs.append(TuningRecommendation(
                    param="min_confluence_score",
                    current_value=self.params["min_confluence_score"],
                    suggested_value=round(self.params["min_confluence_score"] + 0.05, 2),
                    rationale=(
                        f"Win rate only {worst['win_rate_pct']}% for score ≤ "
                        f"{worst['score_bucket']} in {worst['session']} session."
                    ),
                ))

        # Analyse recent MAE vs SL → if avg MAE < 60% of SL, SL might be too wide
        # (Simplified — real version queries TradeOutcome.max_adverse)
        # recs.append(...) 

        return recs
```

---

## Target 5 · Execution Engine

### Risk Manager

```python
# execution/risk_manager.py
from dataclasses import dataclass
from typing import Optional

@dataclass
class PositionSizing:
    symbol: str
    direction: str
    entry: float
    sl: float
    tp: float
    position_size: float    # in base currency units
    notional_value: float   # entry × size
    risk_amount: float      # account equity × risk_pct
    risk_reward: float

class RiskManager:
    def __init__(
        self,
        risk_per_trade_pct: float = 0.01,   # 1% of equity per trade
        max_daily_drawdown_pct: float = 0.05,  # 5% daily DD limit
        max_open_trades: int = 3,
    ):
        self.risk_pct = risk_per_trade_pct
        self.max_dd_pct = max_daily_drawdown_pct
        self.max_open = max_open_trades
        self._daily_loss = 0.0
        self._open_count = 0
        self._killed = False

    def calculate_position(
        self,
        account_equity: float,
        symbol: str,
        direction: str,
        entry: float,
        sl: float,
        tp: float,
        min_qty: float = 0.001,  # exchange minimum
        qty_step: float = 0.001,
    ) -> Optional[PositionSizing]:
        """
        Core formula:
            risk_amount = equity × risk_pct
            sl_distance = |entry - sl|
            size = risk_amount / sl_distance
        """
        if self._killed:
            raise RuntimeError("Kill switch is active. No new orders.")
        if self._open_count >= self.max_open:
            raise RuntimeError(f"Max concurrent trades ({self.max_open}) reached.")
        if self._daily_loss >= account_equity * self.max_dd_pct:
            self.trigger_kill_switch("Max daily drawdown breached.")
            raise RuntimeError("Daily drawdown limit hit. Kill switch triggered.")

        sl_distance = abs(entry - sl)
        if sl_distance == 0:
            raise ValueError("SL cannot equal entry price.")

        risk_amount = account_equity * self.risk_pct
        raw_size = risk_amount / sl_distance

        # Round down to nearest valid lot step
        size = max(min_qty, (raw_size // qty_step) * qty_step)

        rr = abs(tp - entry) / sl_distance

        return PositionSizing(
            symbol=symbol,
            direction=direction,
            entry=entry,
            sl=sl,
            tp=tp,
            position_size=size,
            notional_value=round(size * entry, 2),
            risk_amount=round(risk_amount, 2),
            risk_reward=round(rr, 2),
        )

    def record_loss(self, amount: float):
        self._daily_loss += amount
        if self._daily_loss >= 0:  # checked in calculate_position too
            pass

    def trigger_kill_switch(self, reason: str = "Manual"):
        self._killed = True
        print(f"[KILL SWITCH] Activated — {reason}")
        # In production: send Telegram alert + close all open positions

    def reset_daily(self):
        """Call at session start (00:00 UTC)."""
        self._daily_loss = 0.0
        # Note: _killed is NOT reset automatically — requires manual re-enable
```

### Async Order Handler

```python
# execution/order_handler.py
import asyncio
import ccxt.pro as ccxtpro
from execution.risk_manager import RiskManager, PositionSizing

class AsyncOrderHandler:
    def __init__(self, exchange: ccxtpro.Exchange, risk_manager: RiskManager, logger):
        self.exchange = exchange
        self.rm = risk_manager
        self.logger = logger
        self._watch_tasks: dict[str, asyncio.Task] = {}

    async def execute(self, sizing: PositionSizing) -> dict:
        side = "buy" if sizing.direction == "bullish" else "sell"

        # 1. Market entry (or limit — configurable)
        order = await self.exchange.create_order(
            symbol=sizing.symbol,
            type="limit",
            side=side,
            amount=sizing.position_size,
            price=sizing.entry,
        )
        self.rm._open_count += 1
        await self.logger.log_order(order, sizing)

        # 2. Set SL and TP as separate orders (bracket style)
        sl_side = "sell" if side == "buy" else "buy"
        await self.exchange.create_order(
            symbol=sizing.symbol,
            type="stop_market",
            side=sl_side,
            amount=sizing.position_size,
            params={"stopPrice": sizing.sl, "reduceOnly": True},
        )
        await self.exchange.create_order(
            symbol=sizing.symbol,
            type="take_profit_market",
            side=sl_side,
            amount=sizing.position_size,
            params={"stopPrice": sizing.tp, "reduceOnly": True},
        )

        # 3. Watch position in background
        task = asyncio.create_task(self._watch_position(order["id"], sizing))
        self._watch_tasks[order["id"]] = task
        return order

    async def _watch_position(self, order_id: str, sizing: PositionSizing):
        """Monitor the position until it closes, then record outcome."""
        try:
            while True:
                positions = await self.exchange.fetch_positions([sizing.symbol])
                pos = next((p for p in positions if p["info"]["orderId"] == order_id), None)
                if pos is None or pos["contracts"] == 0:
                    # Position closed
                    self.rm._open_count = max(0, self.rm._open_count - 1)
                    await self.logger.log_close(order_id)
                    break
                await asyncio.sleep(5)
        except asyncio.CancelledError:
            pass
```

---

## Database Design Summary

```
signals
├── id, signal_uuid, symbol, direction
├── timeframe_htf, timeframe_ltf
├── entry, sl, tp, confluence_score
├── reasoning (JSON), session, volatility_tag
└── created_at, triggered_at

trade_outcomes
├── id, signal_id → signals.id
├── result (win/loss/expired/invalid)
├── actual_exit, pnl_pct
├── max_adverse (MAE), max_favorable (MFE)
├── duration_candles, invalidation_reason
└── closed_at

strategy_params
├── id, param_key, param_value
├── win_rate_at_change, sample_size
├── changed_at, change_reason
```

**Key indexes:**
```sql
CREATE INDEX idx_signals_symbol_session ON signals(symbol, session);
CREATE INDEX idx_signals_score ON signals(confluence_score);
CREATE INDEX idx_outcomes_result ON trade_outcomes(result);
```

---

## Recommended Tech Stack

| Concern | Recommendation | Rationale |
|---|---|---|
| **DataFrame** | **Polars** | 10–50× faster than Pandas for vectorized candle operations; lazy evaluation ideal for multi-TF pipelines |
| **Concurrency** | **asyncio + ccxt.pro** | Native async WebSocket support; avoids GIL; all I/O-bound work |
| **Heavy CPU work** | `ProcessPoolExecutor` | For batch backtests or ML training — offloads from event loop |
| **Database** | **PostgreSQL + SQLAlchemy async** (`asyncpg` driver) | Robust, supports JSON columns, window functions for scoring queries |
| **Migrations** | **Alembic** | Schema versioning tied to SQLAlchemy models |
| **Charting** | **Matplotlib** (screenshots) + **Plotly** (interactive review) | Matplotlib is lighter for bot-generated PNGs; Plotly for your analysis dashboard |
| **Telegram** | **python-telegram-bot v20+** | Native asyncio support from v20 onwards |
| **Exchange** | **ccxt.pro** | Unified async WebSocket API across 100+ exchanges |
| **Config** | **pydantic-settings** | Type-safe `.env` loading with validation |
| **Logging** | **structlog** | Structured JSON logs — queryable, integrates with Grafana/Loki |
| **Scheduling** | **APScheduler (AsyncIOScheduler)** | Daily reset, session-open triggers, param-tuner runs |

---

## Project Layout

```
trading_bot/
├── main.py                  # asyncio entry point
├── config.py                # pydantic-settings
├── analysis/
│   ├── engine.py            # Multi-TF orchestration
│   ├── detectors.py         # FVG, OB, MSB
│   ├── scorer.py            # Confluence scoring
│   └── context.py           # SignalContext dataclass
├── notifications/
│   └── telegram_dispatcher.py
├── validation/
│   └── heartbeat.py
├── execution/
│   ├── order_handler.py
│   └── risk_manager.py
├── scoring/
│   ├── scorer.py
│   └── tuner.py
├── db/
│   ├── models.py
│   ├── session.py
│   └── migrations/          # Alembic
└── utils/
    ├── logging.py
    └── sessions.py          # Asian/London/NY session detection
```

---

## Implementation Priority Order

1. **Data Layer + FVG/OB/MSB detectors** — foundation everything else depends on
2. **Confluence Scorer + Signal generation** — produces the signal object
3. **Risk Manager** — never execute without this
4. **Async Order Handler** — wire to CCXT testnet first
5. **Heartbeat Monitor** — prevents stale-signal disasters
6. **DB schema + Trade Logger** — run in parallel with step 4
7. **Telegram Dispatcher** — add after core loop is stable
8. **Strategy Scorer + Tuner** — needs ≥30 closed trades to be meaningful

> **Testnet-first rule:** All execution code should run against the exchange's sandbox (e.g., Binance Testnet, Bybit Demo) for a minimum of 2 weeks before live capital.
