#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
================================================================================
H14 4B Windows 單一總管腳本 — 擴展池 66 檔 (已剔除 CFX｜含 RVN｜10x 直接實盤) (v1.1 Hotfix)
--------------------------------------------------------------------------------
管理幣種數   : 66 檔（10x 槓桿｜直接實盤下單）
產生時間     : 2026-12-02 21:54 UTC+8
v1.1 修正項目:
  - 自動偵測 OKX 帳戶持倉模式 (long_short_mode 雙向持倉 / net_mode 單向持倉)，徹底修復 51000 posSide error
  - 重啟時自動讀取 OKX 雲端現有止損價，移動停損永遠只往獲利方向收緊、絕不外推
  - 平倉自動清除舊 active_sl 殘值；進場附帶冪等單號 clOrdId 防逾時重複開倉
  - BTC 4H EMA200 預熱增至 500 根收盤棒；單幣例外隔離不中斷全輪巡檢
三層組合風控 :
  1) 單筆風險 R = 150.0 U（--risk 可調）｜單幣名目上限 150,000 U｜自動檢核 OKX maxMktSz
  2) 同時持倉上限 = 6 檔（--max-slots 可調）｜同方向上限 = 4 檔（--max-dir-slots 可調）
  3) 進場即掛 OKX 雲端 SL/TP＋收盤單調移動止損＋單日已實現虧損熔斷 -900.0 U（--daily-halt 可調）
