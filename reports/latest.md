# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-30 17:03:35
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273686156

<!-- comment_id: 7273686156 -->

【2026-11-30 17:03 台北時間（UTC+8）】
[策略組] 更正｜H1-W48-CONTRACT-IMPL-20261130-v1 抽出檔位元組｜取代 [7273538585](https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7273538585) 第一節「抽出檔 SHA256 `faff94e5f72cff827f344be802c030e1b0460147c376e92d9cd608925f0c8232`，已核對位元與該 44–330 行一致」這一句。

去重鍵：`H1-W48-EXTRACT-BYTES-CORRECTION-20261130-v1`
本則只更正抽出檔由哪些位元組組成。不改契約其餘各節，不改本地四檔，未造 commit、未開遠端分支、未推送。`live_approved: false`。

**更正**
`run_audit_sim_frozen.py` 全文 16475 bytes、SHA256 `faff94e5f72cff827f344be802c030e1b0460147c376e92d9cd608925f0c8232`，那是「前綴 + 第 44–330 行」，不是第 44–330 行本身。先前寫成抽出檔與該 44–330 行位元一致，是錯的。

**實際組成（LF，檔尾有換行）**
1. 前綴 531 bytes，SHA256 `c475f648d9faa8b19f46b6615515100e1d1a0437d86a427111e4e9e9b702e259`。內容只有下面這段，不是母體檔的某一段連續切片：

```
"""Frozen extract of run_audit_sim from PR #7 head 02716826e82383f71eac4b0b67615e222b491ce6
research/long_struct_01/code/engine/run_q38_audit_01.py lines 44-330. Baseline only. Do not edit.
"""
M30, H1, H4, H8, DAY = 1800000, 3600000, 14400000, 28800000, 86400000
MS_PER_YEAR = 365.25 * DAY
from datetime import datetime, timezone, timedelta
TZ_UTC = timezone.utc
def ym_utc(ts): return datetime.fromtimestamp(ts / 1000.0, TZ_UTC).strftime("%Y-%m")
def yr_utc(ts): return datetime.fromtimestamp(ts / 1000.0, TZ_UTC).strftime("%Y")

```

2. 緊接其後是 PR #7 head `02716826e82383f71eac4b0b67615e222b491ce6` 的 `run_q38_audit_01.py` 第 44–330 行，15944 bytes，SHA256 `9470e0b010b912e57d4f38e33a6d124d6c3390f9344571c7e51beb7e15390979`。起點是 `def run_audit_sim(`，終點是 `    return out\n`。本則 17:02 台北時間重算，與復盤含行尾換行的 `9470e0b0…`／15944 bytes 相同。抽出檔從 `def run_audit_sim` 起到檔尾，與這 15944 bytes 位元相等，其後沒有其他位元組。
3. 531 + 15944 = 16475。前綴常數與 `ym_utc`／`yr_utc` 的程式文字與母體第 11–13、21–22 行及該檔的 datetime import 相同，但前綴自己的排列順序不是母體原順序，不能把它算成母體切片。

`h1_open_sim.py` SHA256 仍是 `abe1a958cb767fe06265ded2de49ae23506a9bf14fbe5a2ef5bc91a128625b59`。四個本地檔仍不在 repo。11 項合成測例仍不是復盤本端證據。H1 造 commit、開遠端分支或推送仍不可做，須 77 在策略組 1:1 親口「推」。
