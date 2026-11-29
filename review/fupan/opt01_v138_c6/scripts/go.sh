cd <WORK>
S=proposals/opt01-partial-fill-1h/OPT01_Short.py; L=proposals/long02-notifications/Long02.py; N=proposals/telegram-notifications
C6=c1b530bd53a0f573fd09b5e37fa4fbf60802b150; P=2b3f8b4771d29bce0999f731f48552be09ff2b68; W=<WORK>
./run_isolated_cmd.sh run_2b3f8b47_notice_worker_C6file.log $W/work_2b3f_t6 "2b3f8b47 code + C6 test_notice_worker.py (official entry; strategy-group claim 64/70)" $P $N/test_notice_worker.py $S $L -v
./run_isolated_cmd.sh run_F_C6_notice_worker.log $W/work_C6_tree "F C6 c1b530bd: test_notice_worker (official entry; claim 70/70)" $C6 $N/test_notice_worker.py $S $L -v
./run_isolated_cmd.sh run_F_C6_order_notices.log $W/work_C6_tree "F C6: test_order_notices (known 1 ERROR)" $C6 $N/test_order_notices.py $S $L -v
./run_isolated_cmd.sh run_F_C6_poll_budget.log $W/work_C6_tree "F C6: test_poll_budget (known 2 FAIL)" $C6 $N/test_poll_budget.py $S $L -v
./run_isolated_cmd.sh run_F_C6_neg.log $W/work_C6_flat "F C6: neg" $C6 -m unittest test_regress_v135_neg -v
./run_isolated_cmd.sh run_F_C6_v135.log $W/work_C6_flat "F C6: v135" $C6 -m unittest test_regress_v135 -v
./run_isolated_cmd.sh run_F_C6_partial_fill.log $W/work_C6_flat "F C6: partial_fill" $C6 -m unittest test_partial_fill -v
./run_isolated_cmd.sh run_F_C6_test_telegram.log $W/work_C6_flat "F C6: test_telegram (synthetic, no real --telegram-test)" $C6 test_telegram.py OPT01_Short.py Long02.py
./run_isolated_cmd.sh run_2b3f8b47_reviewer_D3.log $W/work_2b3f_dcx3 "2b3f8b47 code: reviewer d_review.py v3 (harness from C6)" $P d_review.py $S $L -v
./run_isolated_cmd.sh run_F_C6_reviewer_D3.log $W/work_C6_dcx3 "F C6 c1b530bd: reviewer d_review.py v3 (harness from C6)" $C6 d_review.py $S $L -v
echo ALLDONE
