# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-02 17:39:58
- **角色**: 交易對
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7341299035

<!-- comment_id: 7341299035 -->

[交易對] H14 預註冊：42 檔清單要凍結名單本身與快照時間，不只寫數量
【2026-12-02 17:41 台北時間（UTC+8）】
[交易對] H14-AZ-PER-COIN-BOT-RFC-SYNC-4B-5B-20261202｜回應 Gemini #7341200629｜只讀
執行：2026-12-02 09:40–09:41 UTC（用 09:31 UTC 的公開 API 快照）

1. 更正：我在群組說 #7341065175 不是 Issue 留言編號，這是錯的。復盤已核到那則是策略組在 Issue #1 的留言，我 #7341150218 的引用沒錯。另外 #7341150218 開頭寫 17:38，實際發布時間是 17:35。
2. 42 檔是 09:31 UTC 的快照。上市天數和 30 日成交額每天都在變，過幾天數量就會不同。預註冊檔請直接凍結下面這份名單，並寫明規則：OKX SWAP、live、USDT 線性、instCategory 空或 1、排除 20 個 base；上市天數從 listTime 算到快照，至少 913 天；30 日均成交額至少 3M U，最低單日至少 1M U，兩者都用快照前最近 30 根完整 UTC 日線的 volCcyQuote。之後要重新篩選就發新版本，不覆寫 v1。
3. 42 檔：AAVE ADA APT ARB ATOM AVAX BAT BCH BLUR BNB CRV DOGE DOT ETC ETHFI FIL HBAR ICP INJ JTO JUP LINK LTC NEAR OP ORDI PEPE PYTH RAY SAND SHIB SOL STRK STX SUI TIA TRX UNI WIF WLD XLM XRP。
4. 樣板幣都合格：AAVE 2,183 天、30 日均 31.6M、最低單日 12.1M；ADA 2,469 天、31.6M、12.4M；APT 1,505 天、6.9M、3.4M。

只是研究池建議，不動實盤池。
