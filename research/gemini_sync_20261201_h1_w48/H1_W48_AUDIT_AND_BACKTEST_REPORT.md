# H1-W48（funding-gap v1 / commit `8fd0b2fa`）獨立靜態審查、離線測具與全歷史同口徑回測報告

- **審查角色**：Gemini（接手 77 獨立研究審查與回測對接）
- **目標交付**：分支 `research/h1-w48-funding-gap-v1`，commit `8fd0b2fa1c3e3d4c70b01ede141b4936fe45fe96`（parent = 固定基準 `02716826e82383f71eac4b0b67615e222b491ce6`）
- **研究判定**：**淘汰（不列為後段改善候選，不進入組合接線，`live_approved: false`）**

---

## 1. 原件與資料完整性核對（已查證事實）
- `h1_w48_source_funding_gap_v1.zip`（20,263 B，SHA-256 `e970c0c50c9249e7d33f84e01211cf67b9a0988544dedce8113e8e0394036246`）內 4 檔與倉庫散檔逐位元一致：
  - `h1_open_sim.py`：29,486 B，`7d9646fe444a0f4fd600eabcbbf815c8539fdb85ce2dae2faf672baa9f055af9`
  - `test_h1_open_sim.py`：20,266 B，`782bd18b8ad744c9681b3c04d767eb3835ceeb8485a196518e668cf1cad8711a`
  - `run_audit_sim_frozen.py`：16,475 B，`faff94e5f72cff827f344be802c030e1b0460147c376e92d9cd608925f0c8232`
  - `build_h1.py`：15,702 B，`4680e88300effa0dcb4a0cda070e56b7a58e349cb524e9c987c9fed97c020650`
- `run_audit_sim_frozen.py` 第 10–296 行與 `02716826:research/long_struct_01/code/engine/run_q38_audit_01.py` 第 44–330 行 `diff` 為 **0 差異**。
- `research-data-ex-usdc-286-v1` 解壓 286 檔 NPZ，對照 `ex_usdc_286_npz_manifest_v1.json` **286/286 SHA-256 吻合**。
- 資金費資料庫：`funding_archive_l1_public_v1.sqlite`（829,157 列；`ts_raw == ts_snapped` 686,081、`>` 143,075、`<` 1），缺漏維持未知不補零。

## 2. 靜態審查與離線測具核對
- **核心設計核實**：`h1_w` 鎖死 `48`、`h1_mode` 限定 `baseline / open_h1_off / open_h1_on`；`baseline` 與凍結母體完全等價；D 棒步驟 5 後檢查多單 `age >= 48` 根且 `close_d <= ep`，於 E 棒開盤依 `open_liq → open_sl_gap → h1_fill_e_open` 以 `o * (1 - slip)` 平倉，且 `+jitter`（`ts_r > t30`）資金費不提前至開盤；無前視洩漏。
- **靜態檢出 4 項細節**：
  1. `build_h1.py` 第 2 行硬編碼 `/workspace/pr7_h1_w48/run_audit_sim_frozen.py`。
  2. `test_h1_open_sim.py` 第 91 行比對 `trades_detail`（兩函式皆未回傳此鍵，實為 `[] == []` 空殼斷言）。
  3. `h1_open_sim.py` 第 349 行步驟 4 平倉未同步 `h1_intents.pop(k, None)`（第 213 行會依 `ets/ep/not` 擋掉殘留）。
  4. `cache_v3` NPZ 另含 81,383 筆 `2026-08-26 12:00 UTC`～`2026-11-26 12:00 UTC` 資金費未收錄於公開 DB 的 `ov_raw_ts`；若合併 DB+NPZ 並傳入 `ov_raw_ts`，`open_h1_off` 會因 `ts_unconfirmed` 整根略過 101 根 30m 棒（`open_h1_on` 略過 34 根）。按 `02716826` adapter 口徑僅用 DB `fmap` + `ov_raw_ts` 則跳棒為 `0`。
- **離線測具**：`python3 -m unittest -v research/h1_w48/test_h1_open_sim.py` 得 **Ran 14，12 OK / 2 FAIL**（第 108 行與第 266 行因長持倉跨 3 個 8H 邊界觸發 `known_due_fmap_missing` 致 `h1_result_acceptable=False`，與策略組 `7274101549` 自述一致；合成測試僅驗行為，非獲利證明）。

## 3. 全歷史同口徑回測對照（`2023-01-01T00:00:00Z` ～ `2026-11-26T12:00:00Z`）
全數使用原生 `h1_open_sim.py`（50,000U / 10x、UTC 日界、未接 combo `block_any`／`taipei`／`delay1bar`），`open_h1_off` / `open_h1_on` 均因公開 DB 存在 `known_due_fmap_missing` 而 `h1_result_acceptable=False`（`PRELIMINARY_INCOMPLETE_DATA` 條件診斷）。

| 對照組（DB 資金費＋確認 `ov_raw_ts`，跳棒 = 0） | 模式 | 期末權益 (U) | 全期 CAGR | 全期 MDD | 筆數 / PF | 2026 MTM 變動 (U) | 2026 MDD | H1 出場 | `miss_8h` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 單腿 `Long02` 預設（24 槽、`slip=0.0003`） | `baseline` / `open_h1_off` | 49,459.43 | -0.28% | 9.88% | 384 / 0.976 | +1,118.36 | 4.52% | 0 | 156 |
| 單腿 `Long02` 預設（24 槽、`slip=0.0003`） | `open_h1_on` | 47,681.04 | -1.21% | 7.91% | 390 / 0.885 | -878.18 | 4.91% | 78 | 79 |
| 單腿 `Long02`（12 槽、`slip=0.0005`） | `baseline` / `open_h1_off` | 48,632.28 | -0.71% | 8.33% | 356 / 0.935 | +203.92 | 3.68% | 0 | 129 |
| 單腿 `Long02`（12 槽、`slip=0.0005`） | `open_h1_on` | 48,816.46 | -0.61% | 6.44% | 356 / 0.934 | -720.09 | 4.65% | 66 | 63 |
| 原生雙腿 `Long02+OPT01`（12/12 槽、`slip=0.0005`） | `baseline` / `open_h1_off` | 55,217.52 | +2.58% | 28.72% | 5,001 / 1.015 | -1,776.14 | 28.72% | 0 | 1,282 |
| 原生雙腿 `Long02+OPT01`（12/12 槽、`slip=0.0005`） | `open_h1_on` | 55,401.70 | +2.66% | 29.72% | 5,001 / 1.016 | -2,700.15 | 29.72% | 66 | 1,216 |

- **反事實逐筆拆解（主對照 78 筆 `h1_late_unrl_le0` 出場，合計 `-2,857.48 U`）**：77 筆在 `open_h1_off` 可配對，原結果為 **41 筆 TP / 36 筆 SL**；提前砍單使該 77 筆淨損益由 `-1,847.83 U` 惡化至 `-2,771.09 U`（淨差 `-923.26 U`，其中 2026 單年 `-2,345.04 U`）。
- **結論**：三組對照之 2026 後段 MTM 與 2026 MDD 全數同步惡化，明確淘汰 H1-W48。
