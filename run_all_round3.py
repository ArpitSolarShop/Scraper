"""
Master Runner for Varanasi Saturation Round 3
=============================================
Runs Workers 27, 28, 29, 30 concurrently using multiprocessing,
monitors their execution, and automatically executes finalize_absolute_maximum_r3.py
upon completion.
"""

import subprocess
import time
import sys
import os

WORKERS = [
    {"id": 27, "start": 0, "end": 15, "output": "sat3_part27.csv"},
    {"id": 28, "start": 15, "end": 30, "output": "sat3_part28.csv"},
    {"id": 29, "start": 30, "end": 45, "output": "sat3_part29.csv"},
    {"id": 30, "start": 45, "end": 60, "output": "sat3_part30.csv"},
]

def main():
    print("=" * 65)
    print("  LAUNCHING 4 CONCURRENT SATURATION R3 WORKERS")
    print("=" * 65)

    processes = []
    log_files = []

    for w in WORKERS:
        cmd = [
            "./venv/bin/python",
            "saturation_round3.py",
            "--worker", str(w["id"]),
            "--start", str(w["start"]),
            "--end", str(w["end"]),
            "--output", w["output"]
        ]
        log_f = open(f"sat3_w{w['id']}.log", "w")
        log_files.append(log_f)
        p = subprocess.Popen(cmd, stdout=log_f, stderr=subprocess.STDOUT)
        processes.append((w["id"], p, log_f))
        print(f"Launched Worker {w['id']} (PID {p.pid}) -> output: {w['output']}")

    print("\nAll 4 workers running in parallel. Monitoring progress...")

    start_time = time.time()
    while True:
        alive = 0
        status_line = []
        for wid, p, _ in processes:
            poll = p.poll()
            if poll is None:
                alive += 1
                status_line.append(f"W{wid}: RUNNING")
            else:
                status_line.append(f"W{wid}: DONE({poll})")

        elapsed = int(time.time() - start_time)
        print(f"[{elapsed}s elapsed] " + " | ".join(status_line), flush=True)

        if alive == 0:
            break
        time.sleep(10)

    # Close log files
    for _, _, lf in processes:
        lf.close()

    print("\nAll workers have completed! Running final consolidation...")
    import finalize_absolute_maximum_r3
    finalize_absolute_maximum_r3.finalize()

    # Clean up worker logs
    for w in WORKERS:
        log_path = f"sat3_w{w['id']}.log"
        if os.path.exists(log_path):
            try:
                os.remove(log_path)
            except Exception:
                pass

    print("\nRound 3 Saturation & Finalization Complete!")

if __name__ == "__main__":
    main()
