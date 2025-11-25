import asyncio
from datetime import datetime, time as dtime, timedelta

class AsyncDailyScheduler:
    def __init__(self, job_coro, hour=23, minute=0):
        self.job_coro = job_coro
        self.hour = hour
        self.minute = minute
        self._task = None

    async def start(self):
        while True:
            now = datetime.now()
            next_run = now.replace(hour=self.hour, minute=self.minute, second=0, microsecond=0)
            if next_run <= now:
                next_run += timedelta(days=1)
            wait_seconds = (next_run - now).total_seconds()
            await asyncio.sleep(wait_seconds)
            await self.job_coro()
