import asyncio
from datetime import datetime, timedelta


class AsyncDailyScheduler:
    def __init__(self, job_coro, hour=23, minute=0):
        self.job_coro = job_coro
        self.hour = hour
        self.minute = minute

    async def start(self):
        while True:
            now = datetime.now()
            next_run = now.replace(hour=self.hour, minute=self.minute, second=0, microsecond=0)

            # اگر زمان اجرای امروز گذشته بود → برای فردا ست کن
            if next_run <= now:
                next_run += timedelta(days=1)

            wait_seconds = (next_run - now).total_seconds()
            await asyncio.sleep(wait_seconds)

            try:
                await self.job_coro()
            except Exception as e:
                print(f"[Scheduler Error] {e}")
                # جلوگیری از مرگ scheduler
                await asyncio.sleep(2)
                continue
