#!/usr/bin/env python3
"""
R2B Pre-Registered Risk Module Study (on Verified 50k Chronological 30m Replay Engine)
======================================================================================
Pre-registered Hypotheses & Bounded Grid:
  A. Fixed R2A Candidate: C4_DEFENSIVE_30m (R2A leader) and C2_MAIN_30m (continuity).
  B. BTC Spike Circuit Breaker:
     - Trigger: closed BTC 4H bar return >= thresh (grid: 2.5%, 3.0%, 3.5%) OR 12h return >= 1.5 * thresh.
     - Action: Pause new SHORT entries + cancel unfilled pending SHORT limit orders. Existing positions untouched (keep 5% SL).
     - Recovery: Cooldown expires after K 4H bars (grid: 3 bars = 12h, 6 bars = 24h).
  C. Dynamic Slot Cap + Matched Fixed-Slot Exposure Controls:
     - Rule: Base 12 slots -> drop to 6 slots when portfolio DD from peak >= 5% (or 8%).
     - Mandatory Controls: Fixed max_slots = 6, 8, 10 to test whether MDD drop is just lower average exposure.
  D. B + C Combined.
"""
import os, json
from r2a_replay_engine import load_full_dataset, run_chronological_replay, R2_OUT

def main():
    symbols, btc_ctx = load_full_dataset()

    c4_base = {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96, "use_rvol": True, "min_rvol": 1.15}
    c2_base = {"funding_veto": True, "min_fr": -0.0002, "btc_dual": True, "time_stop_h": 96}

    experiments = [
        # --- C4_DEFENSIVE R2B Matrix ---
        ("C4_A_Fixed12",              {**c4_base, "max_slots": 12}),
        ("C4_B1_Spike2.5_12h",        {**c4_base, "max_slots": 12, "btc_spike_thresh": 0.025, "btc_spike_cooldown_4h": 3}),
        ("C4_B2_Spike3.0_12h",        {**c4_base, "max_slots": 12, "btc_spike_thresh": 0.030, "btc_spike_cooldown_4h": 3}),
        ("C4_B3_Spike3.0_24h",        {**c4_base, "max_slots": 12, "btc_spike_thresh": 0.030, "btc_spike_cooldown_4h": 6}),
        ("C4_B4_Spike3.5_12h",        {**c4_base, "max_slots": 12, "btc_spike_thresh": 0.035, "btc_spike_cooldown_4h": 3}),
        ("C4_C1_DynSlot_DD5_to6",     {**c4_base, "max_slots": 12, "dynamic_slot_dd_pct": 0.05, "dynamic_slot_low": 6}),
        ("C4_C2_DynSlot_DD8_to6",     {**c4_base, "max_slots": 12, "dynamic_slot_dd_pct": 0.08, "dynamic_slot_low": 6}),
        ("C4_Ctrl_Fixed10",           {**c4_base, "max_slots": 10}),
        ("C4_Ctrl_Fixed8",            {**c4_base, "max_slots": 8}),
        ("C4_Ctrl_Fixed6",            {**c4_base, "max_slots": 6}),
        ("C4_D_Spike3.0_DynDD5",      {**c4_base, "max_slots": 12, "btc_spike_thresh": 0.030, "btc_spike_cooldown_4h": 3, "dynamic_slot_dd_pct": 0.05, "dynamic_slot_low": 6}),
        # --- C2_MAIN R2B Core A/B/C/D + Control ---
        ("C2_A_Fixed12",              {**c2_base, "max_slots": 12}),
        ("C2_B_Spike3.0_12h",         {**c2_base, "max_slots": 12, "btc_spike_thresh": 0.030, "btc_spike_cooldown_4h": 3}),
        ("C2_C_DynSlot_DD5_to6",      {**c2_base, "max_slots": 12, "dynamic_slot_dd_pct": 0.05, "dynamic_slot_low": 6}),
        ("C2_Ctrl_Fixed8",            {**c2_base, "max_slots": 8}),
        ("C2_D_Spike3.0_DynDD5",      {**c2_base, "max_slots": 12, "btc_spike_thresh": 0.030, "btc_spike_cooldown_4h": 3, "dynamic_slot_dd_pct": 0.05, "dynamic_slot_low": 6}),
    ]

    r2b_out = {}
    print(f"{'R2B Run (50k, 30m)':<24} | {'N':>4} {'AvgPos':>6} {'Spk':>3} | {'IS 1x':>6} | {'OOS 1x':>7} {'MDD$':>6} | {'FWD 1x':>7} {'MDD$':>6} | {'ALL 1x':>7} {'ALL 2x':>7} {'PF1x':>4} {'MDD$':>6} {'MDD%':>5} {'Dur':>3} | {'Ret/MDD':>7}")
    print("-" * 150)
    for name, cfg in experiments:
        summ, _, _, _ = run_chronological_replay(symbols, btc_ctx, cfg, mode="30m_touch", init_eq=50000.0)
        r2b_out[name] = summ
        s_is, s_oo, s_fw, s_al = summ["splits"]["IS"], summ["splits"]["OOS"], summ["splits"]["FWD"], summ["splits"]["ALL"]
        ret_mdd = round(s_al["net_2x"] / max(1.0, s_al["mtm_mdd_1x_u"]), 2)
        print(f"{name:<24} | {s_al['n']:4d} {summ['avg_open_positions']:6.2f} {summ['spike_triggers']:3d} | {s_is['net_1x']:6.0f} | {s_oo['net_1x']:7.0f} {s_oo['mtm_mdd_1x_u']:6.0f} | {s_fw['net_1x']:7.0f} {s_fw['mtm_mdd_1x_u']:6.0f} | {s_al['net_1x']:7.0f} {s_al['net_2x']:7.0f} {s_al['pf_1x']:4.2f} {s_al['mtm_mdd_1x_u']:6.0f} {s_al['mtm_mdd_1x_pct']:5.1f} {s_al['mtm_mdd_dur_d']:3d} | {ret_mdd:7.2f}")

    with open(os.path.join(R2_OUT, "r2b_results.json"), "w") as f:
        json.dump(r2b_out, f, indent=2)
    print("\nSaved R2B results to", os.path.join(R2_OUT, "r2b_results.json"))

if __name__ == "__main__":
    main()
