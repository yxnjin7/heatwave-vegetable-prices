"""KAMIS 일별 도매가격 → 주간 가격 + 가락 정산가와 비교 (가격자료 강건성용)

입력: data/raw/kamis/kamis_daily_<최신>.csv (01), data/interim/garak_price_weekly.csv (06)
출력:
  data/interim/kamis_price_weekly.csv   품목×주: KAMIS 상품 등급 주평균 가격 (kg당, 오이는 개당)
  outputs/tables/kamis_vs_garak.csv     품목별 두 가격의 상관 (수준·주간 변화율) 등
규칙
  - 메인 품종: 적상추 적(4kg), 시금치(4kg), 대파(1kg), 오이 다다기계통(50개) / 등급 = 상품(04)
  - 주 = 월요일 시작, 그 주 거래일 가격의 단순 평균
  - 단위: 4kg 상자 → ÷4, 1kg 그대로 (kg당). 오이는 50개 → ÷50 (개당, kg 환산 불가)
    로그 변화율·고정효과 회귀에서는 단위 차이가 상수로 흡수됨
uv run python scripts/08_build_kamis_weekly.py
"""

import numpy as np
import pandas as pd

from ep26 import config

MAIN = {  # item_code, kind_code → (패널 품목명, 단위 나눗수, 가격 단위)
    ("214", "01"): ("상추", 4, "원/kg"),
    ("213", "00"): ("시금치", 4, "원/kg"),
    ("246", "00"): ("대파", 1, "원/kg"),
    ("223", "02"): ("오이", 50, "원/개"),
}

f = sorted(config.RAW.glob("kamis/kamis_daily_*.csv"))[-1]
k = pd.read_csv(f, dtype=str, parse_dates=["date"])
k = k[k["rank_code"] == "04"].copy()
k["price"] = pd.to_numeric(k["dpr1"].str.replace(",", ""), errors="coerce")  # '-' → 결측
k["key"] = list(zip(k["item_code"], k["kind_code"]))
k = k[k["key"].isin(MAIN)].copy()
k["item"] = k["key"].map(lambda x: MAIN[x][0])
k["price_unit"] = k["price"] / k["key"].map(lambda x: MAIN[x][1])
k["unit_label"] = k["key"].map(lambda x: MAIN[x][2])
k["week_start"] = k["date"] - pd.to_timedelta(k["date"].dt.day_of_week, unit="D")

w = (k.dropna(subset=["price_unit"]).groupby(["item", "unit_label", "week_start"])
       .agg(kamis_price=("price_unit", "mean"), n_days=("price_unit", "size")).reset_index())
w.to_csv(config.INTERIM / "kamis_price_weekly.csv", index=False, encoding="utf-8-sig")
print("KAMIS 파일:", f.name, "| 일별 행", len(k), "| 가격 결측('-')", k["price"].isna().sum())

# 가락 정산가와 비교 (패널 표본 = 목요일이 6~9월인 주)
g = pd.read_csv(config.INTERIM / "garak_price_weekly.csv", parse_dates=["week_start"])
g = g[g["main"]][["item", "week_start", "price_kg"]]
m = g.merge(w, on=["item", "week_start"], how="left")
thu = m["week_start"] + pd.Timedelta(days=3)
m = m[thu.dt.month.isin(config.MONTHS)].copy()
m["year"] = thu.dt.year
m["ln_g"], m["ln_k"] = np.log(m["price_kg"]), np.log(m["kamis_price"])
m = m.sort_values(["item", "week_start"])
for c in ["ln_g", "ln_k"]:
    m["d_" + c] = m.groupby(["item", "year"])[c].diff()  # 같은 해 안의 주간 변화율

rows = []
for item, d in m.groupby("item"):
    rows.append(dict(item=item, garak_unit="원/kg", kamis_unit=d["unit_label"].dropna().iloc[0] if d["unit_label"].notna().any() else "",
                     weeks=len(d), kamis_missing_weeks=int(d["kamis_price"].isna().sum()),
                     corr_level=round(d["ln_g"].corr(d["ln_k"]), 3),
                     corr_weekly_change=round(d["d_ln_g"].corr(d["d_ln_k"]), 3),
                     garak_mean=round(d["price_kg"].mean()), kamis_mean=round(d["kamis_price"].mean())))
res = pd.DataFrame(rows)
config.TABLES.mkdir(parents=True, exist_ok=True)
res.to_csv(config.TABLES / "kamis_vs_garak.csv", index=False, encoding="utf-8-sig")
print(res.to_string(index=False))
