import time

import structlog

from api import logs
from db.jobs import run_one

logs.setup()

# P2-T05 (D-023): jobs live in Postgres. No handlers yet: each agent adds its own later.
# Until then a job of any kind ends as failed ("unknown kind").
HANDLERS: dict = {}

structlog.get_logger().info("worker_started")
while True:
    if not run_one(HANDLERS):
        time.sleep(1)  # nothing pending
