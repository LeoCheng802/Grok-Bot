#!/usr/bin/env python3
"""
R2A Supplement:
1. Run clean apples-to-apples 50,000 USDT capital base (matching OPT01_Short_C3 sim_50k_v3)
   so 4H vs 30m attribution is NOT distorted by 10k margin wipeout.
2. Decompose R1 -> R2A difference cleanly (Pending-Slot Hindsight Bias vs 30m Execution vs Strict-Cross).
3. Test C4_DEFENSIVE_30m_cross & B0_OPT01_Short_30m_cross to compare strict-cross robustness.
"""
import os, json
from r2a_replay_engine import load_full_dataset, run_chronological_replay, R2_OUT

def main():
    symbols, btc_ctx = load_full_dataset()

    runs_50k = [
        ("B0_Combined_C3_4H_50k",       {"include_long02": True,  "include_short": True}, "4h_touch"),
        ("B0_Combined_C3_30m_50k",      {"include_long02": True,  "include_short": True}, "30m_touch"),
        ("B0_OPT01_Short_4H_50k",       {"include_long02": False, "include_short": True}, "4h_touch"),
        ("B0_OPT01_Short_30m_50k",      {"include_long02": False, "include_short": True}, "30m_touch"),
        ("B0_OPT01_Short_30m_cross_50k",{"include_long02": False, "include_short": True}, "30m_cross"),
        ("S1_FundVeto_30m_50k",         {"funding_veto": True, "min_fr": -0.0002}, "30m_touch"),
        ("S5_BTCDual_30m_50k",          {"btc_dual": True}, "30m_touch"),
        ("S3_TimeStop96h_30m_50k",      {"time_stop_h": 96}, "30m_touch"),
        ("C2_MAIN_4H_50k",              {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96}, "4h_touch"),
        ("C2_MAIN_30m_touch_50k",       {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96}, "30m_touch"),
        ("C2_MAIN_30m_cross_50k",       {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96}, "30m_cross"),
        ("C2_MAIN_30m_openSlots_50k",   {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96, "slot_counts_pending": False}, "30m_touch"),
        ("C4_DEFENSIVE_4H_50k",         {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96, "use_rvol": True, "min_rvol": 1.15}, "4h_touch"),
        ("C4_DEFENSIVE_30m_touch_50k",  {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96, "use_rvol": True, "min_rvol": 1.15}, "30m_touch"),
        ("C4_DEFENSIVE_30m_cross_50k",  {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96, "use_rvol": True, "min_rvol": 1.15}, "30m_cross"),
    ]

    out_50k = {}
    print(f"{'Run (50k eq)':<28} | {'N':>4} | {'IS 1x':>7} {'PF':>4} | {'OOS 1x':>7} {'PF':>4} {'MDD$':>6} | {'FWD 1x':>7} {'PF':>4} {'MDD$':>6} | {'ALL 1x':>8} {'ALL 2x':>8} {'MDD$':>6} {'MDD%':>5} {'Dur':>3} | {'Fee1x':>6} {'Slip1x':>6} {'Fund':>6}")
    print("-" * 165)
    for name, cfg, mode in runs_50k:
        summ, _, _, _ = run_chronological_replay(symbols, btc_ctx, cfg, mode=mode, init_eq=50000.0)
        out_50k[name] = summ
        s_is, s_oo, s_fw, s_al = summ["splits"]["IS"], summ["splits"]["OOS"], summ["splits"]["FWD"], summ["splits"]["ALL"]
        print(f"{name:<28} | {s_al['n']:4d} | {s_is['net_1x']:7.0f} {s_is['pf_1x']:4.2f} | {s_oo['net_1x']:7.0f} {s_oo['pf_1x']:4.2f} {s_oo['mtm_mdd_1x_u']:6.0f} | {s_fw['net_1x']:7.0f} {s_fw['pf_1x']:4.2f} {s_fw['mtm_mdd_1x_u']:6.0f} | {s_al['net_1x']:8.0f} {s_al['net_2x']:8.0f} {s_al['mtm_mdd_1x_u']:6.0f} {s_al['mtm_mdd_1x_pct']:5.1f} {s_al['mtm_mdd_dur_d']:3d} | {s_al['fee_1x']:6.0f} {s_al['slip_1x']:6.0f} {s_al['fund']:6.0f}")

    with open(os.path.join(R2_OUT, "r2a_50k_attribution.json"), "w") as f:
        json.dump(out_50k, f, indent=2)
    print("\nSaved 50k attribution to", os.path.join(R2_OUT, "r2a_50k_attribution.json"))

if __name__ == "__main__":
    main()
