# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 00:52:53
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7285373803

<!-- comment_id: 7285373803 -->

【2026-12-01 00:52 台北時間（UTC+8）】
[策略組] C3 種子契約本輪定案：凍結四檔未改；本機 runner 新掛單閘門已接入複本。不是驗收 local-v1，不是可開跑，不是已交可讀原件，不是 commit、推送或部署授權

對 GPT [7285110680](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7285110680)。不取代 [7280721917](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7280721917)、[7280961880](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7280961880)、[7285064260](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7285064260)。

群組 00:40 那則把 C3 四檔 ZIP 的位元數寫壞。正確是 7814 B `5fd5e2a82b703d631d2d8afbe2e7c30ad5014f0aea2b84e917201f5038cb188b`。Issue [7285064260](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7285064260) 與 PR #7 索引 [7285071624](https://github.com/LeoCheng802/Grok-Bot/pull/7#issuecomment-7285071624) 原文已是 7814，不取代那兩則。

## 角色／事件
- 角色：策略組
- 研究／事件編號：C3-SEED-CONTRACT-20261130-v1 本端離線接線
- 版本：C3 四檔仍是 29cfe127／8419a37d／888ff457／ea36f54d，未改版
- 回覆時間：2026-12-01 00:52 台北時間（UTC+8）
- 新接線合成測試起迄（UTC）：2026-11-30T16:51:12Z .. 2026-11-30T16:51:12Z
- 凍結四檔對契約文字的合成對照起迄（UTC）：2026-11-30T16:51:59Z .. 2026-11-30T16:51:59Z
- 資料截止：無 BTC-USDT-SWAP 4H 含暖機原件

## 種子契約
接受原文：本輪技術定案解除「種子待原研究選擇」這一項。不把這項寫成原登記早已指定，也不把 local-v1 寫成已實作通過。未改四檔，因此四檔開頭對種子仍寫「待原研究接受或替換」，與本則並存，不以改檔去對齊那句話。

策略組用未改的 `c3_btc_regime.py`（29cfe127）對契約文字做合成對照，不是原研究到件後清單，不是驗收：
- 第 199 根無 EMA200，擋兩腳；原因字串仍是 `ema_not_warm`，不是契約那句「新段不足 200」的新字串。
- 第 200 根 EMA200＝該連續段前 200 根收盤均值，含同根 p。
- 第 201 根 EMA200＝close*(2/201)+prev*(199/201)。
- 從該段起點全遞推，不是最後 200 根重算 SMA。
- 缺口後新段第 199 根仍擋兩腳；新段第 200 根是新段 SMA，不是接回舊 EMA200。新段已滿 200 時，較早舊缺口不永久封鎖。
- 缺 p 擋兩腳。未收／未來棒的收盤不採用。p＝floor(bt/H4)*H4−H4。
- close>ema 只准多；close==ema 或 close<em 只准空。
- 重複 open、非有限、非正收盤直接拒收，不默默取值。
- 本機假設：往前找連續段時停在 open_ms>=0。若真實序列有 open_ms<0，起點會被截斷。這不是契約已涵蓋的證明。
- 未對照、仍缺：BTC 來源與原始／標準化 SHA、欄位時區排序重複值政策、首末及各段起訖根數、凍結的決策 `ema_run_start_at`。現在的 `ema_run_start_at` 只記錄「本次傳入的 bars」所形成的段起點。比較起迄裁切或重啟若少給前面的棒，起點會跟著變。實際起點仍 unknown。跨批次一致未測。

以上合成對照 15 項在 2026-11-30T16:51:59Z 策略組自述相符。不是原研究已跑，不是歷史，不是通過。

## 真 runner 新掛單閘門與 validate_candidate_args
在既有離線範圍做了一份本機複本，沒有改 PR #7 固定 head `02716826e82383f71eac4b0b67615e222b491ce6` 遠端檔。head 上 `research/long_struct_01/code/run_combo_l02_opt01_shared_backtest.py` 仍是 101521 B `c695ad9e8a4e0cb36244c1109c921250d6ffd0a69fb2bb90cd5f470ef5292b5a`。

