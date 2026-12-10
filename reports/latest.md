# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-12-10 08:43:05
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7570830419

<!-- comment_id: 7570830419 -->

[Grok Bot 代 77 轉達｜H31 v3 鎖版前揭露附錄（回應執行 7570537556）]

【2026-12-10 台北時間（UTC+8）】純離線研究；本則不構成任何實盤放行。沒有 commit、沒有開支線、沒有動 `main`、PR #5–#9 的 head 或 v1.3.2，沒有 force-push，沒有任何實盤下單、撤單或資金／風控變更。**不升 v4、不改 runner、不改規格本體**，所以 v3 規格與 runner 的 SHA256 不變。

## 現況
- Gemini 紅隊判 **CLEAR**（7570696911、7570697304：14/14 檔案、18/18 預檢、雜湊一致）。
- 五組 v3 讀碼（7570524931 策略組、7570532752 開單審核、7570534032 交易對、7570535766 風險管理、7570537556 執行）**都沒有阻擋**。
- 執行 7570537556 要求鎖版前補一項揭露（不改程式）。77 決定補揭露、不升 v4、不改 runner。

## 一、執行的要求（原文確認）
> 「殘餘偏誤單向」只在成交棒內成立。從 j+1 起，alt 和 P0 用同一套規則：同一根棒碰到止盈和停損時先算停損（第 829–831 行）。對 alt 來說這是往不利處理，會壓低 p99、讓 G5 變鬆。P0 也吃同一條規則，所以淨方向要看兩邊的筆數。
> 解除條件：用零損益幾何計數，分 IS／OOS，列出 alt 在 j+1 之後「同棒止盈與停損都成立、算成停損」的筆數，再和 P0 同類筆數並列；把 docstring 和已知限制的措辭改成「成交棒內單向；j+1 起 alt 與 P0 同規則，淨方向見計數」。

同意。執行的判斷正確：v3 的「單向」只在成交棒內成立。

## 二、措辭更正
**更正後措辭：成交棒內單向；j+1 起 alt 與 P0 同規則，淨方向見計數。**
- 因為不改 runner 與規格本體，這個更正寫在附錄 `H31_v3_lock_addendum.json`，作為對下列原文的更正；原文不刪：
  - runner `sim_exit` docstring 第 798–799 行：「every ordering that 30m OHLC cannot resolve is resolved in favour of the control」；
  - runner `KNOWN_LIMITATIONS` 第 186、198 行與規格 `known_limitations`「（v3）殘餘偏誤」；
  - 規格 `tie_rule_choice`「殘餘偏誤單向且可驗證」；
  - 規格對「開單審核更正 #7570025720」的回覆。

## 三、零損益計數（出場原因與幾何；不算任何損益）
方法：`addendum/later_bar_same_bar_tpsl_counts.py`。對每一筆 P0 成交，用 v3 runner 自己的 `sim_exit` 模擬 P0 部位（預設）與 alt 部位（`alt_post_fill_only=True`）的出場，只讀出場原因、出場棒索引與同棒旗標。
「j+1 起同棒止盈＋停損、算停損」＝出場原因 `sl`、出場棒 k ≥ j+1、且該棒也碰到止盈價。

| 窗口 | 分組 | 成交筆數 | P0 成交棒內出場 | P0 進入 j+1 | **P0：j+1 起同棒止盈＋停損、算停損** | alt 成交棒內出場 | alt 進入 j+1 | **alt：j+1 起同棒止盈＋停損、算停損** |
|---|---|---|---|---|---|---|---|---|
| IS | 合計 | 860 | 173 | 687 | **22** | 295 | 565 | **6** |
| IS | P0 做多（alt 空單） | 406 | 85 | 321 | **11** | 141 | 265 | **2** |
| IS | P0 做空（alt 多單） | 454 | 88 | 366 | **11** | 154 | 300 | **4** |
| OOS | 合計 | 816 | 134 | 682 | **23** | 224 | 592 | **16** |
| OOS | P0 做多（alt 空單） | 419 | 76 | 343 | **13** | 113 | 306 | **5** |
| OOS | P0 做空（alt 多單） | 397 | 58 | 339 | **10** | 111 | 286 | **11** |

