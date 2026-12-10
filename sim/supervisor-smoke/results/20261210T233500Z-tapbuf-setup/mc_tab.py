import json,statistics as st,collections
d=json.load(open("setup_tapbuf_ss_mc.envelope.json/report.json"))
print(d['status'],d['corner_count'],d['environment']['remote']['job_id'] if 'remote' in d['environment'] else '', d['environment'].get('monte_carlo',{}).get('seed'))
S=collections.defaultdict(list)
for u in d['corners']:
    m={x['name']:x.get('value') for x in u['measurements']}
    S[u['monte_carlo']['sample_index']].append((u['supply_v']['VLEAD'],(m['t_ref_r2']-m['t_taph_f'])*1e12,m['bup_end'],u['status']))
res={}
nonmono=0; nopass=0; allpass=0
for k,v in sorted(S.items()):
    v.sort()
    low=[(L,p) for (_,p,b,s) in [(a[0],a[1],a[2],a[3]) for a in v] for L in [p] if True]
    flags=[(a[1],a[2]<0.54) for a in v]
    passing=[p for p,ok in flags if ok]
    failing=[p for p,ok in flags if not ok]
    mono=all(flags[i][1]<=flags[i+1][1] for i in range(len(flags)-1))
    if not mono: nonmono+=1
    if not passing: nopass+=1; continue
    res[k]=(max(failing) if failing else None, min(passing))
    if not failing: allpass+=1
vals=[r[1] for r in res.values()]
print("samples with a bracket:",len(res),"non-monotonic:",nonmono,"never passing on grid:",nopass,"passing at lowest grid lead:",allpass)
print("smallest passing pin lead ps: min %.1f median %.1f max %.1f  mean %.1f sigma %.1f (n=%d)"%(min(vals),st.median(vals),max(vals),st.mean(vals),st.stdev(vals),len(vals)))
print("per-lead grid (pin lead, mean over samples):",[round(st.mean([a[1] for k in S for a in S[k] if a[0]==L]),1) for L in sorted({a[0] for k in S for a in S[k]})])
fail100=0
for k,(f,p) in res.items():
    if p>100: fail100+=1
print("samples whose smallest passing grid lead > 100 ps:",fail100,"of",len(res))
for k,(f,p) in sorted(res.items()): print(k,f,round(p,1))
