import uuid
import pandas as pd
from typing import Dict, List, Any
from loguru import logger
from exchange.tokocrypto_client import TokocryptoClient

class PaperTradingClient:
    """
    A paper trading client that mimics the TokocryptoClient interface for simulation purposes.
    """

    def __init__(self, exchange_client: TokocryptoClient, initial_balance: float = 10000.0):
        self.exchange_client = exchange_client
        self.balances = {
            'USDT': {'free': initial_balance, 'used': 0.0, 'total': initial_balance}
        }
        self.open_orders: List[Dict[str, Any]] = []
        self.order_history: List[Dict[str, Any]] = []
        self.fee_rate = 0.001  # 0.1%

    async def connect(self):
        """
        Connects to the exchange (no-op for paper trading, logs start).
        """
        logger.info("PaperTradingClient started in simulation mode.")

    async def fetch_ohlcv(self, pair: str, timeframe: str, limit: int = 100) -> pd.DataFrame:
        """
        Delegates market data fetching to the real client.
        """
        return await self.exchange_client.fetch_ohlcv(pair, timeframe, limit)

    async def fetch_ticker(self, pair: str) -> dict:
        """
        Delegates ticker fetching to the real client.
        """
        return await self.exchange_client.fetch_ticker(pair)

    async def fetch_balance(self) -> dict:
        """
        Returns the virtual balance.
        """
        return self.balances

    def _apply_fee(self, amount: float) -> float:
        """
        Deducts the 0.1% fee from the given amount.
        """
        return amount * (1 - self.fee_rate)

    async def place_market_order(self, pair: str, side: str, amount: float) -> dict:
        """
        Simulates filling a market order immediately at the current price.
        Deducts fees and updates virtual balances.
        """
        ticker = await self.fetch_ticker(pair)
        price = float(ticker.get('last', ticker.get('lastPrice', 0.0)))

        cost = amount * price

        if side.upper() == 'BUY':
            if self.balances.get('USDT', {}).get('free', 0) < cost:
                raise ValueError("Insufficient USDT balance for paper trading")
            
            self.balances['USDT']['free'] -= cost
            self.balances['USDT']['total'] -= cost

            base_asset = pair.replace('USDT', '')
            if base_asset not in self.balances:
                self.balances[base_asset] = {'free': 0.0, 'used': 0.0, 'total': 0.0}

            received_amount = self._apply_fee(amount)
            self.balances[base_asset]['free'] += received_amount
            self.balances[base_asset]['total'] += received_amount
        else:
            base_asset = pair.replace('USDT', '')
            if self.balances.get(base_asset, {}).get('free', 0) < amount:
                raise ValueError(f"Insufficient {base_asset} balance for paper trading")

            self.balances[base_asset]['free'] -= amount
            self.balances[base_asset]['total'] -= amount

            received_usdt = self._apply_fee(cost)
            self.balances['USDT']['free'] += received_usdt
            self.balances['USDT']['total'] += received_usdt

        order = {
            'id': str(uuid.uuid4()),
            'pair': pair,
            'side': side.upper(),
            'type': 'MARKET',
            'amount': amount,
            'price': price,
            'status': 'FILLED'
        }
        self.order_history.append(order)
        return order

    async def place_limit_order(self, pair: str, side: str, amount: float, price: float) -> dict:
        """
        Adds a limit order to the list of pending orders.
        """
        order = {
            'id': str(uuid.uuid4()),
            'pair': pair,
            'side': side.upper(),
            'type': 'LIMIT',
            'amount': amount,
            'price': price,
            'status': 'NEW'
        }
        self.open_orders.append(order)
        return order

    async def cancel_order(self, order_id: str, pair: str) -> bool:
        """
        Removes an order from pending orders.
        """
        for i, order in enumerate(self.open_orders):
            if order['id'] == order_id:
                self.open_orders.pop(i)
                return True
        return False

    async def get_open_orders(self, pair: str = None) -> list:
        """
        Returns pending orders, optionally filtered by pair.
        """
        if pair:
            return [o for o in self.open_orders if o['pair'] == pair]
        return self.open_orders

    async def close(self):
        """
        No-op for paper trading.
        """
        pass