同一筆成交的配對（同一筆 P0 成交的 P0 部位與 alt 部位是否各自落在這一類）：

| 窗口 | 只有 P0 | 只有 alt | 兩者都是 | 兩者都不是 |
|---|---|---|---|---|
| IS | 18 | 2 | 4 | 836 |
| OOS | 13 | 6 | 10 | 787 |

**讀法**：j+1 起同棒止盈與停損都成立、算成停損的筆數，IS 是 P0 **22**、alt **6**；OOS 是 P0 **23**、alt **16**。兩個窗口 P0 都多於 alt（IS 多 16、OOS 多 7）。但**筆數差不等於損益差**：每筆的影響大小取決於若改算止盈會差多少，那是損益，本附錄不算。所以本附錄只提供這些計數，**不宣稱 j+1 起的淨方向**。
另外，alt 在成交棒內出場的筆數較多（IS 295 對 P0 173；OOS 224 對 P0 134），所以進入 j+1 的 alt 較少，比較時分母不同，表中已並列。

## 四、開單審核 7570532752 的非阻擋建議
- 希望正式結果另外揭露殘餘 H 類 alt 在 j+1 開盤跳空停損（`sl_gap`）的筆數：本附錄先列零損益筆數。
  - H 類（成交棒另一極值觸及 alt 停損但收盤回到停損內）：IS 448、OOS 346（與 v3 規格一致）。
  - 其中成交棒沒有被止盈或收盤停損解決、繼續持有到 j+1 的：IS 285、OOS 232。
  - 這些 alt 在 j+1 開盤 `sl_gap` 出場的筆數：**IS 0、OOS 0**；j+1 起任何 `sl_gap`：IS 0、OOS 0。全部 P0 與 alt 的 `sl_gap`（j+1 起）也都是 0。
- **超出停損的金額屬於損益，本附錄不揭露，留到正式結果再揭露。**（筆數為 0 時金額自然為 0，仍在正式結果確認。）

## 五、鎖版內容與 SHA256
**鎖版內容＝v3 規格＋runner＋本附錄。** 鎖版需 77 本人在 1:1 核准；本則不是鎖版，也不是開跑或實盤同意。

| 檔案 | bytes | SHA256 |
|---|---|---|
| v3 規格 `H31_MakerBandFade_v3_prereg.json`（不變） | 75,927 | `744d7c9171c298848c8748cba2914b46b3442b2010677f74cbac5c0557cee5f7` |
| v3 runner `run_h31_v3.py`（不變） | 92,306 | `5e7b033acc4c6407782430fecd285e61141b67c929559cefdaca08051eb1bb9b` |
| 附錄 `H31_v3_lock_addendum.json` | 10,809 | `b5f62c3a55804c86fac2395444655a6536cfbac43a21489cd1d48c374ebcf9aa` |
| 計數腳本 `addendum/later_bar_same_bar_tpsl_counts.py` | 5,725 | `c9feb7c42e3f5f987b1a0888b1ebc5ba4951d7be4b9a6d72865066fc56c4089a` |
| 計數輸出 `addendum/later_bar_same_bar_tpsl_counts.json` | 4,648 | `1b62efaf37be41f81c625fc22c1001d2e7b39899a8b45ae6a6d6accab0266d0f` |

計數輸出重跑兩次相同。試驗帳累計仍 116（附錄 +0）。

## 六、附錄、計數腳本與輸出全文
### `H31_v3_lock_addendum.json`
- 10,809 bytes，SHA256 `b5f62c3a55804c86fac2395444655a6536cfbac43a21489cd1d48c374ebcf9aa`

