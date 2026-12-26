import json,sys
for c in sys.argv[1:]:
    d=json.load(open(f"rise_hold_{c}.envelope.json/report.json"))
    print(c,d['status'],d['environment']['remote']['job_id'])
    for u in d['corners']:
        m={x['name']:x.get('value') for x in u['measurements']}
        off=(m['t_taph_r']-m['t_ref_r2'])*1e12 if m.get('t_taph_r') and m.get('t_ref_r2') else None
        print(f" src={u['supply_v']['VLEAD']*1e3:5.0f} pin_off={None if off is None else round(off,1)} bup_end={m.get('bup_end'):.4g} bup_max={m.get('bup_max'):.4g} pre={m.get('bup_pre_max'):.4g} over_pk={m.get('over_pk'):.4g}")
