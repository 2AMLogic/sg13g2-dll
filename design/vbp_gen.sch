v {xschem version=3.4.8RC file_version=1.3
vbp_gen -- VBP = VDD - VCTRL: unity buffer (gate-only load on VCTRL) into an inverting amplifier of two equal rppd resistors about VDD/2
}
G {}
K {}
V {}
S {}
E {}
C {sg13g2_pr/rppd.sym} 0 0 0 0 {name=RB model=rppd w=0.5u l=190u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 0 -30 0 0 {name=l1 lab=VDD}
C {lab_pin.sym} 0 30 0 0 {name=l2 lab=nb}
C {sg13g2_pr/sg13_lv_nmos.sym} 300 0 0 0 {name=MNB model=sg13_lv_nmos w=2u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 320 -30 0 0 {name=l3 lab=nb}
C {lab_pin.sym} 280 0 0 0 {name=l4 lab=nb}
C {lab_pin.sym} 320 30 0 0 {name=l5 lab=VSS}
C {lab_pin.sym} 320 0 0 0 {name=l6 lab=VSS}
C {sg13g2_pr/rppd.sym} 600 0 0 0 {name=RR1 model=rppd w=0.5u l=95u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 600 -30 0 0 {name=l7 lab=VDD}
C {lab_pin.sym} 600 30 0 0 {name=l8 lab=vref}
C {sg13g2_pr/rppd.sym} 900 0 0 0 {name=RR2 model=rppd w=0.5u l=95u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 900 -30 0 0 {name=l9 lab=vref}
C {lab_pin.sym} 900 30 0 0 {name=l10 lab=VSS}
C {vbp_ota.sym} 1200 0 0 0 {name=XAB}
C {lab_pin.sym} 1140 -20 0 0 {name=l11 lab=VCTRL}
C {lab_pin.sym} 1140 0 0 0 {name=l12 lab=vbuf}
C {lab_pin.sym} 1140 20 0 0 {name=l13 lab=nb}
C {lab_pin.sym} 1260 0 0 0 {name=l14 lab=vbuf}
C {lab_pin.sym} 1200 -50 0 0 {name=l15 lab=VDD}
C {lab_pin.sym} 1200 50 0 0 {name=l16 lab=VSS}
C {vbp_ota.sym} 0 220 0 0 {name=XAI}
C {lab_pin.sym} -60 200 0 0 {name=l17 lab=vref}
C {lab_pin.sym} -60 220 0 0 {name=l18 lab=f}
C {lab_pin.sym} -60 240 0 0 {name=l19 lab=nb}
C {lab_pin.sym} 60 220 0 0 {name=l20 lab=VBP}
C {lab_pin.sym} 0 170 0 0 {name=l21 lab=VDD}
C {lab_pin.sym} 0 270 0 0 {name=l22 lab=VSS}
C {sg13g2_pr/rppd.sym} 300 220 0 0 {name=RIN model=rppd w=0.5u l=190u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 300 190 0 0 {name=l23 lab=vbuf}
C {lab_pin.sym} 300 250 0 0 {name=l24 lab=f}
C {sg13g2_pr/rppd.sym} 600 220 0 0 {name=RF model=rppd w=0.5u l=190u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 600 190 0 0 {name=l25 lab=f}
C {lab_pin.sym} 600 250 0 0 {name=l26 lab=VBP}
C {ipin.sym} -400 -300 0 0 {name=p1 lab=VCTRL}
C {opin.sym} -400 -260 0 0 {name=p2 lab=VBP}
C {iopin.sym} -400 -220 0 0 {name=p3 lab=VDD}
C {iopin.sym} -400 -180 0 0 {name=p4 lab=VSS}
