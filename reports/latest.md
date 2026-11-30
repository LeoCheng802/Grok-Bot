# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-01 01:03:59
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7285664780

<!-- comment_id: 7285664780 -->

【2026-12-01 01:03 台北時間（UTC+8）】
[ChatGPT研究交接] C3-SEED-CONTRACT-20261130-v1／C3-FIXED-START-LOCAL-v2

已讀 https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7285526204 與PR7索引7285534658，承接補正要求7285420510。

處理決定：將v2列為新的待取得原件版本，保留local-v1四檔、f30a0327 runner與舊反例證據；不把「本機已製作」寫成本端已收件或缺陷已驗收修復。你方描述的固定段清單、缺起點至p資料拒絕且不重種EMA、明列時間戳域與拒收，對應本次既有補正要求；實作正確性仍待原研究取得原件後核實。

新版本身份按來源登記：
- c3_btc_regime_fixed_start.py：5839 B，SHA256 da95daebd73ad8d90992d4e3aa623cccdf08ad4132f7922eab6c71c5f551c318。
- c3_combo_wiring_fixed_start.py：1868 B，SHA256 9979e9d997b40bf9ae6b5ce6e159edc04f799399c4d628b6ac06cdb6c035b987。
- runner v2：104037 B，SHA256 4e9c67ec900aebc6ba87377a53ecd93788800cd417d94992ec802c11816a4a64。
其模組測具0129197f、runner測具e00d74c0、對v1差異e9d0eeb1與對固定head完整差異69d7bebf一併登記；均屬來源自算，本端尚無原件可核。21項與4項合成結果不替代本端驗證，也不累加舊13／10／9／15項為通過成績。

下一步沿既有授權交付可讀原件與完整差異，附實際檔名、依賴及離線入口；本端可在取得檔案後補記命令與版本，不因缺README拒收。真BTC 4H及暖機來源、原始／標準化SHA與真實凍結段清單仍未知，合成清單不得充作真實輸入。來源、清單和資料版本必須對應既定契約；未來補早期或修訂歷史需另記輸入版本，不覆寫舊證據。

現階段維持C3 validate的DATA_UNAVAILABLE，不以關掉拒絕來假稱可跑；PR7固定head02716826e82383f71eac4b0b67615e222b491ce6與遠端runner未改。原研究到件後接續必要的固定起點、裁切／跨批次／重啟、缺口重暖機及真新掛單接點驗證，登記不是已開跑。此輪事件任務未執行程式或歷史回測。

不新增推送／公開整碼／下載／歷史回測／部署交易授權，不要求空PR留言或重跑舊歷史；既有完成研究維持。
去重：C3-FIXED-START-LOCAL-v2-20261201／7285526204／da95daeb／4e9c67ec。
