"""KAMIS 기간별 도매가격 (periodProductList).

인증키가 유효하지 않으면 API가 날짜를 무시하고 최근 1년만 돌려준다(2026-11-29 확인).
→ 반드시 .env의 KAMIS_CERT_KEY / KAMIS_CERT_ID 를 채운 뒤 사용.
"""

from __future__ import annotations

import os
import time

import pandas as pd
import requests
from dotenv import load_dotenv

URL = "https://www.kamis.or.kr/service/price/xml.do"


def _creds() -> tuple[str, str]:
    load_dotenv()
    key, cid = (os.getenv("KAMIS_CERT_KEY") or "").strip(), (os.getenv("KAMIS_CERT_ID") or "").strip()  # 붙여넣기 때 섞인 공백·탭 제거
    if not key or not cid:
        raise RuntimeError(".env에 KAMIS_CERT_KEY, KAMIS_CERT_ID를 입력하세요.")
    return key, cid


def fetch_period(item_code: str, kind_code: str, start: str, end: str,
                 category: str = "200", rank: str = "04", region: str = "1101") -> pd.DataFrame:
    """한 품목·품종의 일별 도매가격. start/end = 'YYYY-MM-DD' (1년 이내 권장)."""
    key, cid = _creds()
    params = dict(
        action="periodProductList", p_productclscode="02",  # 02 = 도매
        p_startday=start, p_endday=end,
        p_itemcategorycode=category, p_itemcode=item_code, p_kindcode=kind_code,
        p_productrankcode=rank, p_countrycode=region, p_convert_kg_yn="N",
        p_cert_key=key, p_cert_id=cid, p_returntype="json",
    )
    r = requests.get(URL, params=params, timeout=60)
    r.raise_for_status()
    js = r.json()
    cond = js["condition"][0]
    if cond["p_startday"] != start:
        raise RuntimeError(f"KAMIS가 요청 기간을 무시함 (인증 실패 가능): {cond['p_startday']}~{cond['p_endday']}")
    data = js["data"]
    if not isinstance(data, dict) or not data.get("item"):
        return pd.DataFrame()

    df = pd.DataFrame(data["item"])
    df = df[df["countyname"] == "서울"].copy()  # '평균'·'평년' 행 제외
    df["date"] = pd.to_datetime(df["yyyy"] + "/" + df["regday"], format="%Y/%m/%d")
    df["price"] = pd.to_numeric(df["price"].str.replace(",", ""), errors="coerce")  # '-' → NaN
    df["item_code"], df["kind_code"], df["rank_code"] = item_code, kind_code, rank
    return df[["date", "itemname", "kindname", "marketname", "item_code", "kind_code", "rank_code", "price"]]


def fetch_years(item_code: str, kind_code: str, years, **kw) -> pd.DataFrame:
    frames = []
    for y in years:
        frames.append(fetch_period(item_code, kind_code, f"{y}-01-01", f"{y}-12-31", **kw))
        time.sleep(0.5)
    return pd.concat(frames, ignore_index=True)


def fetch_day(day: str, category: str = "200", cls: str = "02", country: str = "1101",
              retries: int = 8) -> pd.DataFrame:
    """하루치 부류별 도매가격 (dailyPriceByCategoryList). day = 'YYYY-MM-DD'.

    periodProductList는 최근 1년만 돌려주므로(2026-12-02 확인) 과거 자료는 이 함수로 하루씩 받는다.
    휴장일은 빈 표를 돌려준다.
    """
    key, cid = _creds()
    params = dict(action="dailyPriceByCategoryList", p_product_cls_code=cls, p_item_category_code=category,
                  p_country_code=country, p_regday=day, p_convert_kg_yn="N",
                  p_cert_key=key, p_cert_id=cid, p_returntype="json")
    for attempt in range(retries):
        try:
            js = requests.get(URL, params=params, timeout=60).json()
            break
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(min(15 * (attempt + 1), 120))
    data = js.get("data")
    if data == ["001"]:  # 001 = 해당 날짜 자료 없음 (휴장일)
        return pd.DataFrame()
    if not isinstance(data, dict):  # 900 = 인증 실패 등
        raise RuntimeError(f"KAMIS 오류 코드: {data}")
    if data.get("error_code") != "000" or not data.get("item"):
        return pd.DataFrame()
    df = pd.DataFrame(data["item"])
    df.insert(0, "date", pd.Timestamp(day))
    return df
