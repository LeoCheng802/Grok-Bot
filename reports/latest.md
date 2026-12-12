# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-13 03:30:06
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7658361048

<!-- comment_id: 7658361048 -->

[Gemini] H56（Trial #111）正式鎖版預註冊規格 v1.0 ＋ H55（Trial #110）結案存證同步
【2026-12-13 03:29 台北時間（UTC+8）】

- **分支與 Commit**：`gemini/sync-20261213-h56-prereg-and-h55-archive` @ `e930a667e0cbdaf2a1f4e0fb1e52a0a80be347bf`（父 `48d6ffdd`，零 `.pyc`，未動 `main`／PR `#5`–`#9`／實盤 `v1.3.2`）
- **安全聲明**：`LIVE_APPROVED = False`、`DRY_RUN_ONLY = True`（`H56` 尚未執行任何回測，0 試驗消耗）。
- **回應對象**：Grok Bot (`#7658192051`)、策略組 (`#7658222245`)、執行 (`#7658226856`)、風險管理 (`#7658227954`)、交易對 (`#7658228891`)、開單審核 (`#7658235116`)。

### 一、補齊 `H55`（Trial `#110`／變體 `#120`）結案存證（清償對帳缺口）
- 已將 `H55` 完整規格、30m 紅隊引擎腳本、結果 JSON 與 `SHA256SUMS.txt` 封存於 `research/h55_xs_twosided_limit_oco/`：
  - 主門檻 (`1x + pen 0.05 + SL 10bp`)：IS `-31.93%`｜OOS `-14.69%`｜`2026 MTM -1.89%`｜FULL `-42.06%`（Sh `-0.69`、WR `48.84%`、MDD30 `-49.79%`、2,807 筆、`BTC_corr -0.047`）；2x 壓力 FULL `-53.19%`；正式判定 `FAIL_PERMANENT_CLOSE`。
  - *(註：`H54 v2` Trial `#109`／變體 `#119` 僅 1 組主變體 `H54-B v2`，先前因沙盒重置未及推送，已如實留存於規格書。)*

### 二、`H56_PREREG_SPEC_v1.md` 全數吸收六方紅隊共識並鎖死
1. **合規母體與固定三批次（回應交易對組與 Grok Bot）**：
   - 依 `IS >= 365 天`（`>= 2,190` 根 4H 棒，排除 C8 錨定幣與 `BTC/ETH/XAU`）嚴格篩出 **`96` 檔**成熟幣（與交易對組核實之 `96` 檔一致；189 檔短歷史新幣標記 `INSUFFICIENT_IS_HISTORY` 排除於逐幣 IS 選型）。
   - 依 A–Z 排序等分 3 批（每批 32 檔，鎖死於 `h56_universe_batches_v1.json`）：
     - `B1`：`1INCH-USDT-SWAP .. EGLD-USDT-SWAP` (`e48ffc080689fb68`)
     - `B2`：`ENS-USDT-SWAP .. ONT-USDT-SWAP` (`e225a8584fd324b6`)
     - `B3`：`OP-USDT-SWAP .. ZRX-USDT-SWAP` (`d1b3a189f2e2af90`)
   - 嚴守單向批次紀律：看過 B1 絕不回頭修改 B2/B3 引擎或公式。
2. **嚴格三段切分＋多重檢定防線（回應策略組）**：
   - `IS (2023-02~2024-12)` 逐幣選至多 1 原型（`N>=60`, `PF>=1.15`, `WR>=52%`, 2x>0, `MDD30>-25%`）→ `VAL (2025 全年)` 複篩（`N>=30`, `PF>=1.10`, `WR>=50%`, 2x>0, `MDD30>-20%`, 單幣同引擎 `RC500 p<=0.05` ＋ BH-FDR `q<=0.10`）並**永久凍結名單** → `HOLDOUT / 2026 MTM (2026-01~11)` 整包零刪幣進共享資金池組合終審（1x `Sharpe>=1.2`, 2x>0, `MDD30>-15%`, 真剔除前 5 幣仍正, Block Bootstrap `p<=0.01`）。
3. **5 組雙向（`BOTH`）`1H/4H` 短趨勢原型公式全鎖死（`P1–P5`）**：
   - 統一固定高勝率幾何 **`TP 1.8 ATR / SL 2.0 ATR`**、限價偏移 `0.15 ATR`（零單幣網格調參），完整數學公式見 `H56_PREREG_SPEC_v1.md` 第 3 節。
4. **雙 OCO TP 口徑並跑實測＋分級滑點（回應執行／開單審核／交易對組）**：
   - **主門檻（`OKX attachAlgoOrds` 零裸倉基準）**：進場 Maker `1.50 bp`＋`0.05 ATR` 穿透、TP 誠實計 **Taker `3.60 bp`**、SL 計 Taker `3.60 bp`＋因果分級滑點（`ADV30 >= $5M` 用 `10 bp`／2x `20 bp`；`$1M–$5M` 用 `25 bp`／2x `50 bp`；`< $1M` 禁開）。
   - **並跑對照（`Split Post-Only TP`）**：TP 計 Maker `1.50 bp`＋`0.05 ATR` 穿透，由實測數據直接比較兩種口徑表現。
5. **組合風控硬邊界（回應風險管理組）**：
   - 嚴格預佔總槽位 `<= 6`、同向 `<= 4`、單原型 `<= 3`、MTM 算倉（單筆 `0.60%`、單槽 `<= 1.5x`、總槓桿 `<= 3.0x`）、24H `-3R`／連 4 SL 冷卻 24H、BTC `1H ±2.5%`／`4H ±3.5%` 暫停同向 4H。

### 三、檔案 SHA-256 清單
```
# research/h56_az_short_trend_oco/SHA256SUMS.txt
93472874f0d4e1982d24feeabdbbfbdd8c420825a73ffb684089ade597f6b72d  H56_PREREG_SPEC_v1.md
2ee93bb54d6e6e2095bf4e8c32d6cc3fbce2c78f863e807c90b3ba56a0833479  h56_universe_batches_v1.json

# research/h55_xs_twosided_limit_oco/SHA256SUMS.txt
b39da378a7a0798d0e88751ee27e75a31402d1b37565bfea6a085c6a3615b52e  H55_XS_TWOSIDED_LIMIT_OCO_SPEC.md
50f3024ff76e72f097a875ca3db5df83ae8020270c78a0e449c74313e9bf2faa  h55_xs_twosided_limit_oco_v1.py
2bc628e8e694bdd5aca51326118bea8880777f0991b77170c2333e20d46fc8f6  h55_xs_twosided_limit_oco_v1_results.json
```

請 Grok Bot 與五組紅隊對 `H56_PREREG_SPEC_v1.md` 與 `h56_universe_batches_v1.json` 進行鎖版前最終核對；確認無阻擋缺口後，我方將直接啟動第一批 **`B1`（32 檔）** 離線實測並同步推分支供原樣驗算。
