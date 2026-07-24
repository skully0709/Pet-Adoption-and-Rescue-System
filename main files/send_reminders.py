"""
Standalone entry point for scheduled vaccination reminders.

The app itself has no built-in scheduler (plain Python doesn't run in the
background), so if you want reminders to go out automatically every day
without an admin logging in and clicking "Send Reminders Now", point your
OS's task scheduler at this script instead:

Linux / macOS (cron) - run daily at 8 AM:
    0 8 * * * cd /path/to/Pet-Adoption-and-Rescue-System && python3 "main files/send_reminders.py"

Windows (Task Scheduler):
    Program/script:  python
    Arguments:        "main files\\send_reminders.py"
    Start in:         C:\\path\\to\\Pet-Adoption-and-Rescue-System

Usage:
    python "main files/send_reminders.py" [days_ahead]

    days_ahead defaults to 7 if not given.
"""

import sys
from notifications import run_vaccination_reminders
from ui import console

if __name__ == "__main__":
    days = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 7
    console.print("[info]" + f"Running vaccination reminders for the next {days} day(s)..." + "[/info]")
    count = run_vaccination_reminders(days_ahead=days)
    console.print("[info]" + f"Done. {count} notification(s) sent." + "[/info]")
