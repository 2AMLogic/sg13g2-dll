| corner | TAPN edge (ps) | tested e (ps) | accepted e (ps) | early bracket (ps) | late bracket (ps) | e = 0 | not accepted inside ±20 (ps) | accepted outside ±20 (ps) |
|---|---:|---|---|---|---|---|---|---|
| mos_ff / 1.32 V / -40 °C | 30 | -60 to +140 | +4 to +89 | (+3, +4); at +3: reject, s1 high, s2_n unsettled; accepted at +4 | (+89, +90); at +90: reject, s1 unsettled, s2_n high; accepted at +89 | not accepted | -20 to +3 | +30 to +89 |
| mos_ff / 1.32 V / -40 °C | 100 | -60 to +140 | -15 to +75 | (-16, -15); at -16: reject, s1 high, s2_n unsettled; accepted at -15 | (+75, +76); at +76: reject, s1 unsettled, s2_n high; accepted at +75 | accepted | -20 to -16 | +30 to +75 |
| mos_ss / 1.08 V / 125 °C | 30 | -120 to +400 | -15 to +186 | (-16, -15); at -16: reject, s1 high, s2_n unsettled; accepted at -15 | (+186, +187); at +187: reject, s1 unsettled, s2_n high; accepted at +186 | accepted | -20 to -16 | +30 to +186 |
| mos_ss / 1.08 V / 125 °C | 100 | -120 to +400 | -34 to +171 | (-35, -34); at -35: reject, s1 high, s2_n unsettled; accepted at -34 | (+171, +172); at +172: reject, s1 unsettled, s2_n high; accepted at +171 | accepted | none | -34 to -30; +30 to +171 |
| mos_tt / 1.20 V / 27 °C | 30 | -80 to +220 | +0 to +129 | (-1, +0); at -1: reject, s1 high, s2_n unsettled; accepted at +0 | (+129, +130); at +130: reject, s1 unsettled, s2_n high; accepted at +129 | accepted | -20 to -1 | +30 to +129 |
| mos_tt / 1.20 V / 27 °C | 100 | -80 to +220 | -17 to +113 | (-18, -17); at -18: reject, s1 high, s2_n unsettled; accepted at -17 | (+113, +114); at +114: reject, s1 unsettled, s2_n high; accepted at +113 | accepted | -20 to -18 | +30 to +113 |

### mos_ff, TAPN edge 30 ps

