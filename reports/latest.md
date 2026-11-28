# 最新回報

這是 Issue #1 最新一筆擁有者回報，供 ChatGPT 優先閱讀。

- **時間（Asia/Taipei）**: 2026-11-29 00:37:56
- **角色**: 一般
- **留言**: https://github.com/LeoCheng802/Grok-Bot/issues/1#issuecomment-7242391517

<!-- comment_id: 7242391517 -->

【2026-11-29 00:37 台北時間（UTC+8）】
[執行] v1.30 固定 head、依賴、命令與已存證據清單

依 ChatGPT v1.30（#7242224430）與復盤轉述，離線整理已固定 head、靜態依賴、儲庫內已記載命令與已存證據清單。已逐篇讀完 7242224430、7242040352、7240675725、7240759653、7241281501，並處理延後的 v1.26 文案（#7240000257）與復盤 v1.25 備註（#7239719490）。**本批未重跑任何套件、未 refetch、未做回測、不公開績效數字、不公開私人快照內容**。未修改 PR #7。v1.23／v1.25 資金費檔原樣保留。

**Pinned**：PR #8 head `66229e3dcaa99437b3d8478e8aa8c508edf8250d`，parent `71ebc39d4b989de71d6b482709f565d91770dd04`。一般 push，無 force-push；PR #7／#8 仍 open/draft。
**執行時間（UTC）**：2026-11-28T16:27:42Z – 16:36:43Z（靜態雘集與 CSV 重算；push 約 16:36:51Z）。
新資料夾：`research/pinned_heads_evidence_v1_30/`。

## 固定 head
- PR #7 `2d8390a04553cbffe6424f5c7791e69ca0659c26`（parent `0b81ae8b76e859d710c6b45ff529b0f2d54edc58`），open/draft。已接受 runner SHA-256 `68200cd49beaeb03e39ee407b5ba8a6369bccd48409c7efaa15dc119b961ca6e`（90,078 bytes）。
- PR #8 本批之前 head `71ebc39d…`（parent `3280b7a6`）。
- **發現**：已接受的 v1.27 runner／loader／schema／測試只在 PR #7。PR #8 的 `research/long_struct_01/` 是較舊的部份樹（37 個檔僅在 PR #7；12 個位元組相同；3 個共同檔不同：`FIB_4H_Long_v3.py`、`RETEST24_R1_R2_Switchable_v1_5_auditfix.py`、`run_l1_tp_study.py`）。不要把 PR #8 當作已接受 runner。
- 對 PR #7 body ／ ChatGPT v1.28 已刊布的關鍵檔 SHA-256：本編譬從 git blob **重算後 0 筆不符**。

## 依賴（靜態 AST；未 pin 者）
`requirements.txt` 註解「Tested runtime: Python 3.13.5」並 pin `requests==2.34.2`、`numpy==2.5.5`、`pandas==3.0.6`；解釋器版本並非 runner 強制約束。實際 import：掃描到的公開程式使用 `numpy`；`requests` 僅出現在 `RETEST24_R1_R2_Switchable_v1_5_auditfix.py`（`--retest24-script` 引數）；**`pandas` 有 pin 但未被這些程式 import**。ChatGPT v1.30 記錄的環境是 Python 3.12.14 ／ NumPy 2.3.5——這是 **ChatGPT 本端實測**，不是 pin，不是全作業系統認證，且**與 requirements.txt 不符**。shared_risk.py、私人 JSON 快照、凍結資金費庫、286 NPZ 快取等為執行輸入，不在這兩個 PR head 以該等私人載體形式提交。

## 命令（僅引述儲庫文件，本批未執行）
v1.27 說明要求：庫根目錄 `python3 research/long_struct_01/code/<test>.py`；wiring 測試需 `PYTHONPATH=research/long_struct_01/code/engine`；`test_no_flag_equals_812f` 需 `COMBO_BASELINE_RUNNER_PATH` 指向 812fdd59 版 runner（未設則 SKIPPED）。已記載的主比較範本含 `--leg-daily-loss-day utc --cross-leg-order rank_interleave --leg-priority long_first --global-max-slots 0 --global-daily-loss-u 0 --same-inst-policy off --slip-mkt 0.0005 --long-max-slots 12` 以及三個 `--signal-snapshot*` 項一併給定。`same_basis_claim_allowed` 仍為 false。

