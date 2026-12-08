import time

# No queue yet (D-008). The worker only stays alive until X1 is decided.
print("worker idle (no queue yet, D-008)", flush=True)
while True:
    time.sleep(3600)
