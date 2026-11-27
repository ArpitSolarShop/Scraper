"""
Multi-Process Orchestrator for Varanasi Schools Scraping
========================================================
Launches 4 parallel background workers to saturate Google Maps.
"""

import subprocess
import sys
import time

workers = [
    {"worker": 1, "start": 0, "end": 19, "output": "schools_part1.csv"},
    {"worker": 2, "start": 19, "end": 38, "output": "schools_part2.csv"},
    {"worker": 3, "start": 38, "end": 57, "output": "schools_part3.csv"},
    {"worker": 4, "start": 57, "end": 76, "output": "schools_part4.csv"},
]

processes = []
print("=" * 65)
print("  LAUNCHING 4 CONCURRENT SCHOOL SCRAPING WORKERS")
print("=" * 65)

for w in workers:
    cmd = [
        sys.executable,
        "scrape_schools_google_maps.py",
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
        print(f"[{time.strftime('%H:%M:%S')}] Active workers: {alive}/4", flush=True)
        if alive == 0:
            print("\nAll 4 workers completed!")
            break
        time.sleep(12)
finally:
    for _, _, log in processes:
        log.close()