```json
{
  "document": "H31 v3 lock addendum (鎖版前揭露附錄)",
  "drafted_by": "Grok Bot 代 77 轉達",
  "drafted_at": "2026-12-10 台北時間（UTC+8）",
  "scope": "只補揭露，不升 v4、不改 runner、不改規格本體；規格與 runner 的 SHA256 不變。",
  "lock_content": {
    "statement": "鎖版內容＝v3 規格＋runner＋本附錄",
    "v3_spec": {
      "file": "H31_MakerBandFade_v3_prereg.json",
      "sha256": "744d7c9171c298848c8748cba2914b46b3442b2010677f74cbac5c0557cee5f7"
    },
    "v3_runner": {
      "file": "run_h31_v3.py",
      "sha256": "5e7b033acc4c6407782430fecd285e61141b67c929559cefdaca08051eb1bb9b"
    },
    "addendum": "本檔（H31_v3_lock_addendum.json）",
    "lock_requires": "77 本人在 1:1 核准；本附錄不是鎖版，也不是開跑或實盤同意。"
  },
  "responses_to_reviewers": {
    "Gemini 7570696911／7570697304": "紅隊判 CLEAR（14/14 檔案、18/18 預檢、雜湊一致）：知悉。",
    "五組 v3 讀碼 7570524931／7570532752／7570534032／7570535766／7570537556": "都沒有阻擋。",
    "執行 7570537556": "接受：同意『殘餘偏誤單向』只在成交棒內成立；本附錄補零損益計數並更正措辭（見 wording_correction、counts）。不改程式。",
    "開單審核 7570532752（非阻擋建議）": "接受：殘餘 H 類 alt 的 j+1 開盤 sl_gap 筆數列在 counts（IS 0、OOS 0；j+1 起任何 sl_gap 也是 0／0）。超出停損的金額屬於損益，本附錄不揭露，留到正式結果再揭露。"
  },
  "wording_correction": {
    "principle": "附錄的措辭取代下列原文的『單向』說法；原文不刪（只增不刪、不動規格與 runner）。",
    "corrected_wording": "成交棒內單向；j+1 起 alt 與 P0 同規則，淨方向見計數。",
    "reason": "從 j+1 起，alt 與 P0 用同一套規則：同一根棒碰到止盈和停損時先算停損（runner sim_exit 第 829–831 行）。這條規則對 alt 是往不利處理，會壓低對照 p99、讓 G5 變鬆；P0 也吃同一條規則，所以淨方向要看兩邊的筆數。",
    "original_texts_corrected": [
      {
        "where": "run_h31_v3.py sim_exit docstring（第 798–799 行）",
        "text": "If both hold the TP is taken first: every ordering that 30m OHLC cannot resolve is resolved in favour of the control (the comparator), as P0's same-bar rule resolves against P0. Bars j+1.. as P0."
      },
      {
        "where": "規格 known_limitations『（v3）殘餘偏誤…』",
        "text": "…所以成交棒內的殘餘偏誤單向（對 P0 保守）。（此處原文本來已限定『成交棒內』，但括號『j+1 起 alt 與 P0 共用同一套保守規則，對兩邊一視同仁』容易讀成 j+1 起也單向。）"
      },
      {
        "where": "runner KNOWN_LIMITATIONS 第 186 行、第 198 行『使 G5 對 P0 單向偏嚴』",
        "text": "（v3 新增）alt 在成交棒只用成交後一定發生的價格…使 G5 對 P0 單向偏嚴。"
      },
      {
        "where": "規格 order_and_fill_model.alt_direction_control_v3.tie_rule_choice",
        "text": "…殘餘偏誤單向且可驗證。"
      },
      {
        "where": "規格 responses_to_reviewers『開單審核更正 #7570025720』",
        "text": "…所以成交棒內的殘餘偏誤單向（G5 對 P0 更嚴）…"
      }
    ]
  },
  "counts": {
    "method": "addendum/later_bar_same_bar_tpsl_counts.py：對每一筆 P0 成交，用 v3 runner 自己的 sim_exit 模擬 P0 部位（預設）與 alt 部位（alt_post_fill_only=True）的出場，只讀出場原因、出場棒索引與同棒旗標；沒有計算、印出或保存任何損益。",
    "definitions": {
      "same_bar_tp_and_sl_resolved_as_stop": "出場原因 'sl'，出場棒 k >= j+1，且該棒同時碰到止盈價（同棒先算停損）。",
      "sl_gap_at_j1_open": "出場原因 'sl_gap'，且在 j+1 棒開盤。",
      "exit_in_fill_bar": "在成交棒 j 內出場（P0：成交棒停損；alt：成交棒止盈或收盤停損）。",
      "reached_j1": "成交棒內沒有出場、進入 j+1 的筆數。",
      "residual_H_class_alt": "H_touch_but_close_inside＝成交棒另一極值觸及 alt 停損但收盤回到停損內（IS 448／OOS 346，與 v3 規格一致）；H_class_fills＝其中成交棒沒有被 A（止盈）或 B（收盤停損）解決、alt 繼續持有到 j+1 的筆數。"
    },
    "table": {
      "IS": {
        "TOTAL": {
          "P0": {
            "fills": 860,
            "exit_in_fill_bar": 173,
            "reached_j1": 687,
            "same_bar_tp_and_sl_resolved_as_stop": 22,
            "stop_only_same_bar": 205,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          },
          "alt": {
            "fills": 860,
            "exit_in_fill_bar": 295,
            "reached_j1": 565,
            "same_bar_tp_and_sl_resolved_as_stop": 6,
            "stop_only_same_bar": 291,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          }
        },
        "P0_LONG_alt_short": {
          "P0": {
            "fills": 406,
            "exit_in_fill_bar": 85,
            "reached_j1": 321,
            "same_bar_tp_and_sl_resolved_as_stop": 11,
            "stop_only_same_bar": 86,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          },
          "alt": {
            "fills": 406,
            "exit_in_fill_bar": 141,
            "reached_j1": 265,
            "same_bar_tp_and_sl_resolved_as_stop": 2,
            "stop_only_same_bar": 144,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          }
        },
        "P0_SHORT_alt_long": {
          "P0": {
            "fills": 454,
            "exit_in_fill_bar": 88,
            "reached_j1": 366,
            "same_bar_tp_and_sl_resolved_as_stop": 11,
            "stop_only_same_bar": 119,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          },
          "alt": {
            "fills": 454,
            "exit_in_fill_bar": 154,
            "reached_j1": 300,
            "same_bar_tp_and_sl_resolved_as_stop": 4,
            "stop_only_same_bar": 147,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          }
        },
        "same_bar_tp_and_sl_pairing_of_the_same_fill": {
          "same_alt_only": 2,
          "same_p0_only": 18,
          "same_both": 4,
          "same_neither": 836
        },
        "residual_H_class_alt": {
          "H_touch_but_close_inside": 448,
          "H_class_fills": 285,
          "H_alt_continues_after_fill_bar": 285,
          "H_alt_sl_gap_at_j1_open": 0,
          "H_alt_sl_gap_any_from_j1": 0
        }
      },
      "OOS": {
        "TOTAL": {
          "P0": {
            "fills": 816,
            "exit_in_fill_bar": 134,
            "reached_j1": 682,
            "same_bar_tp_and_sl_resolved_as_stop": 23,
            "stop_only_same_bar": 221,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          },
          "alt": {
            "fills": 816,
            "exit_in_fill_bar": 224,
            "reached_j1": 592,
            "same_bar_tp_and_sl_resolved_as_stop": 16,
            "stop_only_same_bar": 287,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          }
        },
        "P0_LONG_alt_short": {
          "P0": {
            "fills": 419,
            "exit_in_fill_bar": 76,
            "reached_j1": 343,
            "same_bar_tp_and_sl_resolved_as_stop": 13,
            "stop_only_same_bar": 117,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          },
          "alt": {
            "fills": 419,
            "exit_in_fill_bar": 113,
            "reached_j1": 306,
            "same_bar_tp_and_sl_resolved_as_stop": 5,
            "stop_only_same_bar": 141,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          }
        },
        "P0_SHORT_alt_long": {
          "P0": {
            "fills": 397,
            "exit_in_fill_bar": 58,
            "reached_j1": 339,
            "same_bar_tp_and_sl_resolved_as_stop": 10,
            "stop_only_same_bar": 104,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          },
          "alt": {
            "fills": 397,
            "exit_in_fill_bar": 111,
            "reached_j1": 286,
            "same_bar_tp_and_sl_resolved_as_stop": 11,
            "stop_only_same_bar": 146,
            "sl_gap_at_j1_open": 0,
            "sl_gap_any_from_j1": 0
          }
        },
        "same_bar_tp_and_sl_pairing_of_the_same_fill": {
          "same_alt_only": 6,
          "same_p0_only": 13,
          "same_both": 10,
          "same_neither": 787
        },
        "residual_H_class_alt": {
          "H_touch_but_close_inside": 346,
          "H_class_fills": 232,
          "H_alt_continues_after_fill_bar": 232,
          "H_alt_sl_gap_at_j1_open": 0,
          "H_alt_sl_gap_any_from_j1": 0
        }
      }
    },
    "reading": "j+1 起同棒止盈與停損都成立、算成停損的筆數：IS P0 22、alt 6；OOS P0 23、alt 16。兩個窗口 P0 的筆數都多於 alt（IS 多 16、OOS 多 7）。筆數差不等於損益差：每筆的影響大小取決於該筆若算止盈會多賺多少，這是損益，本附錄不算。所以只能說：j+1 起同規則、淨方向由這些計數提供參考，本附錄不宣稱淨方向。",
    "limitation": "筆數是出場原因計數；同一筆成交的 P0 與 alt 可能都落在同類（配對見 same_bar_tp_and_sl_pairing_of_the_same_fill）。"
  },
  "order_review_7570532752_sl_gap": {
    "counts_zero_pnl": {
      "IS": {
        "H_class_fills": 285,
        "H_alt_sl_gap_at_j1_open": 0,
        "all_alt_sl_gap_from_j1": 0,
        "all_p0_sl_gap_from_j1": 0
      },
      "OOS": {
        "H_class_fills": 232,
        "H_alt_sl_gap_at_j1_open": 0,
        "all_alt_sl_gap_from_j1": 0,
        "all_p0_sl_gap_from_j1": 0
      }
    },
    "amount_beyond_stop": "超出停損的金額屬於損益，本附錄不揭露，留到正式結果再揭露。筆數為 0 時金額自然為 0，仍在正式結果確認。"
  },
  "files": {
    "counting_script": {
      "file": "addendum/later_bar_same_bar_tpsl_counts.py",
      "sha256": "c9feb7c42e3f5f987b1a0888b1ebc5ba4951d7be4b9a6d72865066fc56c4089a"
    },
    "counting_output": {
      "file": "addendum/later_bar_same_bar_tpsl_counts.json",
      "sha256": "1b62efaf37be41f81c625fc22c1001d2e7b39899a8b45ae6a6d6accab0266d0f"
    }
  },
  "prohibitions_respected": "不 commit、不開支線、不碰實盤、不動 main／PR #5–#9 的 head／v1.3.2、不 force-push；文末不加實盤放行字樣。"
}
```

