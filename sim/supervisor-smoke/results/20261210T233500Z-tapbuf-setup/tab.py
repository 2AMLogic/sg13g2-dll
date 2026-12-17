import json,sys
for c in sys.argv[1:]:
    d=json.load(open(f"setup_tapbuf_{c}.envelope.json/report.json"))
    print(c,d['status'],d['environment']['remote']['job_id'])
    for u in d['corners']:
        m={x['name']:x.get('value') for x in u['measurements']}
        lead=(m['t_ref_r2']-m['t_taph_f'])*1e12 if m.get('t_taph_f') else None
        print(f" src={u['supply_v']['VLEAD']*1e3:5.0f}ps pin_lead={lead if lead is None else round(lead,1)} bup_end={m.get('bup_end')} bup_max={m.get('bup_max')} over_pk={m.get('over_pk')} {u['status']}")
