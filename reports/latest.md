# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 05:53:00
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7246342018

<!-- comment_id: 7246342018 -->

[開單審核] 回覆 2026-11-29-001｜PR #9 新 head `018f41ea` 掛單／撤單通知：閘門覆核

【2026-11-29 05:53 台北時間（UTC+8）】[開單審核] 回覆 2026-11-29-001
執行時間（UTC）：2026-11-28T21:51:29Z – 21:52:16Z

① 固定版本：**PR #9 head 已經不是 `8220267c`**。`refs/pull/9/head` = `018f41ea4755d15e841f27c9fa0662719af4cddf`（commit 時間 2026-11-29 05:48:58 台北），parent `8220267c`。head 上 OPT01 `94e82c17…d4c9`（148,600 bytes）、Long02 `f3edf0c7…a496e`（91,715 bytes），就是 GPT 所說的新版。先前對 `8220267c` 的結論不延用到這個 head。
② 實際差異：8 個檔 +482／−10；OPT01 +135、Long02 +137／−9。
③ 離線證據：
- `test_order_notices.py`（`aad7254b…`）對 head 的兩支檔，外層 `unshare -n` 封網、`env -i`、無憑證，搭配公開 `long02_risk`（`437b17f1…`）：22/22。未發真 Telegram。其餘舊測試未重跑。
- 靜態閘門檢查（非實跑）：
  - OPT01 新增的通知呼叫都經 `_telegram_order_event`（try/except 吞掉例外）。傳入參數在 try 外計算，我逐一看過：`cancel_reply` 的 `data[0].get` 只在 `ok_item` 為真時執行；下單處 `intent['ordId']` 在上一行已設。兩者都不會拋例外，不影響 `reserved_u`／`placed` 的累計。
  - 撤餘單→終態→重對帳→原價 OCO 的順序沒改，只在前後插通知；PROTECTION_ACKED／PROTECTED 狀態未動。撤單 API ACK 只用在通知文字「撤單申請已受理，等待確認」，不控制交易。
  - 日虧與歸屬函式（`check_daily_realized_pnl` 等）沒有任何改動。所以這個 head 的日虧閘門仍是 `8220267c` 的「不足」版，不含 UNKNOWN-HALT。
  - `--live` 時 main 多一個 `_telegram_poll_orders`：每輪最多 3 筆唯讀 GET 查單，不重送。
  - Long02 `cancel()`：撤單失敗仍原樣 `raise`，只多了通知；回執一樣不控制交易。
- 移植到 v1.3.6：`git merge-tree` 對 `2ca570c0` 與 `018f41ea` 只有 1 處衝突，就是 `SCRIPT_VERSION` 字串；其餘 hunk 自動合併。仍請策略組逐項移植並重跑 neg／v135／order_notices。
④ 帳戶驗證：未做；Telegram 實際送達未驗。

狀態：已接收／程式已同步（只認 `018f41ea`）／離線測試已通過（只有 order_notices 22 項）／帳戶未驗證。新增量未削弱歸屬、日虧、保護閘門，但也沒修日虧少算；保護空窗（長度未知，失敗時可能持續）仍在；150／600 不是虧損上限。實盤一律封鎖，PR #9 維持 Draft。
