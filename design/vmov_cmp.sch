v {xschem version=3.4.8RC file_version=1.3
vmov_cmp -- VCTRL movement sensor: STILL = 1 while lowpass(copy) lies within +-I*R of the direct copy
}
G {}
K {}
V {}
S {}
E {}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 0 0 0 {name=MFA model=sg13_lv_nmos w=8u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 -30 0 0 {name=l1 lab=VDD}
C {lab_pin.sym} -20 0 0 0 {name=l2 lab=VCTRL}
C {lab_pin.sym} 20 30 0 0 {name=l3 lab=vsah}
C {lab_pin.sym} 20 0 0 0 {name=l4 lab=VSS}
C {sg13g2_pr/rppd.sym} 300 0 0 0 {name=RTA model=rppd w=1u l=1u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 300 -30 0 0 {name=l5 lab=vsah}
C {lab_pin.sym} 300 30 0 0 {name=l6 lab=vsa}
C {sg13g2_pr/rppd.sym} 600 0 0 0 {name=RBA model=rppd w=1u l=1u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 600 -30 0 0 {name=l7 lab=vsa}
C {lab_pin.sym} 600 30 0 0 {name=l8 lab=vsal}
C {sg13g2_pr/sg13_lv_nmos.sym} 900 0 0 0 {name=MSA model=sg13_lv_nmos w=8u l=2u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 -30 0 0 {name=l9 lab=xa}
C {lab_pin.sym} 880 0 0 0 {name=l10 lab=nbias}
C {lab_pin.sym} 920 30 0 0 {name=l11 lab=VSS}
C {lab_pin.sym} 920 0 0 0 {name=l12 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 1200 0 0 0 {name=MCA model=sg13_lv_nmos w=8u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 1220 -30 0 0 {name=l13 lab=vsal}
C {lab_pin.sym} 1180 0 0 0 {name=l14 lab=nc}
C {lab_pin.sym} 1220 30 0 0 {name=l15 lab=xa}
C {lab_pin.sym} 1220 0 0 0 {name=l16 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 220 0 0 {name=MFB model=sg13_lv_nmos w=8u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 190 0 0 {name=l17 lab=VDD}
C {lab_pin.sym} -20 220 0 0 {name=l18 lab=VCTRL}
C {lab_pin.sym} 20 250 0 0 {name=l19 lab=vsbh}
C {lab_pin.sym} 20 220 0 0 {name=l20 lab=VSS}
C {sg13g2_pr/rppd.sym} 300 220 0 0 {name=RTB model=rppd w=1u l=1u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 300 190 0 0 {name=l21 lab=vsbh}
C {lab_pin.sym} 300 250 0 0 {name=l22 lab=vsb0}
C {sg13g2_pr/rppd.sym} 600 220 0 0 {name=RBB model=rppd w=1u l=1u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 600 190 0 0 {name=l23 lab=vsb0}
C {lab_pin.sym} 600 250 0 0 {name=l24 lab=vsbl}
C {sg13g2_pr/sg13_lv_nmos.sym} 900 220 0 0 {name=MSB model=sg13_lv_nmos w=8u l=2u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 190 0 0 {name=l25 lab=xb}
C {lab_pin.sym} 880 220 0 0 {name=l26 lab=nbias}
C {lab_pin.sym} 920 250 0 0 {name=l27 lab=VSS}
C {lab_pin.sym} 920 220 0 0 {name=l28 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 1200 220 0 0 {name=MCB model=sg13_lv_nmos w=8u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 1220 190 0 0 {name=l29 lab=vsbl}
C {lab_pin.sym} 1180 220 0 0 {name=l30 lab=nc}
C {lab_pin.sym} 1220 250 0 0 {name=l31 lab=xb}
C {lab_pin.sym} 1220 220 0 0 {name=l32 lab=VSS}
C {sg13g2_pr/rppd.sym} 0 440 0 0 {name=RK1 model=rppd w=0.5u l=16u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 0 410 0 0 {name=l33 lab=VDD}
C {lab_pin.sym} 0 470 0 0 {name=l34 lab=rk1}
C {sg13g2_pr/rppd.sym} 300 440 0 0 {name=RK2 model=rppd w=0.5u l=16u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 300 410 0 0 {name=l35 lab=rk1}
C {lab_pin.sym} 300 470 0 0 {name=l36 lab=rk2}
C {sg13g2_pr/rppd.sym} 600 440 0 0 {name=RK3 model=rppd w=0.5u l=16u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 600 410 0 0 {name=l37 lab=rk2}
C {lab_pin.sym} 600 470 0 0 {name=l38 lab=rk3}
C {sg13g2_pr/rppd.sym} 900 440 0 0 {name=RK4 model=rppd w=0.5u l=16u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 900 410 0 0 {name=l39 lab=rk3}
C {lab_pin.sym} 900 470 0 0 {name=l40 lab=rk4}
C {sg13g2_pr/rppd.sym} 1200 440 0 0 {name=RK5 model=rppd w=0.5u l=16u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 1200 410 0 0 {name=l41 lab=rk4}
C {lab_pin.sym} 1200 470 0 0 {name=l42 lab=rk5}
C {sg13g2_pr/rppd.sym} 0 660 0 0 {name=RK6 model=rppd w=0.5u l=16u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 0 630 0 0 {name=l43 lab=rk5}
C {lab_pin.sym} 0 690 0 0 {name=l44 lab=kg}
C {sg13g2_pr/rppd.sym} 300 660 0 0 {name=RS1 model=rppd w=0.5u l=10.2u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 300 630 0 0 {name=l45 lab=ks}
C {lab_pin.sym} 300 690 0 0 {name=l46 lab=rs1}
C {sg13g2_pr/rppd.sym} 600 660 0 0 {name=RS2 model=rppd w=0.5u l=10.2u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 600 630 0 0 {name=l47 lab=rs1}
C {lab_pin.sym} 600 690 0 0 {name=l48 lab=rs2}
C {sg13g2_pr/rppd.sym} 900 660 0 0 {name=RS3 model=rppd w=0.5u l=10.2u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 900 630 0 0 {name=l49 lab=rs2}
C {lab_pin.sym} 900 690 0 0 {name=l50 lab=rs3}
C {sg13g2_pr/rppd.sym} 1200 660 0 0 {name=RS4 model=rppd w=0.5u l=10.2u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 1200 630 0 0 {name=l51 lab=rs3}
C {lab_pin.sym} 1200 690 0 0 {name=l52 lab=rs4}
C {sg13g2_pr/rppd.sym} 0 880 0 0 {name=RS5 model=rppd w=0.5u l=10.2u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 0 850 0 0 {name=l53 lab=rs4}
C {lab_pin.sym} 0 910 0 0 {name=l54 lab=rs5}
C {sg13g2_pr/rppd.sym} 300 880 0 0 {name=RS6 model=rppd w=0.5u l=10.2u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 300 850 0 0 {name=l55 lab=rs5}
C {lab_pin.sym} 300 910 0 0 {name=l56 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 600 880 0 0 {name=MK1 model=sg13_lv_nmos w=8u l=2u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 850 0 0 {name=l57 lab=kg}
C {lab_pin.sym} 580 880 0 0 {name=l58 lab=ks}
C {lab_pin.sym} 620 910 0 0 {name=l59 lab=VSS}
C {lab_pin.sym} 620 880 0 0 {name=l60 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 900 880 0 0 {name=MK2 model=sg13_lv_nmos w=8u l=2u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 850 0 0 {name=l61 lab=kp}
C {lab_pin.sym} 880 880 0 0 {name=l62 lab=kg}
C {lab_pin.sym} 920 910 0 0 {name=l63 lab=ks}
C {lab_pin.sym} 920 880 0 0 {name=l64 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 1200 880 0 0 {name=MKP1 model=sg13_lv_pmos w=8u l=2u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 1220 910 0 0 {name=l65 lab=kp}
C {lab_pin.sym} 1180 880 0 0 {name=l66 lab=kp}
C {lab_pin.sym} 1220 850 0 0 {name=l67 lab=VDD}
C {lab_pin.sym} 1220 880 0 0 {name=l68 lab=VDD}
C {sg13g2_pr/sg13_lv_pmos.sym} 0 1100 0 0 {name=MKP2 model=sg13_lv_pmos w=8u l=2u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 1130 0 0 {name=l69 lab=nc}
C {lab_pin.sym} -20 1100 0 0 {name=l70 lab=kp}
C {lab_pin.sym} 20 1070 0 0 {name=l71 lab=VDD}
C {lab_pin.sym} 20 1100 0 0 {name=l72 lab=VDD}
C {sg13g2_pr/rppd.sym} 300 1100 0 0 {name=RC model=rppd w=0.5u l=15u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 300 1070 0 0 {name=l73 lab=nc}
C {lab_pin.sym} 300 1130 0 0 {name=l74 lab=nbias}
C {sg13g2_pr/sg13_lv_nmos.sym} 600 1100 0 0 {name=MBC model=sg13_lv_nmos w=8u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 1070 0 0 {name=l75 lab=nbias}
C {lab_pin.sym} 580 1100 0 0 {name=l76 lab=nc}
C {lab_pin.sym} 620 1130 0 0 {name=l77 lab=xd}
C {lab_pin.sym} 620 1100 0 0 {name=l78 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 900 1100 0 0 {name=MBD model=sg13_lv_nmos w=8u l=2u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 1070 0 0 {name=l79 lab=xd}
C {lab_pin.sym} 880 1100 0 0 {name=l80 lab=nbias}
C {lab_pin.sym} 920 1130 0 0 {name=l81 lab=VSS}
C {lab_pin.sym} 920 1100 0 0 {name=l82 lab=VSS}
C {sg13g2_pr/rppd.sym} 1200 1100 0 0 {name=RL1 model=rppd w=0.5u l=8u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 1200 1070 0 0 {name=l83 lab=vsb0}
C {lab_pin.sym} 1200 1130 0 0 {name=l84 lab=lp1}
C {sg13g2_pr/rppd.sym} 0 1320 0 0 {name=RL2 model=rppd w=0.5u l=8u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 0 1290 0 0 {name=l85 lab=lp1}
C {lab_pin.sym} 0 1350 0 0 {name=l86 lab=lp2}
C {sg13g2_pr/rppd.sym} 300 1320 0 0 {name=RL3 model=rppd w=0.5u l=8u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 300 1290 0 0 {name=l87 lab=lp2}
C {lab_pin.sym} 300 1350 0 0 {name=l88 lab=lp3}
C {sg13g2_pr/rppd.sym} 600 1320 0 0 {name=RL4 model=rppd w=0.5u l=8u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 600 1290 0 0 {name=l89 lab=lp3}
C {lab_pin.sym} 600 1350 0 0 {name=l90 lab=lp4}
C {sg13g2_pr/rppd.sym} 900 1320 0 0 {name=RL5 model=rppd w=0.5u l=8u body=VSS b=0 m=1 spiceprefix=X}
C {lab_pin.sym} 900 1290 0 0 {name=l91 lab=lp4}
C {lab_pin.sym} 900 1350 0 0 {name=l92 lab=vsb}
C {sg13g2_pr/cap_cmim.sym} 1200 1320 0 0 {name=CL model=cap_cmim w=34u l=34u m=1 spiceprefix=X}
C {lab_pin.sym} 1200 1290 0 0 {name=l93 lab=vsb}
C {lab_pin.sym} 1200 1350 0 0 {name=l94 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 0 1540 0 0 {name=MTA model=sg13_lv_pmos w=1.5u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 1570 0 0 {name=l95 lab=tla}
C {lab_pin.sym} -20 1540 0 0 {name=l96 lab=VSS}
C {lab_pin.sym} 20 1510 0 0 {name=l97 lab=VDD}
C {lab_pin.sym} 20 1540 0 0 {name=l98 lab=VDD}
C {sg13g2_pr/sg13_lv_pmos.sym} 300 1540 0 0 {name=MA1 model=sg13_lv_pmos w=4u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 320 1570 0 0 {name=l99 lab=da}
C {lab_pin.sym} 280 1540 0 0 {name=l100 lab=vsb}
C {lab_pin.sym} 320 1510 0 0 {name=l101 lab=tla}
C {lab_pin.sym} 320 1540 0 0 {name=l102 lab=VDD}
C {sg13g2_pr/sg13_lv_pmos.sym} 600 1540 0 0 {name=MA2 model=sg13_lv_pmos w=4u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 1570 0 0 {name=l103 lab=oa}
C {lab_pin.sym} 580 1540 0 0 {name=l104 lab=vsah}
C {lab_pin.sym} 620 1510 0 0 {name=l105 lab=tla}
C {lab_pin.sym} 620 1540 0 0 {name=l106 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 900 1540 0 0 {name=MLA1 model=sg13_lv_nmos w=1u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 1510 0 0 {name=l107 lab=da}
C {lab_pin.sym} 880 1540 0 0 {name=l108 lab=da}
C {lab_pin.sym} 920 1570 0 0 {name=l109 lab=VSS}
C {lab_pin.sym} 920 1540 0 0 {name=l110 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 1200 1540 0 0 {name=MLA2 model=sg13_lv_nmos w=1u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 1220 1510 0 0 {name=l111 lab=oa}
C {lab_pin.sym} 1180 1540 0 0 {name=l112 lab=da}
C {lab_pin.sym} 1220 1570 0 0 {name=l113 lab=VSS}
C {lab_pin.sym} 1220 1540 0 0 {name=l114 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 0 1760 0 0 {name=MQPAR model=sg13_lv_pmos w=4u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 1790 0 0 {name=l115 lab=ra}
C {lab_pin.sym} -20 1760 0 0 {name=l116 lab=ra}
C {lab_pin.sym} 20 1730 0 0 {name=l117 lab=VDD}
C {lab_pin.sym} 20 1760 0 0 {name=l118 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 300 1760 0 0 {name=MQNAR model=sg13_lv_nmos w=2u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 320 1730 0 0 {name=l119 lab=ra}
C {lab_pin.sym} 280 1760 0 0 {name=l120 lab=da}
C {lab_pin.sym} 320 1790 0 0 {name=l121 lab=VSS}
C {lab_pin.sym} 320 1760 0 0 {name=l122 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 600 1760 0 0 {name=MQPAS model=sg13_lv_pmos w=4u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 1790 0 0 {name=l123 lab=sa}
C {lab_pin.sym} 580 1760 0 0 {name=l124 lab=ra}
C {lab_pin.sym} 620 1730 0 0 {name=l125 lab=VDD}
C {lab_pin.sym} 620 1760 0 0 {name=l126 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 900 1760 0 0 {name=MQNAS model=sg13_lv_nmos w=2u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 1730 0 0 {name=l127 lab=sa}
C {lab_pin.sym} 880 1760 0 0 {name=l128 lab=oa}
C {lab_pin.sym} 920 1790 0 0 {name=l129 lab=VSS}
C {lab_pin.sym} 920 1760 0 0 {name=l130 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 1200 1760 0 0 {name=MXPA model=sg13_lv_pmos w=4u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 1220 1790 0 0 {name=l131 lab=sa_n}
C {lab_pin.sym} 1180 1760 0 0 {name=l132 lab=sa}
C {lab_pin.sym} 1220 1730 0 0 {name=l133 lab=VDD}
C {lab_pin.sym} 1220 1760 0 0 {name=l134 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 1980 0 0 {name=MXNA model=sg13_lv_nmos w=2u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 1950 0 0 {name=l135 lab=sa_n}
C {lab_pin.sym} -20 1980 0 0 {name=l136 lab=da}
C {lab_pin.sym} 20 2010 0 0 {name=l137 lab=VSS}
C {lab_pin.sym} 20 1980 0 0 {name=l138 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 300 1980 0 0 {name=MTB model=sg13_lv_pmos w=1.5u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 320 2010 0 0 {name=l139 lab=tlb}
C {lab_pin.sym} 280 1980 0 0 {name=l140 lab=VSS}
C {lab_pin.sym} 320 1950 0 0 {name=l141 lab=VDD}
C {lab_pin.sym} 320 1980 0 0 {name=l142 lab=VDD}
C {sg13g2_pr/sg13_lv_pmos.sym} 600 1980 0 0 {name=MB1 model=sg13_lv_pmos w=4u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 2010 0 0 {name=l143 lab=db}
C {lab_pin.sym} 580 1980 0 0 {name=l144 lab=vsal}
C {lab_pin.sym} 620 1950 0 0 {name=l145 lab=tlb}
C {lab_pin.sym} 620 1980 0 0 {name=l146 lab=VDD}
C {sg13g2_pr/sg13_lv_pmos.sym} 900 1980 0 0 {name=MB2 model=sg13_lv_pmos w=4u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 2010 0 0 {name=l147 lab=ob}
C {lab_pin.sym} 880 1980 0 0 {name=l148 lab=vsb}
C {lab_pin.sym} 920 1950 0 0 {name=l149 lab=tlb}
C {lab_pin.sym} 920 1980 0 0 {name=l150 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 1200 1980 0 0 {name=MLB1 model=sg13_lv_nmos w=1u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 1220 1950 0 0 {name=l151 lab=db}
C {lab_pin.sym} 1180 1980 0 0 {name=l152 lab=db}
C {lab_pin.sym} 1220 2010 0 0 {name=l153 lab=VSS}
C {lab_pin.sym} 1220 1980 0 0 {name=l154 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 2200 0 0 {name=MLB2 model=sg13_lv_nmos w=1u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 2170 0 0 {name=l155 lab=ob}
C {lab_pin.sym} -20 2200 0 0 {name=l156 lab=db}
C {lab_pin.sym} 20 2230 0 0 {name=l157 lab=VSS}
C {lab_pin.sym} 20 2200 0 0 {name=l158 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 300 2200 0 0 {name=MQPBR model=sg13_lv_pmos w=4u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 320 2230 0 0 {name=l159 lab=rb}
C {lab_pin.sym} 280 2200 0 0 {name=l160 lab=rb}
C {lab_pin.sym} 320 2170 0 0 {name=l161 lab=VDD}
C {lab_pin.sym} 320 2200 0 0 {name=l162 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 600 2200 0 0 {name=MQNBR model=sg13_lv_nmos w=2u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 2170 0 0 {name=l163 lab=rb}
C {lab_pin.sym} 580 2200 0 0 {name=l164 lab=db}
C {lab_pin.sym} 620 2230 0 0 {name=l165 lab=VSS}
C {lab_pin.sym} 620 2200 0 0 {name=l166 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 900 2200 0 0 {name=MQPBS model=sg13_lv_pmos w=4u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 2230 0 0 {name=l167 lab=sb}
C {lab_pin.sym} 880 2200 0 0 {name=l168 lab=rb}
C {lab_pin.sym} 920 2170 0 0 {name=l169 lab=VDD}
C {lab_pin.sym} 920 2200 0 0 {name=l170 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 1200 2200 0 0 {name=MQNBS model=sg13_lv_nmos w=2u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 1220 2170 0 0 {name=l171 lab=sb}
C {lab_pin.sym} 1180 2200 0 0 {name=l172 lab=ob}
C {lab_pin.sym} 1220 2230 0 0 {name=l173 lab=VSS}
C {lab_pin.sym} 1220 2200 0 0 {name=l174 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 0 2420 0 0 {name=MXPB model=sg13_lv_pmos w=4u l=1u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 2450 0 0 {name=l175 lab=sb_n}
C {lab_pin.sym} -20 2420 0 0 {name=l176 lab=sb}
C {lab_pin.sym} 20 2390 0 0 {name=l177 lab=VDD}
C {lab_pin.sym} 20 2420 0 0 {name=l178 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 300 2420 0 0 {name=MXNB model=sg13_lv_nmos w=2u l=0.5u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 320 2390 0 0 {name=l179 lab=sb_n}
C {lab_pin.sym} 280 2420 0 0 {name=l180 lab=db}
C {lab_pin.sym} 320 2450 0 0 {name=l181 lab=VSS}
C {lab_pin.sym} 320 2420 0 0 {name=l182 lab=VSS}
C {sg13g2_pr/sg13_lv_pmos.sym} 600 2420 0 0 {name=MNORP1 model=sg13_lv_pmos w=2u l=0.13u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 620 2450 0 0 {name=l183 lab=still_p}
C {lab_pin.sym} 580 2420 0 0 {name=l184 lab=sa_n}
C {lab_pin.sym} 620 2390 0 0 {name=l185 lab=VDD}
C {lab_pin.sym} 620 2420 0 0 {name=l186 lab=VDD}
C {sg13g2_pr/sg13_lv_pmos.sym} 900 2420 0 0 {name=MNORP2 model=sg13_lv_pmos w=2u l=0.13u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 920 2450 0 0 {name=l187 lab=STILL}
C {lab_pin.sym} 880 2420 0 0 {name=l188 lab=sb_n}
C {lab_pin.sym} 920 2390 0 0 {name=l189 lab=still_p}
C {lab_pin.sym} 920 2420 0 0 {name=l190 lab=VDD}
C {sg13g2_pr/sg13_lv_nmos.sym} 1200 2420 0 0 {name=MNORN1 model=sg13_lv_nmos w=1u l=0.13u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 1220 2390 0 0 {name=l191 lab=STILL}
C {lab_pin.sym} 1180 2420 0 0 {name=l192 lab=sa_n}
C {lab_pin.sym} 1220 2450 0 0 {name=l193 lab=VSS}
C {lab_pin.sym} 1220 2420 0 0 {name=l194 lab=VSS}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 2640 0 0 {name=MNORN2 model=sg13_lv_nmos w=1u l=0.13u ng=1 m=1 spiceprefix=X}
C {lab_pin.sym} 20 2610 0 0 {name=l195 lab=STILL}
C {lab_pin.sym} -20 2640 0 0 {name=l196 lab=sb_n}
C {lab_pin.sym} 20 2670 0 0 {name=l197 lab=VSS}
C {lab_pin.sym} 20 2640 0 0 {name=l198 lab=VSS}
C {ipin.sym} -400 -300 0 0 {name=p1 lab=VCTRL}
C {opin.sym} -400 -260 0 0 {name=p2 lab=STILL}
C {iopin.sym} -400 -220 0 0 {name=p3 lab=VDD}
C {iopin.sym} -400 -180 0 0 {name=p4 lab=VSS}
