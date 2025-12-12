"""
Strategy Worker - MVP Result-Driven Implementation

This worker:
1. Loads candles from database for configured timeframes
2. Runs market structure detection
3. Detects Order Blocks
4. Generates trading signals
5. Persists signals to database

Designed to produce REAL signals and trades in the database.
"""

import logging
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Optional, Dict
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from decimal import Decimal

from novax.config.settings import DatabaseConfig
from novax.config.strategy_config import StrategyWorkerConfig
from novax.storage.candle_queries import (
    query_latest_candles,
    query_candles_daterange,
    ensure_symbol_and_timeframes_exist,
    get_candle_count
)
from novax.storage.repositories import SignalRepository, OrderBlockRepository
from novax.storage.models import OrderBlockDirection, OrderBlockStatus
from novax.core.market_structure import StructureDetector
from novax.core.smc_order_blocks import OrderBlockDetector
from novax.signals.smc_signal_engine import SMCSignalEngine
from novax.core.types import Timeframe as TimeframeEnum

logger = logging.getLogger(__name__)


class StrategyWorker:
    """
    Main Strategy Worker that orchestrates the full strategy pipeline
    
    Pipeline:
    1. Load Candles (HTF, MTF, LTF)
    2. Detect Market Structure
    3. Detect Order Blocks
    4. Generate Signals
    5. Persist to Database
    """
    
    def __init__(
        self,
        db_config: DatabaseConfig,
        strategy_config: StrategyWorkerConfig
    ):
        """
        Initialize Strategy Worker
        
        Args:
            db_config: Database configuration
            strategy_config: Strategy worker configuration
        """
        self.db_config = db_config
        self.config = strategy_config
        self.config.validate()
        
        # Initialize database connection
        db_url = f"postgresql://{db_config.user}:{db_config.password}@{db_config.host}:{db_config.port}/{db_config.database}"
        self.engine = create_engine(db_url, pool_size=5, max_overflow=10)
        self.SessionLocal = sessionmaker(bind=self.engine)
        
        # Initialize detectors and engines
        self.structure_detector = StructureDetector(
            lookback=5,
            strength=2
        )
        self.ob_detector = OrderBlockDetector(
            lookback_candles=50,
            min_impulse_pips=10.0
        )
        self.signal_engine = SMCSignalEngine(
            min_rr_ratio=strategy_config.min_rr_ratio,
            default_tp_r=strategy_config.default_rr_targets
        )
        
        logger.info("✅ StrategyWorker initialized")
    
    def run_cycle(
        self,
        symbol: str,
        mode: str = "live"
    ) -> Dict:
        """
        Run one complete strategy cycle
        
        Args:
            symbol: Symbol to analyze (e.g., "XAU/USD")
            mode: "live" or "backtest"
            
        Returns:
            Dict with cycle results
        """
        cycle_start = datetime.now()
        logger.info(f"\n{'='*60}")
        logger.info(f"🚀 STRATEGY CYCLE START: {symbol} | Mode: {mode}")
        logger.info(f"{'='*60}")
        
        session = self.SessionLocal()
        results = {
            "symbol": symbol,
            "timestamp": cycle_start,
            "candles_loaded": {},
            "obs_detected": 0,
            "signals_generated": 0,
            "signals_persisted": 0,
            "errors": []
        }
        
        try:
            # Step 1: Ensure symbol and timeframes exist
            logger.info("\n📋 Step 1: Ensuring database references exist...")
            timeframes = [
                self.config.htf_timeframe,
                self.config.mtf_timeframe,
                self.config.ltf_timeframe
            ]
            symbol_model, timeframe_models = ensure_symbol_and_timeframes_exist(
                session, symbol, timeframes
            )
            logger.info(f"✅ Symbol ID: {symbol_model.id}, Timeframes: {list(timeframe_models.keys())}")
            
            # Step 2: Load candles for all timeframes
            logger.info("\n📊 Step 2: Loading candles from database...")
            candles_data = self._load_candles(session, symbol)
            results["candles_loaded"] = {
                tf: len(df) for tf, df in candles_data.items()
            }
            
            if not all(len(df) > 50 for df in candles_data.values()):
                logger.warning("⚠️ Insufficient candles for analysis")
                return results
            
            # Step 3: Update market structure
            logger.info("\n🏗️ Step 3: Detecting market structure...")
            htf_df = candles_data[self.config.htf_timeframe]
            mtf_df = candles_data[self.config.mtf_timeframe]
            ltf_df = candles_data[self.config.ltf_timeframe]
            
            # Detect swings on HTF
            htf_highs, htf_lows = self.structure_detector.detect_swings(
                htf_df.reset_index(),
                TimeframeEnum.H1
            )
            logger.info(f"   HTF Swings: {len(htf_highs)} highs, {len(htf_lows)} lows")
            
            # Detect swings on MTF
            mtf_highs, mtf_lows = self.structure_detector.detect_swings(
                mtf_df.reset_index(),
                TimeframeEnum.M15
            )
            logger.info(f"   MTF Swings: {len(mtf_highs)} highs, {len(mtf_lows)} lows")
            
            # Determine HTF trend
            htf_trend = self.structure_detector.identify_trend(htf_highs, htf_lows)
            logger.info(f"   HTF Trend: {htf_trend.value}")
            
            # Step 4: Detect Order Blocks
            logger.info("\n💎 Step 4: Detecting Order Blocks...")
            bullish_obs = self.ob_detector.detect_bullish_obs(
                mtf_df.reset_index(),
                TimeframeEnum.M15
            )
            bearish_obs = self.ob_detector.detect_bearish_obs(
                mtf_df.reset_index(),
                TimeframeEnum.M15
            )
            
            all_obs = bullish_obs + bearish_obs
            results["obs_detected"] = len(all_obs)
            logger.info(f"   Detected: {len(bullish_obs)} bullish, {len(bearish_obs)} bearish OBs")
            
            # Filter OBs by score
            quality_obs = [
                ob for ob in all_obs 
                if ob.score >= self.config.min_ob_score
            ]
            logger.info(f"   Quality OBs (score >= {self.config.min_ob_score}): {len(quality_obs)}")
            
            # Persist OBs to database
            ob_repo = OrderBlockRepository(session)
            persisted_ob_ids = []
            for ob in quality_obs:
                try:
                    db_ob = ob_repo.save_order_block(
                        ob=ob,
                        symbol_name=symbol,
                        timeframe_name=self.config.mtf_timeframe
                    )
                    persisted_ob_ids.append(db_ob.id)
                except Exception as e:
                    logger.warning(f"   OB already exists or error: {e}")
            
            logger.info(f"   ✅ Persisted {len(persisted_ob_ids)} OBs to database")
            
            # Step 5: Generate signals
            logger.info("\n🚦 Step 5: Generating trading signals...")
            signals = []
            
            for ob in quality_obs:
                try:
                    # Generate signal from OB
                    signal = self.signal_engine.generate_signal_from_ob(
                        ob=ob,
                        htf_trend=htf_trend,
                        current_candles=ltf_df.reset_index(),
                        htf_timeframe=self.config.htf_timeframe,
                        ltf_timeframe=self.config.ltf_timeframe
                    )
                    
                    if signal and signal.confluence.total >= self.config.min_confluence_score:
                        signals.append(signal)
                        logger.info(
                            f"   ✅ Signal: {signal.direction.value} @ {signal.entry_price:.2f} "
                            f"| Confluence: {signal.confluence.total:.1f} | RR: {signal.risk_reward:.1f}R"
                        )
                except Exception as e:
                    logger.error(f"   ❌ Error generating signal: {e}")
                    results["errors"].append(str(e))
            
            results["signals_generated"] = len(signals)
            logger.info(f"\n   Total signals generated: {len(signals)}")
            
            # Step 6: Persist signals to database
            if signals:
                logger.info("\n💾 Step 6: Persisting signals to database...")
                signal_repo = SignalRepository(session)
                
                for signal in signals:
                    try:
                        # Find matching OB ID
                        ob_id = None
                        for i, ob in enumerate(quality_obs):
                            if (ob.ob_type.value == signal.order_block_type and 
                                abs(float(ob.top) - float(signal.entry_price)) < 5.0):
                                ob_id = persisted_ob_ids[i] if i < len(persisted_ob_ids) else None
                                break
                        
                        db_signal = signal_repo.save_signal(
                            signal=signal,
                            symbol_name=symbol,
                            timeframe_name=self.config.ltf_timeframe,
                            htf_timeframe_name=self.config.htf_timeframe,
                            ob_id=ob_id
                        )
                        results["signals_persisted"] += 1
                        logger.info(f"   ✅ Saved signal: {db_signal.signal_uid}")
                    except Exception as e:
                        logger.error(f"   ❌ Error persisting signal: {e}")
                        results["errors"].append(str(e))
                
                logger.info(f"\n   Total signals persisted: {results['signals_persisted']}")
            
            session.commit()
            
        except Exception as e:
            logger.error(f"❌ Cycle error: {e}", exc_info=True)
            results["errors"].append(str(e))
            session.rollback()
        finally:
            session.close()
        
        cycle_end = datetime.now()
        duration = (cycle_end - cycle_start).total_seconds()
        
        logger.info(f"\n{'='*60}")
        logger.info(f"✅ CYCLE COMPLETE: {duration:.2f}s")
        logger.info(f"   Candles: {sum(results['candles_loaded'].values())}")
        logger.info(f"   OBs: {results['obs_detected']}")
        logger.info(f"   Signals: {results['signals_generated']} generated, {results['signals_persisted']} persisted")
        logger.info(f"{'='*60}\n")
        
        return results
    
    def run_backtest(
        self,
        symbol: str,
        start_date: str,
        end_date: str
    ) -> Dict:
        """
        Run backtest over historical data
        
        Args:
            symbol: Symbol to backtest
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            
        Returns:
            Dict with backtest results
        """
        logger.info(f"\n🔄 BACKTEST MODE: {symbol} | {start_date} to {end_date}")
        
        session = self.SessionLocal()
        results = {
            "symbol": symbol,
            "start_date": start_date,
            "end_date": end_date,
            "cycles": 0,
            "total_signals": 0,
            "total_obs": 0
        }
        
        try:
            # Load all candles for date range
            ltf_candles = query_candles_daterange(
                session, symbol, self.config.ltf_timeframe, start_date, end_date
            )
            
            if ltf_candles.empty:
                logger.error(f"❌ No candles found for {symbol} in date range")
                return results
            
            logger.info(f"📊 Loaded {len(ltf_candles)} LTF candles for backtest")
            
            # Run cycle (simplified for MVP - full backtest can be enhanced)
            cycle_result = self.run_cycle(symbol, mode="backtest")
            results["cycles"] = 1
            results["total_signals"] = cycle_result["signals_persisted"]
            results["total_obs"] = cycle_result["obs_detected"]
            
        except Exception as e:
            logger.error(f"❌ Backtest error: {e}", exc_info=True)
        finally:
            session.close()
        
        return results
    
    def _load_candles(
        self,
        session: Session,
        symbol: str
    ) -> Dict[str, pd.DataFrame]:
        """
        Load candles for all required timeframes
        
        Args:
            session: Database session
            symbol: Symbol name
            
        Returns:
            Dict of {timeframe: DataFrame}
        """
        candles = {}
        
        for tf_name in [self.config.htf_timeframe, self.config.mtf_timeframe, self.config.ltf_timeframe]:
            df = query_latest_candles(
                session,
                symbol,
                tf_name,
                count=self.config.lookback_candles
            )
            
            if df.empty:
                logger.warning(f"⚠️ No candles found for {symbol} {tf_name}")
            else:
                count = get_candle_count(session, symbol, tf_name)
                logger.info(f"   {tf_name}: Loaded {len(df)} candles (DB total: {count})")
            
            candles[tf_name] = df
        
        return candles
