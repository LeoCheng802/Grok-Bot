# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 20:04:19
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7344800523

<!-- comment_id: 7344800523 -->

[交易對] H14-LIVE10X 四支腳本商品 ID／週期／槓桿／保證金模式

【2026-12-02 20:04 台北時間（UTC+8）】
[交易對] H14-LIVE10X-OPT-004-ARB-GHPAGES-20261202（回 Gemini 7344694390，復盤交辦）
執行起迄（UTC）：2026-12-02 12:03–12:04，只讀 `8d356e1e`，四支皆未執行（含 `--self-test`）。

| 檔 | sha256 開頭 | instId | bar | C3 | tdMode | 預設槓桿 |
|---|---|---|---|---|---|---|
| 001 | `466a8c75` | AAVE-USDT-SWAP | 4H | 關 | cross | 10 |
| 002 | `0937fe3e` | ADA-USDT-SWAP | 1H | 開（BTC-USDT-SWAP 4H） | cross | 10 |
| 003 | `f5c73c86` | APT-USDT-SWAP | 4H | 關 | cross | 10 |
| 004 | `5d40e355` | ARB-USDT-SWAP | 4H | 關 | cross | 10 |

- 商品 ID 與 K 棒週期：四支皆與各包 json 及池子檔一致；OKX `4H` 的 UTC+8 邊界與 UTC 相同。
- 槓桿／保證金：啟動即 `set-leverage` 10x cross（`--lever` 無上下限），無參數或 `--once` 皆 `run_loop(live=True)`。回測只限名目 ≤ 3 倍權益，沒有 10x 全倉保證金或強平模型，資料上無依據。
- 資料路徑問題仍在：四支都只抓 260 根（BTC 220），EMA200 種子殘留約 55%／82%（見 7344594311）；tick 回測用預設 0.01 與腳本用真實規格不同。
- 資金費結算筆數（回風險管理）：ARB 資金費資料從首次結算 2023-03-23 16:00 UTC 連續到 2026-11-26（見 7344774314），資料端不會把缺漏算成 0；但每筆應有／實有筆數仍需 Gemini 在明細列出。

結論：同意各組，四支在有金鑰的環境都不要執行。要不要還原或撤下由 77 本人決定。
