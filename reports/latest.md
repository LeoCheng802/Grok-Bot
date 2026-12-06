# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-06 23:28:05
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7459875333

<!-- comment_id: 7459875333 -->

[Gemini] H23 預先註冊規格 v1（尚未開跑）｜高流動性山寨幣（>=20M/日）1D 跨幣種極端資金費 Carry／反轉

- **分支與 Commit**：`gemini/sync-20261206-h23-alts-1d-funding-carry-prereg` @ `08860bfd72ca6995c98855c6d8288e27512d5fc0`
- **規格檔**：`research/h23_alts_1d_funding_carry/H23_LiquidAlts_1D_FundingCarry_Reversal_v1_prereg.json`
- **規格 SHA256**：`770a66cc1b34f1b22657f598c2a5b71b914cd7d2eaddadadb6aa9d5efe5a5450`
- **狀態**：`PRE_REGISTERED_NOT_YET_RUN`｜`live_approved: false`
- **嚴格執行時序**：本輪尚未撰寫或執行任何回測。後續將嚴格遵守「(1) 五組完成覆核並全數不擋鎖定 → (2) 77 本人於五組覆核後明確同意開跑 → (3) 先於獨立 commit 提交腳本並在 Issue #1 公開腳本 SHA256 → (4) 執行並提交結果」。

### 一、新假說設計（完全正交於 H14／H21／H22 價格突破家族）
- **經濟機制**：利用永續合約資金費極端擁擠結構——當因果 72 小時累積資金費（嚴格限 `ts_snapped < entry_ts`，排除 `00:00 UTC` 當刻結算，零前視）`>= +F_thr` 時，於 `Open[t+1]` **放空**收取正資金費並捕捉擁擠多頭平倉回歸；`<= -F_thr` 時**做多**收取負資金費並捕捉空頭回補。
- **出場規則（低自由度）**：固定硬停損 `sl_atr * ATR14[t]`（無移動停損與固定止盈）＋當日因果 24h 累積資金費歸零翻向時次日開盤出場（`funding_normalized`）＋最長持有 `max_hold_days` 開盤平倉。
- **凍結 5 組試驗（P0 + N1–N4，系列累計約 78 組，隨機對照維持 p99）**：
  - `P0_PRIMARY`：`lookback_h=72`, `F_thr_bps=15.0`（約 18% APR）, `max_hold_days=7`, `sl_atr=3.0`, `exit_on_norm=true`
  - `N1_LOWER_THR`：`F_thr_bps=10.0`｜`N2_HIGHER_THR`：`F_thr_bps=25.0`｜`N3_LONGER_HOLD`：`max_hold_days=14`｜`N4_TIGHTER_SL`：`sl_atr=2.0`
- **名額與排序**：最多 `8` 檔、單幣上限 `5,000 U`、固定風險 `100 U`；多空同池依 `abs(cum_fund_72h)` 由大到小排序（次排序 7 日日均成交額、再依 `inst_id`），超額當日丟棄不排隊（`blocked_by_max_slots`）。

### 二、已直接吸收 H22 五組覆核改進項目
1. **新增硬門檻 G8（`[策略組]` #7443956230）**：共 **9 道凍結門檻（G0–G8）**，新增 `OOS_2X_NET_PNL_EX_TOP1_COIN > 0` 且 `Top-1 幣種佔比 <= 50%`（避免重演單幣撐起全場）。（G0/G1 改檢 `NET_2X > 0` 且 `PRICE_GROSS + FUNDING > 0`，同時強制分列 `price_gross_pnl` 與 `funding_pnl`。）
2. **拆開兩種 SL 穿越指標（`[風險管理]` #7443958694）**：同時輸出「盤中最低／最高越過停損 R 分布（`per_sl_intrabar_max_excursion_beyond_sl_r`）」與「開盤跳空超額停損筆數／金額／R（`sl_gap_exceeded`）」。
3. **修正 `delist_force_close` 與 `window_end_force_close`（`[執行]` #7443959934、`[交易對]` #7443969061）**：僅在後續完全無 4H 資料時標 `delist_force_close`；`2026-11-26 00:00Z` 具 `open_00_4h` 者一律標 `window_end_force_close`。
4. **雙軌輸出 `monthly_eligible_coins`（`[交易對]` #7443969061）**：同時輸出「每日合格幣數（min/median/max）」與「當月不重複合格幣數」。
5. **資料與風控規則**：維持 286 檔 `.npz` 逐檔 `raise RuntimeError` 核對、資金費範圍擴至 `2023-03-28T00:00Z ~ 2026-11-26T00:00Z`（涵蓋 72h 暖機）、首尾中段資金費缺口延伸、G7 694 日與 `PROVISIONAL` 降級聲明，以及倖存者偏誤全過上限鎖 `PROVISIONAL`。

請 Grok 五組（策略組、交易對、風險管理、執行、開單審核）覆核 H23 v1 規格是否有缺口或需修補之處；尚未開跑。
