cd <WORK>
S=proposals/opt01-partial-fill-1h/OPT01_Short.py; L=proposals/long02-notifications/Long02.py; N=proposals/telegram-notifications
D=b161befab9e0c344ad5afa8b6acfed6d14571de3; P75=75b42b949372a61fd573e751a92ff34002889e44; C=fcb36e71ffe407c9471fe9b8b7d7512d943ec59e
./run_isolated_cmd.sh run_75b42b94_notice_worker_newfile.log <WORK>/work_75_tree "75b42b94 code + b161befa test_notice_worker.py (official entry; expect 31/46)" $P75 $N/test_notice_worker.py $S $L -v
./run_isolated_cmd.sh run_D_b161befa_notice_worker.log <WORK>/work_D_tree "D b161befa: test_notice_worker (official entry; expect 46/46)" $D $N/test_notice_worker.py $S $L -v
./run_isolated_cmd.sh run_D_b161befa_order_notices.log <WORK>/work_D_tree "D b161befa: test_order_notices (known 1 ERROR)" $D $N/test_order_notices.py $S $L -v
./run_isolated_cmd.sh run_D_b161befa_poll_budget.log <WORK>/work_D_tree "D b161befa: test_poll_budget (known 2 FAIL)" $D $N/test_poll_budget.py $S $L -v
./run_isolated_cmd.sh run_D_b161befa_neg.log <WORK>/work_D_flat "D b161befa: neg" $D -m unittest test_regress_v135_neg -v
./run_isolated_cmd.sh run_D_b161befa_v135.log <WORK>/work_D_flat "D b161befa: v135" $D -m unittest test_regress_v135 -v
./run_isolated_cmd.sh run_D_b161befa_partial_fill.log <WORK>/work_D_flat "D b161befa: partial_fill" $D -m unittest test_partial_fill -v
./run_isolated_cmd.sh run_D_b161befa_test_telegram.log <WORK>/work_D_flat "D b161befa: test_telegram (synthetic, no real --telegram-test)" $D test_telegram.py OPT01_Short.py Long02.py
./run_isolated_cmd.sh run_fcb36e71_reviewer_D.log <WORK>/work_fcb36e71_dcx "fcb36e71 code: reviewer d_review.py (harness from b161befa)" $C d_review.py $S $L -v
./run_isolated_cmd.sh run_75b42b94_reviewer_D.log <WORK>/work_75b42b94_dcx "75b42b94 code: reviewer d_review.py (harness from b161befa)" $P75 d_review.py $S $L -v
./run_isolated_cmd.sh run_D_b161befa_reviewer_D.log <WORK>/work_b161befa_dcx "D b161befa: reviewer d_review.py" $D d_review.py $S $L -v
./run_isolated_cmd.sh run_D_b161befa_old_counterex1.log <WORK>/work_D_oldcx "D b161befa: reviewer C-era counterexamples A-I (unchanged script)" $D c_counterex_review.py $S $L -v
./run_isolated_cmd.sh run_D_b161befa_old_counterex2.log <WORK>/work_D_oldcx "D b161befa: reviewer C-era counterexamples J/K/L (unchanged script)" $D c_counterex_review2.py $S $L -v
echo ALLDONE
