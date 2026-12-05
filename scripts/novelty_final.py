"""Final analyses for the revised manuscript (forward-chained prediction, threshold sensitivity, cross-platform transferability,
variance decomposition with interactions). Usage: python novelty_final.py <repo>/results/raw <dir with linux csv files>"""
import sys, os, itertools, math, numpy as np, pandas as pd
RAW, LIN = sys.argv[1], sys.argv[2]; OPS = ["insert","search","delete","traverse"]
os.makedirs("out", exist_ok=True)
def load(p, pl):
    d = pd.read_csv(p); d["platform"] = pl
    return d.melt(id_vars=["language","structure","n","repeat","platform"], value_vars=[o+"_ns" for o in OPS],
                  var_name="op", value_name="ns").assign(op=lambda x: x.op.str.replace("_ns",""))
df = pd.concat([load(f"{RAW}/combined.csv","Mac"), load(f"{RAW}/windows_combined.csv","Windows"),
                load(f"{LIN}/linux_combined.csv","Linux"), load(f"{LIN}/linux_large_combined.csv","Linux")], ignore_index=True)
med = df.groupby(["platform","language","structure","op","n"]).ns.median().reset_index()
TICK = {"Mac": 125/3, "Windows": 100.0, "Linux": 1.0}
def W(st, op, n):
    q = max(10, 0.01*n); d = max(1, 0.01*n)
    if op in ("insert","traverse"): return n
    if op == "search": return q if st == "hash" else q*n
    return d if st == "hash" else d*n
# ---- A. forward-chained prediction: fit on all sizes <= s_k (at least 3 sizes), predict s_{k+1}
rows = []
for (pl,lg,st,op), g in med.groupby(["platform","language","structure","op"]):
    g = g.sort_values("n"); ns = g.n.values; t = g.ns.values
    for k in range(3, len(ns)):
        if (t[:k] <= 0).any() or t[k] <= 0: continue
        a = np.exp(np.mean(np.log(t[:k]) - np.log([W(st,op,x) for x in ns[:k]])))
        sl, ic = np.polyfit(np.log(ns[:k]), np.log(t[:k]), 1)
        rows.append(dict(platform=pl, language=lg, structure=st, op=op, fit_max=int(ns[k-1]), predict_n=int(ns[k]),
                         err_workload=100*(a*W(st,op,ns[k])/t[k]-1), err_free=100*(np.exp(ic)*ns[k]**sl/t[k]-1)))
fc = pd.DataFrame(rows); fc.to_csv("out/A_forward_chain.csv", index=False)
summ = fc.groupby(["platform","predict_n"]).apply(lambda g: pd.Series({"groups":len(g),
    "workload_medAbs":g.err_workload.abs().median(), "workload_within25":100*(g.err_workload.abs()<25).mean(),
    "free_medAbs":g.err_free.abs().median(), "free_within25":100*(g.err_free.abs()<25).mean()}), include_groups=False)
summ.to_csv("out/A_forward_chain_summary.csv"); print("== A. Forward-chained prediction =="); print(summ.round(1).to_string())
# ---- B. reliability sensitivity (n = 25,000)
rows = []
for pl in ["Mac","Windows","Linux"]:
    sub = df[(df.platform==pl)&(df.n==25000)]
    for ticks, cvmax in itertools.product([50,100,200],[5,10,20]):
        ok = 0; tot = 0
        for st in ["array","linked","hash"]:
            for op in OPS:
                a = sub[(sub.language=="python")&(sub.structure==st)&(sub.op==op)].ns.values; b = sub[(sub.language=="cpp")&(sub.structure==st)&(sub.op==op)].ns.values
                cv = lambda x: x.std(ddof=1)/x.mean()*100
                tot += 1; ok += int(np.median(b) >= ticks*TICK[pl] and cv(a) < cvmax and cv(b) < cvmax)
        rows.append(dict(platform=pl, ticks=ticks, cv_max=cvmax, reliable=ok, total=tot))
sens = pd.DataFrame(rows); sens.to_csv("out/B_reliability_sensitivity.csv", index=False)
print("\n== B. Reliable ratios out of 12 (rows: ticks; cols: CV limit) ==")
for pl in ["Mac","Windows","Linux"]:
    print(pl); print(sens[sens.platform==pl].pivot(index="ticks", columns="cv_max", values="reliable").to_string())
# ---- C. cross-platform transferability at n = 25,000
r = med[med.n==25000].pivot_table(index=["structure","op"], columns=["platform","language"], values="ns")
ratio = pd.DataFrame({pl: r[(pl,"python")]/r[(pl,"cpp")] for pl in ["Mac","Windows","Linux"]}); ratio.to_csv("out/C_ratios.csv")
spread = ratio.max(axis=1)/ratio.min(axis=1)
print("\n== C. Python/C++ ratio spread across 3 platforms: median %.2f, min %.2f, max %.2f ==" % (spread.median(), spread.min(), spread.max()))
print("ops with spread > 2x:", int((spread>2).sum()), "of", len(spread)); print(ratio.corr(method="spearman").round(2).to_string())
# ---- D. variance decomposition, 3 platforms, standard sizes, with interactions
m = med[(med.language.isin(["cpp","python"])) & (med.ns>0) & (med.n<=25000)].copy()
m["y"] = np.log10(m.ns); m["W"] = m.structure+"_"+m.op; m["S"] = np.log10(m.n)
m["LxW"] = m.language+"_"+m.W; m["PxW"] = m.platform+"_"+m.W; m["PxL"] = m.platform+"_"+m.language
def X(cols):
    parts = [np.ones((len(m),1))]
    for c in cols: parts.append(m[[c]].values if c=="S" else pd.get_dummies(m[c], drop_first=True).values.astype(float))
    return np.hstack(parts)
def r2(cols):
    if not cols: return 0.0
    A = X(cols); b,*_ = np.linalg.lstsq(A, m.y.values, rcond=None); e = m.y.values-A@b
    return 1-(e@e)/(((m.y-m.y.mean())**2).sum())
F = {"workload":"W","input size":"S","language":"language","platform":"platform"}; names = list(F); shap = {}
for k in names:
    oth = [x for x in names if x!=k]; s = 0
    for rr in range(len(oth)+1):
        for sub in itertools.combinations(oth, rr):
            s += math.factorial(rr)*math.factorial(len(names)-rr-1)/math.factorial(len(names))*(r2([F[x] for x in sub]+[F[k]])-r2([F[x] for x in sub]))
    shap[k] = s
base = r2(list(F.values()))
add = {"language x workload": r2(list(F.values())+["LxW"])-base, "platform x workload": r2(list(F.values())+["PxW"])-base, "platform x language": r2(list(F.values())+["PxL"])-base}
full = r2(list(F.values())+["LxW","PxW","PxL"])
vd = pd.DataFrame([(k,100*v) for k,v in shap.items()]+[("(+) "+k,100*v) for k,v in add.items()]+[("total R2 additive",100*base),("total R2 all interactions",100*full)], columns=["factor","pct_variance"])
vd.to_csv("out/D_variance.csv", index=False); print("\n== D. Variance (3 platforms, n<=25,000) =="); print(vd.round(1).to_string(index=False))