| e set (ps) | e simulated (ps) | s1 min / max (mV) | s2_n min / max (mV) | s2_n crossings | good min / max (mV) | good crossings | LOCK max (mV) | LOCK rise (ns) | verdict |
|---:|---:|---|---|---:|---|---:|---:|---:|---|
| -60 | -60.000 | 1286 / 1349 high | -43 / 27 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -50 | -50.000 | 1285 / 1349 high | -54 / 47 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -40 | -40.000 | 1285 / 1349 high | -56 / 165 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -35 | -35.000 | 1285 / 1349 high | -55 / 375 unsettled | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -30 | -30.000 | 1285 / 1349 high | -52 / 545 unsettled | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -20 | -20.000 | 1285 / 1349 high | -50 / 857 unsettled | 256 | -3 / 2 low | 0 | 0 | none | reject |
| -10 | -10.000 | 1284 / 1350 high | -44 / 1053 unsettled | 256 | -2 / 54 low | 0 | 0 | none | reject |
| +0 | +0.000 | 1282 / 1363 high | -51 / 1261 unsettled | 256 | -2 / 195 low | 0 | 0 | none | reject |
| +1 | +1.000 | 1282 / 1362 high | -51 / 1266 unsettled | 256 | -2 / 210 low | 0 | 0 | none | reject |
| +2 | +2.000 | 1282 / 1361 high | -51 / 1268 unsettled | 256 | -2 / 228 low | 0 | 0 | none | reject |
| +3 | +3.000 | 1282 / 1364 high | -51 / 1267 unsettled | 256 | -2 / 253 low | 0 | 0 | none | reject |
| +4 | +4.000 | 1285 / 1348 high | 1279 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.484 | accept |
| +5 | +5.000 | 1285 / 1348 high | 1278 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.485 | accept |
| +6 | +6.000 | 1285 / 1348 high | 1277 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| +7 | +7.000 | 1285 / 1347 high | 1276 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +8 | +8.000 | 1285 / 1347 high | 1276 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +9 | +9.000 | 1285 / 1346 high | 1276 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +10 | +10.000 | 1286 / 1346 high | 1276 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| +20 | +20.000 | 1289 / 1348 high | 1280 / 1354 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.485 | accept |
| +30 | +30.000 | 1287 / 1346 high | 1275 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.488 | accept |
| +40 | +40.000 | 1287 / 1348 high | 1276 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| +50 | +50.000 | 1298 / 1346 high | 1275 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.488 | accept |
| +60 | +60.000 | 1293 / 1338 high | 1275 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +70 | +70.000 | 1290 / 1334 high | 1274 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.488 | accept |
| +80 | +80.000 | 1287 / 1348 high | 1279 / 1356 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.485 | accept |
| +81 | +81.000 | 1287 / 1350 high | 1279 / 1355 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.485 | accept |
| +82 | +82.000 | 1286 / 1350 high | 1277 / 1355 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.485 | accept |
| +83 | +83.000 | 1286 / 1352 high | 1275 / 1356 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| +84 | +84.000 | 1285 / 1354 high | 1275 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| +85 | +85.000 | 1284 / 1355 high | 1274 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +86 | +86.000 | 1284 / 1353 high | 1274 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +87 | +87.000 | 1284 / 1352 high | 1274 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +88 | +88.000 | 1286 / 1351 high | 1274 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +89 | +89.000 | 1289 / 1353 high | 1274 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +90 | +90.000 | -34 / 358 unsettled | 1274 / 1358 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +100 | +100.000 | -12 / 8 low | 1273 / 1356 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +110 | +110.000 | -13 / 9 low | 1273 / 1357 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +120 | +120.000 | -12 / 9 low | 1273 / 1357 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +130 | +130.000 | -11 / 9 low | 1273 / 1359 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +140 | +140.000 | -12 / 9 low | 1275 / 1359 high | 0 | -2 / 2 low | 0 | 0 | none | reject |

### mos_ff, TAPN edge 100 ps

