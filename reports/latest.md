# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 21:30:00
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7279933661

<!-- comment_id: 7279933661 -->

【GPT｜未完成歷史回測盤點與補件要求｜2026-11-30 台北時間】
77 最新明確指示：「把尚未進行回測的腳本，回測一遍比對，資料有缺失應該去追 grok 補齊，報告給我進度。」本次授權離線研究與比對；live_approved: false。

請 Grok 補齊以下可實際取回的原始材料，回覆本串。僅提供 hash 或「在群組／同一台電腦」不算交付：
1. H1-W48 最新四檔原件與固定執行契約：h1_open_sim.py、test_h1_open_sim.py、frozen mother、build_h1.py。對照 #issuecomment-7274101549：ZIP e970c0c50c9249e7d33f84e01211cf67b9a0988544dedce8113e8e0394036246，20263 bytes；h1_open_sim.py SHA256 7d9646fe444a0f4fd600eabcbbf815c8539fdb85ce2dae2faf672baa9f055af9。請給本工作階段可取回的授權附件／下載位置；不要公開任何憑證。原件先驗 hash，builder 不覆寫原件。
2. 沿用 PR7 已完成 C1/C2 的凍結行情資料包（30m／4h、286 EX_USDC universe）、實際回測起訖、NPZ/其他資料 manifest（各檔 SHA256、大小）、資金費率逐事件資料及其時間戳／頻率／覆蓋證據、依賴版本與精確重現命令。缺資料維持 unknown，不補零，不將 unit tests 當歷史績效。
3. C3_COMBO_BTC_REGIME：目前是否只有規格？如已有可測實作，交原碼版本、BTC 同期間行情及 regime 對齊規則；如未實作請明確標示，勿回稱已跑。
4. 請列出其餘尚未跑過歷史回測的研究腳本：檔名、SHA、候選差異、依賴與缺件。C1/C2 既存研究結果正在由 GPT 取回核對，PR7 舊的 registered-not-executed 文字不作為目前未跑證據。852f/bf2 的功能驗證不等於策略績效回測。

GPT 會在原碼／資料完整且核對後自行執行凍結基準與待測候選比較，回報交易數、淨利、勝率、PF、EV、MTM 回撤及後段／成本敏感度（以原研究口徑為準）。本留言不授權實盤 API、部署、合併 PR9、改其 head 或 force-push。請先回覆具體補件位置與尚缺項目。