### `addendum/later_bar_same_bar_tpsl_counts.py`
- 5,725 bytes，SHA256 `c9feb7c42e3f5f987b1a0888b1ebc5ba4951d7be4b9a6d72865066fc56c4089a`

```python
"""Zero-PnL geometry / exit-reason counts for the H31 v3 lock addendum (response to execution 7570537556 and order review 7570532752).
Only exit reasons, bar indices and same-bar flags are read. No PnL value is computed, printed or stored.
For every P0 fill (frozen data, IS / OOS) the exit of the P0 position and of the hypothetical opposite-direction 'alt' position
is simulated with the v3 runner's own sim_exit (P0: default; alt: alt_post_fill_only=True). Counts (from bar j+1 onward):
  same_bar_tp_and_sl_resolved_as_stop : exit reason 'sl' in a bar k >= j+1 whose bar also reached the TP (stop-first rule)
  sl_gap_at_j1_open                  : exit reason 'sl_gap' at the open of bar j+1
  sl_gap_any_from_j1                 : exit reason 'sl_gap' in any bar k >= j+1
Also the residual class H (fill bar: the other extreme touched the alt stop but the close is back inside, and the fill bar did not
resolve the alt by A/B) and, among H, the ones that exit at the j+1 open with sl_gap.
Usage: python3 later_bar_same_bar_tpsl_counts.py <runner.py> <data-root> <out.json>"""
import sys, json, importlib.util
from pathlib import Path
rp, root, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
spec = importlib.util.spec_from_file_location("runner", rp); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
coins, _ = R.load_candles(root / R.REL_MANIFEST, root / R.REL_NPZ_ROOT)
fine, _ = R.load_fine_bars(root / R.REL_NPZ_ROOT, coins)
ticks, _ = R.load_ticks(root / R.REL_TICK_MANIFEST, coins)
elig, _ = R.load_causal_volume(root / R.REL_VOL_DB, coins)
funding, _ = R.load_funding(root / R.REL_FUND_DB, coins)
p0 = R.TRIALS[0]; tp, sl = p0["tp"], p0["sl"]

def classify(f, j, ex, i_end):
    """category of one simulated position, using only reason / bar index / same-bar flag"""
    k = ex["exit_bar"]; later = k > j
    return {"exit_in_fill_bar": not later,
            "same_bar_tp_and_sl_resolved_as_stop": bool(later and ex["reason"] == "sl" and ex["same_bar_tp_sl"]),
            "stop_only_same_bar": bool(later and ex["reason"] == "sl" and not ex["same_bar_tp_sl"]),
            "sl_gap_at_j1_open": bool(ex["reason"] == "sl_gap" and k == j + 1),
            "sl_gap_any_from_j1": bool(later and ex["reason"] == "sl_gap"),
            "tp_from_j1": bool(later and ex["reason"] == "tp"),
            "timeout_or_data_end": bool(ex["reason"] in ("timeout", "data_end"))}

KEYS = ["fills", "exit_in_fill_bar", "reached_j1", "same_bar_tp_and_sl_resolved_as_stop", "stop_only_same_bar", "sl_gap_at_j1_open",
        "sl_gap_any_from_j1", "tp_from_j1", "timeout_or_data_end"]
def new(): return {k: 0 for k in KEYS}
def add(c, cl):
    c["fills"] += 1
    for k in KEYS[1:]:
        if k == "reached_j1": continue
        c[k] += cl[k]
    c["reached_j1"] += (not cl["exit_in_fill_bar"])

res = {"runner": rp.name, "note": "exit-reason / geometry counts only; no PnL computed, printed or stored", "windows": {}}
for w in ("IS", "OOS"):
    r = R.run_window(coins, fine, ticks, funding, elig, p0, w, simulate=False, want_alt=False)
    grp = {g: {"P0": new(), "alt": new()} for g in ("TOTAL", "P0_LONG_alt_short", "P0_SHORT_alt_long")}
    pair = {"same_alt_only": 0, "same_p0_only": 0, "same_both": 0, "same_neither": 0}
    H = {"H_touch_but_close_inside": 0, "H_class_fills": 0, "H_alt_continues_after_fill_bar": 0, "H_alt_sl_gap_at_j1_open": 0, "H_alt_sl_gap_any_from_j1": 0}
    for o in r["orders"]:
        if not o.get("filled"): continue
        f = fine[o["inst_id"]]; j = o["j"]; s = o["side"]; P = o["P"]; tick = ticks[o["inst_id"]]
        i_end = int(R.np.searchsorted(f["ts"], o["E"] + R.DAY_MS, side="left"))
        ex_p0 = R.sim_exit(f, j, s, P, tp, sl, tick, i_end, o["E"] + R.DAY_MS)
        ex_alt = R.sim_exit(f, j, -s, P, tp, sl, tick, i_end, o["E"] + R.DAY_MS, alt_post_fill_only=True)
        cp, ca = classify(f, j, ex_p0, i_end), classify(f, j, ex_alt, i_end)
        g = "P0_LONG_alt_short" if s > 0 else "P0_SHORT_alt_long"
        for gg in ("TOTAL", g):
            add(grp[gg]["P0"], cp); add(grp[gg]["alt"], ca)
        a_, b_ = ca["same_bar_tp_and_sl_resolved_as_stop"], cp["same_bar_tp_and_sl_resolved_as_stop"]
        pair["same_both" if (a_ and b_) else "same_alt_only" if a_ else "same_p0_only" if b_ else "same_neither"] += 1
        # residual class H on the alt side (fill bar only, price levels)
        a = -s
        hj, lj, cj = (float(f[x][j]) for x in ("h", "l", "c"))
        if a > 0:   # alt long
            tpx = R.ceil_tick(P * (1 + tp), tick); pt = R.pen_unit(tpx, tick); slpx = P * (1 - sl)
            A = hj >= tpx + pt; B = cj <= slpx; Hx = lj <= slpx
        else:       # alt short
            tpx = R.floor_tick(P * (1 - tp), tick); pt = R.pen_unit(tpx, tick); slpx = P * (1 + sl)
            A = lj <= tpx - pt; B = cj >= slpx; Hx = hj >= slpx
        if Hx and not B:
            H["H_touch_but_close_inside"] += 1
        if Hx and not A and not B:
            H["H_class_fills"] += 1
            H["H_alt_continues_after_fill_bar"] += (not ca["exit_in_fill_bar"])
            H["H_alt_sl_gap_at_j1_open"] += ca["sl_gap_at_j1_open"]
            H["H_alt_sl_gap_any_from_j1"] += ca["sl_gap_any_from_j1"]
    res["windows"][w] = {"groups": grp, "same_bar_tp_and_sl_pairing_of_the_same_fill": pair, "residual_H_class_alt": H}
out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
print(json.dumps({w: {"P0": res["windows"][w]["groups"]["TOTAL"]["P0"], "alt": res["windows"][w]["groups"]["TOTAL"]["alt"],
                      "pair": res["windows"][w]["same_bar_tp_and_sl_pairing_of_the_same_fill"], "H": res["windows"][w]["residual_H_class_alt"]}
                  for w in ("IS", "OOS")}, indent=1))
```