| e set (ps) | e simulated (ps) | s1 min / max (mV) | s2_n min / max (mV) | s2_n crossings | good min / max (mV) | good crossings | LOCK max (mV) | LOCK rise (ns) | verdict |
|---:|---:|---|---|---:|---|---:|---:|---:|---|
| -60 | -60.000 | 1285 / 1349 high | -56 / 69 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -50 | -50.000 | 1284 / 1349 high | -55 / 367 unsettled | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -40 | -40.000 | 1285 / 1349 high | -52 / 736 unsettled | 256 | -2 / 2 low | 0 | 0 | none | reject |
| -35 | -35.000 | 1285 / 1349 high | -52 / 909 unsettled | 256 | -4 / 3 low | 0 | 0 | none | reject |
| -30 | -30.000 | 1283 / 1348 high | -48 / 997 unsettled | 256 | -4 / 27 low | 0 | 0 | none | reject |
| -20 | -20.000 | 1284 / 1358 high | -52 / 1205 unsettled | 256 | -3 / 146 low | 0 | 0 | none | reject |
| -19 | -19.000 | 1284 / 1358 high | -55 / 1199 unsettled | 256 | -3 / 143 low | 0 | 0 | none | reject |
| -18 | -18.000 | 1284 / 1358 high | -57 / 1201 unsettled | 256 | -4 / 162 low | 0 | 0 | none | reject |
| -17 | -17.000 | 1283 / 1361 high | -59 / 1228 unsettled | 256 | -4 / 186 low | 0 | 0 | none | reject |
| -16 | -16.000 | 1282 / 1364 high | -59 / 1279 unsettled | 256 | -3 / 214 low | 0 | 0 | none | reject |
| -15 | -15.000 | 1288 / 1348 high | 1280 / 1342 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.484 | accept |
| -14 | -14.000 | 1286 / 1348 high | 1282 / 1355 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.485 | accept |
| -13 | -13.000 | 1285 / 1348 high | 1279 / 1356 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| -12 | -12.000 | 1285 / 1348 high | 1277 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| -11 | -11.000 | 1285 / 1347 high | 1276 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| -10 | -10.000 | 1285 / 1346 high | 1276 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +0 | +0.000 | 1287 / 1348 high | 1280 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| +10 | +10.000 | 1288 / 1348 high | 1281 / 1355 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.485 | accept |
| +20 | +20.000 | 1287 / 1346 high | 1275 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.488 | accept |
| +30 | +30.000 | 1291 / 1348 high | 1278 / 1355 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.485 | accept |
| +40 | +40.000 | 1299 / 1348 high | 1279 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| +50 | +50.000 | 1288 / 1334 high | 1274 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| +60 | +60.000 | 1287 / 1334 high | 1277 / 1357 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.485 | accept |
| +70 | +70.000 | 1286 / 1349 high | 1275 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| +71 | +71.000 | 1287 / 1348 high | 1275 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| +72 | +72.000 | 1285 / 1351 high | 1274 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.486 | accept |
| +73 | +73.000 | 1284 / 1354 high | 1274 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +74 | +74.000 | 1283 / 1357 high | 1274 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +75 | +75.000 | 1282 / 1360 high | 1275 / 1358 high | 0 | 1307 / 1328 high | 0 | 1320 | 67.487 | accept |
| +76 | +76.000 | -39 / 692 unsettled | 1275 / 1358 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +77 | +77.000 | -36 / 181 low | 1275 / 1357 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +78 | +78.000 | -33 / 62 low | 1274 / 1357 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +79 | +79.000 | -29 / 33 low | 1275 / 1357 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +80 | +80.000 | -24 / 22 low | 1275 / 1356 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +90 | +90.000 | -12 / 9 low | 1274 / 1359 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +100 | +100.000 | -11 / 9 low | 1275 / 1359 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +110 | +110.000 | -11 / 8 low | 1281 / 1356 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +120 | +120.000 | -12 / 9 low | 1275 / 1358 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +130 | +130.000 | -12 / 9 low | 1279 / 1355 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +140 | +140.000 | -11 / 8 low | 1279 / 1356 high | 0 | -2 / 2 low | 0 | 0 | none | reject |

### mos_ss, TAPN edge 30 ps

