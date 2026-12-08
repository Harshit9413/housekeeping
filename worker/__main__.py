import time

import structlog

from api import logs

logs.setup()
# No queue yet (D-008). The worker only stays alive until X1 is decided.
structlog.get_logger().info("worker_idle", reason="no queue yet (D-008)")
while True:
    time.sleep(3600)
