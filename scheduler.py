"""
AgentPulse Scheduler
Runs the LangGraph pipeline on a cron schedule and sends emails via Gmail SMTP.
"""

import asyncio
import os
import sys

from dotenv import load_dotenv

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

load_dotenv()

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger


async def run_scheduled_pipeline():
    """Run the newsletter pipeline and send emails."""
    print("🕐 Scheduled pipeline starting...")

    from agents.graph import run_pipeline
    from api.email_service import send_to_all_subscribers

    try:
        result = await run_pipeline()

        newsletter = result.get("newsletter")
        if newsletter:
            # Send to all subscribers
            send_to_all_subscribers(
                subject=newsletter.get("title", "AgentPulse Newsletter"),
                html_content=newsletter.get("html", ""),
                text_content=newsletter.get("markdown", ""),
            )
            print("✅ Scheduled pipeline completed successfully")
        else:
            print("⚠️ Pipeline completed but no newsletter was generated")

    except Exception as e:
        print(f"❌ Scheduled pipeline failed: {e}")


def start_scheduler():
    """Start the APScheduler with configured schedule."""
    schedule = os.getenv("NEWSLETTER_SCHEDULE", "weekly")
    day = os.getenv("NEWSLETTER_DAY", "monday").lower()
    hour = int(os.getenv("NEWSLETTER_HOUR", "8"))

    scheduler = AsyncIOScheduler()

    if schedule == "daily":
        trigger = CronTrigger(hour=hour, minute=0)
        print(f"📅 Scheduler: daily at {hour}:00 UTC")
    else:
        # Weekly
        day_map = {"monday": "mon", "tuesday": "tue", "wednesday": "wed",
                   "thursday": "thu", "friday": "fri", "saturday": "sat", "sunday": "sun"}
        day_abbrev = day_map.get(day, "mon")
        trigger = CronTrigger(day_of_week=day_abbrev, hour=hour, minute=0)
        print(f"📅 Scheduler: every {day.capitalize()} at {hour}:00 UTC")

    scheduler.add_job(run_scheduled_pipeline, trigger, id="newsletter_pipeline")
    scheduler.start()

    return scheduler


if __name__ == "__main__":
    print("🤖 AgentPulse Scheduler Starting...")

    scheduler = start_scheduler()

    # Keep the scheduler running
    try:
        loop = asyncio.get_event_loop()
        loop.run_forever()
    except (KeyboardInterrupt, SystemExit):
        print("\n⏹️ Scheduler stopped")
        scheduler.shutdown()
