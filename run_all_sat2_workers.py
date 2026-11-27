"""
Multi-Process Orchestrator for Varanasi Schools Round 2 Saturation
===================================================================
Launches 4 parallel background workers to saturate blocks and colleges.
"""

import subprocess
import sys
import time

workers = [
    {"worker": 5, "start": 0, "end": 15, "output": "schools_sat2_part1.csv"},
    {"worker": 6, "start": 15, "end": 30, "output": "schools_sat2_part2.csv"},
    {"worker": 7, "start": 30, "end": 45, "output": "schools_sat2_part3.csv"},
    {"worker": 8, "start": 45, "end": 60, "output": "schools_sat2_part4.csv"},
]

processes = []
print("=" * 65)
print("  LAUNCHING 4 CONCURRENT ROUND 2 SCHOOL SCRAPING WORKERS")
print("=" * 65)

for w in workers:
    cmd = [
        sys.executable,
        "schools_saturation_round2.py",
        "--worker", str(w["worker"]),
        "--start", str(w["start"]),
        "--end", str(w["end"]),
        "--output", w["output"]
    ]
    log_file = open(f"worker_school_{w['worker']}.log", "w")
    p = subprocess.Popen(cmd, stdout=log_file, stderr=subprocess.STDOUT)
    processes.append((w["worker"], p, log_file))
    print(f"Started Worker {w['worker']} (PID {p.pid}) -> {w['output']}")
    time.sleep(1.5)

print("\nAll 4 workers running in parallel. Monitoring progress...")

try:
    while True:
        alive = sum(1 for _, p, _ in processes if p.poll() is None)
        print(f"[{time.strftime('%H:%M:%S')}] Active Saturation workers: {alive}/4", flush=True)
        if alive == 0:
            print("\nAll 4 saturation workers completed!")
            break
        time.sleep(12)
finally:
    for _, _, log in processes:
        log.close()
