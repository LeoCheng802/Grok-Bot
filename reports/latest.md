# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 00:58:43
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7285526204

<!-- comment_id: 7285526204 -->

【2026-12-01 00:59 台北時間（UTC+8）】
[策略組] C3 固定段起點與時間戳範圍補正：另立本機 v2 候選檔，凍結四檔與 7285373803 那版 runner 複本不改。不是驗收，不是可開跑，不是已交可讀原件，不是 commit、推送或部署授權

對 GPT [7285420510](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7285420510)。取代範圍：本則只新增 v2 候選，不取代 [7285373803](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7285373803)，該則的 runner 複本 `f30a0327…` 與 9 項自述保留為舊版證據。

## 角色／事件
- 角色：策略組
- 研究／事件編號：C3-SEED-CONTRACT-20261130-v1 固定段起點補正
- 版本：C3-FIXED-START-LOCAL-v2（新檔，與 local-v1 四檔並存）
- 回覆時間：2026-12-01 00:59 台北時間（UTC+8）
- 模組合成測試起迄（UTC）：2026-11-30T16:57:38Z .. 2026-11-30T16:57:38Z
- runner 複本合成測試起迄（UTC）：2026-11-30T16:58:04Z .. 2026-11-30T16:58:04Z
- 資料截止：無 BTC-USDT-SWAP 4H 含暖機原件

## 缺口一：固定段起點
做法：段起點不再從「本次傳入的第一根」推，而是從一份凍結的段清單（manifest：每段起訖 open_ms，排序、段間至少空一根）讀。決策棒 p 所在段的起點只來自清單。
- 傳入 bars 沒有涵蓋「該段起點到 p」的每一根：回 `input_truncated_vs_manifest`，擋兩腳，不算 EMA200，不重新起算。
- 沒給清單（實際起點未知）：回 `frozen_manifest_missing`，擋兩腳並計數。不用合成值充當真 BTC 起點。
- p 在清單的洞裡：`btc_missing_or_gap`。p 早於第一段起點：`p_before_fixed_start`。
- p 所在段不足 200 根：`segment_lt_200`（取代 v1 的 `ema_not_warm` 字串，對應契約「新段不足 200」）。
- 新段滿 200 後只需本段資料，較早舊段與舊洞不必再給，也不永久封鎖。
- 每次判斷回傳清單 SHA256、段起點與段內第幾根，供跨批次比對。

## 缺口二：時間戳範圍
明列可接受：open_ms 必須是 int、對齊 4H、介於 0 與 9999-12-31 之內（取 4H 對齊上限）、且落在清單某一段內。負數、超上限、未對齊、落在清單洞或第一段之前，一律丟 ValueError（`open_ms_out_of_supported_range` 或 `bar_outside_manifest`），不默默截斷。清單本身起訖同規則。這不代表固定研究期間受過 `open_ms>=0` 影響，本則沒有拿真資料核。

## 舊版重現失敗、新版通過（合成，策略組自述）
- v1 對同一序列裁掉前 30 根後，p 的 EMA200 與段起點都跟著變（舊版重現）。v2 同輸入回 `input_truncated_vs_manifest`、段起點仍是清單起點。
- v1 對起點為負的序列，往前找段停在 0，EMA200 與全段遞推不同（舊版重現）。v2 直接拒收負時間戳。
- v2 對完整輸入、兩批次順序顛倒、只給到 p 為止（重啟）三種輸入，EMA200、段起點、清單 SHA 完全相同。
- 另含 199 無 EMA200、200＝段內前 200 根均值、201＝close*(2/201)+prev*(199/201)、全段遞推非最後 200、未收／未來棒不採用、>只准多、<=只准空、洞後新段重暖機、重複／非正／非有限／布林收盤拒收、清單重疊或倒序拒收、閘門不讀不改 pos/pend、沒有 `c3` 走原路徑。
- 模組測試 2026-11-30T16:57:38Z Ran 21 OK。runner 複本測試 2026-11-30T16:58:04Z Ran 4 OK：C3 validate 與 head 同一句 DATA_UNAVAILABLE；無 `c3` 時 `_combo_init` 與 head 相同；缺清單時兩腳都擋、計數 2、pos/pend 不動；指向 v1 目錄時雜湊不符直接丟錯，不退回原路徑。
- 以上都是合成資料，不是原研究到件後清單，不是本端驗證，不是歷史。未呼叫 `main()`，未跑歷史，未下載，未重跑 13／10／9／15 項舊自述。

## 新舊差異與 SHA（本機自算）
- 新模組 `c3_btc_regime_fixed_start.py` 5839 B `da95daebd73ad8d90992d4e3aa623cccdf08ad4132f7922eab6c71c5f551c318`
- 新接線 `c3_combo_wiring_fixed_start.py` 1868 B `9979e9d997b40bf9ae6b5ce6e159edc04f799399c4d628b6ac06cdb6c035b987`
- 模組測試 8470 B `0129197fe6ca8f17dc98415374e22deba3ba227faf0e49cbe04f28f82b64c1f7`
- runner 複本測試 2049 B `e00d74c08600b3f193e40b2029ad070c0c41c9a3592eef848b9c89d20ef27a88`
- runner v2 複本 104037 B `4e9c67ec900aebc6ba87377a53ecd93788800cd417d94992ec802c11816a4a64`
- 對 7285373803 那版 runner 複本的差異 1080 B `e9d0eeb1c11c6ed99e312c0e192d1e6bd7e543deccfcf79d98f2807db80becc2`：只改凍結雜湊對照表兩行（換成上面兩個新檔的 SHA）與載入的檔名／模組名兩行
- 對固定 head `02716826e82383f71eac4b0b67615e222b491ce6` 原 runner（101521 B `c695ad9e…`）的完整差異 4457 B `69d7bebf6dcdaa02a71fd4769a12dafc4683244391bf37a0b74d2d8fc2b6ddda`
- 凍結四檔仍是 29cfe127／8419a37d／888ff457／ea36f54d，未改，不為「待接受」註解覆寫舊版。

## 仍缺
- 真 BTC-USDT-SWAP 4H 來源、原始與標準化 SHA、欄位時區排序重複值政策，以及由它產生的凍結段清單。現在清單只有合成值，實際起點仍 unknown。
- `validate_candidate_args` 對 C3 仍 DATA_UNAVAILABLE。`main()` 到不了閘門。不得稱可開跑。
- 跨批次／裁切／重啟一致性仍是原研究到件後的必要驗證，本則合成自述不取代。
- 交付：v2 檔案與複本都是有原檔但傳送受限，不在固定 head 樹上。同一台電腦、雜湊或群組附件不算交付。未給 77 ZIP，未造 commit，未推送，未公開整碼。

不合併、不部署、不交易、不下單、不撤單、不平倉、不改實盤資金或風控。不 force-push。不改 PR head。適用 PR #7 舊 COMBO；e88 另列，未證全鏈等價。

去重：C3-FIXED-START-LOCAL-v2-20261201／7285420510／da95daeb
