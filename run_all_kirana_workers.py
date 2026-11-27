"""
Concurrent Orchestrator for Varanasi Kirana & General Stores Scrapers
=====================================================================
Launches 4 parallel background Playwright workers to scrape Google Maps
across all sectors of Varanasi. Monitors worker lifecycles and saves
partition files kirana_part1.csv through kirana_part4.csv.
"""

import subprocess
import sys
import time
import os

workers = [
    {"worker": 1, "start": 0, "end": 23, "output": "kirana_part1.csv"},
    {"worker": 2, "start": 23, "end": 46, "output": "kirana_part2.csv"},
    {"worker": 3, "start": 46, "end": 69, "output": "kirana_part3.csv"},
    {"worker": 4, "start": 69, "end": 92, "output": "kirana_part4.csv"},
]

processes = []
print("=" * 65)
print("  LAUNCHING 4 CONCURRENT KIRANA & GENERAL STORE WORKERS")
print("=" * 65)

python_bin = sys.executable

for w in workers:
    cmd = [
        python_bin,
        "scrape_kirana_google_maps.py",
        "--worker", str(w["worker"]),
        "--start", str(w["start"]),
        "--end", str(w["end"]),
        "--output", w["output"]
    ]
    log_name = f"worker_kirana_{w['worker']}.log"
    log_file = open(log_name, "w")
    p = subprocess.Popen(cmd, stdout=log_file, stderr=subprocess.STDOUT)
    processes.append((w["worker"], p, log_file, w["output"]))
    print(f"Started Worker {w['worker']} (PID {p.pid}) -> {w['output']} (Log: {log_name})")
    time.sleep(1.5)

print("\nAll 4 workers running in parallel. Monitoring progress...\n")

try:
    while True:
        alive = 0
        total_records = 0
        status_strs = []
        for wid, p, _, out_f in processes:
            is_alive = p.poll() is None
            if is_alive:
                alive += 1
            count = 0
            if os.path.exists(out_f):
                try:
                    with open(out_f, "r") as f:
                        count = max(0, sum(1 for _ in f) - 1)
                except Exception:
                    pass
            total_records += count
            status_strs.append(f"W{wid}: {'RUNNING' if is_alive else 'DONE'} ({count} recs)")

        print(f"[{time.strftime('%H:%M:%S')}] Active: {alive}/4 | Total Collected: {total_records} | " + " | ".join(status_strs), flush=True)

        if alive == 0:
            print(f"\nAll 4 workers finished! Total raw store records: {total_records}")
            break
        time.sleep(15)
finally:
    for _, _, log, _ in processes:
        log.close()
