import asyncio
from datetime import datetime
from typing import Optional, Dict, Any, List
from loguru import logger
import traceback

from config.settings import Settings
from config.pairs import get_active_pairs, get_scoring_weights
from database.repository import Repository
from database.models import init_db
from exchange.tokocrypto_client import TokocryptoClient
from exchange.paper_trading import PaperTradingClient
from core.data_feed import DataFeedManager
from strategy.strategy_manager import StrategyManager
from strategy.signal_scorer import SignalScorer, TradeSignal
from risk.risk_manager import RiskManager
from risk.position_sizer import PositionSizer
from core.scheduler import BotScheduler
from utils.logger import setup_logger

class TradingEngine:
    """Main trading engine orchestrating all bot components."""
    
    def __init__(self, settings: Settings):
        self.settings = settings
        self.exchange_client = None
        self.data_feed = None
        self.strategy_manager = None
        self.risk_manager = None
        self.position_sizer = None
        self.repository = Repository()
        self.scheduler = BotScheduler()
        self.is_running = False
        self.ws_manager = None
        self.start_time = None
        
    async def start(self):
        """Starts the trading engine."""
        setup_logger(self.settings.LOG_LEVEL)
        logger.info("Initializing database...")
        await init_db()
        
        logger.info(f"Setting up exchange client for {self.settings.TRADING_MODE} mode...")
        real_client = TokocryptoClient(
            api_key=self.settings.EXCHANGE_API_KEY,
            secret=self.settings.EXCHANGE_API_SECRET
        )
        
        if self.settings.TRADING_MODE.upper() == 'PAPER':
            self.exchange_client = PaperTradingClient(exchange_client=real_client, initial_balance=10000.0)
        else:
            self.exchange_client = real_client
            
        await self.exchange_client.connect()
        
        self.data_feed = DataFeedManager(self.exchange_client)
        scorer = SignalScorer(weights=get_scoring_weights(), settings=self.settings)
        self.strategy_manager = StrategyManager(
            data_feed=self.data_feed,
            scorer=scorer,
            settings=self.settings
        )
        self.risk_manager = RiskManager(settings=self.settings, repository=self.repository)
        self.position_sizer = PositionSizer(settings=self.settings)
        
        active_pairs = get_active_pairs()
        logger.info(f"Starting analysis loop for {len(active_pairs)} active pairs...")
        for pair in active_pairs:
            self.scheduler.add_analysis_job(
                func=self._analysis_cycle,
                interval_seconds=60,
                pair=pair
            )
            
        self.scheduler.add_snapshot_job(
            func=self._take_balance_snapshot,
            interval_minutes=5
        )
        
        # Add open position check job
        self.scheduler.add_interval_job(
            func=self._check_open_positions,
            interval_seconds=15,
            job_id="check_positions",
            name="Check Open Positions"
        )
        
        self.scheduler.start()
        self.is_running = True
        self.start_time = datetime.now()
        
        msg = f"Bot started in {self.settings.TRADING_MODE} mode"
        logger.info(msg)
        await self.repository.create_notification(type="system", title="Bot Started", message=msg)
        
    async def stop(self):
        """Stops the trading engine."""
        if not self.is_running:
            return
            
        logger.info("Stopping trading engine...")
        self.scheduler.stop()
        if self.exchange_client:
            await self.exchange_client.close()
            
        self.is_running = False
        
        msg = "Bot stopped"
        logger.info(msg)
        await self.repository.create_notification(type="system", title="Bot Stopped", message=msg)
        
    async def _analysis_cycle(self, pair: str):
        """Runs one analysis cycle for a given pair."""
        if pair == "check_positions":
            return # Handled separately
            
        try:
            signal: Optional[TradeSignal] = await self.strategy_manager.analyze_pair(pair)
            if not signal or signal.direction.value == "NEUTRAL":
                return
                
            logger.info(f"Signal generated for {pair}: {signal.direction.value} (Score: {signal.total_score})")
            
            # Save signal to database
            signal_data = {
                "pair": pair,
                "direction": signal.direction.value,
                "score": signal.total_score,
                "confidence": signal.confidence,
                "price": signal.entry_price,
                "timestamp": signal.timestamp
            }
            await self.repository.create_signal(signal_data)
            
            can_trade, reason = await self.risk_manager.can_open_trade()
            if not can_trade:
                logger.info(f"Trade blocked by risk manager: {reason}")
                return
                
            balance_info = await self.exchange_client.fetch_balance()
            equity = balance_info.get("total", {}).get("USDT", 0.0) # Assuming USDT base
            
            # Approximate ATR from signal meta or default
            atr = abs(signal.entry_price - signal.suggested_sl) / self.settings.DEFAULT_STOP_LOSS_ATR_MULT if signal.suggested_sl else 0.0
            
            size = self.position_sizer.calculate_position_size(
                equity=equity,
                entry=signal.entry_price,
                sl=signal.suggested_sl,
                atr=atr
            )
            size = self.position_sizer.adjust_for_confidence(size, signal.confidence)
            
            if size <= 0:
                logger.warning("Calculated position size is <= 0")
                return
                
            logger.info(f"Executing trade for {pair}: {signal.direction.value} size={size}")
            
            order_res = await self.exchange_client.place_market_order(
                pair=pair,
                side="BUY" if signal.direction.value == "BUY" else "SELL",
                amount=size
            )
            
            trade_data = {
                "pair": pair,
                "direction": signal.direction.value,
                "entry_price": signal.entry_price,
                "amount": size,
                "status": "OPEN",
                "stop_loss": signal.suggested_sl,
                "take_profit": signal.suggested_tp,
                "open_time": datetime.now(),
                "order_id": order_res.get("id", "")
            }
            trade = await self.repository.create_trade(trade_data)
            
            msg = f"Opened {signal.direction.value} on {pair} at {signal.entry_price}"
            await self.repository.create_notification(type="trade", title="Trade Opened", message=msg)
            
            if self.ws_manager:
                await self.ws_manager.broadcast({"type": "trade_update", "trade": trade.id})
                
        except Exception as e:
            logger.error(f"Error in analysis cycle for {pair}: {e}")
            logger.debug(traceback.format_exc())

    async def _check_open_positions(self):
        """Checks open positions for exit conditions."""
        try:
            open_trades = await self.repository.get_open_trades()
            for trade in open_trades:
                current_price = await self.data_feed.get_current_price(trade.pair)
                
                # Check trailing stop
                atr = current_price * 0.01 # Fallback dummy ATR
                new_sl = self.risk_manager.should_trailing_stop(
                    entry=trade.entry_price,
                    current=current_price,
                    sl=trade.stop_loss,
                    direction=trade.direction,
                    atr=atr
                )
                if new_sl:
                    logger.info(f"Updating trailing stop for {trade.pair} to {new_sl}")
                    await self.repository.update_trade(trade.id, {"stop_loss": new_sl})
                    trade.stop_loss = new_sl
                
                exit_position, reason = await self.risk_manager.check_exit_conditions(trade, current_price)
                if exit_position:
                    logger.info(f"Closing position {trade.pair}: {reason}")
                    side = "SELL" if trade.direction == "BUY" else "BUY"
                    await self.exchange_client.place_market_order(
                        pair=trade.pair,
                        side=side,
                        amount=trade.amount
                    )
                    
                    update_data = {
                        "status": "CLOSED",
                        "exit_price": current_price,
                        "close_time": datetime.now(),
                        "pnl": (current_price - trade.entry_price) * trade.amount if trade.direction == "BUY" else (trade.entry_price - current_price) * trade.amount
                    }
                    await self.repository.update_trade(trade.id, update_data)
                    
                    msg = f"Closed {trade.direction} on {trade.pair} at {current_price} ({reason})"
                    await self.repository.create_notification(type="trade", title="Trade Closed", message=msg)
                    
                    if self.ws_manager:
                        await self.ws_manager.broadcast({"type": "trade_update", "trade": trade.id})
                        
        except Exception as e:
            logger.error(f"Error checking open positions: {e}")
            logger.debug(traceback.format_exc())

    async def _take_balance_snapshot(self):
        """Takes a snapshot of the current balance and equity."""
        try:
            balance = await self.exchange_client.fetch_balance()
            total_usdt = balance.get("total", {}).get("USDT", 0.0)
            
            open_trades = await self.repository.get_open_trades()
            unrealized_pnl = 0.0
            
            for trade in open_trades:
                current_price = await self.data_feed.get_current_price(trade.pair)
                if trade.direction == "BUY":
                    unrealized_pnl += (current_price - trade.entry_price) * trade.amount
                else:
                    unrealized_pnl += (trade.entry_price - current_price) * trade.amount
                    
            snapshot_data = {
                "timestamp": datetime.now(),
                "total_balance": total_usdt,
                "unrealized_pnl": unrealized_pnl,
                "equity": total_usdt + unrealized_pnl
            }
            await self.repository.create_balance_snapshot(snapshot_data)
            
        except Exception as e:
            logger.error(f"Error taking balance snapshot: {e}")
            logger.debug(traceback.format_exc())

    def get_status(self) -> dict:
        """Returns the current status of the bot engine."""
        uptime = str(datetime.now() - self.start_time) if self.start_time else "0"
        return {
            "is_running": self.is_running,
            "mode": self.settings.TRADING_MODE,
            "uptime": uptime,
            "active_pairs": len(get_active_pairs())
        }
