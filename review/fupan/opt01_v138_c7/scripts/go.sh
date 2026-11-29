cd <WORK>
S=proposals/opt01-partial-fill-1h/OPT01_Short.py; L=proposals/long02-notifications/Long02.py; N=proposals/telegram-notifications
C7=131845af647846464e32730b7c7c64640166f391; C6=c1b530bd53a0f573fd09b5e37fa4fbf60802b150; W=<WORK>
./run_isolated_cmd.sh run_G_C7_notice_worker.log $W/work_C7_tree "G C7 131845af: test_notice_worker (official entry; strategy-group claim 82/82)" $C7 $N/test_notice_worker.py $S $L -v
./run_isolated_cmd.sh run_G_C7_order_notices.log $W/work_C7_tree "G C7: test_order_notices (known 1 ERROR)" $C7 $N/test_order_notices.py $S $L -v
./run_isolated_cmd.sh run_G_C7_poll_budget.log $W/work_C7_tree "G C7: test_poll_budget (known 2 FAIL)" $C7 $N/test_poll_budget.py $S $L -v
./run_isolated_cmd.sh run_G_C7_neg.log $W/work_C7_flat "G C7: neg" $C7 -m unittest test_regress_v135_neg -v
./run_isolated_cmd.sh run_G_C7_v135.log $W/work_C7_flat "G C7: v135" $C7 -m unittest test_regress_v135 -v
./run_isolated_cmd.sh run_G_C7_partial_fill.log $W/work_C7_flat "G C7: partial_fill" $C7 -m unittest test_partial_fill -v
./run_isolated_cmd.sh run_G_C7_test_telegram.log $W/work_C7_flat "G C7: test_telegram (synthetic, no real --telegram-test)" $C7 test_telegram.py OPT01_Short.py Long02.py
./run_isolated_cmd.sh run_G_C6_reviewer_D3.log $W/work_C6_dcx3 "G C6 c1b530bd: reviewer d_review.py v3 unchanged (harness from C6)" $C6 d_review.py $S $L -v
./run_isolated_cmd.sh run_G_C7_reviewer_D3.log $W/work_C7_dcx3 "G C7 131845af: reviewer d_review.py v3 unchanged (harness from C6)" $C7 d_review.py $S $L -v
echo ALLDONE