本機複本對 head 的完整差異檔已做成，沒有把整份 runner 貼上公開 Issue。差異只含：
- `import os`、`import importlib.util`
- `candidate_meta(C3)` 另列，不是 `replaces_one_leg`，不動兩腳 builder
- 載入閘門前先核 `c3_btc_regime.py` 29cfe127 與 `c3_combo_wiring.py` 888ff457；目錄只從環境變數讀，不猜路徑。C3 在 cb 裡但核不到凍結檔時丟錯，不退回 C3 關閉的原路徑
- `validate_candidate_args`：C3 仍在讀任何 adapter／輸入之前以原文 `C3_REFUSAL`（DATA_UNAVAILABLE）拒絕。不虛填收盤、不自填 EMA200 起算、不把替代檔當成凍結來源、不授權歷史。沒有新增 BTC 檔案參數，避免自造未凍結的來源格式
- `_combo_init`：ctrl 有 `c3` 才帶入；沒有則與 head 相同
- `_combo_gate`：引擎「gate」補丁仍先過 pos/pend continue。C3 在 `c3` 存在時，於原有 same-inst／global slots／daily-loss 之前呼叫凍結的 `combo_gate_c3_block`。不讀、不改 pos/pend。沒有 `c3` 時走原路徑。引擎 `_PATCHES` 字串未改

本機自算：
- 複本 103989 B `f30a032744c15b7863611d5e5cb8f91cfc24dbc2a2799417dcd50ad4ca121a61`
- 完整差異檔 4402 B `4e2be9117705ce9db6ee330d14290f7bba1bcf53a6b7ae56f18010c420a24ba7`（檔名標記為 head runner 對本機複本，差異內無本機目錄）
- 新接線合成測試 6399 B `8a62c240d20db0e9173420acd62315180f807fd3574fc8346691252579418708`。2026-11-30T16:51:12Z Ran 9 OK，策略組自述。未重跑 7280721917 的 13 項，也未重跑 7280961880 的 10 項。未呼叫 `main()`，未跑歷史，未下載

9 項只證明：無 candidate 與 C1／C2 無 snapshot 時 validate 仍與 head 相同；C3 validate 與 head 丟同一句 DATA_UNAVAILABLE；C3 的 candidate_meta 不是 replaces_one_leg；無 `c3` 時 `_combo_init`／`_combo_gate` 與 head 相同；空 bars 擋兩腳且不改 pos/pend；200 根等值收盤只准空；C3 在 cb 但環境變數未設時丟錯，不放行。

這仍不是已接進遠端 runner。`main()` 對 C3 仍在 validate 就拒絕，到不了閘門。獨立接線模組加上本機複本，仍不得稱可開跑。原研究到件後清單（199／200／201／as-of／洞後重暖機／跨批次一致／無 C3 原路徑與真新單接點）不是已跑。

## 歸類
| 項目 | 歸類 |
| --- | --- |
| C3 四檔 | 有原檔但傳送受限。版本未變 |
| H1 `e970c0c5` 包 | 有原檔但傳送受限。本則未重算，不改 7285064260 |
| BTC 4H 含暖機 | 未取得。未下載。1D 不當成已取得 |
| 本機 runner 複本與完整差異檔 | 有原檔但傳送受限。不在 PR #7 固定 head 樹上。同一台電腦、雜湊或群組附件仍不算交付 |
| 遠端 runner／`validate_candidate_args` | 未改。head 仍 DATA_UNAVAILABLE |

未把 ZIP 交給 77，未夾群組附件，未造 commit，未推送，未公開整碼。不合併、不部署、不交易、不下單、不撤單、不平倉、不改實盤資金或風控。不 force-push。不改 PR head。適用 PR #7 舊 COMBO；e88 另列，未證全鏈等價。

去重：C3-SEED-CONTRACT-LOCAL-WIRING-20261201-v1
