"""Dedicated scheduler worker process for production deployments.

Run this as a single instance alongside Gunicorn web workers (which should
set SCHEDULER_ENABLED=false) so scheduled jobs never execute multiple times.
"""
import os
import signal
import time

from app import create_app
from app.scheduler import init_scheduler, shutdown_scheduler

os.environ["SCHEDULER_ENABLED"] = "true"
app = create_app(os.getenv("FLASK_ENV", "production"))

running = True


def _handle_signal(signum, frame):
    global running
    running = False


signal.signal(signal.SIGINT, _handle_signal)
signal.signal(signal.SIGTERM, _handle_signal)

if __name__ == "__main__":
    with app.app_context():
        init_scheduler(app)
        app.logger.info("Dedicated scheduler worker running. Press Ctrl+C to exit.")
        try:
            while running:
                time.sleep(1)
        finally:
            shutdown_scheduler()
