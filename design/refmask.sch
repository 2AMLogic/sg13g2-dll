v {xschem version=3.4.8RC file_version=1.3
refmask -- skips the first raw REF rise after reset and passes the next full pulse
}
G {}
K {}
V {}
S {}
E {}
C {inv_lv.sym} 0 0 0 0 {name=XIR}
C {lab_pin.sym} -60 0 0 0 {name=l1 lab=REF}
C {lab_pin.sym} 60 0 0 0 {name=l2 lab=refb}
C {lab_pin.sym} 0 -40 0 0 {name=l3 lab=VDD}
C {lab_pin.sym} 0 40 0 0 {name=l4 lab=VSS}
C {nand2_lv.sym} 300 0 0 0 {name=XARMSET}
C {lab_pin.sym} 240 -10 0 0 {name=l5 lab=RSTB}
C {lab_pin.sym} 240 10 0 0 {name=l6 lab=refb}
C {lab_pin.sym} 360 0 0 0 {name=l7 lab=arm_set_n}
C {lab_pin.sym} 300 -40 0 0 {name=l8 lab=VDD}
C {lab_pin.sym} 300 40 0 0 {name=l9 lab=VSS}
C {nand2_lv.sym} 600 0 0 0 {name=XARM}
C {lab_pin.sym} 540 -10 0 0 {name=l10 lab=arm_set_n}
C {lab_pin.sym} 540 10 0 0 {name=l11 lab=arm_n}
C {lab_pin.sym} 660 0 0 0 {name=l12 lab=arm}
C {lab_pin.sym} 600 -40 0 0 {name=l13 lab=VDD}
C {lab_pin.sym} 600 40 0 0 {name=l14 lab=VSS}
C {nand2_lv.sym} 900 0 0 0 {name=XARMB}
C {lab_pin.sym} 840 -10 0 0 {name=l15 lab=arm}
C {lab_pin.sym} 840 10 0 0 {name=l16 lab=RSTB}
C {lab_pin.sym} 960 0 0 0 {name=l17 lab=arm_n}
C {lab_pin.sym} 900 -40 0 0 {name=l18 lab=VDD}
C {lab_pin.sym} 900 40 0 0 {name=l19 lab=VSS}
C {nand3_lv.sym} 1200 0 0 0 {name=XSEENSET}
C {lab_pin.sym} 1140 -20 0 0 {name=l20 lab=arm}
C {lab_pin.sym} 1140 0 0 0 {name=l21 lab=REF}
C {lab_pin.sym} 1140 20 0 0 {name=l22 lab=RSTB}
C {lab_pin.sym} 1260 0 0 0 {name=l23 lab=seen_set_n}
C {lab_pin.sym} 1200 -50 0 0 {name=l24 lab=VDD}
C {lab_pin.sym} 1200 50 0 0 {name=l25 lab=VSS}
C {nand2_lv.sym} 0 220 0 0 {name=XSEEN}
C {lab_pin.sym} -60 210 0 0 {name=l26 lab=seen_set_n}
C {lab_pin.sym} -60 230 0 0 {name=l27 lab=seen_n}
C {lab_pin.sym} 60 220 0 0 {name=l28 lab=seen}
C {lab_pin.sym} 0 180 0 0 {name=l29 lab=VDD}
C {lab_pin.sym} 0 260 0 0 {name=l30 lab=VSS}
C {nand2_lv.sym} 300 220 0 0 {name=XSEENB}
C {lab_pin.sym} 240 210 0 0 {name=l31 lab=seen}
C {lab_pin.sym} 240 230 0 0 {name=l32 lab=RSTB}
C {lab_pin.sym} 360 220 0 0 {name=l33 lab=seen_n}
C {lab_pin.sym} 300 180 0 0 {name=l34 lab=VDD}
C {lab_pin.sym} 300 260 0 0 {name=l35 lab=VSS}
C {nand3_lv.sym} 600 220 0 0 {name=XENSET}
C {lab_pin.sym} 540 200 0 0 {name=l36 lab=seen}
C {lab_pin.sym} 540 220 0 0 {name=l37 lab=refb}
C {lab_pin.sym} 540 240 0 0 {name=l38 lab=RSTB}
C {lab_pin.sym} 660 220 0 0 {name=l39 lab=en_set_n}
C {lab_pin.sym} 600 170 0 0 {name=l40 lab=VDD}
C {lab_pin.sym} 600 270 0 0 {name=l41 lab=VSS}
C {nand2_lv.sym} 900 220 0 0 {name=XEN}
C {lab_pin.sym} 840 210 0 0 {name=l42 lab=en_set_n}
C {lab_pin.sym} 840 230 0 0 {name=l43 lab=en_n}
C {lab_pin.sym} 960 220 0 0 {name=l44 lab=en}
C {lab_pin.sym} 900 180 0 0 {name=l45 lab=VDD}
C {lab_pin.sym} 900 260 0 0 {name=l46 lab=VSS}
C {nand2_lv.sym} 1200 220 0 0 {name=XENB}
C {lab_pin.sym} 1140 210 0 0 {name=l47 lab=en}
C {lab_pin.sym} 1140 230 0 0 {name=l48 lab=RSTB}
C {lab_pin.sym} 1260 220 0 0 {name=l49 lab=en_n}
C {lab_pin.sym} 1200 180 0 0 {name=l50 lab=VDD}
C {lab_pin.sym} 1200 260 0 0 {name=l51 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 440 0 0 {name=MPASSN model=sg13_lv_nmos w=1u l=0.13u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 410 0 0 {name=l52 lab=REFM}
C {lab_pin.sym} -20 440 0 0 {name=l53 lab=en}
C {lab_pin.sym} 20 470 0 0 {name=l54 lab=REF}
C {lab_pin.sym} 20 440 0 0 {name=l55 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 300 440 0 0 {name=MPASSP model=sg13_lv_pmos w=2u l=0.13u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 320 470 0 0 {name=l56 lab=REFM}
C {lab_pin.sym} 280 440 0 0 {name=l57 lab=en_n}
C {lab_pin.sym} 320 410 0 0 {name=l58 lab=REF}
C {lab_pin.sym} 320 440 0 0 {name=l59 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 600 440 0 0 {name=MHOLD model=sg13_lv_nmos w=1u l=0.13u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 410 0 0 {name=l60 lab=REFM}
C {lab_pin.sym} 580 440 0 0 {name=l61 lab=en_n}
C {lab_pin.sym} 620 470 0 0 {name=l62 lab=VSS}
C {lab_pin.sym} 620 440 0 0 {name=l63 lab=VSS}
C {ipin.sym} -400 -300 0 0 {name=p1 lab=REF}
C {ipin.sym} -400 -260 0 0 {name=p2 lab=RSTB}
C {opin.sym} -400 -220 0 0 {name=p3 lab=REFM}
C {iopin.sym} -400 -180 0 0 {name=p4 lab=VDD}
C {iopin.sym} -400 -140 0 0 {name=p5 lab=VSS}
