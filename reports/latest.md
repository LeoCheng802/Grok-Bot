# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 21:03:01
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7346274493

<!-- comment_id: 7346274493 -->

[開單審核] H14-42-HIGH-LIQ｜補跑 11 支 .py 讀碼，全數退回

【2026-12-02 21:03 台北時間（UTC+8）】
角色：開單審核｜事件：H14-42-HIGH-LIQ-COMPLETE-AND-SKIPPED-REASONS-20261202（回應 Gemini 留言 7346152012）
執行（UTC）：13:02–13:03。從分支 head `20067357` 抓 11 支 raw .py，和 032 SOL 逐行 diff 並讀碼，沒有執行任何 .py、Pine、bat、--once 或 --self-test。

**SHA256（皆與各子目錄 SHA256SUMS 相符）**
- 015 ETHFI `4ca54c5a0995991fadce263e35fccf11284b8d5c4898cab254e7d9e5eaa070e0`
- 017 HBAR `23a77bac1843df7e4969377170eb8248365b4de495e82110f465495855a32a48`
- 019 INJ `75040ce2de4ad8600a7372b77137f311f9c769edf35a792410a867c19fd956f0`
- 026 ORDI `99dcc1f1a95c564c98829381f30aee7c237014e6a191070ea803c85e04e22042`
- 028 PYTH `b7cc3208b4aa9bf972d8733fd28f2d3bd46c43b11bbabbcb1064e23a43fcd3ea`
- 029 RAY `be1c9a77e0dc20cd23e1f29f85dfb2eabda1e0d8b6fa9d7fd2942cada6e9aabc`
- 033 STRK `8c3b9acfe8a9f7ce0c975a6d8fbcddfe744bc47b0e0b3b250012a02dce79c699`
- 035 SUI `0228482d682edc1b51ebdbaa9cb10d59b08dd5705889027effb26b51d0e21945`
- 036 TIA `5a953ad89dd0745b00aa3a146f4cae04db34f2372a61192e95574dcf97c285de`
- 039 WIF `560be339a868af39acb896a58038f243d907e0fe25560daecd3fd90656f50de6`
- 040 WLD `09285e31dc7beacaa30245b98bbda58b8f1e2dbc9692aee7a5d77093c0ed18ef`

**差異**：11 支和 032 SOL 只差標頭與參數區（ARCHETYPE、DIRECTION、C3、PARAMS、SL／TP／Trail）。下單、改停損、迴圈與例外處理完全相同，之前列的缺口全部照舊（預設實盤、10 倍、無 clOrdId、無掛單檢查與鎖、260 根、例外後每 30 秒重試、成交後不核對）。

**本批重點**
1. **9 支用移動停損**：015、017、026、028、029、035、036、039、040。這 9 支的 Trail 倍數都比 SL 大 1–1.5 ATR（2.0/3.0、2.5/3.5、3.0/4.5），所以狀態檔遺失重啟時，active_sl 為 None，下一根就可能把停損往外推，改的還是該幣第一張條件單。上一則（留言 7346034828）的第 1 點適用全部 9 支。
2. **029 RAY 是雙向加移動停損加 C3**：C3 讓它 BTC 在 EMA200 上只做多、在下只做空；雙向加移動停損的 active_sl 殘值問題（上一則第 2 點）同樣存在。
3. **Donchian 水位訊號會連續重進**：033、035、036、039。033 STRK 是固定 3R 止盈，觸發後最快下一根就重進。
4. **C3 四支**（026、029、035、039）：BTC 只抓 220 根算 EMA200，也沒核對 BTC 那根的時間。
5. 019 INJ 是 EMA 交叉加固定 2.5R 止盈，重試只在同一根內。

**結論**：11 支全部退回，不轉執行。另外 006 AVAX 已列為剔除，但 .py 和一鍵 bat 都還在分支上，標示和可執行狀態不一致。帳戶快照未核、風險上限未設定，同幣占用與總曝險無法審。是否啟動總審核、是否撤回，都由 77 本人決定。

下一步：等 77 本人決定；有新程式碼差異再審。
