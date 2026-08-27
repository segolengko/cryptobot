from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from loguru import logger
from typing import Callable, Any

class BotScheduler:
    """Task scheduler for running recurring bot jobs."""
    
    def __init__(self):
        """Initialize the asynchronous task scheduler."""
        self.scheduler = AsyncIOScheduler()
        self.jobs = []

    def add_analysis_job(self, func: Callable[..., Any], interval_seconds: int, pair: str):
        """
        Schedule a recurring analysis job for a specific trading pair.
        
        Args:
            func: The asynchronous function to execute.
            interval_seconds: Frequency in seconds.
            pair: Trading pair to analyze.
        """
        job_id = f"analyze_{pair.replace('/', '_')}"
        self.scheduler.add_job(
            func,
            trigger=IntervalTrigger(seconds=interval_seconds),
            args=[pair],
            id=job_id,
            name=f"Market Analysis for {pair}",
            replace_existing=True
        )
        self.jobs.append(job_id)
        logger.info(f"Scheduled analysis job for {pair} every {interval_seconds}s")

    def add_snapshot_job(self, func: Callable[..., Any], interval_minutes: int):
        """
        Schedule a recurring balance snapshot job.
        
        Args:
            func: The asynchronous function to execute.
            interval_minutes: Frequency in minutes.
        """
        job_id = "balance_snapshot"
        self.scheduler.add_job(
            func,
            trigger=IntervalTrigger(minutes=interval_minutes),
            id=job_id,
            name="Periodic Balance Snapshot",
            replace_existing=True
        )
        self.jobs.append(job_id)
        logger.info(f"Scheduled balance snapshot job every {interval_minutes}m")

    def add_interval_job(self, func: Callable[..., Any], interval_seconds: int, job_id: str, name: str = ""):
        """
        Schedule a recurring parameterless job at a given interval.
        """
        self.scheduler.add_job(
            func,
            trigger=IntervalTrigger(seconds=interval_seconds),
            id=job_id,
            name=name or job_id,
            replace_existing=True
        )
        self.jobs.append(job_id)
        logger.info(f"Scheduled recurring job {job_id} every {interval_seconds}s")

    def start(self):
        """Start the scheduler."""
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("Bot scheduler started.")

    def stop(self):
        """Stop the scheduler."""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Bot scheduler stopped.")
