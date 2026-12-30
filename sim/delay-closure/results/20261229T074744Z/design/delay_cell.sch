v {xschem version=3.4.8RC file_version=1.3
delay_cell -- option d, one inverting stage with the 0020 widths
}
G {}
K {}
V {}
S {}
E {}
C {sg13g2_pr/sg13_lv_pmos.sym} 0 0 0 0 {name=MPH1 model=sg13_lv_pmos w=6u l=0.13u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 30 0 0 {name=l1 lab=nh1}
C {lab_pin.sym} -20 0 0 0 {name=l2 lab=VBP}
C {lab_pin.sym} 20 -30 0 0 {name=l3 lab=VDD}
C {lab_pin.sym} 20 0 0 0 {name=l4 lab=VDD}
C {sg13g2_pr/sg13_lv_pmos.sym} 300 0 0 0 {name=MP1 model=sg13_lv_pmos w=1u l=0.13u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 320 30 0 0 {name=l5 lab=OUT}
C {lab_pin.sym} 280 0 0 0 {name=l6 lab=IN}
C {lab_pin.sym} 320 -30 0 0 {name=l7 lab=nh1}
C {lab_pin.sym} 320 0 0 0 {name=l8 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 600 0 0 0 {name=MN1 model=sg13_lv_nmos w=0.5u l=0.13u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 -30 0 0 {name=l9 lab=OUT}
C {lab_pin.sym} 580 0 0 0 {name=l10 lab=IN}
C {lab_pin.sym} 620 30 0 0 {name=l11 lab=nt1}
C {lab_pin.sym} 620 0 0 0 {name=l12 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 900 0 0 0 {name=MNT1 model=sg13_lv_nmos w=3u l=0.13u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 -30 0 0 {name=l13 lab=nt1}
C {lab_pin.sym} 880 0 0 0 {name=l14 lab=VBN}
C {lab_pin.sym} 920 30 0 0 {name=l15 lab=VSS}
C {lab_pin.sym} 920 0 0 0 {name=l16 lab=VSS}
C {ipin.sym} -400 -300 0 0 {name=p1 lab=IN}
C {ipin.sym} -400 -260 0 0 {name=p2 lab=VBP}
C {ipin.sym} -400 -220 0 0 {name=p3 lab=VBN}
C {opin.sym} -400 -180 0 0 {name=p4 lab=OUT}
C {iopin.sym} -400 -140 0 0 {name=p5 lab=VDD}
C {iopin.sym} -400 -100 0 0 {name=p6 lab=VSS}
