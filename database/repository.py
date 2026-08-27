from typing import List, Optional
from datetime import datetime, timedelta
from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession
import json

from .models import Trade, Signal, BalanceSnapshot, Notification, get_session

class Repository:
    """Async CRUD repository for database models."""
    
    async def create_trade(self, trade_data: dict) -> Trade:
        """Create a new trade record."""
        async with get_session() as session:
            trade = Trade(**trade_data)
            session.add(trade)
            await session.commit()
            await session.refresh(trade)
            return trade

    async def update_trade(self, trade_id: int, data: dict) -> Optional[Trade]:
        """Update an existing trade record."""
        async with get_session() as session:
            stmt = update(Trade).where(Trade.id == trade_id).values(**data)
            await session.execute(stmt)
            await session.commit()
            
            result = await session.execute(select(Trade).where(Trade.id == trade_id))
            return result.scalar_one_or_none()

    async def get_open_trades(self) -> List[Trade]:
        """Retrieve all currently open trades."""
        async with get_session() as session:
            result = await session.execute(select(Trade).where(Trade.status == 'OPEN'))
            return list(result.scalars().all())

    async def get_trade_history(self, pair: Optional[str] = None, limit: int = 50, offset: int = 0) -> List[Trade]:
        """Retrieve historical trades."""
        async with get_session() as session:
            stmt = select(Trade)
            if pair:
                stmt = stmt.where(Trade.pair == pair)
            stmt = stmt.order_by(Trade.entry_time.desc()).limit(limit).offset(offset)
            result = await session.execute(stmt)
            return list(result.scalars().all())

    async def get_today_trades(self) -> List[Trade]:
        """Retrieve all trades that were opened today."""
        async with get_session() as session:
            today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            stmt = select(Trade).where(Trade.entry_time >= today_start)
            result = await session.execute(stmt)
            return list(result.scalars().all())

    async def get_daily_pnl(self) -> float:
        """Calculate the sum of PnL for trades closed today."""
        async with get_session() as session:
            today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
            stmt = select(func.sum(Trade.pnl)).where(Trade.exit_time >= today_start, Trade.status == 'CLOSED')
            result = await session.execute(stmt)
            pnl = result.scalar()
            return pnl if pnl is not None else 0.0

    async def get_win_rate(self) -> float:
        """Calculate the win rate based on closed trades."""
        async with get_session() as session:
            result = await session.execute(select(Trade.pnl).where(Trade.status == 'CLOSED'))
            pnls = [row[0] for row in result.all() if row[0] is not None]
            
            if not pnls:
                return 0.0
            winning_trades = sum(1 for p in pnls if p > 0)
            return (winning_trades / len(pnls)) * 100.0

    async def create_signal(self, signal_data: dict) -> Signal:
        """Create a new signal record."""
        async with get_session() as session:
            signal = Signal(**signal_data)
            session.add(signal)
            await session.commit()
            await session.refresh(signal)
            return signal

    async def get_recent_signals(self, limit: int = 20) -> List[Signal]:
        """Retrieve the most recent signals."""
        async with get_session() as session:
            stmt = select(Signal).order_by(Signal.created_at.desc()).limit(limit)
            result = await session.execute(stmt)
            return list(result.scalars().all())

    async def create_balance_snapshot(self, data: dict) -> BalanceSnapshot:
        """Create a balance snapshot."""
        async with get_session() as session:
            snapshot = BalanceSnapshot(**data)
            session.add(snapshot)
            await session.commit()
            await session.refresh(snapshot)
            return snapshot

    async def get_equity_curve(self, days: int = 30) -> List[BalanceSnapshot]:
        """Retrieve balance snapshots for the equity curve over the last n days."""
        async with get_session() as session:
            start_date = datetime.utcnow() - timedelta(days=days)
            stmt = select(BalanceSnapshot).where(BalanceSnapshot.created_at >= start_date).order_by(BalanceSnapshot.created_at.asc())
            result = await session.execute(stmt)
            return list(result.scalars().all())

    async def create_notification(self, type: str, title: str, message: str) -> Notification:
        """Create a new system notification."""
        async with get_session() as session:
            notification = Notification(type=type, title=title, message=message)
            session.add(notification)
            await session.commit()
            await session.refresh(notification)
            return notification

    async def get_notifications(self, unread_only: bool = False, limit: int = 50) -> List[Notification]:
        """Retrieve notifications, optionally filtering for unread only."""
        async with get_session() as session:
            stmt = select(Notification)
            if unread_only:
                stmt = stmt.where(Notification.is_read == False)
            stmt = stmt.order_by(Notification.created_at.desc()).limit(limit)
            result = await session.execute(stmt)
            return list(result.scalars().all())

    async def mark_notification_read(self, notification_id: int):
        """Mark a specific notification as read."""
        async with get_session() as session:
            stmt = update(Notification).where(Notification.id == notification_id).values(is_read=True)
            await session.execute(stmt)
            await session.commit()

    async def mark_all_notifications_read(self):
        """Mark all notifications as read."""
        async with get_session() as session:
            stmt = update(Notification).where(Notification.is_read == False).values(is_read=True)
            await session.execute(stmt)
            await session.commit()
