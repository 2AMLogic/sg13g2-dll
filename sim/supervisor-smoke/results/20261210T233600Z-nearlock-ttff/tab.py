import json,sys
for c in sys.argv[1:]:
    d=json.load(open(f"nearlock_{c}.envelope.json/report.json"))
    print(c,d['status'],d['environment']['remote']['job_id'])
    for u in d['corners']:
        m={x['name']:x.get('value') for x in u['measurements']}
        f=lambda k:'None' if m.get(k) is None else f"{m[k]:.4g}"
        print(f" d={u['supply_v']['Vd']:.2f}T st={u['status']} rst[{f('rst_min')},{f('rst_max')}] over[{f('over_min')},{f('over_max')}] set[{f('set_min')},{f('set_max')}] bup[{f('bup_min')},{f('bup_max')}] aup[{f('aup_min')},{f('aup_max')}] adnn[{f('adnn_min')},{f('adnn_max')}]")
