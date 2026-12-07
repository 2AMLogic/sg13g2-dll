# layout run record 20261207T150000Z (pfd only, PR #380 review fix)

- base: 1d92468822fb32f4b6c93d10f82e0bc69c8d376c
- klt: pinned klayout-tools==0.8.0 (scripts/klt.sh); klayout 0.30.13
- Scope: only pfd was rebuilt (parent routing changed: mirrored column order,
  shared pair tracks, reset trunk/branch tree). The 16 other streams and the
  six flat references regenerate byte-for-byte unchanged (git status clean).
- The committed pfd drc_report.json / lvs_report.json are this run's envelopes.

pfd gds=f34e49f9b2b962b2749cf5345173e38e2043a5fd84f456e8a1c1e8bb900a9265 drc=clean lvs=match
