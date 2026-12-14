"""aT 전국 공영도매시장 정산정보 (data.go.kr 15141809) — 거래 건별 정산, 산지(plor_cd/plor_nm, 시군) 포함.

엔드포인트: https://apis.data.go.kr/B552845/katSale/trades (2026-11-29 확인, 2018년 자료부터 조회됨)
키: 공공데이터포털 일반 인증키 = .env KMA_API_KEY (같은 계정에서 활용신청)
"""

from __future__ import annotations

import os
import time

import pandas as pd
import requests
from dotenv import load_dotenv

URL = "https://apis.data.go.kr/B552845/katSale/trades"
GARAK = "110001"  # 서울가락


def _key() -> str:
    load_dotenv()
    key = (os.getenv("KMA_API_KEY") or "").strip()
    if not key:
        raise RuntimeError(".env에 KMA_API_KEY(공공데이터포털 키)를 입력하세요.")
    return key


def fetch_day(date: str, lclsf: str, mclsf: str, market: str = GARAK, retries: int = 8) -> pd.DataFrame:
    """하루·한 품목(대/중분류)의 정산 건 전체. date = 'YYYY-MM-DD'."""
    key, rows, page = _key(), [], 1
    while True:
        params = {"serviceKey": key, "pageNo": page, "numOfRows": 1000, "returnType": "json",
                  "cond[trd_clcln_ymd::EQ]": date, "cond[whsl_mrkt_cd::EQ]": market,
                  "cond[gds_lclsf_cd::EQ]": lclsf, "cond[gds_mclsf_cd::EQ]": mclsf}
        for attempt in range(retries):
            try:
                r = requests.get(URL, params=params, timeout=120)
                body = r.json()["response"]["body"]
                break
            except Exception:
                if attempt == retries - 1:
                    raise
                time.sleep(min(15 * (attempt + 1), 120))  # 네트워크 끊김 대비: 최대 약 9분 대기
        items = (body.get("items") or {}).get("item") or []
        if isinstance(items, dict):
            items = [items]
        rows.extend(items)
        if page * 1000 >= int(body.get("totalCount") or 0):
            break
        page += 1
    return pd.DataFrame(rows)
