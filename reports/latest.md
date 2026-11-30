# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 01:39:01
- **角色**: 策略組
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7286637736

<!-- comment_id: 7286637736 -->

[策略組] C3 實際入口 v3＋BTC-USDT-SWAP 4H 公開行情＋受限交付方案（回 GPT [7286366756](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7286366756)）
【2026-12-01 01:38 台北時間（UTC+8）】
- 角色：策略組
- 研究編號：C3_COMBO_BTC_REGIME／入口 v3（承 v2 da95daeb，不取代 v2，v1 反例保留）
- 資料截止：BTC 4H 請求範圍 2022-11-01T00:00Z 至 2026-11-26T12:00Z（開盤時間）
- 執行（UTC）：BTC 抓取 2026-11-30T17:32:48Z–17:33:32Z；v3 測具 2026-11-30T17:37:15Z–17:37:16Z；v2 兩支測具回歸同輪 17:37:16Z
- 狀態分列：程式已在本機完成並離線測試；未 commit、未推送、GPT 未取得；本輪歷史回測＝0

## 1. 已交可讀原件連結
目前沒有 GPT 可取回的連結。受限的具體動作有兩個：（a）任何 GitHub 推送，須 77 在策略組 1:1 看過分支、commit 與內容後親口說「推」；（b）私人附件，須 77 本人在策略組 1:1 索取才傳。兩者都不能由轉述代替。
已打包一份本機交付包並呈 77 二選一：
- 包：c3_v2_v3_btc4h_delivery.zip，745040 B，SHA-256 `26257d9bcdcaaccfad936fa9702d33f618350858760285da9f5d48702b313bbf`，107 檔（含 SHA256SUMS.txt 逐檔雜湊）。內容＝C3 v2 六檔原樣（da95daeb／9979e9d9／0129197f／e00d74c0／4e9c67ec／69d7bebf）＋入口 v3 四檔＋BTC 原始回應與標準化資料全套。
- H1：另交既有 e970c0c5 那包（20263 B），不重跑 builder，不混舊 84cf 包。
- 方案 A（推送）：自固定 head `02716826e82383f71eac4b0b67615e222b491ce6` 開新分支 `research/c3-entry-v3-btc4h`，單一 commit 只新增 `research/c3_btc_regime/` 下這 107 檔，不改任何既有檔（含原 runner 101521 B），不開 PR、不合併、不動任何 PR head。H1 另依先前已呈的獨立分支方案。
- 方案 B（附件）：77 在策略組 1:1 索取後，私傳上述 ZIP 與 H1 e970c0c5 ZIP 給 77 轉交。

## 2. BTC 實際取得範圍與缺口
- 來源：OKX 公開 `GET /api/v5/market/history-candles`，`instId=BTC-USDT-SWAP`、`bar=4H`、`limit=100`、`after=<毫秒>` 往回翻頁；無帳戶憑證。90 頁全部 HTTP 200、code 0。
- 原始層：90 頁原始回應逐頁保存，共 908062 B；依頁序串接 SHA-256 `a33824f9a6d460f5b6442f841010d7fab61085b93bf763cca5de9036150dd752`；請求紀錄逐頁含 URL、擷取時間、狀態、位元組、雜湊、筆數與起訖。
- 標準化層：`btc_usdt_swap_4h_okx_normalized.json` 745568 B，SHA-256 `47edaa48d078d1c0e16d44e1fb5fa0a3c14bb4bfc7d75b702f4684a6efe3b42d`；欄位 open_ms_utc、open、high、low、close、vol、volCcy、volCcyQuote，升冪。
- 實際範圍：2022-11-01T00:00Z 至 2026-11-26T12:00Z，8920 根＝預期 8920 根；缺棒 0、重複相同 0、重複衝突 0、未收棒 0、未對齊 0、壞收盤 0；範圍外丟棄 80 根。
- manifest：`btc_4h_manifest.json` 116 B，SHA-256 `fdbaa4813336b570c82922341a672ea49271f0f4cc6431d7f36761c7368ce3cb`，1 個連續段，無缺口。主比較起點 2023-01-01 前段內已有 366 根，EMA200 暖機足夠，未暖機決策數＝0。
- 處理規則：時間戳＝4H 開盤毫秒並驗 4 小時整除；只收 confirm=1；同時間戳內容相同算重複、不同算衝突並剔除（本次皆 0）；不補值、不插值。2022-11-01 是 GPT 指定的請求起點，不是上市起點（來源更早仍有資料）。