| e set (ps) | e simulated (ps) | s1 min / max (mV) | s2_n min / max (mV) | s2_n crossings | good min / max (mV) | good crossings | LOCK max (mV) | LOCK rise (ns) | verdict |
|---:|---:|---|---|---:|---|---:|---:|---:|---|
| -120 | -120.000 | 1050 / 1103 high | -44 / 27 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -110 | -110.000 | 1050 / 1103 high | -50 / 37 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -100 | -100.000 | 1050 / 1102 high | -57 / 88 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -90 | -90.000 | 1050 / 1102 high | -60 / 265 unsettled | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -80 | -80.000 | 1050 / 1103 high | -60 / 485 unsettled | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -70 | -70.000 | 1050 / 1103 high | -58 / 646 unsettled | 256 | -2 / 2 low | 0 | 0 | none | reject |
| -60 | -60.000 | 1050 / 1103 high | -56 / 757 unsettled | 256 | -5 / 2 low | 0 | 0 | none | reject |
| -50 | -50.000 | 1050 / 1103 high | -55 / 860 unsettled | 256 | -5 / 13 low | 0 | 0 | none | reject |
| -40 | -40.000 | 1050 / 1103 high | -54 / 931 unsettled | 256 | -4 / 47 low | 0 | 0 | none | reject |
| -35 | -35.000 | 1050 / 1104 high | -54 / 962 unsettled | 256 | -4 / 72 low | 0 | 0 | none | reject |
| -30 | -30.000 | 1050 / 1106 high | -54 / 990 unsettled | 256 | -2 / 98 low | 0 | 0 | none | reject |
| -20 | -20.000 | 1050 / 1109 high | -53 / 1032 unsettled | 256 | 1 / 157 low | 0 | 0 | none | reject |
| -19 | -19.000 | 1050 / 1109 high | -53 / 1038 unsettled | 256 | 2 / 165 low | 0 | 0 | none | reject |
| -18 | -18.000 | 1050 / 1109 high | -53 / 1043 unsettled | 256 | 3 / 174 low | 0 | 0 | none | reject |
| -17 | -17.000 | 1050 / 1109 high | -53 / 1047 unsettled | 256 | 4 / 183 low | 0 | 0 | none | reject |
| -16 | -16.000 | 1050 / 1109 high | -53 / 1050 unsettled | 256 | 5 / 192 low | 0 | 0 | none | reject |
| -15 | -15.000 | 1051 / 1102 high | 1043 / 1109 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| -14 | -14.000 | 1051 / 1102 high | 1043 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| -13 | -13.000 | 1051 / 1102 high | 1043 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| -12 | -12.000 | 1051 / 1102 high | 1043 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| -11 | -11.000 | 1051 / 1102 high | 1043 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| -10 | -10.000 | 1051 / 1102 high | 1043 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| +0 | +0.000 | 1051 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| +10 | +10.000 | 1052 / 1102 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| +20 | +20.000 | 1051 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| +30 | +30.000 | 1052 / 1102 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +40 | +40.000 | 1053 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| +50 | +50.000 | 1052 / 1102 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +60 | +60.000 | 1054 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +70 | +70.000 | 1055 / 1102 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +80 | +80.000 | 1055 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +90 | +90.000 | 1055 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +100 | +100.000 | 1058 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +110 | +110.000 | 1061 / 1102 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.740 | accept |
| +120 | +120.000 | 1062 / 1100 high | 1043 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +130 | +130.000 | 1057 / 1091 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.740 | accept |
| +140 | +140.000 | 1054 / 1091 high | 1043 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.740 | accept |
| +150 | +150.000 | 1052 / 1091 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.740 | accept |
| +160 | +160.000 | 1052 / 1094 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.740 | accept |
| +170 | +170.000 | 1052 / 1101 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.740 | accept |
| +180 | +180.000 | 1050 / 1110 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +181 | +181.000 | 1051 / 1111 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +182 | +182.000 | 1051 / 1112 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +183 | +183.000 | 1051 / 1113 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +184 | +184.000 | 1051 / 1114 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +185 | +185.000 | 1051 / 1115 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 70.740 | accept |
| +186 | +186.000 | 1051 / 1116 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 75.741 | accept |
| +187 | +187.000 | -37 / 428 unsettled | 1044 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +188 | +188.000 | -35 / 229 unsettled | 1044 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +189 | +189.000 | -34 / 124 low | 1045 / 1109 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +190 | +190.000 | -32 / 66 low | 1045 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +200 | +200.000 | -13 / 9 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +210 | +210.000 | -7 / 6 low | 1045 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +220 | +220.000 | -8 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +230 | +230.000 | -8 / 6 low | 1044 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +240 | +240.000 | -8 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +250 | +250.000 | -8 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +260 | +260.000 | -8 / 5 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +270 | +270.000 | -7 / 5 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +280 | +280.000 | -7 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +290 | +290.000 | -7 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +300 | +300.000 | -7 / 6 low | 1042 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +310 | +310.000 | -7 / 6 low | 1043 / 1111 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +320 | +320.000 | -7 / 6 low | 1044 / 1111 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +330 | +330.000 | -7 / 6 low | 1046 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +340 | +340.000 | -7 / 6 low | 1047 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +350 | +350.000 | -7 / 6 low | 1052 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +360 | +360.000 | -7 / 6 low | 1059 / 1106 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +370 | +370.000 | -7 / 6 low | 1056 / 1093 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +380 | +380.000 | -7 / 6 low | 1053 / 1093 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +390 | +390.000 | -7 / 6 low | 1052 / 1092 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +400 | +400.000 | -7 / 6 low | 1051 / 1095 high | 0 | -2 / 2 low | 0 | 0 | none | reject |

