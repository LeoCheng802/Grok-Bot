cd <WORK>
S=proposals/opt01-partial-fill-1h/OPT01_Short.py; L=proposals/long02-notifications/Long02.py
C7=131845af647846464e32730b7c7c64640166f391; C6=c1b530bd53a0f573fd09b5e37fa4fbf60802b150; W=<WORK>
./run_isolated_cmd.sh run_G_C6_reviewer_D4.log $W/work_C6_dcx4 "G C6 c1b530bd: reviewer d_review.py v4 (v3 + V4_*; harness from C7)" $C6 d_review.py $S $L -v
./run_isolated_cmd.sh run_G_C7_reviewer_D4.log $W/work_C7_dcx4 "G C7 131845af: reviewer d_review.py v4 (v3 + V4_*; harness from C7)" $C7 d_review.py $S $L -v
echo ALLDONE