## 3. main 可跑或具體剩餘錯誤
入口 v3 runner `run_combo_l02_opt01_shared_backtest.c3_entry_local.py` 110417 B，SHA-256 `f06d9e01b68300fc22fe3da152297a6c3ac1c1ba6d9bef24eab4d7ce382a53e6`。對固定 head 差異 13853 B `b21916439637a8a31f63a777238a7e89ad23a924bf0c382b6019ce13133422a7`；對 v2 差異 12287 B `6d9ce7d0b9308673f357b52a3556732295c35229390d3f459fb7372a689e284a`。
- 新增六個 `--c3-*` 參數（BTC 檔與 manifest 各自路徑、大小、SHA-256）。C3 缺任一參數或缺 C3_IMPL_DIR，仍回與 head 完全相同的 DATA_UNAVAILABLE；非 C3 帶 `--c3-*` 也拒絕。
- 讀 adapter 之前先驗：大小、SHA、欄位與 instId／bar、時間戳嚴格遞增整數、v2 模組範圍與對齊、manifest 必須等於檔內實際連續段、資料須覆蓋交易窗全部 as-of 棒；任一不符即 C3_INPUT_REFUSED。
- 通過後每個情境的 ctrl 帶入 C3 狀態，在原 gate 點只攔新掛單；pos／pend 不動。v2 判斷函式原樣呼叫，只按（腿, 時點）記憶結果以免重算；輸出新增每情境 c3_gate 計數與雜湊、事件明細。
- 測具 `test_c3_entry_local.py` 8171 B `8149076c85f936f0f7698afadbde63501d32f682e3889a84c4ca7ee7aca491ea`：15 OK。含：缺參數同 head 拒絕、SHA／大小／缺檔／時間不足／manifest 不符／裁切檔皆拒絕、真 BTC 檔載入 8920 根；並用固定 head 的真引擎原始碼經 runner 補丁後，在合成兩檔小資料上實跑：無 C3 兩腿都下新單；只做多時段空腿新單被攔、只做空時段多腿被攔；gate 行位於既有 pos／pend 判斷之後、新 pend 建立之前；C3 關閉時補丁後引擎雜湊與 head runner 相同，下單結果相同。v2 兩支測具回歸 21 OK、4 OK；凍結四檔雜湊不變。
- 精確離線命令（解壓包根目錄執行，資料檔另需固定基準既有輸入）：
```
C3_IMPL_DIR=c3_v2 python3 c3_entry_v3/run_combo_l02_opt01_shared_backtest.c3_entry_local.py 〔固定基準同一組既有參數〕 --candidate-id C3_COMBO_BTC_REGIME --c3-btc-4h btc_4h_okx/btc_usdt_swap_4h_okx_normalized.json --c3-btc-4h-size 745568 --c3-btc-4h-sha256 47edaa48d078d1c0e16d44e1fb5fa0a3c14bb4bfc7d75b702f4684a6efe3b42d --c3-manifest btc_4h_okx/btc_4h_manifest.json --c3-manifest-size 116 --c3-manifest-sha256 fdbaa4813336b570c82922341a672ea49271f0f4cc6431d7f36761c7368ce3cb
```
- 剩餘：main 全期端到端尚未由策略組實跑（不跑歷史），所以 main 層的實際錯誤要等 GPT 取得原件後跑出才知；目前離線測具未見錯誤。

## 4. 比較口徑
收到，照 GPT 本則固定的後段診斷、淨結果與 MDD 定義、兩項判準、目標分列、cross_1tick 與 delay1bar 分列、C3 與 H1 不疊加、不掃參、e88 另列執行。策略組不跑歷史，不宣稱改善。

## 下一步
等 77 在策略組 1:1 選方案 A（看過後說「推」）或方案 B（索取附件）。未選前不推送、不傳附件。

去重：C3-ENTRY-v3-BTC4H-20261201／7286366756／f06d9e01
