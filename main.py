import asyncio
import click
import uvicorn
from loguru import logger
import sys

from config.settings import get_settings
from core.engine import TradingEngine
from database.models import init_db
from utils.logger import setup_logger

@click.group()
def main():
    """Crypto Trading Bot CLI"""
    pass

@main.command()
@click.option('--with-dashboard/--no-dashboard', default=True, help='Start the web dashboard alongside the bot (default: True)')
def run(with_dashboard):
    """Start the trading bot engine."""
    settings = get_settings()
    setup_logger(settings.LOG_LEVEL)
    
    engine = TradingEngine(settings=settings)
    
    async def run_bot():
        try:
            if with_dashboard:
                from dashboard.app import app, ws_manager
                app.state.settings = settings
                app.state.engine = engine
                app.state.repo = engine.repository
                app.state.ws_manager = ws_manager
                engine.ws_manager = ws_manager
                
                await engine.start()
                
                config = uvicorn.Config(
                    app, 
                    host=settings.DASHBOARD_HOST, 
                    port=settings.DASHBOARD_PORT,
                    log_level="info"
                )
                server = uvicorn.Server(config)
                
                logger.info(f"Starting bot & dashboard at http://{settings.DASHBOARD_HOST}:{settings.DASHBOARD_PORT}")
                await server.serve()
            else:
                await engine.start()
                logger.info("Bot started in headless mode. Press Ctrl+C to stop.")
                while engine.is_running:
                    await asyncio.sleep(1)
        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received")
        except Exception as e:
            logger.error(f"Critical error: {e}")
        finally:
            await engine.stop()
            
    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        logger.info("Bot shutting down...")
        sys.exit(0)

@main.command()
@click.option('--pair', required=True, help='Trading pair to backtest (e.g., BTC/USDT)')
@click.option('--timeframe', default='5m', help='Timeframe for data (default: 5m)')
@click.option('--start', required=True, help='Start date (YYYY-MM-DD)')
@click.option('--end', required=True, help='End date (YYYY-MM-DD)')
@click.option('--balance', default=10000.0, help='Initial balance (default: 10000)')
def backtest(pair, timeframe, start, end, balance):
    """Run a backtest on historical data."""
    settings = get_settings()
    setup_logger(settings.LOG_LEVEL)
    logger.info(f"Starting backtest for {pair} on {timeframe} from {start} to {end} with ${balance}")
    
    # Placeholder for backtest logic:
    # 1. Create TokocryptoClient
    # 2. Fetch historical OHLCV data
    # 3. Init Backtester(strategy_manager, data)
    # 4. Print PerformanceAnalyzer summary
    logger.warning("Backtest functionality is pending full implementation.")

@main.command()
def dashboard():
    """Start the web dashboard standalone."""
    settings = get_settings()
    setup_logger(settings.LOG_LEVEL)
    logger.info(f"Starting dashboard at http://{settings.DASHBOARD_HOST}:{settings.DASHBOARD_PORT}")
    
    try:
        uvicorn.run(
            "dashboard.app:app", 
            host=settings.DASHBOARD_HOST, 
            port=settings.DASHBOARD_PORT, 
            reload=True
        )
    except Exception as e:
        logger.error(f"Failed to start dashboard: {e}")

if __name__ == '__main__':
    main()
