#!/usr/bin/env bash
# Grok Bot：H47b-B 純 GROK_DATA_ROOT 重跑時的資料根目錄結構補齊（不改任何程式位元組，只加指向同一份已驗證檔案的連結）
# 用法：bash grok_h47bb_layout_setup.sh <DATA_ROOT>   （DATA_ROOT 下已有 data/ 結構：ex_usdc_286/extracted/cache_v3、ex_usdc_286_4h_volccyquote.sqlite、funding_db/…）
set -euo pipefail
ROOT="$1"; mkdir -p "$ROOT/work/h14_bar_by_bar_out"; cd "$ROOT/work"
ln -sfn ../data/ex_usdc_286/extracted/cache_v3 cache_v3
ln -sfn ../data/ex_usdc_286_4h_volccyquote.sqlite vol4h_all_286.sqlite
ln -sfn ../data/funding_db/funding_archive_full_1049539_v1_11_r5.sqlite funding_all_286.sqlite
# 另需 work/h14_qualified_universe_v1.json（deps 內同名檔）與 work/h14_v132_release/（引擎讀取名單用，不隨本分支發佈）
# 執行：cd H47bB_anti_chase_gate && GROK_DATA_ROOT="$ROOT" python3 h47bb_anti_chase_gate.py
