import time

import structlog

from api import logs
from db.jobs import run_one
from worker import orchestrator

logs.setup()

# P2-T05 (D-023): jobs live in Postgres. A job of a kind not listed here ends as failed ("unknown kind").
# P2-T10: every new event gets one event.route job; the Orchestrator runs that event's agents (D-025).
HANDLERS: dict = {"event.route": orchestrator.route}

structlog.get_logger().info("worker_started")
while True:
    if not run_one(HANDLERS):
        time.sleep(1)  # nothing pending
