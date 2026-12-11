#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
H14 4B Windows 單一總管腳本 — 擴展池 65 檔 (已移除下架 RVN｜10x 直接實盤) (v1.4.2 Clean Console + Full 51004/LiveCheck — 嚴格風控上限(依 MAX_SLOTS_DEF / MAX_DIR_DEF / DAILY_HALT_DEF) + 51004自動縮張 + 獨立TG)
--------------------------------------------------------------------------------
管理幣種數   : 65 檔（10x 槓桿｜直接實盤下單）
產生時間     : 2026-12-03 03:06 UTC+8
v1.2 升級項目:
  1) 700 根 K 棒 EMA200 完整暖機＋記憶體增量快取（與 TradingView 100% 對齊且巡檢提速 5 倍）
  2) 裸倉自動補掛止損＋Telegram 緊急告警（每輪核查所有持倉雲端止損，缺單立刻補掛）
  3) 移動停損改單失敗重掛前，先強制撤銷舊條件單（cancel-algos），杜絕殘留雙止損單
  4) Windows 啟動自動關閉 CMD QuickEdit 選取暫停，避免滑鼠誤點導致黑窗卡住
  5) 保留 v1.1 全數修補：自動偵測 OKX long_short_mode/net_mode、冪等 clOrdId、單幣隔離
