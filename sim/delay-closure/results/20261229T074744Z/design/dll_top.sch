v {xschem version=3.4.8RC file_version=1.3
dll_top -- DLL top level (issue #58): delay line, PFD, charge pump and its bias, loop filter, false-lock supervisor and lock detector, and the delay line's PMOS-head bias generator (vbp_gen)
}
G {}
K {}
V {}
S {}
E {}
C {delay_line.sym} 0 0 0 0 {name=XDL}
C {lab_pin.sym} -60 -120 0 0 {name=l1 lab=REF}
C {lab_pin.sym} -60 -80 0 0 {name=l2 lab=vbp}
C {lab_pin.sym} -60 -40 0 0 {name=l3 lab=VCTRL}
C {lab_pin.sym} 60 -180 0 0 {name=l4 lab=T0}
C {lab_pin.sym} 60 -140 0 0 {name=l5 lab=T1}
C {lab_pin.sym} 60 -100 0 0 {name=l6 lab=T2}
C {lab_pin.sym} 60 -60 0 0 {name=l7 lab=T3}
C {lab_pin.sym} 60 -20 0 0 {name=l8 lab=T4}
C {lab_pin.sym} 60 20 0 0 {name=l9 lab=T5}
C {lab_pin.sym} 60 60 0 0 {name=l10 lab=T6}
C {lab_pin.sym} 60 100 0 0 {name=l11 lab=T7}
C {lab_pin.sym} 60 140 0 0 {name=l12 lab=T8}
C {lab_pin.sym} -40 -200 0 0 {name=l13 lab=VDD}
C {lab_pin.sym} 40 200 0 0 {name=l14 lab=VSS}
C {pfd.sym} 300 0 0 0 {name=XPFD}
C {lab_pin.sym} 240 -10 0 0 {name=l15 lab=refm}
C {lab_pin.sym} 240 10 0 0 {name=l16 lab=t8_pfd}
C {lab_pin.sym} 360 -10 0 0 {name=l17 lab=up}
C {lab_pin.sym} 360 10 0 0 {name=l18 lab=dn}
C {lab_pin.sym} 300 -40 0 0 {name=l19 lab=VDD}
C {lab_pin.sym} 300 40 0 0 {name=l20 lab=VSS}
C {cp.sym} 600 0 0 0 {name=XCP}
C {lab_pin.sym} 540 -50 0 0 {name=l21 lab=up}
C {lab_pin.sym} 540 -30 0 0 {name=l22 lab=dn}
C {lab_pin.sym} 540 -10 0 0 {name=l23 lab=ibp}
C {lab_pin.sym} 540 10 0 0 {name=l24 lab=icp}
C {lab_pin.sym} 540 30 0 0 {name=l25 lab=ibn}
C {lab_pin.sym} 540 50 0 0 {name=l26 lab=icn}
C {lab_pin.sym} 660 0 0 0 {name=l27 lab=VCTRL}
C {lab_pin.sym} 600 -80 0 0 {name=l28 lab=VDD}
C {lab_pin.sym} 600 80 0 0 {name=l29 lab=VSS}
C {cp_bias.sym} 900 0 0 0 {name=XBIAS}
C {lab_pin.sym} 960 -30 0 0 {name=l30 lab=ibp}
C {lab_pin.sym} 960 -10 0 0 {name=l31 lab=icp}
C {lab_pin.sym} 960 10 0 0 {name=l32 lab=ibn}
C {lab_pin.sym} 960 30 0 0 {name=l33 lab=icn}
C {lab_pin.sym} 900 -60 0 0 {name=l34 lab=VDD}
C {lab_pin.sym} 900 60 0 0 {name=l35 lab=VSS}
C {loop_filter.sym} 1200 0 0 0 {name=XLF}
C {lab_pin.sym} 1200 -40 0 0 {name=l36 lab=VCTRL}
C {lab_pin.sym} 1200 40 0 0 {name=l37 lab=VSS}
C {vbp_gen.sym} 0 290 0 0 {name=XVBP}
C {lab_pin.sym} -60 290 0 0 {name=l38 lab=VCTRL}
C {lab_pin.sym} 60 290 0 0 {name=l39 lab=vbp}
C {lab_pin.sym} 0 250 0 0 {name=l40 lab=VDD}
C {lab_pin.sym} 0 330 0 0 {name=l41 lab=VSS}
C {supervisor.sym} 300 290 0 0 {name=XSUP}
C {lab_pin.sym} 240 250 0 0 {name=l42 lab=REF}
C {lab_pin.sym} 240 270 0 0 {name=l43 lab=t8_sup}
C {lab_pin.sym} 240 290 0 0 {name=l44 lab=t4_sup}
C {lab_pin.sym} 240 310 0 0 {name=l45 lab=EN}
C {lab_pin.sym} 240 330 0 0 {name=l46 lab=VCTRL}
C {lab_pin.sym} 360 280 0 0 {name=l47 lab=refm}
C {lab_pin.sym} 360 300 0 0 {name=l48 lab=rst}
C {lab_pin.sym} 300 220 0 0 {name=l49 lab=VDD}
C {lab_pin.sym} 300 360 0 0 {name=l50 lab=VSS}
C {lock_detector.sym} 600 290 0 0 {name=XLOCK}
C {lab_pin.sym} 540 270 0 0 {name=l51 lab=REF}
C {lab_pin.sym} 540 290 0 0 {name=l52 lab=t8_lock}
C {lab_pin.sym} 540 310 0 0 {name=l53 lab=VCTRL}
C {lab_pin.sym} 660 290 0 0 {name=l54 lab=LOCK}
C {lab_pin.sym} 600 240 0 0 {name=l55 lab=VDD}
C {lab_pin.sym} 600 340 0 0 {name=l56 lab=VSS}
C {tap_buffer.sym} 900 290 0 0 {name=XB_t4_sup}
C {lab_pin.sym} 860 290 0 0 {name=l57 lab=T4}
C {lab_pin.sym} 940 290 0 0 {name=l58 lab=t4_sup}
C {lab_pin.sym} 880 230 0 0 {name=l59 lab=VDD}
C {lab_pin.sym} 920 350 0 0 {name=l60 lab=VSS}
C {tap_buffer.sym} 1200 290 0 0 {name=XB_t8_pfd}
C {lab_pin.sym} 1160 290 0 0 {name=l61 lab=T8}
C {lab_pin.sym} 1240 290 0 0 {name=l62 lab=t8_pfd}
C {lab_pin.sym} 1180 230 0 0 {name=l63 lab=VDD}
C {lab_pin.sym} 1220 350 0 0 {name=l64 lab=VSS}
C {tap_buffer.sym} 0 510 0 0 {name=XB_t8_sup}
C {lab_pin.sym} -40 510 0 0 {name=l65 lab=T8}
C {lab_pin.sym} 40 510 0 0 {name=l66 lab=t8_sup}
C {lab_pin.sym} -20 450 0 0 {name=l67 lab=VDD}
C {lab_pin.sym} 20 570 0 0 {name=l68 lab=VSS}
C {tap_buffer.sym} 300 510 0 0 {name=XB_t8_lock}
C {lab_pin.sym} 260 510 0 0 {name=l69 lab=T8}
C {lab_pin.sym} 340 510 0 0 {name=l70 lab=t8_lock}
C {lab_pin.sym} 280 450 0 0 {name=l71 lab=VDD}
C {lab_pin.sym} 320 570 0 0 {name=l72 lab=VSS}
C {iopin.sym} -400 -300 0 0 {name=p1 lab=VDD}
C {ipin.sym} -400 -260 0 0 {name=p2 lab=REF}
C {ipin.sym} -400 -220 0 0 {name=p3 lab=EN}
C {opin.sym} -400 -180 0 0 {name=p4 lab=T0}
C {opin.sym} -400 -140 0 0 {name=p5 lab=T1}
C {opin.sym} -400 -100 0 0 {name=p6 lab=T2}
C {opin.sym} -400 -60 0 0 {name=p7 lab=T3}
C {opin.sym} -400 -20 0 0 {name=p8 lab=T4}
C {opin.sym} -400 20 0 0 {name=p9 lab=T5}
C {opin.sym} -400 60 0 0 {name=p10 lab=T6}
C {opin.sym} -400 100 0 0 {name=p11 lab=T7}
C {opin.sym} -400 140 0 0 {name=p12 lab=T8}
C {opin.sym} -400 180 0 0 {name=p13 lab=LOCK}
C {iopin.sym} -400 220 0 0 {name=p14 lab=VCTRL}
C {iopin.sym} -400 260 0 0 {name=p15 lab=VSS}
