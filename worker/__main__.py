import threading
import time

import structlog

from api import logs
from db.jobs import run_one
from worker import orchestrator
from worker.agents import a03_inspection, a06_repair_check

logs.setup()

# P2-T05 (D-023): jobs live in Postgres. Each loop only takes its own kinds; a job of an unlisted kind stays pending.
# P2-T10: every new event gets one event.route job; the Orchestrator runs that event's agents (D-025).
# AI photo checks (rooms and repairs) run in their own loop, so a slow AI call (up to 60 s) never holds up routing.
# ponytail: the AI call runs inside the job's open DB step; move it outside if photo checks pile up.
HANDLERS: dict = {"event.route": orchestrator.route, "photo.check": a03_inspection.run, "repair.check": a06_repair_check.run}
PHOTO_KINDS = ["photo.check", "repair.check"]


def loop(kinds: list[str]) -> None:
    while True:
        try:
            if not run_one(HANDLERS, kinds):
                time.sleep(1)  # nothing pending
        except Exception as e:  # DB down etc.: log and retry, so the photo thread never dies quietly
            structlog.get_logger().error("worker_loop_error", kinds=kinds, error=type(e).__name__)
            time.sleep(5)


structlog.get_logger().info("worker_started")
threading.Thread(target=loop, args=(PHOTO_KINDS,), daemon=True).start()
loop([k for k in HANDLERS if k not in PHOTO_KINDS])
