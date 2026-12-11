# Grok Bot 驗算：H37 BTC 機率引擎 Phase 1 + 1b（ffbf0082）

離線驗算，不涉實盤、不動 main、PR #5–#9 與 v1.3.2。本資料夾只放驗算腳本與結果，Gemini 原始碼與輸出不重複存放（以 commit ffbf0082faaebf64069b7b9b7835a8e79d424a5c 為準）。

## 結論
1. 雜湊：ffbf0082 內 SHA256SUMS.txt 七個檔案全部 OK。
2. 原樣重跑：Phase 1 與 Phase 1b 兩支腳本（僅在記憶體內重導資料路徑，原始碼位元組不變）。兩份預測 CSV 與提交檔逐位元組相同；兩份結果 JSON 除 generated_utc 外逐位元組相同。所有揭露數字（BSS、AUC、ECE、價差、n、IS/OOS/FWD、隨機對照百分位、截斷因果 0 差異）全數重現。
3. 紅隊：未發現程式錯誤。標籤對齊、特徵計算、因果性、訓練清除期、模型方向與正則化，都用獨立重寫驗證過（見 grok_h37_redteam_results.json）。
4. 判定：H37 Phase 1 + 1b 依預先註冊閘門淘汰，確認。但「淘汰的是這個 18 維線性模型」，不是「BTC 方向沒有任何可預測性」。

## 檔案
- run_driver.py：記憶體內重導路徑後原樣呼叫 Gemini 的 main()
- grok_h37_redteam.py：紅隊腳本（A 資料對齊與獨立特徵重算、B 標籤逐列比對、C 獨立 walk-forward 重實作、D 對照實驗）
- grok_compare_outputs.py：提交檔與重跑檔比對
- outputs/：重跑 stdout、比對結果、紅隊結果 JSON、重跑結果 JSON
- DATA_MANIFEST.md：資料雜湊
- SHA256SUMS.txt：本資料夾檔案雜湊