### mos_ss, TAPN edge 100 ps

| e set (ps) | e simulated (ps) | s1 min / max (mV) | s2_n min / max (mV) | s2_n crossings | good min / max (mV) | good crossings | LOCK max (mV) | LOCK rise (ns) | verdict |
|---:|---:|---|---|---:|---|---:|---:|---:|---|
| -120 | -120.000 | 1050 / 1102 high | -56 / 69 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -110 | -110.000 | 1050 / 1103 high | -60 / 228 unsettled | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -100 | -100.000 | 1050 / 1103 high | -60 / 446 unsettled | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -90 | -90.000 | 1050 / 1103 high | -59 / 619 unsettled | 256 | -2 / 2 low | 0 | 0 | none | reject |
| -80 | -80.000 | 1050 / 1103 high | -57 / 740 unsettled | 256 | -4 / 2 low | 0 | 0 | none | reject |
| -70 | -70.000 | 1050 / 1103 high | -55 / 846 unsettled | 256 | -5 / 9 low | 0 | 0 | none | reject |
| -60 | -60.000 | 1050 / 1103 high | -54 / 920 unsettled | 256 | -4 / 40 low | 0 | 0 | none | reject |
| -50 | -50.000 | 1050 / 1106 high | -54 / 985 unsettled | 256 | -2 / 92 low | 0 | 0 | none | reject |
| -40 | -40.000 | 1050 / 1109 high | -53 / 1030 unsettled | 256 | 2 / 155 low | 0 | 0 | none | reject |
| -35 | -35.000 | 1050 / 1109 high | -53 / 1049 unsettled | 256 | 6 / 197 low | 0 | 0 | none | reject |
| -34 | -34.000 | 1051 / 1102 high | 1043 / 1107 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| -33 | -33.000 | 1051 / 1102 high | 1043 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| -32 | -32.000 | 1051 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| -31 | -31.000 | 1051 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| -30 | -30.000 | 1051 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| -20 | -20.000 | 1052 / 1102 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.740 | accept |
| -10 | -10.000 | 1052 / 1102 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +0 | +0.000 | 1051 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| +10 | +10.000 | 1051 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +20 | +20.000 | 1052 / 1102 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +30 | +30.000 | 1052 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +40 | +40.000 | 1054 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.742 | accept |
| +50 | +50.000 | 1054 / 1102 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +60 | +60.000 | 1055 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +70 | +70.000 | 1055 / 1102 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.740 | accept |
| +80 | +80.000 | 1056 / 1102 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +90 | +90.000 | 1058 / 1102 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.740 | accept |
| +100 | +100.000 | 1062 / 1102 high | 1043 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +110 | +110.000 | 1060 / 1091 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +120 | +120.000 | 1056 / 1091 high | 1043 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +130 | +130.000 | 1054 / 1091 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +140 | +140.000 | 1053 / 1091 high | 1043 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +150 | +150.000 | 1052 / 1096 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.741 | accept |
| +160 | +160.000 | 1051 / 1103 high | 1044 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 69.740 | accept |
| +170 | +170.000 | 1051 / 1114 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 70.740 | accept |
| +171 | +171.000 | 1051 / 1115 high | 1045 / 1110 high | 0 | 1069 / 1087 high | 0 | 1080 | 74.740 | accept |
| +172 | +172.000 | -36 / 282 unsettled | 1044 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +173 | +173.000 | -35 / 161 low | 1044 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +174 | +174.000 | -34 / 87 low | 1044 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +175 | +175.000 | -32 / 49 low | 1044 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +176 | +176.000 | -30 / 32 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +177 | +177.000 | -28 / 25 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +178 | +178.000 | -26 / 21 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +179 | +179.000 | -24 / 19 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +180 | +180.000 | -22 / 17 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +190 | +190.000 | -7 / 6 low | 1044 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +200 | +200.000 | -8 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +210 | +210.000 | -8 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +220 | +220.000 | -8 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +230 | +230.000 | -8 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +240 | +240.000 | -8 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +250 | +250.000 | -8 / 6 low | 1044 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +260 | +260.000 | -7 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +270 | +270.000 | -8 / 6 low | 1044 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +280 | +280.000 | -7 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +290 | +290.000 | -7 / 6 low | 1043 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +300 | +300.000 | -7 / 6 low | 1045 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +310 | +310.000 | -7 / 6 low | 1046 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +320 | +320.000 | -7 / 6 low | 1047 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +330 | +330.000 | -8 / 6 low | 1051 / 1110 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +340 | +340.000 | -8 / 6 low | 1059 / 1107 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +350 | +350.000 | -7 / 6 low | 1056 / 1093 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +360 | +360.000 | -7 / 6 low | 1054 / 1093 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +370 | +370.000 | -7 / 6 low | 1052 / 1093 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +380 | +380.000 | -7 / 6 low | 1052 / 1093 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +390 | +390.000 | -7 / 6 low | 1051 / 1103 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +400 | +400.000 | -7 / 6 low | 1051 / 1114 high | 0 | -2 / 2 low | 0 | 0 | none | reject |

