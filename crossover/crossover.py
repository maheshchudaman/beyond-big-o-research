"""Python side of the array-scan vs hash-lookup crossover experiment.
Per-query cost of `q in list` and `q in dict` for hit and miss queries over a fine size grid.
Usage: python crossover.py out_python.csv"""
import csv, platform, random, sys, time
SEED = 20260823
GRID = [1,2,3,4,6,8,12,16,24,32,48,64,96,128,192,256,512,1024,4096,16384,65536]
REPEATS, WARMUPS = 21, 3
def batch(n): return max(200, min(20000, 2_000_000 // n))
def run(container, queries):
    c = 0; t = time.perf_counter_ns()
    for q in queries:
        if q in container: c += 1
    return time.perf_counter_ns() - t, c
rows = []
for n in GRID:
    rng = random.Random(SEED + n); values = list(range(n)); rng.shuffle(values)
    arr = values; hsh = {v: v for v in values}; Q = batch(n)
    sets = {"hit": [rng.choice(values) for _ in range(Q)], "miss": [n + i for i in range(Q)]}
    for mode, qs in sets.items():
        want = Q if mode == "hit" else 0
        for struct, cont in (("array", arr), ("hash", hsh), ("empty", ())):
            for r in range(WARMUPS + REPEATS):
                dt, c = run(cont, qs)
                if struct != "empty": assert c == want, (struct, mode, n, c)
                if r >= WARMUPS: rows.append(("python", struct, mode, n, Q, r - WARMUPS, dt / Q))
with open(sys.argv[1], "w", newline="") as f:
    w = csv.writer(f); w.writerow(["language","structure","mode","n","queries","repeat","ns_per_query"]); w.writerows(rows)
print("python", platform.python_version(), platform.platform())
