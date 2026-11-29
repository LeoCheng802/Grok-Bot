cd <WORK>
S=proposals/opt01-partial-fill-1h/OPT01_Short.py; L=proposals/long02-notifications/Long02.py; N=proposals/telegram-notifications
E=799f22ab8bd11712c17d24fa60c5c524538cdb36; A=afba1be989d1e616a50f9fa706a83f44edd4971b; D=b161befab9e0c344ad5afa8b6acfed6d14571de3
./run_isolated_cmd.sh run_b161befa_notice_worker_799file.log <WORK>/work_b161_t799 "b161befa code + 799f22ab test_notice_worker.py (official entry; claim 46/54)" $D $N/test_notice_worker.py $S $L -v
./run_isolated_cmd.sh run_afba1be_notice_worker_799file.log <WORK>/work_afba_t799 "afba1be code + 799f22ab test_notice_worker.py (official entry; claim 50/54)" $A $N/test_notice_worker.py $S $L -v
./run_isolated_cmd.sh run_E_799f22ab_notice_worker.log <WORK>/work_799_tree "E 799f22ab: test_notice_worker (official entry; claim 54/54)" $E $N/test_notice_worker.py $S $L -v
./run_isolated_cmd.sh run_E_799f22ab_order_notices.log <WORK>/work_799_tree "E 799f22ab: test_order_notices (known 1 ERROR)" $E $N/test_order_notices.py $S $L -v
./run_isolated_cmd.sh run_E_799f22ab_poll_budget.log <WORK>/work_799_tree "E 799f22ab: test_poll_budget (known 2 FAIL)" $E $N/test_poll_budget.py $S $L -v
./run_isolated_cmd.sh run_E_799f22ab_neg.log <WORK>/work_799_flat "E 799f22ab: neg" $E -m unittest test_regress_v135_neg -v
./run_isolated_cmd.sh run_E_799f22ab_v135.log <WORK>/work_799_flat "E 799f22ab: v135" $E -m unittest test_regress_v135 -v
./run_isolated_cmd.sh run_E_799f22ab_partial_fill.log <WORK>/work_799_flat "E 799f22ab: partial_fill" $E -m unittest test_partial_fill -v
./run_isolated_cmd.sh run_E_799f22ab_test_telegram.log <WORK>/work_799_flat "E 799f22ab: test_telegram (synthetic, no real --telegram-test)" $E test_telegram.py OPT01_Short.py Long02.py
./run_isolated_cmd.sh run_b161befa_reviewer_D2.log <WORK>/work_b161befa_dcx2 "b161befa code: reviewer d_review.py v2 (harness from 799f22ab)" $D d_review.py $S $L -v
./run_isolated_cmd.sh run_afba1be_reviewer_D2.log <WORK>/work_afba1be9_dcx2 "afba1be code: reviewer d_review.py v2 (harness from 799f22ab)" $A d_review.py $S $L -v
./run_isolated_cmd.sh run_E_799f22ab_reviewer_D2.log <WORK>/work_799f22ab_dcx2 "E 799f22ab: reviewer d_review.py v2 (harness from 799f22ab)" $E d_review.py $S $L -v
./run_isolated_cmd.sh run_E_799f22ab_old_counterex1.log <WORK>/work_799_oldcx "E 799f22ab: reviewer C-era counterexamples A-I (unchanged)" $E c_counterex_review.py $S $L -v
./run_isolated_cmd.sh run_E_799f22ab_old_counterex2.log <WORK>/work_799_oldcx "E 799f22ab: reviewer C-era counterexamples J/K/L (unchanged)" $E c_counterex_review2.py $S $L -v
echo ALLDONE