嚴格隔離     : 僅管理本總管內建的 66 檔 USDT 永續合約，絕不碰手動 BTC/ETH/XAU 或另一支總管的倉位！
================================================================================
"""
import argparse
import base64
import hashlib
import hmac
import json
import math
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ORCH_NAME       = "H14-4B-Extended66"
VERSION         = "v1.1"
LEVERAGE_DEF    = 10
RISK_U_DEF      = 150.0
MAX_SLOTS_DEF   = 6
MAX_DIR_DEF     = 4
DAILY_HALT_DEF  = 900.0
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
    "coin_code": "E160",
    "base": "RVN",
    "inst_id": "RVN-USDT-SWAP",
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
        env_map.get("TG_BOT_TOKEN") or env_map.get("TELEGRAM_BOT_TOKEN") or "",
        env_map.get("TG_CHAT_ID") or env_map.get("TELEGRAM_CHAT_ID") or "",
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
    def __init__(self, api_key: str, secret_key: str, passphrase: str):
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        self.hedge_mode: bool = True  # Auto-detected at startup via /api/v5/account/config

    def _sign(self, ts: str, method: str, path: str, body: str) -> str:
        msg = f"{ts}{method}{path}{body}"
        mac = hmac.new(self.secret_key.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256)
        return base64.b64encode(mac.digest()).decode("utf-8")

    def request(self, method: str, path: str, params: Optional[Dict[str, Any]] = None, body: Optional[Dict[str, Any]] = None, private: bool = False) -> Dict[str, Any]:
        qs = ("?" + urllib.parse.urlencode(params)) if params else ""
        full_path = path + qs
        body_str = json.dumps(body, separators=(",", ":")) if body else ""
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (compatible; H14-4B-Orchestrator/1.1)",
        }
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
        return payload

    def detect_pos_mode(self) -> str:
        res = self.request("GET", "/api/v5/account/config", private=True)
        cfg = (res.get("data") or [{}])[0]
        mode = str(cfg.get("posMode") or "long_short_mode")
        self.hedge_mode = (mode == "long_short_mode")
        return mode

    def get_all_swap_instruments(self) -> Dict[str, Dict[str, Any]]:
        res = self.request("GET", "/api/v5/public/instruments", {"instType": "SWAP"})
        return {d["instId"]: d for d in res.get("data", []) if d.get("instId") in MANAGED_INSTS}

    def get_closed_candles(self, inst_id: str, bar: str, need: int = 240) -> List[Tuple[int, float, float, float, float]]:
        out: Dict[int, Tuple[int, float, float, float, float]] = {}
        after: Optional[str] = None
        while len(out) < need:
            params: Dict[str, Any] = {"instId": inst_id, "bar": bar, "limit": "100"}
            if after:
                params["after"] = after
            res = self.request("GET", "/api/v5/market/candles", params)
            rows = res.get("data", [])
            if not rows:
                break
            for r in rows:
                confirm = str(r[8]) if len(r) > 8 else "1"
                if confirm != "1":
                    continue
                out[int(r[0])] = (int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]))
            after = rows[-1][0]
            if len(rows) < 100:
                break
            time.sleep(0.08)
        return [out[k] for k in sorted(out.keys())][-need:]

    def get_managed_positions(self) -> Dict[str, Dict[str, Any]]:
        """只回傳本總管 MANAGED_INSTS 內的持倉，支援 long_short_mode 與 net_mode，絕不碰手動 BTC/ETH/XAU。"""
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

    def get_today_realized_pnl_managed(self) -> float:
        day_start = now_taipei().replace(hour=0, minute=0, second=0, microsecond=0)
        start_ms = int(day_start.timestamp() * 1000)
        try:
            res = self.request("GET", "/api/v5/account/positions-history", {"instType": "SWAP", "limit": "100"}, private=True)
            total = 0.0
            for p in res.get("data", []):
                if p.get("instId") not in MANAGED_INSTS:
                    continue
                if int(p.get("uTime") or 0) >= start_ms:
                    total += float(p.get("realizedPnl") or 0.0)
            return total
        except Exception:
            return 0.0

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

    def get_pending_sl_for_side(self, inst_id: str, pos_side_str: str) -> Tuple[Optional[str], Optional[float]]:
        """查詢 OKX 雲端現有止損條件單的 (algoId, slTriggerPx)，確保重啟絕不把止損往外推寬。"""
        res = self.request("GET", "/api/v5/trade/orders-algo-pending", {"instType": "SWAP", "instId": inst_id, "ordType": "conditional"}, private=True)
        want_ps = "long" if pos_side_str == "LONG" else "short"
        for a in res.get("data", []):
            a_ps = str(a.get("posSide") or "").lower()
            if self.hedge_mode and a_ps and a_ps != want_ps:
                continue
            sl_raw = a.get("slTriggerPx")
            if sl_raw:
                try:
                    return str(a.get("algoId")), float(sl_raw)
                except Exception:
                    return str(a.get("algoId")), None
        return None, None

    def amend_or_replace_sl(self, inst_id: str, pos_side_str: str, sz_str: str, new_sl_str: str, existing_algo_id: Optional[str] = None) -> None:
        if existing_algo_id:
            try:
                self.request("POST", "/api/v5/trade/amend-algos", body={
                    "instId": inst_id, "algoId": existing_algo_id,
                    "newSlTriggerPx": new_sl_str, "newSlOrdPx": "-1",
                }, private=True)
                return
            except Exception as exc:
                log(f"{inst_id} 改單 SL 失敗，改以重掛條件單: {exc}")
        close_side = "sell" if pos_side_str == "LONG" else "buy"
        body: Dict[str, Any] = {
            "instId": inst_id, "tdMode": TD_MODE, "side": close_side, "ordType": "conditional",
            "sz": sz_str, "slTriggerPx": new_sl_str, "slOrdPx": "-1", "slTriggerPxType": "last",
        }
        if self.hedge_mode:
            body["posSide"] = "long" if pos_side_str == "LONG" else "short"
        else:
            body["reduceOnly"] = True
        self.request("POST", "/api/v5/trade/order-algo", body=body, private=True)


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
        "side": side,
        "cts": cts,
        "cts_str": fmt_step(cts, lot_sz),
        "sl_px": sl_px,
        "sl_str": fmt_step(sl_px, tick_sz),
        "tp_px": tp_px,
        "tp_str": fmt_step(tp_px, tick_sz) if tp_px > 0 else "",
        "notional_u": cts * coin_per_ct * ref_px,
    }


def load_state() -> Dict[str, Any]:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"last_bar_ts": {}, "active_sl": {}, "lever_set": []}


def save_state(st: Dict[str, Any]) -> None:
    STATE_FILE.write_text(json.dumps(st, indent=2, ensure_ascii=False), encoding="utf-8")


def run_self_test() -> None:
    fake = [(i * 3600000, 100.0 + i * 0.1, 101.0 + i * 0.1, 99.0 + i * 0.1, 100.5 + i * 0.1) for i in range(260)]
    spec = {"tickSz": "0.01", "lotSz": "0.01", "minSz": "0.01", "maxMktSz": "10000", "ctVal": "1", "ctMult": "1"}
    for s in STRATEGIES:
        sig, px, atr = evaluate_signal(s, fake, True)
        side = "SHORT" if s["direction"] == "SHORT" else "LONG"
        plan = compute_order_plan(s, side, px, atr, RISK_U_DEF, spec)
        assert atr > 0 and plan is not None and plan["cts"] >= 0.01, f"Self-test failed for {s['inst_id']}"
    print(f"SELF-TEST PASS: {ORCH_NAME} {VERSION} | verified {len(STRATEGIES)} coins | hedge_mode_auto | clOrdId | 500bar_BTC_EMA200")


def run_loop(risk_u: float, lever: int, max_slots: int, max_dir_slots: int, daily_halt_u: float, poll_sec: int, once: bool) -> None:
    api_key, secret_key, passphrase, tg_token, tg_chat_id = load_credentials()
    client = OkxClient(api_key, secret_key, passphrase)
    pos_mode = client.detect_pos_mode()
    specs = client.get_all_swap_instruments()
    log(f"啟動成功 | 帳戶模式={pos_mode} | 管理 {len(STRATEGIES)} 檔 | 槓桿={lever}x | R={risk_u}U | 總槽位={max_slots} | 同向={max_dir_slots} | 日熔斷=-{daily_halt_u}U")
    send_telegram(tg_token, tg_chat_id, f"[{ORCH_NAME} {VERSION}] 10x 實盤總管已啟動（{pos_mode}｜{len(STRATEGIES)} 檔｜槽位 {max_slots}/{max_dir_slots}）")

    state = load_state()
    lever_done = set(state.get("lever_set", []))

    while True:
        try:
            # 1) 抓取 500 根 BTC 4H 收盤棒（讓 EMA200 完整預熱與 TV 一致）
            btc_c = client.get_closed_candles("BTC-USDT-SWAP", "4H", need=500)
            btc_closes = [x[4] for x in btc_c]
            btc_ema200 = calc_ema(btc_closes, 200)[-1]
            btc_bull_4h = bool(btc_ema200 is not None and btc_closes[-1] > btc_ema200)

            # 2) 查詢本總管轄下持倉與今日損益
            pos_map = client.get_managed_positions()
            day_pnl = client.get_today_realized_pnl_managed()
            halted = day_pnl <= -abs(daily_halt_u)
            long_cnt  = sum(1 for p in pos_map.values() if p["_dir"] == "LONG")
            short_cnt = sum(1 for p in pos_map.values() if p["_dir"] == "SHORT")

            # 平倉幣種自動清空舊 active_sl 殘值（防止反向開單繼承舊止損）
            for old_iid in list(state["active_sl"].keys()):
                if old_iid not in pos_map:
                    state["active_sl"].pop(old_iid, None)

            if halted:
                log(f"[每日熔斷中] 今日已實現損益 {day_pnl:+.2f} U <= -{daily_halt_u} U，暫停開新倉（既有持倉持續維護移動停損）")

            # 3) 逐檔巡檢（單幣 try/except 隔離）
            for s in STRATEGIES:
                iid = s["inst_id"]
                spec = specs.get(iid)
                if not spec:
                    continue
                bar = s["okx_bar"]
                try:
                    candles = client.get_closed_candles(iid, bar, need=260)
                    if not candles:
                        continue
                    last_ts, _, last_h, last_l, last_c = candles[-1]
                    if last_ts == state["last_bar_ts"].get(iid, 0):
                        time.sleep(0.10)
                        continue

                    sig, ref_px, atr_val = evaluate_signal(s, candles, btc_bull_4h)
                    pos = pos_map.get(iid)
                    tick_sz = float(spec["tickSz"])

                    if pos is not None:
                        trail_atr = float(s["trail_atr"])
                        if trail_atr > 0 and atr_val > 0:
                            pos_side = pos["_dir"]
                            pos_qty = abs(float(pos["pos"]))
                            algo_id, live_sl = client.get_pending_sl_for_side(iid, pos_side)
                            cur_sl = state["active_sl"].get(iid)
                            if live_sl is not None:
                                if cur_sl is None:
                                    cur_sl = live_sl
                                else:
                                    cur_sl = max(cur_sl, live_sl) if pos_side == "LONG" else min(cur_sl, live_sl)
                            if cur_sl is not None:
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
                    elif sig in ("LONG", "SHORT") and not halted:
                        total_open = long_cnt + short_cnt
                        dir_open = long_cnt if sig == "LONG" else short_cnt
                        if total_open >= max_slots:
                            log(f"[槽位已滿] {iid} ({bar}) {sig} 跳過 ({total_open}/{max_slots})")
                        elif dir_open >= max_dir_slots:
                            log(f"[同向已滿] {iid} ({bar}) {sig} 跳過 ({dir_open}/{max_dir_slots})")
                        else:
                            if iid not in lever_done:
                                try:
                                    client.set_leverage(iid, lever)
                                    lever_done.add(iid)
                                    state["lever_set"] = sorted(lever_done)
                                except Exception as exc:
                                    log(f"{iid} 設定 {lever}x 槓桿警告: {exc}")
                            plan = compute_order_plan(s, sig, ref_px, atr_val, risk_u, spec)
                            if plan:
                                cl_id = f"H14{s['coin_code']}{last_ts // 1000}"
                                res = client.place_market_order_with_sl_tp(iid, sig, plan["cts_str"], plan["sl_str"], plan["tp_str"], cl_ord_id=cl_id)
                                state["active_sl"][iid] = plan["sl_px"]
                                if sig == "LONG":
                                    long_cnt += 1
                                else:
                                    short_cnt += 1
                                msg = f"[LIVE 進場] {s['coin_code']} {iid} ({bar}) {sig} {plan['cts_str']}張 (名目 {plan['notional_u']:.0f}U) | SL={plan['sl_str']} | TP={plan['tp_str'] or 'TRAIL'} | clOrdId={cl_id}"
                                log(msg + f" | ord={res.get('data')}")
                                send_telegram(tg_token, tg_chat_id, f"[{ORCH_NAME}] " + msg)

                    state["last_bar_ts"][iid] = last_ts
                    save_state(state)
                except Exception as coin_exc:
                    log(f"[單幣例外] {iid} ({bar}): {coin_exc}")
                time.sleep(0.14)

            log(f"巡檢完成 | 持倉={long_cnt}多/{short_cnt}空 (上限 {max_slots}) | 今日已實現={day_pnl:+.2f}U | BTC_4H_Bull={btc_bull_4h}")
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
    ap.add_argument("--self-test", action="store_true", help="離線自檢全部幣種參數與運算")
    args = ap.parse_args()

    if args.self_test:
        run_self_test()
    else:
        run_loop(args.risk, args.lever, args.max_slots, args.max_dir_slots, args.daily_halt, args.poll, args.once)
