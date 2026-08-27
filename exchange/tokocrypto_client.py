import ccxt.async_support as ccxt
import pandas as pd
import asyncio
from loguru import logger
from typing import Dict, List, Optional, Any

class TokocryptoClient:
    """Async CCXT wrapper for Tokocrypto exchange."""
    
    def __init__(self, api_key: str, secret: str):
        """
        Initialize the Tokocrypto CCXT client.
        
        Args:
            api_key: Exchange API key.
            secret: Exchange API secret.
        """
        self.exchange = ccxt.tokocrypto({
            'apiKey': api_key,
            'secret': secret,
            'enableRateLimit': True,
        })
        self._max_retries = 3

    async def _retry_on_error(self, func, *args, **kwargs):
        """Helper to retry async exchange calls with exponential backoff."""
        for attempt in range(self._max_retries):
            try:
                return await func(*args, **kwargs)
            except ccxt.RateLimitExceeded as e:
                logger.warning(f"Rate limit exceeded on attempt {attempt + 1}. Backing off.")
                await asyncio.sleep(2 ** attempt)
            except ccxt.NetworkError as e:
                logger.warning(f"Network error on attempt {attempt + 1}: {e}")
                await asyncio.sleep(2 ** attempt)
            except Exception as e:
                logger.error(f"Unexpected error in exchange API call: {e}")
                raise
        raise Exception("Max retries exceeded for exchange API call.")

    async def connect(self):
        """Load markets and verify connection."""
        try:
            await self._retry_on_error(self.exchange.load_markets)
            logger.info("Successfully connected to Tokocrypto and loaded markets.")
        except Exception as e:
            logger.error(f"Failed to connect to Tokocrypto: {e}")
            raise

    async def fetch_ohlcv(self, pair: str, timeframe: str, limit: int = 100) -> pd.DataFrame:
        """Fetch OHLCV data and return as a pandas DataFrame."""
        try:
            ohlcv = await self._retry_on_error(self.exchange.fetch_ohlcv, pair, timeframe, limit=limit)
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            return df
        except Exception as e:
            logger.error(f"Error fetching OHLCV for {pair} {timeframe}: {e}")
            return pd.DataFrame()

    async def fetch_ticker(self, pair: str) -> Dict[str, Any]:
        """Fetch the current ticker for a pair."""
        return await self._retry_on_error(self.exchange.fetch_ticker, pair)

    async def fetch_balance(self) -> Dict[str, float]:
        """Fetch account balance information."""
        balance_data = await self._retry_on_error(self.exchange.fetch_balance)
        return {
            'total': balance_data.get('total', {}),
            'free': balance_data.get('free', {}),
            'used': balance_data.get('used', {})
        }

    async def place_market_order(self, pair: str, side: str, amount: float) -> Dict[str, Any]:
        """Place a market order."""
        logger.info(f"Placing MARKET {side} order for {amount} of {pair}")
        return await self._retry_on_error(self.exchange.create_market_order, pair, side.lower(), amount)

    async def place_limit_order(self, pair: str, side: str, amount: float, price: float) -> Dict[str, Any]:
        """Place a limit order."""
        logger.info(f"Placing LIMIT {side} order for {amount} of {pair} at {price}")
        return await self._retry_on_error(self.exchange.create_limit_order, pair, side.lower(), amount, price)

    async def cancel_order(self, order_id: str, pair: str) -> bool:
        """Cancel an open order."""
        try:
            await self._retry_on_error(self.exchange.cancel_order, order_id, pair)
            logger.info(f"Successfully cancelled order {order_id} for {pair}")
            return True
        except Exception as e:
            logger.error(f"Failed to cancel order {order_id}: {e}")
            return False

    async def get_open_orders(self, pair: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetch open orders, optionally filtered by pair."""
        return await self._retry_on_error(self.exchange.fetch_open_orders, pair)

    async def get_order_status(self, order_id: str, pair: str) -> Dict[str, Any]:
        """Fetch the status of a specific order."""
        return await self._retry_on_error(self.exchange.fetch_order, order_id, pair)

    async def close(self):
        """Close the exchange connection."""
        if hasattr(self, 'exchange') and self.exchange:
            await self.exchange.close()
            logger.info("Tokocrypto connection closed.")
