"""
Multi-Process Runner for Varanasi Pure Schools Micro-Sweep
==========================================================
Launches 4 parallel workers strictly targeting schools (no colleges).
"""

import subprocess
import sys
import time

workers = [
    {"worker": "A", "start": 0, "end": 12, "output": "pure_schools_partA.csv"},
    {"worker": "B", "start": 12, "end": 24, "output": "pure_schools_partB.csv"},
    {"worker": "C", "start": 24, "end": 36, "output": "pure_schools_partC.csv"},
    {"worker": "D", "start": 36, "end": 48, "output": "pure_schools_partD.csv"},
]

processes = []
print("=" * 65)
print("  LAUNCHING 4 CONCURRENT PURE SCHOOL WORKERS (NO COLLEGES)")
print("=" * 65)

for w in workers:
    cmd = [
        sys.executable,
        "scrape_more_pure_schools.py",
        "--worker", str(w["worker"]),
        "--start", str(w["start"]),
        "--end", str(w["end"]),
        "--output", w["output"]
    ]
    log_file = open(f"worker_pure_{w['worker']}.log", "w")
    p = subprocess.Popen(cmd, stdout=log_file, stderr=subprocess.STDOUT)
    processes.append((w["worker"], p, log_file))
    print(f"Started Worker {w['worker']} (PID {p.pid}) -> {w['output']}")
    time.sleep(1.5)

print("\nAll 4 pure school workers running in parallel. Monitoring...")

try:
    while True:
        alive = sum(1 for _, p, _ in processes if p.poll() is None)
        print(f"[{time.strftime('%H:%M:%S')}] Active Pure School workers: {alive}/4", flush=True)
        if alive == 0:
            print("\nAll 4 pure school workers completed!")
            break
        time.sleep(12)
finally:
    for _, _, log in processes:
        log.close()