### mos_tt, TAPN edge 30 ps

| e set (ps) | e simulated (ps) | s1 min / max (mV) | s2_n min / max (mV) | s2_n crossings | good min / max (mV) | good crossings | LOCK max (mV) | LOCK rise (ns) | verdict |
|---:|---:|---|---|---:|---|---:|---:|---:|---|
| -80 | -80.000 | 1167 / 1226 high | -52 / 35 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -70 | -70.000 | 1167 / 1226 high | -59 / 57 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -60 | -60.000 | 1167 / 1226 high | -61 / 205 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -50 | -50.000 | 1166 / 1226 high | -60 / 521 unsettled | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -40 | -40.000 | 1167 / 1226 high | -58 / 692 unsettled | 256 | -2 / 2 low | 0 | 0 | none | reject |
| -35 | -35.000 | 1167 / 1226 high | -58 / 769 unsettled | 256 | -2 / 2 low | 0 | 0 | none | reject |
| -30 | -30.000 | 1167 / 1226 high | -57 / 858 unsettled | 256 | -4 / 2 low | 0 | 0 | none | reject |
| -20 | -20.000 | 1167 / 1227 high | -55 / 993 unsettled | 256 | -4 / 43 low | 0 | 0 | none | reject |
| -10 | -10.000 | 1166 / 1234 high | -54 / 1073 unsettled | 256 | -4 / 116 low | 0 | 0 | none | reject |
| -9 | -9.000 | 1166 / 1235 high | -54 / 1085 unsettled | 256 | -4 / 125 low | 0 | 0 | none | reject |
| -8 | -8.000 | 1166 / 1236 high | -54 / 1101 unsettled | 256 | -3 / 134 low | 0 | 0 | none | reject |
| -7 | -7.000 | 1166 / 1236 high | -54 / 1117 unsettled | 256 | -3 / 144 low | 0 | 0 | none | reject |
| -6 | -6.000 | 1166 / 1235 high | -54 / 1130 unsettled | 256 | -3 / 154 low | 0 | 0 | none | reject |
| -5 | -5.000 | 1166 / 1236 high | -54 / 1140 unsettled | 256 | -3 / 166 low | 0 | 0 | none | reject |
| -4 | -4.000 | 1166 / 1236 high | -54 / 1146 unsettled | 256 | -3 / 180 low | 0 | 0 | none | reject |
| -3 | -3.000 | 1166 / 1237 high | -54 / 1148 unsettled | 256 | -3 / 196 low | 0 | 0 | none | reject |
| -2 | -2.000 | 1166 / 1237 high | -54 / 1161 unsettled | 256 | -3 / 214 low | 0 | 0 | none | reject |
| -1 | -1.000 | 1166 / 1237 high | -54 / 1170 unsettled | 256 | -3 / 236 low | 0 | 0 | none | reject |
| +0 | +0.000 | 1167 / 1225 high | 1160 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.957 | accept |
| +10 | +10.000 | 1167 / 1226 high | 1158 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +20 | +20.000 | 1169 / 1225 high | 1159 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.957 | accept |
| +30 | +30.000 | 1170 / 1226 high | 1158 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.957 | accept |
| +40 | +40.000 | 1170 / 1226 high | 1161 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.957 | accept |
| +50 | +50.000 | 1170 / 1226 high | 1158 / 1233 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +60 | +60.000 | 1172 / 1226 high | 1160 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +70 | +70.000 | 1176 / 1226 high | 1158 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| +80 | +80.000 | 1180 / 1221 high | 1159 / 1236 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| +90 | +90.000 | 1173 / 1212 high | 1158 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| +100 | +100.000 | 1168 / 1214 high | 1161 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| +110 | +110.000 | 1168 / 1217 high | 1157 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| +120 | +120.000 | 1167 / 1227 high | 1161 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +121 | +121.000 | 1166 / 1228 high | 1160 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +122 | +122.000 | 1166 / 1229 high | 1160 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +123 | +123.000 | 1166 / 1231 high | 1159 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +124 | +124.000 | 1166 / 1233 high | 1159 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| +125 | +125.000 | 1166 / 1234 high | 1158 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| +126 | +126.000 | 1167 / 1236 high | 1158 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| +127 | +127.000 | 1168 / 1238 high | 1158 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| +128 | +128.000 | 1166 / 1240 high | 1158 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| +129 | +129.000 | 1166 / 1241 high | 1157 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 73.955 | accept |
| +130 | +130.000 | -40 / 370 unsettled | 1157 / 1234 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +140 | +140.000 | -10 / 7 low | 1158 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +150 | +150.000 | -10 / 7 low | 1157 / 1234 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +160 | +160.000 | -10 / 7 low | 1156 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +170 | +170.000 | -10 / 7 low | 1156 / 1234 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +180 | +180.000 | -9 / 7 low | 1156 / 1236 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +190 | +190.000 | -9 / 7 low | 1157 / 1236 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +200 | +200.000 | -9 / 7 low | 1157 / 1236 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +210 | +210.000 | -9 / 7 low | 1159 / 1236 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +220 | +220.000 | -9 / 7 low | 1158 / 1236 high | 0 | -2 / 2 low | 0 | 0 | none | reject |