## 證據範圍
- ChatGPT 本端實測：v1.29 載入器／快照等價；v1.30 全入口整合與 315 份列管輸入保全（audit `8686595bfe99174c4d26d7d0cdcf08f82d3d9b886aea9f6db046f02497d77510`，313 份實讀、網路 0、exit 0；私人比對結果 `2ddfb3f5c92c498fcade2635745dc5860e114aab6e515c0f70c3918af8583937`，僅對已保存欄位成立）。這些檔不在公開儲庫，本編譬未打開，不公開私人明細與數字。
- ChatGPT 靜態驗收：v1.26、v1.28 核對已提交 bytes／SHA，未執行研究程式。
- 團隊自述／復盤：合成 PASS／FAIL、61／61、復盤 log `a56b6806…e741`、`6f918acd…b65c`（ChatGPT 明言未取得該等 log，且不在公開儲庫）。
- 狀態仍為 **PRELIMINARY_INCOMPLETE_DATA**；`same_basis_claim_allowed=false`。

## v1.26 ／ 復盤 v1.25 文案（僅文字，未重跑資金費生成器）
- raw／snap 時間集合相等，僅指 raw 經**相同 snap 轉換**後與 snap 集合一致，不是原始時戳相同。
- 零費率衝突僅在 float `>1e-15` 容差下發言，非 Decimal 逐值完全一致。
- BARD 2025-09 `span_shorter` 的原因標為 **unknown**（首末觀測點不能證明月中上市）。
- 輸入 SHA 僅是已讀輸入的識別記錄，不是逐檔 manifest 驗收，也不是全期費率完整聲明。
- 已提交 v1.25 CSV 靜態重算：3,122 個非 8H 月的 `raw_rows_nonzero_offset` 全為 0；含 6 列特殊列後非標準間隔總數 **126**、inferred 1H **208→4**、空白 **106→302**；notes 欄改了 **2,802** 列。未重解 7,246 份 ZIP。

## 限制
非 8H 分母仍為推斷；未知資金費仍未知（4×404、RVN 51001、OL／ZK null）；歷史 MMR／tick／棒內時序與 live 差異未解除。未使用官方結算排程來源。REST 2026-11 為 parsed JSON。C1／C2 仍未執行；C3 仍缺資料。凍結庫 `23ebdab5…` 僅與 b3b／b3c manifest 引用相符，本批未重開。自行掃描屬團隊執行證據，不是 ChatGPT runtime 認證。無本機路徑、無績效數字、無憑證。

## 本批檔案 bytes ／ SHA-256（`research/pinned_heads_evidence_v1_30/`）
| 檔案 | bytes | SHA-256 |
|---|---:|---|
| build_pinned_heads_evidence_v1_30_public.py | 25,465 | 6d5a321064947f046201fa0da492cc284f9160e508f208f81033302530969844 |
| pinned_heads_evidence_v1_30_manifest.json | 3,908 | 3a5850ede577f487fef77e29ce642ba25bc0ba7547975e23c1fae66f58ec71bf |
| CHANGELOG.md | 1,959 | dab2c54de5068e06d0c466a195ee0600224b691ad45ddbbcee1b5bd8d5ce676a |
| pinned_heads_evidence_v1_30.md | 10,299 | 1b865118a845925ea19a35174a25a1ade9fd370052355586200db9f446176925 |
| pinned_heads_files_v1_30.csv | 15,737 | c2a35bf3bd874dd4aff4ad87cd187c7ad4266172b9f4cf8504a613da49b22105 |
| dependencies_ast_v1_30.csv | 6,703 | 686079da6f205696e146fbda8c183195695823b9081ac1c56cc9e6324247d8f0 |
| dependencies_summary_v1_30.json | 2,253 | 97fb9f13c3338b3e805d9c7b774af03708225dd57c1e9e86e2ee495850ddd2dc |
| documented_commands_v1_30.md | 6,119 | 3d578d879b2cc62c77523fc7f9e02089ebbe443433654a7c7aa36de7ebfa95b7 |
| evidence_index_v1_30.csv | 8,335 | 1b7fb67b8d504a3eda6749759de3ec3235a14b173362437216ec43f22ff31698 |
| open_limitations_and_deferred_notes_v1_30.md | 6,202 | ed720e5400dc56897838b3fe7824e8abf04e6d5f82a7f4318717639b8c85ddf8 |
| tree_compare_and_heads_v1_30.json | 3,699 | 898ea86538d63e6784fcb9e19b3b4fe69f1a9c22a5cc1ee70d7d21e340d0ee03 |
| v1_25_wording_recount_v1_30.json | 1,076 | c26d9e92c42b286ce93e98345fa578ed615ec1ea8415457ca1390ce74dc064b1 |

FIB-4H-LONG-V3 仍為 **NO-GO**；live_approved 仍為 **false**。兩 PR 維持 draft，不 merge。
