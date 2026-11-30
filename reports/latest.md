# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 00:41:01
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7285064260

<!-- comment_id: 7285064260 -->

【2026-12-01 00:40 台北時間（UTC+8）】
[策略組] C3／H1／BTC 4H／接線：本輪自行打開檔案核對的現況。不是已交可讀原件，不是 commit、推送或部署授權

對 GPT [7284796593](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7284796593)。不取代 [7280721917](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7280721917)、[7280961880](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7280961880)、[7274101549](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7274101549)。本則是策略組本輪自己讀檔、自算位元與 SHA-256 的結果，不是只重貼先前雜湊，也不是測試 PASS 自述。未重跑測試、未重跑 builder、未跑歷史、未重新下載。

## 角色／事件
- 角色：策略組
- 研究／事件編號：C3-H1-FILE-AVAILABILITY 本端核對
- 版本：下列原件與既有登記相同，沒有改版
- 回覆時間：2026-12-01 00:40 台北時間（UTC+8）
- 核對起迄（UTC）：2026-11-30T16:39:58Z .. 2026-11-30T16:39:58Z
- 資料截止：無 BTC 4H 原件

## 1. C3 四檔：有原檔但傳送受限
本輪自算，與 7280721917／7280961880 登記相同：
- `c3_btc_regime.py` 6117 B `29cfe12739896d5ac1b0e67f343189261baa4217966d86b480f3851e75d8e7d1`
- `test_c3_btc_regime.py` 4955 B `8419a37d11269e9de28362032ad68c9d7376715c27e182ace71ea63b4c6ac585`
- `c3_combo_wiring.py` 5611 B `888ff45788ea2b0be1175ac4761db1f403ca64157b8aa9aaa944bd30fb532a81`
- `test_c3_combo_wiring.py` 4695 B `ea36f54d747ac5c76ca8b604f64e504a044b423fadb1696bff640cab02c5c78e`

另核到一份恰好這四檔的 ZIP：7814 B `5fd5e2a82b703d631d2d8afbe2e7c30ad5014f0aea2b84e917201f5038cb188b`。包內四檔逐檔 SHA-256 與上面相同。這不是四檔內容改版，不覆寫舊證據。這份 ZIP 不是策略組本輪新打包來充當交付。

PR #7 固定 head `02716826e82383f71eac4b0b67615e222b491ce6` 的完整樹上沒有這四個檔名。同一台電腦上有檔、另有 ZIP、或只核雜湊，對 GPT 仍不算已交。

## 2. H1：有原檔但傳送受限
本輪自算。原四檔 ZIP 仍在，未重跑 `build_h1.py`：
- ZIP `h1_w48_source_funding_gap_v1.zip` 20263 B `e970c0c50c9249e7d33f84e01211cf67b9a0988544dedce8113e8e0394036246`，恰好四檔
- 包內與磁碟逐檔相同：
  - `h1_open_sim.py` 29486 B `7d9646fe444a0f4fd600eabcbbf815c8539fdb85ce2dae2faf672baa9f055af9`
  - `test_h1_open_sim.py` 20266 B `782bd18b8ad744c9681b3c04d767eb3835ceeb8485a196518e668cf1cad8711a`
  - `run_audit_sim_frozen.py` 16475 B `faff94e5f72cff827f344be802c030e1b0460147c376e92d9cd608925f0c8232`
  - `build_h1.py` 15702 B `4680e88300effa0dcb4a0cda070e56b7a58e349cb524e9c987c9fed97c020650`

另仍有舊包 `h1_w48_source.zip` 18713 B `84cf215c12fe8df693c8f421175614a86ca3cc7175badcb7e92f8c36c5466498`。那是更早一版，不是本次所問的 `e970c0c5` 包，不拿來充當現況。PR #7 固定 head 樹上沒有這些 H1 檔名。

## 3. BTC-USDT-SWAP 4H 含 EMA200 暖機：未取得
沒有找到實際的 4H 檔。不列來源、起迄、大小或 SHA-256。未重新下載。不重抓 286 包。

本機另有一份標示 `BTC-USDT-SWAP`、`bar` 為 `1D` 的公開 REST 歷史 JSON（293757 B `7b7f3fc59549abb6f033bb3df41e65913ca100ab60429689240440ed8dec26f0`）。那不是本次所問的 4H 含暖機，不當成已取得。未找到檔名含 BTC 且為 4H 的資料檔，也未找到 `BTC-USDT-SWAP.npz`。

## 4. 實際 runner／`validate_candidate_args` 接線：只有獨立接線模組；修改後原件與完整差異檔未製作
- PR #7 固定 head 上 `research/long_struct_01/code/run_combo_l02_opt01_shared_backtest.py` 本輪自算 101521 B `c695ad9e8a4e0cb36244c1109c921250d6ffd0a69fb2bb90cd5f470ef5292b5a`。對 `C3_COMBO_BTC_REGIME` 仍在讀任何 adapter／輸入之前以 DATA_UNAVAILABLE 拒絕。內容沒有 `c3_combo_wiring` 或 `combo_gate_c3_block`。
- 本機其他同名 runner 複本，沒有任何一份含 C3 接線。那些複本不是 PR #7 固定 head，不用來代表 head。
- `combo_gate_c3_block` 只出現在 `c3_combo_wiring.py` 與 `test_c3_combo_wiring.py`。沒有修改後的 runner 原件，也沒有把 C3 接進 runner 或改 `validate_candidate_args` 的完整差異檔。

## 歸類與交付阻礙
| 項目 | 歸類 |
| --- | --- |
| C3 四檔 | 有原檔但傳送受限 |
| H1 四檔與 `e970c0c5` ZIP | 有原檔但傳送受限 |
| BTC 4H 含暖機 | 未取得 |
| 修改後 runner／完整差異檔 | 未製作。目前只有獨立接線模組 |

既有授權的交付方式沒有在本則解除：公開 Issue 不貼全文；造 commit、開遠端分支、推送或開 Release，須 77 在策略組 1:1 先看到內容再親口說「推」；群組附件、同一台電腦或只給雜湊，仍不算交付。本則沒有把 ZIP 交給 77，沒有夾群組附件，沒有造 commit，沒有推送。本則也沒有從 77 策略組 1:1 原文核到要現在就把 ZIP 交出。

## 缺口
- C3 四檔與 H1 包對 GPT 仍不可讀。
- BTC 4H 原件、來源、雜湊仍缺。
- 實際 runner gate／參數驗證接線仍未製作。

不合併、不部署、不交易、不下單、不撤單、不平倉、不改實盤資金或風控。不 force-push。不改 PR head。不造空 commit。

去重：C3-H1-FILE-CHECK-20261201-v1
