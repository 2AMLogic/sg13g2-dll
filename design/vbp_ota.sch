v {xschem version=3.4.8RC file_version=1.3
vbp_ota -- two-stage Miller op-amp for vbp_gen: NMOS pair with PMOS mirror load, PMOS common-source second stage with an NMOS sink, tail and sink mirrored from NB
}
G {}
K {}
V {}
S {}
E {}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 0 0 0 {name=MT model=sg13_lv_nmos w=4u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 -30 0 0 {name=l1 lab=tl}
C {lab_pin.sym} -20 0 0 0 {name=l2 lab=NB}
C {lab_pin.sym} 20 30 0 0 {name=l3 lab=VSS}
C {lab_pin.sym} 20 0 0 0 {name=l4 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 300 0 0 0 {name=M1A model=sg13_lv_nmos w=10u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 320 -30 0 0 {name=l5 lab=a}
C {lab_pin.sym} 280 0 0 0 {name=l6 lab=INN}
C {lab_pin.sym} 320 30 0 0 {name=l7 lab=tl}
C {lab_pin.sym} 320 0 0 0 {name=l8 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 600 0 0 0 {name=M2A model=sg13_lv_nmos w=10u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 -30 0 0 {name=l9 lab=b}
C {lab_pin.sym} 580 0 0 0 {name=l10 lab=INP}
C {lab_pin.sym} 620 30 0 0 {name=l11 lab=tl}
C {lab_pin.sym} 620 0 0 0 {name=l12 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 900 0 0 0 {name=M1B model=sg13_lv_nmos w=10u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 -30 0 0 {name=l13 lab=a}
C {lab_pin.sym} 880 0 0 0 {name=l14 lab=INN}
C {lab_pin.sym} 920 30 0 0 {name=l15 lab=tl}
C {lab_pin.sym} 920 0 0 0 {name=l16 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 1200 0 0 0 {name=M2B model=sg13_lv_nmos w=10u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 1220 -30 0 0 {name=l17 lab=b}
C {lab_pin.sym} 1180 0 0 0 {name=l18 lab=INP}
C {lab_pin.sym} 1220 30 0 0 {name=l19 lab=tl}
C {lab_pin.sym} 1220 0 0 0 {name=l20 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 0 220 0 0 {name=MP1 model=sg13_lv_pmos w=8u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 250 0 0 {name=l21 lab=a}
C {lab_pin.sym} -20 220 0 0 {name=l22 lab=a}
C {lab_pin.sym} 20 190 0 0 {name=l23 lab=VDD}
C {lab_pin.sym} 20 220 0 0 {name=l24 lab=VDD}
C {sg13g2_pr/sg13_lv_pmos.sym} 300 220 0 0 {name=MP2 model=sg13_lv_pmos w=8u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 320 250 0 0 {name=l25 lab=b}
C {lab_pin.sym} 280 220 0 0 {name=l26 lab=a}
C {lab_pin.sym} 320 190 0 0 {name=l27 lab=VDD}
C {lab_pin.sym} 320 220 0 0 {name=l28 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 600 220 0 0 {name=MN5A model=sg13_lv_nmos w=4u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 190 0 0 {name=l29 lab=OUT}
C {lab_pin.sym} 580 220 0 0 {name=l30 lab=NB}
C {lab_pin.sym} 620 250 0 0 {name=l31 lab=VSS}
C {lab_pin.sym} 620 220 0 0 {name=l32 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 900 220 0 0 {name=MN5B model=sg13_lv_nmos w=4u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 190 0 0 {name=l33 lab=OUT}
C {lab_pin.sym} 880 220 0 0 {name=l34 lab=NB}
C {lab_pin.sym} 920 250 0 0 {name=l35 lab=VSS}
C {lab_pin.sym} 920 220 0 0 {name=l36 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 1200 220 0 0 {name=MP5A model=sg13_lv_pmos w=8u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 1220 250 0 0 {name=l37 lab=OUT}
C {lab_pin.sym} 1180 220 0 0 {name=l38 lab=b}
C {lab_pin.sym} 1220 190 0 0 {name=l39 lab=VDD}
C {lab_pin.sym} 1220 220 0 0 {name=l40 lab=VDD}
C {sg13g2_pr/sg13_lv_pmos.sym} 0 440 0 0 {name=MP5B model=sg13_lv_pmos w=8u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 470 0 0 {name=l41 lab=OUT}
C {lab_pin.sym} -20 440 0 0 {name=l42 lab=b}
C {lab_pin.sym} 20 410 0 0 {name=l43 lab=VDD}
C {lab_pin.sym} 20 440 0 0 {name=l44 lab=VDD}
C {sg13g2_pr/sg13_lv_pmos.sym} 300 440 0 0 {name=MP5C model=sg13_lv_pmos w=8u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 320 470 0 0 {name=l45 lab=OUT}
C {lab_pin.sym} 280 440 0 0 {name=l46 lab=b}
C {lab_pin.sym} 320 410 0 0 {name=l47 lab=VDD}
C {lab_pin.sym} 320 440 0 0 {name=l48 lab=VDD}
C {sg13g2_pr/sg13_lv_pmos.sym} 600 440 0 0 {name=MP5D model=sg13_lv_pmos w=8u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 470 0 0 {name=l49 lab=OUT}
C {lab_pin.sym} 580 440 0 0 {name=l50 lab=b}
C {lab_pin.sym} 620 410 0 0 {name=l51 lab=VDD}
C {lab_pin.sym} 620 440 0 0 {name=l52 lab=VDD}
C {sg13g2_pr/rppd.sym} 900 440 0 0 {name=RZ model=rppd w=0.5u l=8u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 900 410 0 0 {name=l53 lab=b}
C {lab_pin.sym} 900 470 0 0 {name=l54 lab=cz}
C {sg13g2_pr/cap_cmim.sym} 1200 440 0 0 {name=CC model=cap_cmim w=10u l=10u m=1 spiceprefix=X}
C {lab_pin.sym} 1200 410 0 0 {name=l55 lab=cz}
C {lab_pin.sym} 1200 470 0 0 {name=l56 lab=OUT}
C {ipin.sym} -400 -300 0 0 {name=p1 lab=INP}
C {ipin.sym} -400 -260 0 0 {name=p2 lab=INN}
C {ipin.sym} -400 -220 0 0 {name=p3 lab=NB}
C {opin.sym} -400 -180 0 0 {name=p4 lab=OUT}
C {iopin.sym} -400 -140 0 0 {name=p5 lab=VDD}
C {iopin.sym} -400 -100 0 0 {name=p6 lab=VSS}