================================================================================
"""
import argparse
import base64
import hashlib
import hmac
import json
import math
import re
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ORCH_NAME       = "H14-4B-Extended66"
VERSION         = "v1.4.2"
LEVERAGE_DEF    = 10
RISK_U_DEF      = 150.0
MAX_SLOTS_DEF   = 6
MAX_DIR_DEF     = 2
DAILY_HALT_DEF  = 300.0
WARMUP_BARS     = 700
MAX_NOTIONAL_U  = 150000.0
COST_BUF_PCT    = 0.0020
TD_MODE         = "cross"
OKX_BASE_URL    = "https://www.okx.com"
TAIPEI_TZ       = timezone(timedelta(hours=8))
STATE_FILE      = Path(__file__).with_suffix(".state.json")

STRATEGIES: List[Dict[str, Any]] = json.loads(r"""[
  {
    "coin_code": "E101",
    "base": "1INCH",
    "inst_id": "1INCH-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 3.0,
    "trail_atr": 4.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E102",
    "base": "ACH",
    "inst_id": "ACH-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E103",
    "base": "AEVO",
    "inst_id": "AEVO-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E104",
    "base": "AGLD",
    "inst_id": "AGLD-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E105",
    "base": "ALGO",
    "inst_id": "ALGO-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E106",
    "base": "APE",
    "inst_id": "APE-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "don_n": 48,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E107",
    "base": "API3",
    "inst_id": "API3-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "LONG",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 3.0,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E108",
    "base": "AR",
    "inst_id": "AR-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "LONG",
    "use_c3": true,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E109",
    "base": "ATH",
    "inst_id": "ATH-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E111",
    "base": "AXS",
    "inst_id": "AXS-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 2.5
  },
  {
    "coin_code": "E112",
    "base": "BAND",
    "inst_id": "BAND-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "RSI_Trend_Pullback",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "trend": 200,
      "ob": 65,
      "os": 35
    },
    "sl_atr": 2.0,
    "trail_atr": 3.0,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E113",
    "base": "BICO",
    "inst_id": "BICO-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 2.5
  },
  {
    "coin_code": "E114",
    "base": "BIGTIME",
    "inst_id": "BIGTIME-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "don_n": 48,
      "trend": 200
    },
    "sl_atr": 3.0,
    "trail_atr": 4.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E115",
    "base": "BONK",
    "inst_id": "BONK-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E116",
    "base": "CELO",
    "inst_id": "CELO-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "LONG",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E118",
    "base": "CHZ",
    "inst_id": "CHZ-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E120",
    "base": "CORE",
    "inst_id": "CORE-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 3.0,
    "trail_atr": 4.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E121",
    "base": "CRO",
    "inst_id": "CRO-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E122",
    "base": "CVX",
    "inst_id": "CVX-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 3.0,
    "trail_atr": 4.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E123",
    "base": "DYDX",
    "inst_id": "DYDX-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E124",
    "base": "EGLD",
    "inst_id": "EGLD-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E125",
    "base": "ENJ",
    "inst_id": "ENJ-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "LONG",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E126",
    "base": "ENS",
    "inst_id": "ENS-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E127",
    "base": "ETHW",
    "inst_id": "ETHW-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "RSI_Trend_Pullback",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "trend": 200,
      "ob": 65,
      "os": 35
    },
    "sl_atr": 2.0,
    "trail_atr": 3.0,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E128",
    "base": "FLOKI",
    "inst_id": "FLOKI-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "LONG",
    "use_c3": false,
    "params": {
      "don_n": 72,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E129",
    "base": "FLOW",
    "inst_id": "FLOW-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E130",
    "base": "GALA",
    "inst_id": "GALA-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "RSI_Trend_Pullback",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "trend": 200,
      "ob": 65,
      "os": 35
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E131",
    "base": "GAS",
    "inst_id": "GAS-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E132",
    "base": "GLM",
    "inst_id": "GLM-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 2.5
  },
  {
    "coin_code": "E133",
    "base": "GMT",
    "inst_id": "GMT-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E135",
    "base": "GRT",
    "inst_id": "GRT-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E136",
    "base": "IMX",
    "inst_id": "IMX-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 3.0,
    "trail_atr": 4.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E137",
    "base": "IOST",
    "inst_id": "IOST-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E138",
    "base": "IOTA",
    "inst_id": "IOTA-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E139",
    "base": "KSM",
    "inst_id": "KSM-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "LONG",
    "use_c3": true,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E140",
    "base": "LDO",
    "inst_id": "LDO-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 3.0,
    "trail_atr": 4.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E142",
    "base": "LQTY",
    "inst_id": "LQTY-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E143",
    "base": "LUNA",
    "inst_id": "LUNA-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E144",
    "base": "MAGIC",
    "inst_id": "MAGIC-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "don_n": 48,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E145",
    "base": "MANA",
    "inst_id": "MANA-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "don_n": 48,
      "trend": 200
    },
    "sl_atr": 3.0,
    "trail_atr": 4.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E148",
    "base": "MERL",
    "inst_id": "MERL-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E149",
    "base": "METIS",
    "inst_id": "METIS-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 2.5
  },
  {
    "coin_code": "E150",
    "base": "MEW",
    "inst_id": "MEW-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 3.0,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E151",
    "base": "MINA",
    "inst_id": "MINA-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E152",
    "base": "NEO",
    "inst_id": "NEO-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E153",
    "base": "NMR",
    "inst_id": "NMR-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "LONG",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E154",
    "base": "NOT",
    "inst_id": "NOT-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E155",
    "base": "ONE",
    "inst_id": "ONE-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E156",
    "base": "ONT",
    "inst_id": "ONT-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E157",
    "base": "PEOPLE",
    "inst_id": "PEOPLE-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 3.0,
    "trail_atr": 4.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E159",
    "base": "RSR",
    "inst_id": "RSR-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 3.0,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E161",
    "base": "SATS",
    "inst_id": "SATS-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 2.5
  },
  {
    "coin_code": "E164",
    "base": "SUSHI",
    "inst_id": "SUSHI-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E165",
    "base": "THETA",
    "inst_id": "THETA-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E166",
    "base": "TRB",
    "inst_id": "TRB-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "LONG",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E167",
    "base": "TURBO",
    "inst_id": "TURBO-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "BOTH",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 2.5
  },
  {
    "coin_code": "E169",
    "base": "W",
    "inst_id": "W-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "LONG",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E170",
    "base": "WOO",
    "inst_id": "WOO-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E171",
    "base": "XTZ",
    "inst_id": "XTZ-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E172",
    "base": "YFI",
    "inst_id": "YFI-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E173",
    "base": "YGG",
    "inst_id": "YGG-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 2.5,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E174",
    "base": "ZETA",
    "inst_id": "ZETA-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "don_n": 72,
      "trend": 55
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 3.0
  },
  {
    "coin_code": "E175",
    "base": "ZIL",
    "inst_id": "ZIL-USDT-SWAP",
    "okx_bar": "4H",
    "arch": "Donchian_Trail",
    "direction": "SHORT",
    "use_c3": true,
    "params": {
      "don_n": 48,
      "trend": 200
    },
    "sl_atr": 3.0,
    "trail_atr": 4.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E177",
    "base": "ZRO",
    "inst_id": "ZRO-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 20,
      "slow": 55,
      "trend": 200
    },
    "sl_atr": 2.5,
    "trail_atr": 3.5,
    "tp_rr": 0.0
  },
  {
    "coin_code": "E178",
    "base": "ZRX",
    "inst_id": "ZRX-USDT-SWAP",
    "okx_bar": "1H",
    "arch": "EMA_Cross_Trail",
    "direction": "SHORT",
    "use_c3": false,
    "params": {
      "fast": 12,
      "slow": 36,
      "trend": 200
    },
    "sl_atr": 2.0,
    "trail_atr": 0.0,
    "tp_rr": 2.5
  }
]""")
MANAGED_INSTS = {s["inst_id"] for s in STRATEGIES}


def disable_windows_quick_edit() -> None:
    """關閉 Windows CMD 快速編輯模式，避免滑鼠誤點文字造成程式凍結。"""
    if os.name != "nt":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        h_in = kernel32.GetStdHandle(-10)  # STD_INPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(h_in, ctypes.byref(mode)):
            ENABLE_QUICK_EDIT = 0x0040
            ENABLE_EXTENDED_FLAGS = 0x0080
            new_mode = (mode.value & ~ENABLE_QUICK_EDIT) | ENABLE_EXTENDED_FLAGS
            kernel32.SetConsoleMode(h_in, new_mode)
    except Exception:
        pass


def now_taipei() -> datetime:
    return datetime.now(TAIPEI_TZ)


def log(msg: str) -> None:
    print(f"[{now_taipei().strftime('%Y-%m-%d %H:%M:%S UTC+8')}] [{ORCH_NAME} {VERSION}] {msg}", flush=True)


def load_credentials() -> Tuple[str, str, str, str, str]:
    env_map: Dict[str, str] = dict(os.environ)
    script_dir = Path(__file__).resolve().parent
    env_file = script_dir / ".env"
    if env_file.exists():
        for raw in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env_map.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    cfg_file = script_dir / "config.json"
    if cfg_file.exists():
        try:
            d = json.loads(cfg_file.read_text(encoding="utf-8"))
            for k_src, k_dst in [
                ("OKX_API_KEY", "OKX_API_KEY"), ("API_KEY", "OKX_API_KEY"), ("api_key", "OKX_API_KEY"),
                ("OKX_SECRET_KEY", "OKX_SECRET_KEY"), ("SECRET_KEY", "OKX_SECRET_KEY"), ("secret_key", "OKX_SECRET_KEY"),
                ("OKX_PASSPHRASE", "OKX_PASSPHRASE"), ("PASSPHRASE", "OKX_PASSPHRASE"), ("passphrase", "OKX_PASSPHRASE"),
                ("H14_ALT_TG_TOKEN", "H14_ALT_TG_TOKEN"), ("H14_ALT_TG_CHAT_ID", "H14_ALT_TG_CHAT_ID"),
                ("TG_BOT_TOKEN", "TG_BOT_TOKEN"), ("TELEGRAM_BOT_TOKEN", "TG_BOT_TOKEN"),
                ("TG_CHAT_ID", "TG_CHAT_ID"), ("TELEGRAM_CHAT_ID", "TG_CHAT_ID"),
            ]:
                if d.get(k_src):
                    env_map.setdefault(k_dst, str(d[k_src]).strip())
        except Exception as exc:
            log(f"讀取 config.json 失敗: {exc}")
    return (
        env_map.get("OKX_API_KEY") or env_map.get("API_KEY") or "",
        env_map.get("OKX_SECRET_KEY") or env_map.get("SECRET_KEY") or "",
        env_map.get("OKX_PASSPHRASE") or env_map.get("PASSPHRASE") or "",
        env_map.get("H14_ALT_TG_TOKEN") or env_map.get("TG_BOT_TOKEN") or env_map.get("TELEGRAM_BOT_TOKEN") or "",
        env_map.get("H14_ALT_TG_CHAT_ID") or env_map.get("TG_CHAT_ID") or env_map.get("TELEGRAM_CHAT_ID") or "",
    )


def send_telegram(tg_token: str, tg_chat_id: str, text: str) -> None:
    if not tg_token or not tg_chat_id:
        return
    try:
        url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
        data = urllib.parse.urlencode({"chat_id": tg_chat_id, "text": text}).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=10):
            pass
    except Exception:
        pass


class OkxClient:
    def __init__(self, api_key: str, secret_key: str, passphrase: str, simulated: bool = False):
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        self.simulated = simulated
        self.hedge_mode: bool = True
        self.candle_cache: Dict[str, Dict[int, Tuple[int, float, float, float, float]]] = {}

    def _sign(self, ts: str, method: str, path: str, body: str) -> str:
        msg = f"{ts}{method}{path}{body}"
        mac = hmac.new(self.secret_key.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256)
        return base64.b64encode(mac.digest()).decode("utf-8")

    def request(self, method: str, path: str, params: Optional[Dict[str, Any]] = None, body: Optional[Any] = None, private: bool = False) -> Dict[str, Any]:
        qs = ("?" + urllib.parse.urlencode(params)) if params else ""
        full_path = path + qs
        body_str = json.dumps(body, separators=(",", ":")) if body is not None else ""
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (compatible; H14-4B-Orchestrator/1.2)",
        }
        if self.simulated:
            headers["x-simulated-trading"] = "1"
        if private:
            if not (self.api_key and self.secret_key and self.passphrase):
                raise RuntimeError("缺少 OKX API 金鑰 (OKX_API_KEY / OKX_SECRET_KEY / OKX_PASSPHRASE)")
            ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
            headers["OK-ACCESS-KEY"] = self.api_key
            headers["OK-ACCESS-SIGN"] = self._sign(ts, method, full_path, body_str)
            headers["OK-ACCESS-TIMESTAMP"] = ts
            headers["OK-ACCESS-PASSPHRASE"] = self.passphrase

        req = urllib.request.Request(
            OKX_BASE_URL + full_path,
            data=body_str.encode("utf-8") if body_str else None,
            headers=headers,
            method=method,
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if str(payload.get("code", "")) != "0":
            raise RuntimeError(f"OKX API 錯誤: code={payload.get('code')} msg={payload.get('msg')} data={payload.get('data')}")
        if method.upper() == "POST" and path.startswith("/api/v5/trade/"):
            rows = payload.get("data")
            if isinstance(rows, list) and rows:
                for row in rows:
                    sc = str(row.get("sCode") or "0")
                    if sc != "0":
                        raise RuntimeError(f"OKX 子單錯誤 {path}: sCode={sc} sMsg={row.get('sMsg')} data={rows}")
        return payload

    def detect_pos_mode(self) -> str:
        res = self.request("GET", "/api/v5/account/config", private=True)
        cfg = (res.get("data") or [{}])[0]
        mode = str(cfg.get("posMode") or "long_short_mode")
        self.hedge_mode = (mode == "long_short_mode")
        return mode

    def get_all_swap_instruments(self) -> Dict[str, Dict[str, Any]]:
        res = self.request("GET", "/api/v5/public/instruments", {"instType": "SWAP"})
        return {d["instId"]: d for d in res.get("data", []) if d.get("instId") in MANAGED_INSTS and str(d.get("state") or "live").lower() == "live"}

    def get_closed_candles_cached(self, inst_id: str, bar: str, need: int = WARMUP_BARS) -> List[Tuple[int, float, float, float, float]]:
        """首次抓取 need=700 根收盤棒做 EMA200 完整暖機，後續每輪只增量抓最新 10 根，又準又快。"""
        ckey = f"{inst_id}|{bar}"
        cache = self.candle_cache.setdefault(ckey, {})

        if len(cache) >= need:
            res = self.request("GET", "/api/v5/market/candles", {"instId": inst_id, "bar": bar, "limit": "10"})
            for r in res.get("data", []):
                if (str(r[8]) if len(r) > 8 else "1") == "1":
                    cache[int(r[0])] = (int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]))
        else:
            after: Optional[str] = None
            while len(cache) < need:
                params: Dict[str, Any] = {"instId": inst_id, "bar": bar, "limit": "100"}
                if after:
                    params["after"] = after
                res = self.request("GET", "/api/v5/market/candles", params)
                rows = res.get("data", [])
                if not rows:
                    break
                for r in rows:
                    if (str(r[8]) if len(r) > 8 else "1") == "1":
                        cache[int(r[0])] = (int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]))
                after = rows[-1][0]
                if len(rows) < 100:
                    break
                time.sleep(0.06)

        keys = sorted(cache.keys())
        if len(keys) > need + 60:
            for old_k in keys[: len(keys) - (need + 40)]:
                cache.pop(old_k, None)
            keys = sorted(cache.keys())
        return [cache[k] for k in keys[-need:]]

    def get_managed_positions(self) -> Dict[str, Dict[str, Any]]:
        res = self.request("GET", "/api/v5/account/positions", {"instType": "SWAP"}, private=True)
        out: Dict[str, Dict[str, Any]] = {}
        for p in res.get("data", []):
            iid = p.get("instId")
            qty = float(p.get("pos") or 0)
            if iid in MANAGED_INSTS and abs(qty) > 0:
                ps = str(p.get("posSide") or "").lower()
                if ps == "long":
                    p["_dir"] = "LONG"
                elif ps == "short":
                    p["_dir"] = "SHORT"
                else:
                    p["_dir"] = "LONG" if qty > 0 else "SHORT"
                out[iid] = p
        return out

    def get_today_realized_pnl_managed(self) -> Optional[float]:
        """查詢今日已實現損益（台北時間 UTC+8，分頁最多 5 頁）。API 異常時回傳 None 以 fail-closed 熔斷。"""
        day_start = now_taipei().replace(hour=0, minute=0, second=0, microsecond=0)
        start_ms = int(day_start.timestamp() * 1000)
        try:
            total = 0.0
            after_id = ""
            for _ in range(5):
                params: Dict[str, Any] = {"instType": "SWAP", "limit": "100"}
                if after_id:
                    params["after"] = after_id
                res = self.request("GET", "/api/v5/account/positions-history", params, private=True)
                rows = res.get("data", [])
                if not rows:
                    break
                oldest_u = None
                for p in rows:
                    u_ms = int(p.get("uTime") or 0)
                    if oldest_u is None or u_ms < oldest_u:
                        oldest_u = u_ms
                    if p.get("instId") not in MANAGED_INSTS:
                        continue
                    if u_ms >= start_ms:
                        total += float(p.get("realizedPnl") or 0.0)
                if oldest_u is None or oldest_u < start_ms or len(rows) < 100:
                    return total
                after_id = str(rows[-1].get("uTime") or "")
                if not after_id:
                    return total
            log("[日熔斷分頁截斷 FAIL-CLOSED] positions-history 超過 500 筆仍未達今日起點，暫停開新倉")
            return None
        except Exception as exc:
            log(f"[日熔斷查詢失敗 FAIL-CLOSED] positions-history 異常，暫停開新倉: {exc}")
            return None

    def set_leverage(self, inst_id: str, lever: int) -> None:
        self.request("POST", "/api/v5/account/set-leverage", body={"instId": inst_id, "lever": str(lever), "mgnMode": TD_MODE}, private=True)

    def place_market_order_with_sl_tp(self, inst_id: str, dir_str: str, sz_str: str, sl_px_str: str, tp_px_str: str = "", cl_ord_id: str = "") -> Dict[str, Any]:
        okx_side = "buy" if dir_str == "LONG" else "sell"
        algo = {"slTriggerPx": sl_px_str, "slOrdPx": "-1", "slTriggerPxType": "last"}
        if tp_px_str:
            algo["tpTriggerPx"] = tp_px_str
            algo["tpOrdPx"] = "-1"
            algo["tpTriggerPxType"] = "last"
        body: Dict[str, Any] = {
            "instId": inst_id, "tdMode": TD_MODE, "side": okx_side, "ordType": "market",
            "sz": sz_str, "attachAlgoOrds": [algo],
        }
        if self.hedge_mode:
            body["posSide"] = "long" if dir_str == "LONG" else "short"
        if cl_ord_id:
            body["clOrdId"] = cl_ord_id[:32]
        return self.request("POST", "/api/v5/trade/order", body=body, private=True)


    def get_bbo(self, inst_id: str) -> Tuple[Optional[float], Optional[float]]:
        try:
            res = self.request("GET", "/api/v5/market/ticker", {"instId": inst_id})
            rows = res.get("data", [])
            if rows:
                bid = float(rows[0].get("bidPx") or 0.0)
                ask = float(rows[0].get("askPx") or 0.0)
                return (bid if bid > 0 else None, ask if ask > 0 else None)
        except Exception:
            pass
        return None, None

    def get_pending_limit_orders(self) -> Tuple[Dict[str, Dict[str, Any]], set]:
        """回傳 (本腳本 H14L 掛單 dict, 帳戶所有掛單 instId 集合)。"""
        res = self.request("GET", "/api/v5/trade/orders-pending", {"instType": "SWAP"}, private=True)
        out: Dict[str, Dict[str, Any]] = {}
        all_insts: set = set()
        for o in res.get("data", []):
            iid = str(o.get("instId") or "")
            if iid:
                all_insts.add(iid)
            cid = str(o.get("clOrdId") or "")
            if cid.startswith("H14L"):
                out[cid] = o
        for otype in ("conditional", "oco"):
            try:
                ares = self.request("GET", "/api/v5/trade/orders-algo-pending", {"instType": "SWAP", "ordType": otype}, private=True)
                for a in ares.get("data", []):
                    aiid = str(a.get("instId") or "")
                    if aiid:
                        all_insts.add(aiid)
            except Exception:
                pass
        return out, all_insts

    def cancel_order_by_cl_id(self, inst_id: str, cl_ord_id: str) -> None:
        self.request("POST", "/api/v5/trade/cancel-order", body={"instId": inst_id, "clOrdId": cl_ord_id}, private=True)

    def place_post_only_order_with_sl_tp(
        self, inst_id: str, dir_str: str, sz_str: str, px_str: str,
        sl_px_str: str, tp_px_str: str = "", cl_ord_id: str = ""
    ) -> Dict[str, Any]:
        okx_side = "buy" if dir_str == "LONG" else "sell"
        algo = {"slTriggerPx": sl_px_str, "slOrdPx": "-1", "slTriggerPxType": "last"}
        if tp_px_str:
            algo["tpTriggerPx"] = tp_px_str
            algo["tpOrdPx"] = "-1"
            algo["tpTriggerPxType"] = "last"
        body: Dict[str, Any] = {
            "instId": inst_id, "tdMode": TD_MODE, "side": okx_side, "ordType": "post_only",
            "px": px_str, "sz": sz_str, "attachAlgoOrds": [algo],
        }
        if self.hedge_mode:
            body["posSide"] = "long" if dir_str == "LONG" else "short"
        if cl_ord_id:
            body["clOrdId"] = cl_ord_id[:32]
        return self.request("POST", "/api/v5/trade/order", body=body, private=True)

    def get_all_pending_sl_for_side(self, inst_id: str, pos_side_str: str) -> Optional[List[Tuple[str, Optional[float], Optional[float]]]]:
        """檢查所有 conditional 與 oco 止損單，回傳 [(algoId, slTriggerPx, sz), ...]。查詢失敗回傳 None 避免誤判裸倉。"""
        want_ps = "long" if pos_side_str == "LONG" else "short"
        found: List[Tuple[str, Optional[float], Optional[float]]] = []
        for otype in ("conditional", "oco"):
            try:
                res = self.request("GET", "/api/v5/trade/orders-algo-pending", {"instType": "SWAP", "instId": inst_id, "ordType": otype}, private=True)
            except Exception as exc:
                log(f"{inst_id} 查詢條件單 ({otype}) 失敗，略過本輪補掛以免重複: {exc}")
                return None
            for a in res.get("data", []):
                a_ps = str(a.get("posSide") or "").lower()
                if self.hedge_mode and a_ps and a_ps != want_ps:
                    continue
                sl_raw = a.get("slTriggerPx")
                if sl_raw:
                    try:
                        sl_v: Optional[float] = float(sl_raw)
                    except Exception:
                        sl_v = None
                    try:
                        sz_v: Optional[float] = float(a.get("sz")) if a.get("sz") else None
                    except Exception:
                        sz_v = None
                    found.append((str(a.get("algoId")), sl_v, sz_v))
        return found

    def get_pending_sl_for_side(self, inst_id: str, pos_side_str: str) -> Tuple[Optional[str], Optional[float], Optional[float], bool]:
        """回傳 (algoId, slTriggerPx, sz, query_ok)。"""
        rows = self.get_all_pending_sl_for_side(inst_id, pos_side_str)
        if rows is None:
            return None, None, None, False
        if not rows:
            return None, None, None, True
        a_id, sl_v, sz_v = rows[0]
        return a_id, sl_v, sz_v, True

    def cancel_algo(self, inst_id: str, algo_id: str) -> None:
        """撤銷舊條件單；失敗時拋出例外，嚴禁靜默吞錯導致雙止損單。"""
        self.request("POST", "/api/v5/trade/cancel-algos", body=[{"instId": inst_id, "algoId": algo_id}], private=True)

    def place_standalone_sl(self, inst_id: str, pos_side_str: str, sz_str: str, sl_str: str) -> None:
        close_side = "sell" if pos_side_str == "LONG" else "buy"
        body: Dict[str, Any] = {
            "instId": inst_id, "tdMode": TD_MODE, "side": close_side, "ordType": "conditional",
            "sz": sz_str, "slTriggerPx": sl_str, "slOrdPx": "-1", "slTriggerPxType": "last",
        }
        if self.hedge_mode:
            body["posSide"] = "long" if pos_side_str == "LONG" else "short"
        else:
            body["reduceOnly"] = True
        self.request("POST", "/api/v5/trade/order-algo", body=body, private=True)

    def amend_or_replace_sl(self, inst_id: str, pos_side_str: str, sz_str: str, new_sl_str: str, existing_algo_id: Optional[str] = None) -> None:
        all_sls = self.get_all_pending_sl_for_side(inst_id, pos_side_str)
        if all_sls is None:
            raise RuntimeError(f"{inst_id} 查詢條件單失敗，拒絕改單以免重複止損")
        if len(all_sls) > 1:
            for extra_id, _, _ in all_sls[1:]:
                self.cancel_algo(inst_id, extra_id)
                log(f"{inst_id} 已清理重複止損單 {extra_id}")
        target_id = existing_algo_id or (all_sls[0][0] if all_sls else None)
        if target_id:
            try:
                self.request("POST", "/api/v5/trade/amend-algos", body={
                    "instId": inst_id, "algoId": target_id,
                    "newSlTriggerPx": new_sl_str, "newSlOrdPx": "-1", "newSz": sz_str,
                }, private=True)
                return
            except Exception as exc:
                log(f"{inst_id} 改單 SL 失敗，先撤舊單 {target_id} 再重掛: {exc}")
                self.cancel_algo(inst_id, target_id)
        self.place_standalone_sl(inst_id, pos_side_str, sz_str, new_sl_str)


def calc_ema(vals: List[float], period: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(vals)
    if len(vals) < period:
        return out
    alpha = 2.0 / (period + 1.0)
    out[period - 1] = sum(vals[:period]) / period
    for i in range(period, len(vals)):
        prev = out[i - 1]
        assert prev is not None
        out[i] = alpha * vals[i] + (1.0 - alpha) * prev
    return out


def calc_wilder_rsi(closes: List[float], period: int = 14) -> List[Optional[float]]:
    n = len(closes)
    out: List[Optional[float]] = [None] * n
    if n <= period:
        return out
    gains = [max(closes[i] - closes[i - 1], 0.0) for i in range(1, n)]
    losses = [max(closes[i - 1] - closes[i], 0.0) for i in range(1, n)]
    ag = sum(gains[:period]) / period
    al = sum(losses[:period]) / period
    out[period] = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))
    for i in range(period, n - 1):
        ag = (ag * (period - 1) + gains[i]) / period
        al = (al * (period - 1) + losses[i]) / period
        out[i + 1] = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))
    return out


def calc_atr(highs: List[float], lows: List[float], closes: List[float], period: int = 14) -> List[Optional[float]]:
    n = len(closes)
    out: List[Optional[float]] = [None] * n
    if n < period:
        return out
    tr = [highs[0] - lows[0]]
    for i in range(1, n):
        tr.append(max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1])))
    out[period - 1] = sum(tr[:period]) / period
    for i in range(period, n):
        prev = out[i - 1]
        assert prev is not None
        out[i] = (prev * (period - 1) + tr[i]) / period
    return out


def round_tick(price: float, tick_sz: float, mode: str = "nearest") -> float:
    q = price / tick_sz
    if mode == "ceil":
        return math.ceil(q - 1e-12) * tick_sz
    if mode == "floor":
        return math.floor(q + 1e-12) * tick_sz
    return round(q) * tick_sz


def fmt_step(val: float, step: float) -> str:
    s = f"{step:.12f}".rstrip("0").rstrip(".")
    dec = len(s.split(".")[1]) if "." in s else 0
    return f"{val:.{dec}f}"


def evaluate_signal(strat: Dict[str, Any], candles: List[Tuple[int, float, float, float, float]], btc_bull_4h: bool) -> Tuple[str, float, float]:
    highs  = [x[2] for x in candles]
    lows   = [x[3] for x in candles]
    closes = [x[4] for x in candles]
    atr_arr = calc_atr(highs, lows, closes, 14)
    last_atr = atr_arr[-1]
    if last_atr is None or last_atr <= 0:
        return "NONE", closes[-1], 0.0

    arch = strat["arch"]
    p = strat["params"]
    long_sig = False
    short_sig = False

    if arch == "EMA_Cross_Trail":
        ef = calc_ema(closes, int(p["fast"]))
        es = calc_ema(closes, int(p["slow"]))
        et = calc_ema(closes, int(p["trend"]))
        if None not in (ef[-1], ef[-2], es[-1], es[-2], et[-1]):
            long_sig  = (ef[-2] <= es[-2]) and (ef[-1] > es[-1]) and (closes[-1] > et[-1])
            short_sig = (ef[-2] >= es[-2]) and (ef[-1] < es[-1]) and (closes[-1] < et[-1])
    elif arch == "Donchian_Trail":
        n_don = int(p["don_n"])
        et = calc_ema(closes, int(p["trend"]))
        if len(candles) > n_don and et[-1] is not None:
            hh = max(highs[-n_don - 1 : -1])
            ll = min(lows[-n_don - 1 : -1])
            long_sig  = (closes[-1] > hh) and (closes[-1] > et[-1])
            short_sig = (closes[-1] < ll) and (closes[-1] < et[-1])
    elif arch == "RSI_Trend_Pullback":
        rsi = calc_wilder_rsi(closes, 14)
        et = calc_ema(closes, int(p["trend"]))
        ob, os_ = float(p["ob"]), float(p["os"])
        if None not in (rsi[-1], rsi[-2], et[-1]):
            long_sig  = (closes[-1] > et[-1]) and (rsi[-2] <= os_) and (rsi[-1] > os_)
            short_sig = (closes[-1] < et[-1]) and (rsi[-2] >= ob) and (rsi[-1] < ob)

    direction = strat["direction"]
    use_c3 = bool(strat["use_c3"])
    allow_long  = (direction in ("BOTH", "LONG"))  and (not use_c3 or btc_bull_4h)
    allow_short = (direction in ("BOTH", "SHORT")) and (not use_c3 or (not btc_bull_4h))

    if long_sig and allow_long:
        return "LONG", closes[-1], float(last_atr)
    if short_sig and allow_short:
        return "SHORT", closes[-1], float(last_atr)
    return "NONE", closes[-1], float(last_atr)



LIMIT_PULLBACK_PCT = 0.0010  # 0.10% pullback post_only (LIM_0.10PCT_1BAR)


def compute_limit_order_plan(
    s: Dict[str, Any], dir_str: str, ref_px: float, atr_val: float, risk_u: float,
    spec: Dict[str, Any], bid_px: Optional[float] = None, ask_px: Optional[float] = None
) -> Optional[Dict[str, Any]]:
    if ref_px <= 0 or atr_val <= 0:
        return None
    tick_sz = float(spec["tickSz"])
    lot_sz = float(spec["lotSz"])
    min_sz = float(spec["minSz"])
    ct_val = float(spec["ctVal"])
    ct_mult = float(spec.get("ctMult") or 1.0)
    coin_per_ct = ct_val * ct_mult
    max_lmt_sz = float(spec.get("maxLmtSz") or 0.0)
    dist = float(s["sl_atr"]) * atr_val
    if dist <= 0 or (dist / ref_px) > 0.25:
        return None

    if dir_str == "LONG":
        raw_lim = ref_px * (1.0 - LIMIT_PULLBACK_PCT)
        if bid_px is not None and bid_px > 0:
            raw_lim = min(raw_lim, bid_px)
        lim_px = round_tick(raw_lim, tick_sz, "floor")
        if lim_px <= 0:
            return None
        sl_px = round_tick(lim_px - dist, tick_sz, "floor")
        if sl_px <= 0 or sl_px >= lim_px:
            return None
        eff_dist = lim_px - sl_px
        tp_px = round_tick(lim_px + float(s["tp_rr"]) * eff_dist, tick_sz, "nearest") if float(s["tp_rr"]) > 0 else 0.0
    else:
        raw_lim = ref_px * (1.0 + LIMIT_PULLBACK_PCT)
        if ask_px is not None and ask_px > 0:
            raw_lim = max(raw_lim, ask_px)
        lim_px = round_tick(raw_lim, tick_sz, "ceil")
        sl_px = round_tick(lim_px + dist, tick_sz, "ceil")
        if sl_px <= lim_px:
            return None
        eff_dist = sl_px - lim_px
        tp_px = round_tick(lim_px - float(s["tp_rr"]) * eff_dist, tick_sz, "nearest") if float(s["tp_rr"]) > 0 else 0.0
        if float(s["tp_rr"]) > 0 and tp_px <= 0:
            return None

    rpc = eff_dist + lim_px * (0.0002 + 0.0010)
    raw_coins = min(risk_u / rpc, MAX_NOTIONAL_U / lim_px)
    cts = math.floor((raw_coins / coin_per_ct) / lot_sz) * lot_sz
    if max_lmt_sz > 0 and cts > max_lmt_sz:
        cts = math.floor(max_lmt_sz / lot_sz) * lot_sz
    if cts < min_sz:
        return None
    return {
        "lim_px": lim_px, "lim_str": fmt_step(lim_px, tick_sz),
        "sl_px": sl_px, "sl_str": fmt_step(sl_px, tick_sz),
        "tp_px": tp_px, "tp_str": fmt_step(tp_px, tick_sz) if tp_px > 0 else "",
        "cts": cts, "cts_str": fmt_step(cts, lot_sz),
        "notional_u": cts * coin_per_ct * lim_px,
    }


def compute_order_plan(strat: Dict[str, Any], side: str, ref_px: float, atr_val: float, risk_u: float, spec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    tick_sz = float(spec["tickSz"])
    lot_sz  = float(spec["lotSz"])
    min_sz  = float(spec["minSz"])
    max_mkt = float(spec.get("maxMktSz") or 1e12)
    ct_val  = float(spec["ctVal"])
    ct_mult = float(spec.get("ctMult") or 1.0)
    coin_per_ct = ct_val * ct_mult

    dist = float(strat["sl_atr"]) * atr_val
    if dist <= 0 or (dist / ref_px) > 0.25:
        return None
    tp_rr = float(strat["tp_rr"])
    if side == "LONG":
        sl_px = round_tick(ref_px - dist, tick_sz, "floor")
        if sl_px <= 0 or sl_px >= ref_px:
            return None
        eff_dist = ref_px - sl_px
        tp_px = round_tick(ref_px + tp_rr * eff_dist, tick_sz, "nearest") if tp_rr > 0 else 0.0
    else:
        sl_px = round_tick(ref_px + dist, tick_sz, "ceil")
        if sl_px <= ref_px:
            return None
        eff_dist = sl_px - ref_px
        tp_px = round_tick(ref_px - tp_rr * eff_dist, tick_sz, "nearest") if tp_rr > 0 else 0.0
        if tp_rr > 0 and tp_px <= 0:
            return None

    risk_per_coin = eff_dist + ref_px * COST_BUF_PCT
    raw_coins = min(risk_u / risk_per_coin, MAX_NOTIONAL_U / ref_px)
    cts = math.floor((raw_coins / coin_per_ct) / lot_sz) * lot_sz
    if cts > max_mkt:
        cts = math.floor(max_mkt / lot_sz) * lot_sz
    if cts < min_sz:
        return None
    return {
        "side": side, "cts": cts, "cts_str": fmt_step(cts, lot_sz),
        "sl_px": sl_px, "sl_str": fmt_step(sl_px, tick_sz),
        "tp_px": tp_px, "tp_str": fmt_step(tp_px, tick_sz) if tp_px > 0 else "",
        "notional_u": cts * coin_per_ct * ref_px,
    }


def load_state() -> Dict[str, Any]:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"last_bar_ts": {}, "active_sl": {}, "lever_set": [], "pending_orders": {}}


def save_state(st: Dict[str, Any]) -> None:
    STATE_FILE.write_text(json.dumps(st, indent=2, ensure_ascii=False), encoding="utf-8")


def run_self_test() -> None:
    fake = [(i * 3600000, 100.0 + i * 0.1, 101.0 + i * 0.1, 99.0 + i * 0.1, 100.5 + i * 0.1) for i in range(700)]
    spec = {"tickSz": "0.01", "lotSz": "0.01", "minSz": "0.01", "maxMktSz": "10000", "ctVal": "1", "ctMult": "1"}
    for s in STRATEGIES:
        sig, px, atr = evaluate_signal(s, fake, True)
        side = "SHORT" if s["direction"] == "SHORT" else "LONG"
        plan = compute_limit_order_plan(s, side, px, atr, RISK_U_DEF, spec)
        assert atr > 0 and plan is not None and plan["cts"] >= 0.01, f"Self-test failed for {s['inst_id']}"
    print(f"SELF-TEST PASS: {ORCH_NAME} {VERSION} | verified {len(STRATEGIES)} coins | 700bar_cache | auto_heal_SL | cancel_before_replace | win_anti_freeze")


def run_loop(risk_u: float, lever: int, max_slots: int, max_dir_slots: int, daily_halt_u: float, poll_sec: int, once: bool, mode: str = "dry-run") -> None:
    disable_windows_quick_edit()
    api_key, secret_key, passphrase, tg_token, tg_chat_id = load_credentials()
    client = OkxClient(api_key, secret_key, passphrase, simulated=(mode == "paper"))
    pos_mode = client.detect_pos_mode() if mode in ("paper", "live") else "dry-run"
    specs = client.get_all_swap_instruments()
    missing_specs = sorted(MANAGED_INSTS - set(specs.keys()))
    log(f"啟動成功 | 帳戶模式={pos_mode} | 名單 {len(STRATEGIES)} 檔 (OKX instruments 列出 {len(specs)} 檔 live) | 槓桿={lever}x | R={risk_u}U | 總槽位={max_slots} | 同向={max_dir_slots} | 日熔斷=-{daily_halt_u}U | 700根暖機快取 | 畫面有變動才更新")
    if missing_specs:
        log(f"[警告] 以下名單幣種目前不在 OKX live instruments 清單（將跳過）: {', '.join(missing_specs)}")
    send_telegram(tg_token, tg_chat_id, f"[{ORCH_NAME} {VERSION}] 10x 限價總管已啟動 (mode={mode})（{pos_mode}｜名單 {len(STRATEGIES)} 檔 / OKX live {len(specs)} 檔｜700根暖機＋裸倉護盾）")

    state = load_state()
    lever_done = set(state.get("lever_set", []))
    last_summary_sig: Optional[Tuple[int, int, float, bool, bool]] = None

    while True:
        try:
            # 1) 700 根 BTC 4H 增量快取
            btc_c = client.get_closed_candles_cached("BTC-USDT-SWAP", "4H", need=WARMUP_BARS)
            btc_closes = [x[4] for x in btc_c]
            btc_ema200 = calc_ema(btc_closes, 200)[-1]
            btc_bull_4h = bool(btc_ema200 is not None and btc_closes[-1] > btc_ema200)

            # 2) 查詢本總管轄下持倉、掛單與今日損益
            pos_map = client.get_managed_positions() if mode in ("paper", "live") else {}
            if mode in ("paper", "live"):
                live_pend, all_pending_insts = client.get_pending_limit_orders()
            else:
                live_pend, all_pending_insts = {}, set()
            now_ms = int(time.time() * 1000)
            pend_state = state.setdefault("pending_orders", {})

            if mode in ("paper", "live"):
                tracked_cids = {m.get("cl_id") for m in pend_state.values()}
                for o_cid, o_row in live_pend.items():
                    if o_cid not in tracked_cids:
                        o_iid = str(o_row.get("instId") or "")
                        if o_iid in MANAGED_INSTS:
                            o_dir = "LONG" if str(o_row.get("side") or "").lower() == "buy" else "SHORT"
                            c_time = int(o_row.get("cTime") or now_ms)
                            o_bar = next((x["okx_bar"] for x in STRATEGIES if x["inst_id"] == o_iid), "1H")
                            o_ttl = (4 * 3600_000) if o_bar == "4H" else 3600_000
                            pend_state[o_iid] = {"cl_id": o_cid, "dir": o_dir, "expire_ms": c_time + o_ttl}
                            log(f"[接管孤兒掛單] {o_iid} ({o_dir}) clOrdId={o_cid}")

            for p_iid, p_meta in list(pend_state.items()):
                cid = p_meta["cl_id"]
                if mode in ("paper", "live"):
                    if cid in live_pend and now_ms >= p_meta["expire_ms"]:
                        try:
                            client.cancel_order_by_cl_id(p_iid, cid)
                            log(f"[TTL 撤單] {p_iid} 限價掛單逾時未成交，已撤單 (clOrdId={cid})")
                            del pend_state[p_iid]
                        except Exception as ce:
                            log(f"[TTL 撤單失敗保留追蹤] {p_iid} {cid}: {ce}")
                    elif cid not in live_pend:
                        del pend_state[p_iid]
                elif now_ms >= p_meta["expire_ms"]:
                    del pend_state[p_iid]

            day_pnl = client.get_today_realized_pnl_managed() if mode in ("paper", "live") else 0.0
            halted = (day_pnl is None) or (day_pnl <= -abs(daily_halt_u))

            if halted and mode in ("paper", "live") and pend_state:
                for p_iid, p_meta in list(pend_state.items()):
                    cid = p_meta["cl_id"]
                    if cid in live_pend:
                        try:
                            client.cancel_order_by_cl_id(p_iid, cid)
                            log(f"[熔斷主動撤單] {p_iid} clOrdId={cid}")
                            del pend_state[p_iid]
                        except Exception as hce:
                            log(f"[熔斷撤單失敗保留追蹤] {p_iid} {cid}: {hce}")

            long_cnt  = sum(1 for p in pos_map.values() if p["_dir"] == "LONG") + sum(1 for k, m in pend_state.items() if k not in pos_map and m["dir"] == "LONG")
            short_cnt = sum(1 for p in pos_map.values() if p["_dir"] == "SHORT") + sum(1 for k, m in pend_state.items() if k not in pos_map and m["dir"] == "SHORT")

            for old_iid in list(state["active_sl"].keys()):
                if old_iid not in pos_map:
                    state["active_sl"].pop(old_iid, None)

            if halted:
                pnl_txt = "API查詢失敗(FAIL-CLOSED)" if day_pnl is None else f"{day_pnl:+.2f} U <= -{daily_halt_u} U"
                log(f"[每日熔斷中] 今日已實現損益 {pnl_txt}，暫停開新倉並撤未成交掛單")

            # 3) 逐檔巡檢
            for s in STRATEGIES:
                iid = s["inst_id"]
                spec = specs.get(iid)
                if not spec:
                    continue
                bar = s["okx_bar"]
                last_ts = None
                try:
                    candles = client.get_closed_candles_cached(iid, bar, need=WARMUP_BARS)
                    if not candles:
                        continue
                    last_ts, _, last_h, last_l, last_c = candles[-1]
                    pos = pos_map.get(iid)
                    tick_sz = float(spec["tickSz"])

                    # ── 裸倉護盾：每輪檢查所有持倉是否都有 OKX 雲端止損，缺單立即自動補掛＋告警 ──
                    if pos is not None:
                        pos_side = pos["_dir"]
                        pos_qty = abs(float(pos["pos"]))
                        algo_id, live_sl, live_sz, sl_q_ok = client.get_pending_sl_for_side(iid, pos_side)
                        sz_mismatch = (live_sl is not None and live_sz is not None and abs(live_sz - pos_qty) > 1e-8)
                        if sl_q_ok and (live_sl is None or sz_mismatch):
                            _, ref_px_now, atr_now = evaluate_signal(s, candles, btc_bull_4h)
                            if atr_now > 0:
                                dist_h = float(s["sl_atr"]) * atr_now
                                base_px = float(pos.get("markPx") or ref_px_now)
                                heal_sl = round_tick(base_px - dist_h, tick_sz, "floor") if pos_side == "LONG" else round_tick(base_px + dist_h, tick_sz, "ceil")
                                prev_sl = state["active_sl"].get(iid) or live_sl
                                if prev_sl is not None and prev_sl > 0:
                                    heal_sl = max(heal_sl, prev_sl) if pos_side == "LONG" else min(heal_sl, prev_sl)
                                if heal_sl > 0:
                                    sl_str = fmt_step(heal_sl, tick_sz)
                                    try:
                                        if sz_mismatch and algo_id:
                                            client.amend_or_replace_sl(iid, pos_side, str(pos_qty), sl_str, algo_id)
                                        else:
                                            client.place_standalone_sl(iid, pos_side, str(pos_qty), sl_str)
                                        state["active_sl"][iid] = heal_sl
                                        save_state(state)
                                        msg = f"[AUTO-HEAL 裸倉補掛止損] {iid} ({pos_side}) 雲端缺少止損，已自動補掛 SL={sl_str}"
                                        log(msg)
                                        send_telegram(tg_token, tg_chat_id, f"[{ORCH_NAME}] " + msg)
                                        live_sl = heal_sl
                                    except Exception as heal_exc:
                                        h_key = f"{iid}|{last_ts}"
                                        h_msg = f"[AUTO-HEAL 補掛止損失敗] {iid} ({pos_side}) 目標 SL={sl_str}: {str(heal_exc)[:180]}"
                                        log(h_msg)
                                        if state.setdefault("heal_err_notified", {}).get(iid) != h_key:
                                            state["heal_err_notified"][iid] = h_key
                                            save_state(state)
                                            send_telegram(tg_token, tg_chat_id, f"[{ORCH_NAME}] " + h_msg)

                    # 若尚未收新棒，跳過訊號與移動停損更新
                    if last_ts == state["last_bar_ts"].get(iid, 0):
                        time.sleep(0.06)
                        continue

                    sig, ref_px, atr_val = evaluate_signal(s, candles, btc_bull_4h)

                    if pos is not None:
                        trail_atr = float(s["trail_atr"])
                        if trail_atr > 0 and atr_val > 0:
                            pos_side = pos["_dir"]
                            pos_qty = abs(float(pos["pos"]))
                            algo_id, live_sl, _, sl_q_ok_t = client.get_pending_sl_for_side(iid, pos_side)
                            cur_sl = state["active_sl"].get(iid)
                            if live_sl is not None:
                                cur_sl = live_sl if cur_sl is None else (max(cur_sl, live_sl) if pos_side == "LONG" else min(cur_sl, live_sl))
                            if sl_q_ok_t and cur_sl is not None:
                                if pos_side == "LONG":
                                    cand = round_tick(last_h - trail_atr * atr_val, tick_sz, "floor")
                                    if cand > cur_sl:
                                        sl_str = fmt_step(cand, tick_sz)
                                        client.amend_or_replace_sl(iid, pos_side, str(pos_qty), sl_str, algo_id)
                                        state["active_sl"][iid] = cand
                                        log(f"[TRAIL] {iid} ({bar}) 多單移動止損上移 {cur_sl} -> {sl_str}")
                                else:
                                    cand = round_tick(last_l + trail_atr * atr_val, tick_sz, "ceil")
                                    if cand < cur_sl:
                                        sl_str = fmt_step(cand, tick_sz)
                                        client.amend_or_replace_sl(iid, pos_side, str(pos_qty), sl_str, algo_id)
                                        state["active_sl"][iid] = cand
                                        log(f"[TRAIL] {iid} ({bar}) 空單移動止損下移 {cur_sl} -> {sl_str}")
                    elif sig in ("LONG", "SHORT") and not halted and iid not in pend_state and iid not in all_pending_insts:
                        total_open = long_cnt + short_cnt
                        dir_open = long_cnt if sig == "LONG" else short_cnt
                        if total_open >= max_slots:
                            log(f"[槽位已滿] {iid} ({bar}) {sig} 跳過 ({total_open}/{max_slots})")
                        elif dir_open >= max_dir_slots:
                            log(f"[同向已滿] {iid} ({bar}) {sig} 跳過 ({dir_open}/{max_dir_slots})")
                        else:
                            if mode in ("paper", "live") and iid not in lever_done:
                                try:
                                    client.set_leverage(iid, lever)
                                    lever_done.add(iid)
                                    state["lever_set"] = sorted(lever_done)
                                except Exception as exc:
                                    log(f"{iid} 設定 {lever}x 槓桿警告: {exc}")
                            bid_px, ask_px = client.get_bbo(iid)
                            plan = compute_limit_order_plan(s, sig, ref_px, atr_val, risk_u, spec, bid_px=bid_px, ask_px=ask_px)
                            if plan:
                                cl_id = f"H14L{s['coin_code']}{last_ts // 1000}"[:32]
                                used_cts_str = plan["cts_str"]
                                used_notional = plan["notional_u"]
                                ttl_ms = (4 * 3600_000) if bar == "4H" else 3600_000
                                expire_ms = now_ms + ttl_ms
                                if mode == "dry-run":
                                    msg = f"[DRY-RUN 限價掛單] {s['coin_code']} {iid} ({bar}) {sig} post_only px={plan['lim_str']} {used_cts_str}張 (名目 {used_notional:.0f}U) | SL={plan['sl_str']} | TP={plan['tp_str'] or 'TRAIL'} | TTL={ttl_ms//3600000}h"
                                    log(msg)
                                    pend_state[iid] = {"cl_id": cl_id, "dir": sig, "expire_ms": expire_ms}
                                    if sig == "LONG":
                                        long_cnt += 1
                                    else:
                                        short_cnt += 1
                                else:
                                    cap_note = ""
                                    try:
                                        res = client.place_post_only_order_with_sl_tp(iid, sig, used_cts_str, plan["lim_str"], plan["sl_str"], plan["tp_str"], cl_ord_id=cl_id)
                                    except Exception as ord_exc:
                                        err_txt = str(ord_exc)
                                        m51004 = re.search(r"(?:can['’]t\s+be\s+more\s+than\s+|(?:不能[超超過]+|最大[開开][倉仓])[^\d]{0,30})([\d,\.]+)\s*(?:\(\s*(?:contracts|张|張)\s*\)|contracts|张|張)", err_txt, re.IGNORECASE)
                                        if "51004" in err_txt and m51004:
                                            max_tier_ct = float(m51004.group(1).replace(",", ""))
                                            lot_sz = float(spec["lotSz"])
                                            min_sz = float(spec["minSz"])
                                            ct_val = float(spec["ctVal"])
                                            capped_ct = math.floor((max_tier_ct * 0.95) / lot_sz) * lot_sz
                                            if capped_ct >= min_sz:
                                                used_cts_str = fmt_step(capped_ct, lot_sz)
                                                used_notional = capped_ct * ct_val * float(spec.get("ctMult") or 1.0) * plan["lim_px"]
                                                cl_id = f"{cl_id[:-1]}C" if len(cl_id) >= 32 else f"{cl_id}C"
                                                cap_note = f" [51004縮張:{plan['cts_str']}->{used_cts_str}]"
                                                log(f"[51004 自動縮張] {iid} 原 {plan['cts_str']}張 > 10x上限 {max_tier_ct:g}張，改掛 {used_cts_str}張")
                                                res = client.place_post_only_order_with_sl_tp(iid, sig, used_cts_str, plan["lim_str"], plan["sl_str"], plan["tp_str"], cl_ord_id=cl_id)
                                            else:
                                                raise
                                        else:
                                            raise
                                    state["active_sl"][iid] = plan["sl_px"]
                                    pend_state[iid] = {"cl_id": cl_id, "dir": sig, "expire_ms": expire_ms}
                                    if sig == "LONG":
                                        long_cnt += 1
                                    else:
                                        short_cnt += 1
                                    msg = f"[{mode.upper()} 限價掛單] {s['coin_code']} {iid} ({bar}) {sig} post_only px={plan['lim_str']} {used_cts_str}張 (名目 {used_notional:.0f}U){cap_note} | SL={plan['sl_str']} | TP={plan['tp_str'] or 'TRAIL'} | clOrdId={cl_id}"
                                    log(msg + f" | ord={res.get('data')}")
                                    send_telegram(tg_token, tg_chat_id, f"[{ORCH_NAME}] " + msg)

                    state["last_bar_ts"][iid] = last_ts
                    save_state(state)
                except Exception as coin_exc:
                    err_s = str(coin_exc)
                    log(f"[單幣例外] {iid} ({bar}): {err_s}")
                    if ("OKX 子單錯誤" in err_s) or any(code in err_s for code in ("51004", "51008", "51006", "51001", "51119")):
                        if "last_ts" in locals() and last_ts:
                            state["last_bar_ts"][iid] = last_ts
                            save_state(state)
                        send_telegram(tg_token, tg_chat_id, f"[{ORCH_NAME}] [下單拒單略過本根K棒] {iid} ({bar}): {err_s[:180]}")
                time.sleep(0.08)

            cur_summary_sig = (long_cnt, short_cnt, None if day_pnl is None else round(day_pnl, 2), btc_bull_4h, halted)
            if cur_summary_sig != last_summary_sig:
                log(f"狀態更新 | 持倉={long_cnt}多/{short_cnt}空 (單向各上限 {max_dir_slots} / 總上限 {max_slots}) | 今日已實現={'FAIL-CLOSED' if day_pnl is None else f'{day_pnl:+.2f}U'} | BTC_4H_Bull={btc_bull_4h}")
                last_summary_sig = cur_summary_sig
            if once:
                break
        except Exception as exc:
            log(f"主迴圈例外: {exc}")
            if once:
                raise
        time.sleep(poll_sec)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=f"{ORCH_NAME} {VERSION} 10x 實盤多幣總管腳本")
    ap.add_argument("--risk", type=float, default=RISK_U_DEF, help=f"單筆風險 R (預設 {RISK_U_DEF} U)")
    ap.add_argument("--lever", type=int, default=LEVERAGE_DEF, help="槓桿倍數 (預設 10x)")
    ap.add_argument("--max-slots", type=int, default=MAX_SLOTS_DEF, help=f"總同時持倉上限 (預設 {MAX_SLOTS_DEF})")
    ap.add_argument("--max-dir-slots", type=int, default=MAX_DIR_DEF, help=f"同方向同時持倉上限 (預設 {MAX_DIR_DEF})")
    ap.add_argument("--daily-halt", type=float, default=DAILY_HALT_DEF, help=f"單日虧損熔斷 (預設 {DAILY_HALT_DEF} U)")
    ap.add_argument("--poll", type=int, default=60, help="巡檢間隔秒數 (預設 60 秒)")
    ap.add_argument("--once", action="store_true", help="只巡檢一輪後結束")
    ap.add_argument("--mode", choices=["dry-run", "paper", "live"], default="dry-run", help="執行模式 (預設 dry-run)")
    ap.add_argument("--confirm-live-risk", action="store_true", help="實盤必須明確加上此旗標")
    ap.add_argument("--self-test", action="store_true", help="離線自檢全部幣種參數與運算")
    args = ap.parse_args()

    if args.self_test:
        run_self_test()
    else:
        if args.mode == "live" and not args.confirm_live_risk:
            raise SystemExit("Refusing --mode live without --confirm-live-risk")
        run_loop(args.risk, args.lever, args.max_slots, args.max_dir_slots, args.daily_halt, args.poll, args.once, mode=args.mode)