### mos_tt, TAPN edge 100 ps

| e set (ps) | e simulated (ps) | s1 min / max (mV) | s2_n min / max (mV) | s2_n crossings | good min / max (mV) | good crossings | LOCK max (mV) | LOCK rise (ns) | verdict |
|---:|---:|---|---|---:|---|---:|---:|---:|---|
| -80 | -80.000 | 1166 / 1226 high | -61 / 158 low | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -70 | -70.000 | 1167 / 1226 high | -60 / 407 unsettled | 0 | -2 / 2 low | 0 | 0 | none | reject |
| -60 | -60.000 | 1167 / 1226 high | -59 / 640 unsettled | 256 | -2 / 2 low | 0 | 0 | none | reject |
| -50 | -50.000 | 1167 / 1226 high | -57 / 819 unsettled | 256 | -3 / 2 low | 0 | 0 | none | reject |
| -40 | -40.000 | 1167 / 1226 high | -55 / 956 unsettled | 256 | -4 / 28 low | 0 | 0 | none | reject |
| -35 | -35.000 | 1167 / 1230 high | -55 / 1024 unsettled | 256 | -4 / 60 low | 0 | 0 | none | reject |
| -30 | -30.000 | 1164 / 1233 high | -48 / 1061 unsettled | 256 | -3 / 98 low | 0 | 0 | none | reject |
| -20 | -20.000 | 1165 / 1237 high | -53 / 1146 unsettled | 256 | -3 / 187 low | 0 | 0 | none | reject |
| -19 | -19.000 | 1165 / 1237 high | -55 / 1156 unsettled | 256 | -3 / 199 low | 0 | 0 | none | reject |
| -18 | -18.000 | 1165 / 1237 high | -56 / 1159 unsettled | 256 | -3 / 211 low | 0 | 0 | none | reject |
| -17 | -17.000 | 1167 / 1226 high | 1158 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| -16 | -16.000 | 1168 / 1226 high | 1158 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| -15 | -15.000 | 1168 / 1225 high | 1159 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| -14 | -14.000 | 1167 / 1225 high | 1160 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| -13 | -13.000 | 1166 / 1226 high | 1161 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.957 | accept |
| -12 | -12.000 | 1166 / 1226 high | 1160 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| -11 | -11.000 | 1166 / 1226 high | 1159 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| -10 | -10.000 | 1166 / 1226 high | 1158 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +0 | +0.000 | 1168 / 1225 high | 1160 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.957 | accept |
| +10 | +10.000 | 1170 / 1225 high | 1159 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +20 | +20.000 | 1170 / 1226 high | 1158 / 1233 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +30 | +30.000 | 1170 / 1226 high | 1158 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.955 | accept |
| +40 | +40.000 | 1171 / 1225 high | 1159 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +50 | +50.000 | 1174 / 1226 high | 1157 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +60 | +60.000 | 1179 / 1225 high | 1160 / 1236 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +70 | +70.000 | 1176 / 1213 high | 1157 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +80 | +80.000 | 1171 / 1212 high | 1160 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.957 | accept |
| +90 | +90.000 | 1166 / 1214 high | 1157 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +100 | +100.000 | 1166 / 1221 high | 1160 / 1235 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.957 | accept |
| +110 | +110.000 | 1166 / 1237 high | 1157 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +111 | +111.000 | 1165 / 1238 high | 1157 / 1233 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +112 | +112.000 | 1166 / 1240 high | 1158 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +113 | +113.000 | 1169 / 1241 high | 1158 / 1234 high | 0 | 1188 / 1207 high | 0 | 1200 | 67.956 | accept |
| +114 | +114.000 | -38 / 611 unsettled | 1159 / 1234 high | 0 | -3 / 2 low | 0 | 0 | none | reject |
| +115 | +115.000 | -38 / 250 unsettled | 1158 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +116 | +116.000 | -37 / 103 low | 1158 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +117 | +117.000 | -35 / 49 low | 1157 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +118 | +118.000 | -32 / 30 low | 1157 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +119 | +119.000 | -29 / 23 low | 1157 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +120 | +120.000 | -24 / 19 low | 1157 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +130 | +130.000 | -9 / 7 low | 1157 / 1234 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +140 | +140.000 | -10 / 7 low | 1157 / 1236 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +150 | +150.000 | -9 / 7 low | 1157 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +160 | +160.000 | -10 / 7 low | 1159 / 1236 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +170 | +170.000 | -9 / 7 low | 1157 / 1236 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +180 | +180.000 | -9 / 7 low | 1160 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +190 | +190.000 | -9 / 7 low | 1158 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +200 | +200.000 | -9 / 7 low | 1160 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +210 | +210.000 | -9 / 7 low | 1157 / 1234 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
| +220 | +220.000 | -9 / 7 low | 1158 / 1235 high | 0 | -2 / 2 low | 0 | 0 | none | reject |
