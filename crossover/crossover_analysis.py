"""Crossover analysis: where does hash lookup overtake a linear array scan, per language and query type?
Usage: python crossover_analysis.py out_python.csv out_cpp.csv"""
import sys, numpy as np, pandas as pd
d = pd.concat([pd.read_csv(f) for f in sys.argv[1:3]])
med = d.groupby(["language","structure","mode","n"]).ns_per_query.median().unstack("structure")
def interp_cross(n, a, h):
    """smallest n where hash < array, log-interpolated between neighbouring grid points"""
    diff = np.log(h) - np.log(a)
    for i in range(len(n)):
        if diff[i] < 0:
            if i == 0: return float(n[0])
            x0, x1, y0, y1 = np.log(n[i-1]), np.log(n[i]), diff[i-1], diff[i]
            return float(np.exp(x0 + (0 - y0) * (x1 - x0) / (y1 - y0)))
    return np.nan
rng = np.random.default_rng(1); rows = []
for (lang, mode), g in med.groupby(["language","mode"]):
    g = g.reset_index(); n = g.n.values; est = interp_cross(n, g.array.values, g.hash.values)
    boots = []
    sub = d[(d.language == lang) & (d["mode"] == mode)]
    piv = {(s, nn): sub[(sub.structure == s) & (sub.n == nn)].ns_per_query.values for s in ("array","hash") for nn in n}
    for _ in range(1000):
        a = np.array([np.median(rng.choice(piv[("array", nn)], len(piv[("array", nn)]))) for nn in n])
        h = np.array([np.median(rng.choice(piv[("hash", nn)], len(piv[("hash", nn)]))) for nn in n])
        boots.append(interp_cross(n, a, h))
    # scan cost per element from large n; hash cost at n=1024
    big = g[g.n >= 4096]; per_elem = float(np.median(big.array / big.n))
    rows.append(dict(language=lang, mode=mode, crossover_n=est, ci_lo=np.nanpercentile(boots, 2.5), ci_hi=np.nanpercentile(boots, 97.5),
                     scan_ns_per_element=per_elem, hash_ns_at_1024=float(g[g.n == 1024].hash.iloc[0]), array_ns_at_1=float(g[g.n == 1].array.iloc[0])))
res = pd.DataFrame(rows); res.to_csv("crossover_results.csv", index=False)
med.round(2).to_csv("crossover_medians.csv")
pd.set_option("display.width", 200); print(res.round(2).to_string(index=False)); print()
print(med.loc[("python","miss")].round(1).T.to_string()); print(); print(med.loc[("cpp","miss")].round(1).T.to_string())
e = d[(d.structure == "empty")].groupby("n").ns_per_query.median(); print("\nPython empty-loop overhead (ns/query), median across n:", round(e.median(), 1))