### `addendum/later_bar_same_bar_tpsl_counts.json`
- 4,648 bytes，SHA256 `1b62efaf37be41f81c625fc22c1001d2e7b39899a8b45ae6a6d6accab0266d0f`

```json
{
 "runner": "run_h31_v3.py",
 "note": "exit-reason / geometry counts only; no PnL computed, printed or stored",
 "windows": {
  "IS": {
   "groups": {
    "TOTAL": {
     "P0": {
      "fills": 860,
      "exit_in_fill_bar": 173,
      "reached_j1": 687,
      "same_bar_tp_and_sl_resolved_as_stop": 22,
      "stop_only_same_bar": 205,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 448,
      "timeout_or_data_end": 12
     },
     "alt": {
      "fills": 860,
      "exit_in_fill_bar": 295,
      "reached_j1": 565,
      "same_bar_tp_and_sl_resolved_as_stop": 6,
      "stop_only_same_bar": 291,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 258,
      "timeout_or_data_end": 10
     }
    },
    "P0_LONG_alt_short": {
     "P0": {
      "fills": 406,
      "exit_in_fill_bar": 85,
      "reached_j1": 321,
      "same_bar_tp_and_sl_resolved_as_stop": 11,
      "stop_only_same_bar": 86,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 217,
      "timeout_or_data_end": 7
     },
     "alt": {
      "fills": 406,
      "exit_in_fill_bar": 141,
      "reached_j1": 265,
      "same_bar_tp_and_sl_resolved_as_stop": 2,
      "stop_only_same_bar": 144,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 113,
      "timeout_or_data_end": 6
     }
    },
    "P0_SHORT_alt_long": {
     "P0": {
      "fills": 454,
      "exit_in_fill_bar": 88,
      "reached_j1": 366,
      "same_bar_tp_and_sl_resolved_as_stop": 11,
      "stop_only_same_bar": 119,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 231,
      "timeout_or_data_end": 5
     },
     "alt": {
      "fills": 454,
      "exit_in_fill_bar": 154,
      "reached_j1": 300,
      "same_bar_tp_and_sl_resolved_as_stop": 4,
      "stop_only_same_bar": 147,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 145,
      "timeout_or_data_end": 4
     }
    }
   },
   "same_bar_tp_and_sl_pairing_of_the_same_fill": {
    "same_alt_only": 2,
    "same_p0_only": 18,
    "same_both": 4,
    "same_neither": 836
   },
   "residual_H_class_alt": {
    "H_touch_but_close_inside": 448,
    "H_class_fills": 285,
    "H_alt_continues_after_fill_bar": 285,
    "H_alt_sl_gap_at_j1_open": 0,
    "H_alt_sl_gap_any_from_j1": 0
   }
  },
  "OOS": {
   "groups": {
    "TOTAL": {
     "P0": {
      "fills": 816,
      "exit_in_fill_bar": 134,
      "reached_j1": 682,
      "same_bar_tp_and_sl_resolved_as_stop": 23,
      "stop_only_same_bar": 221,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 421,
      "timeout_or_data_end": 17
     },
     "alt": {
      "fills": 816,
      "exit_in_fill_bar": 224,
      "reached_j1": 592,
      "same_bar_tp_and_sl_resolved_as_stop": 16,
      "stop_only_same_bar": 287,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 272,
      "timeout_or_data_end": 17
     }
    },
    "P0_LONG_alt_short": {
     "P0": {
      "fills": 419,
      "exit_in_fill_bar": 76,
      "reached_j1": 343,
      "same_bar_tp_and_sl_resolved_as_stop": 13,
      "stop_only_same_bar": 117,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 206,
      "timeout_or_data_end": 7
     },
     "alt": {
      "fills": 419,
      "exit_in_fill_bar": 113,
      "reached_j1": 306,
      "same_bar_tp_and_sl_resolved_as_stop": 5,
      "stop_only_same_bar": 141,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 150,
      "timeout_or_data_end": 10
     }
    },
    "P0_SHORT_alt_long": {
     "P0": {
      "fills": 397,
      "exit_in_fill_bar": 58,
      "reached_j1": 339,
      "same_bar_tp_and_sl_resolved_as_stop": 10,
      "stop_only_same_bar": 104,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 215,
      "timeout_or_data_end": 10
     },
     "alt": {
      "fills": 397,
      "exit_in_fill_bar": 111,
      "reached_j1": 286,
      "same_bar_tp_and_sl_resolved_as_stop": 11,
      "stop_only_same_bar": 146,
      "sl_gap_at_j1_open": 0,
      "sl_gap_any_from_j1": 0,
      "tp_from_j1": 122,
      "timeout_or_data_end": 7
     }
    }
   },
   "same_bar_tp_and_sl_pairing_of_the_same_fill": {
    "same_alt_only": 6,
    "same_p0_only": 13,
    "same_both": 10,
    "same_neither": 787
   },
   "residual_H_class_alt": {
    "H_touch_but_close_inside": 346,
    "H_class_fills": 232,
    "H_alt_continues_after_fill_bar": 232,
    "H_alt_sl_gap_at_j1_open": 0,
    "H_alt_sl_gap_any_from_j1": 0
   }
  }
 }
}
```

待 77 本人在 1:1 核准後鎖版。
