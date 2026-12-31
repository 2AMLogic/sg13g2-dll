v {xschem version=3.4.8RC file_version=1.3
front_detector -- requests reset after two consecutive T2 rises sample T5 high and T7 low
}
G {}
K {}
V {}
S {}
E {}
C {inv_lv.sym} 0 0 0 0 {name=XCLR}
C {lab_pin.sym} -60 0 0 0 {name=l1 lab=RST}
C {lab_pin.sym} 60 0 0 0 {name=l2 lab=clrb}
C {lab_pin.sym} 0 -40 0 0 {name=l3 lab=VDD}
C {lab_pin.sym} 0 40 0 0 {name=l4 lab=VSS}
C {dffr_lv.sym} 300 0 0 0 {name=XS5}
C {lab_pin.sym} 240 -20 0 0 {name=l5 lab=T5}
C {lab_pin.sym} 240 0 0 0 {name=l6 lab=T2}
C {lab_pin.sym} 240 20 0 0 {name=l7 lab=clrb}
C {lab_pin.sym} 360 -10 0 0 {name=l8 lab=q5}
C {lab_pin.sym} 360 10 0 0 {name=l9 lab=q5b}
C {lab_pin.sym} 300 -50 0 0 {name=l10 lab=VDD}
C {lab_pin.sym} 300 50 0 0 {name=l11 lab=VSS}
C {dffr_lv.sym} 600 0 0 0 {name=XS7}
C {lab_pin.sym} 540 -20 0 0 {name=l12 lab=T7}
C {lab_pin.sym} 540 0 0 0 {name=l13 lab=T2}
C {lab_pin.sym} 540 20 0 0 {name=l14 lab=clrb}
C {lab_pin.sym} 660 -10 0 0 {name=l15 lab=q7}
C {lab_pin.sym} 660 10 0 0 {name=l16 lab=q7b}
C {lab_pin.sym} 600 -50 0 0 {name=l17 lab=VDD}
C {lab_pin.sym} 600 50 0 0 {name=l18 lab=VSS}
C {nand2_lv.sym} 900 0 0 0 {name=XPAT}
C {lab_pin.sym} 840 -10 0 0 {name=l19 lab=q5}
C {lab_pin.sym} 840 10 0 0 {name=l20 lab=q7b}
C {lab_pin.sym} 960 0 0 0 {name=l21 lab=pattern_n}
C {lab_pin.sym} 900 -40 0 0 {name=l22 lab=VDD}
C {lab_pin.sym} 900 40 0 0 {name=l23 lab=VSS}
C {inv_lv.sym} 1200 0 0 0 {name=XINV}
C {lab_pin.sym} 1140 0 0 0 {name=l24 lab=pattern_n}
C {lab_pin.sym} 1260 0 0 0 {name=l25 lab=pattern}
C {lab_pin.sym} 1200 -40 0 0 {name=l26 lab=VDD}
C {lab_pin.sym} 1200 40 0 0 {name=l27 lab=VSS}
C {dffr_lv.sym} 0 220 0 0 {name=XPREV}
C {lab_pin.sym} -60 200 0 0 {name=l28 lab=pattern}
C {lab_pin.sym} -60 220 0 0 {name=l29 lab=T2}
C {lab_pin.sym} -60 240 0 0 {name=l30 lab=clrb}
C {lab_pin.sym} 60 210 0 0 {name=l31 lab=prev}
C {lab_pin.sym} 60 230 0 0 {name=l32 lab=prev_n}
C {lab_pin.sym} 0 170 0 0 {name=l33 lab=VDD}
C {lab_pin.sym} 0 270 0 0 {name=l34 lab=VSS}
C {nand3_lv.sym} 300 220 0 0 {name=XFAULT}
C {lab_pin.sym} 240 200 0 0 {name=l35 lab=prev}
C {lab_pin.sym} 240 220 0 0 {name=l36 lab=q5}
C {lab_pin.sym} 240 240 0 0 {name=l37 lab=q7b}
C {lab_pin.sym} 360 220 0 0 {name=l38 lab=FAULT_N}
C {lab_pin.sym} 300 170 0 0 {name=l39 lab=VDD}
C {lab_pin.sym} 300 270 0 0 {name=l40 lab=VSS}
C {ipin.sym} -400 -300 0 0 {name=p1 lab=T2}
C {ipin.sym} -400 -260 0 0 {name=p2 lab=T5}
C {ipin.sym} -400 -220 0 0 {name=p3 lab=T7}
C {ipin.sym} -400 -180 0 0 {name=p4 lab=RST}
C {opin.sym} -400 -140 0 0 {name=p5 lab=FAULT_N}
C {iopin.sym} -400 -100 0 0 {name=p6 lab=VDD}
C {iopin.sym} -400 -60 0 0 {name=p7 lab=VSS}
