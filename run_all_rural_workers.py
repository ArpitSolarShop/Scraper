"""
Run All 4 Deep-Rural School Scraper Workers in Parallel
======================================================
Spawns 4 background workers and monitors them.
"""

import os
import subprocess
import time
import glob
import pandas as pd

def main():
    print("=" * 65)
    print("  LAUNCHING 4 DEEP-RURAL SCHOOL SCRAPER WORKERS")
    print("=" * 65)

    workers = [1, 2, 3, 4]
    processes = {}

    for w in workers:
        log_file = open(f"rural_worker_{w}.log", "w")
        cmd = ["./venv/bin/python", "scrape_deep_rural_schools.py", "--worker", str(w)]
        p = subprocess.Popen(cmd, stdout=log_file, stderr=subprocess.STDOUT)
        processes[w] = (p, log_file)
        print(f"Started Worker {w} (PID {p.pid}) -> logging to rural_worker_{w}.log")

    print("\nAll 4 rural workers launched. Monitoring progress...\n")

    start_time = time.time()
    while True:
        alive_count = 0
        status_strs = []
        total_scraped = 0

        for w, (p, _) in processes.items():
            poll = p.poll()
            out_file = f"rural_schools_part{w}.csv"
            count = 0
            if os.path.exists(out_file):
                try:
                    df = pd.read_csv(out_file)
                    count = len(df)
                    total_scraped += count
                except Exception:
                    pass

            if poll is None:
                alive_count += 1
                status_strs.append(f"W{w}: {count} saved (RUN)")
            else:
                status_strs.append(f"W{w}: {count} saved (DONE: {poll})")

        elapsed = int(time.time() - start_time)
        print(f"[{elapsed:03d}s] " + " | ".join(status_strs) + f" | TOTAL NEW RURAL: {total_scraped}")

        if alive_count == 0:
            print("\nAll 4 rural workers have completed their sweep!")
            break

        time.sleep(12)

    # Close log files
    for _, (_, f) in processes.items():
        try:
            f.close()
        except Exception:
            pass

    print(f"\nFinal Total New Rural Schools Collected: {total_scraped}")

if __name__ == "__main__":
    main()
