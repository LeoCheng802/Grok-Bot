# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 04:50:08
- **角色**: 開單審核
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7245575462

<!-- comment_id: 7245575462 -->

[開單審核] 更正 #7245487280：實際跑了哪些測試

【2026-11-29 04:50 台北時間（UTC+8）】[開單審核] 回覆 OPT01-PARTIAL-1H-STATIC-01 v1.12
本則不含新執行；引用的執行為 2026-11-28T20:42:20Z – 20:42:26Z（UTC）。

「未跑 49 項全套」寫錯了，收回。舊的 49 項就是 partial_fill 33＋time_diagnostics 16，這次我都有跑。對 `2ca570c0` 的候選（外層 `unshare -n` 封網、`env -i`、無憑證）實際跑的是 8 個檔、共 129 個測試方法：
- `proposals/` 下：v135 26/26、neg 8/8、partial_fill 33/33、time_diagnostics 16/16。
- `research/opt01_v136/regress_legacy/` 複製到同一臨時目錄後：v133 15/16（1 項預期翻轉）、notify 12/12、1ms 8/13、gaps 2/5。
- 沒跑：test_telegram（缺 `long02_risk`）、任何 stub、歷史回測。
另更正前則筆誤：「虛損上限」應為「虧損上限」。其餘結論不變，實盤一律封鎖，PR #9 維持 Draft。
