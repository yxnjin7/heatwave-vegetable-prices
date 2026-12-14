"""기상청 ASOS 일자료 (공공데이터포털 AsosDalyInfoService).

키: data.go.kr에서 '기상청_지상(종관, ASOS) 일자료 조회서비스' 활용신청 → .env KMA_API_KEY
(일반 인증키 Decoding 값을 넣는다)
"""

from __future__ import annotations

import os
import time

import pandas as pd
import requests
from dotenv import load_dotenv

URL = "https://apis.data.go.kr/1360000/AsosDalyInfoService/getWthrDataList"
COLS = {"tm": "date", "stnId": "stn_id", "stnNm": "stn_name",
        "maxTa": "tmax", "minTa": "tmin", "avgTa": "tavg", "sumRn": "rain"}


def fetch_station_year(stn_id: int, year: int) -> pd.DataFrame:
    load_dotenv()
    key = os.getenv("KMA_API_KEY")
    if not key:
        raise RuntimeError(".env에 KMA_API_KEY를 입력하세요.")
    end = min(pd.Timestamp(f"{year}-12-31"), pd.Timestamp.today().normalize() - pd.Timedelta(days=1))
    params = dict(serviceKey=key, pageNo=1, numOfRows=999, dataType="JSON",
                  dataCd="ASOS", dateCd="DAY", startDt=f"{year}0101",
                  endDt=end.strftime("%Y%m%d"), stnIds=stn_id)
    r = requests.get(URL, params=params, timeout=60)
    r.raise_for_status()
    body = r.json()["response"]
    if body["header"]["resultCode"] != "00":
        raise RuntimeError(f"ASOS {stn_id} {year}: {body['header']['resultMsg']}")
    df = pd.DataFrame(body["body"]["items"]["item"])[list(COLS)].rename(columns=COLS)
    df["date"] = pd.to_datetime(df["date"])
    for c in ["tmax", "tmin", "tavg", "rain"]:
        df[c] = pd.to_numeric(df[c].replace("", None), errors="coerce")
    df["rain"] = df["rain"].fillna(0.0)  # 무강수일은 빈 값
    return df


def fetch_stations(stn_ids, years) -> pd.DataFrame:
    frames = []
    for s in stn_ids:
        for y in years:
            frames.append(fetch_station_year(s, y))
            time.sleep(0.3)
    return pd.concat(frames, ignore_index=True)
