"""회귀용 주간 패널 (품목 × 주) → data/processed/panel_weekly.parquet (+ csv)

입력
  data/interim/garak_price_weekly.csv         가격 (06)
  data/interim/garak_supply_region_weekly.csv 산지별 반입량 (06)
  data/external/main_region_station.csv       주산지 → ASOS 관측소, 반입량 가중치
  data/raw/asos/asos_daily_*.csv              일 최고기온·강수 (02)
  data/raw/kosis/retail_index_*.csv           소매판매액지수 (05)
  data/external/holidays.csv, typhoons.csv, open_field.csv

규칙
  - 주: 월요일 시작 (week_start). 주의 '월'은 그 주 목요일이 속한 달 (ISO 방식)
  - 표본: 목요일이 6~9월인 주. 시차 HEAT는 5월 이전 기온으로도 계산되므로 결측 없음
  - HDD_b = 주간 Σ max(Tmax − b, 0). 결측일이 있으면 관측일 평균 × 7로 보정
  - HEAT_it = 품목별 상위 5 주산지 관측소 HDD의 반입량 가중평균
  - ln S = 상위 5 주산지의 주간 반입량 합 (kg). 전체 반입량도 함께 둠
  - D = 음식료품 소매판매액 불변지수 (월 → 같은 달의 주에 그대로)
  - HOL = 추석·설 당일이 그 주 또는 다음 주에 있으면 1 (명절 직전 1~2주)
  - 급등 = 4주 누적 로그 상승률(ln P_t − ln P_{t−4})이 품목별 상위 10% (기준값은 2018~2024로만 계산)
uv run python scripts/07_build_panel.py
"""

import numpy as np
import pandas as pd

from ep26 import config

EXT, INT = config.EXTERNAL, config.INTERIM
BASES = [config.HDD_BASE, *config.HDD_BASE_ROBUST]  # 30, 28, 33

# ── 1) 가격 (메인 시리즈) ──
price = pd.read_csv(INT / "garak_price_weekly.csv", parse_dates=["week_start"])
price = price[price["main"]].rename(columns={"qty_kg": "qty_price_kg"})
price = price[["item", "series", "week_start", "price_kg", "qty_price_kg", "n_trades"]]

# ── 2) 기온 → 관측소 × 주 ──
asos = pd.concat([pd.read_csv(f, parse_dates=["date"]) for f in sorted(config.RAW.glob("asos/asos_daily_*.csv"))])
asos = asos.drop_duplicates(["stn_id", "date"])
asos["week_start"] = asos["date"] - pd.to_timedelta(asos["date"].dt.day_of_week, unit="D")
t = asos["tmax"]
for b in BASES:
    asos[f"hdd{int(b)}"] = (t - b).clip(lower=0)
asos["hdd30_33"] = (t - 30).clip(lower=0, upper=3)        # 비선형: 30~33℃ 구간
asos["hdd33p"] = (t - config.HDD_SPLIT).clip(lower=0)     # 33℃ 초과 구간
asos["hotdays"] = (t >= 33).astype(float).where(t.notna())  # 폭염일수 (일 최고 33℃ 이상)
asos["heavy_rain"] = (asos["rain"] >= 80).astype(float)   # 호우일 (일 강수 80mm 이상)
heat_cols = [f"hdd{int(b)}" for b in BASES] + ["hdd30_33", "hdd33p", "hotdays"]
g = asos.groupby(["stn_id", "week_start"])
sw = g[heat_cols].mean() * 7                               # 결측일 보정: 관측일 평균 × 7
sw["rain"] = g["rain"].sum()
sw["heavy_rain"] = g["heavy_rain"].sum()
sw["tmax_mean"] = g["tmax"].mean()
sw["n_obs"] = g["tmax"].count()
sw = sw.reset_index()

# ── 3) 품목별 가중평균 (주산지 관측소) ──
m = pd.read_csv(EXT / "main_region_station.csv")
w = m.groupby(["item", "stn_id"])["weight"].sum().reset_index()   # 같은 관측소를 쓰는 시군은 가중치 합침
iw = w.merge(sw, on="stn_id")
wcols = heat_cols + ["rain", "heavy_rain", "tmax_mean"]
heat = (iw[wcols].mul(iw["weight"], axis=0).assign(item=iw["item"], week_start=iw["week_start"])
          .groupby(["item", "week_start"])[wcols].sum().reset_index())
heat = heat.sort_values(["item", "week_start"])

# 시차·선행 (연속 주 기준: 기온은 연중 자료라 주가 끊기지 않음)
for k in range(1, max(config.LAGS_EXTENDED) + 1):
    heat[f"hdd30_l{k}"] = heat.groupby("item")["hdd30"].shift(k)
for k in (1, 2):  # placebo: 미래 HDD
    heat[f"hdd30_f{k}"] = heat.groupby("item")["hdd30"].shift(-k)
# 지속성 (H5): 최근 2주 연속 HDD>0 여부와 2주 누적 HDD
heat["hdd30_2w"] = heat["hdd30"] + heat["hdd30_l1"]
heat["hot_streak2"] = ((heat["hdd30"] > 0) & (heat["hdd30_l1"] > 0)).astype(int)

# ── 4) 공급: 주산지 반입량 ──
sup = pd.read_csv(INT / "garak_supply_region_weekly.csv", parse_dates=["week_start"])
main_regions = m[["item", "region"]]
s_main = sup.merge(main_regions, on=["item", "region"]).groupby(["item", "week_start"])["qty_kg"].sum().rename("supply_main_kg")
s_all = sup.groupby(["item", "week_start"])["qty_kg"].sum().rename("supply_all_kg")
supply = pd.concat([s_main, s_all], axis=1).reset_index()

# ── 5) 패널 합치기 ──
p = price.merge(supply, on=["item", "week_start"], how="left").merge(heat, on=["item", "week_start"], how="left")
thu = p["week_start"] + pd.Timedelta(days=3)
p["year"], p["month"] = thu.dt.year, thu.dt.month
p = p[p["month"].isin(config.MONTHS)].copy()
p["t"] = ((p["week_start"] - pd.Timestamp("2018-01-01")).dt.days // 7).astype(int)  # 연속 주번호
p["woy"] = thu.dt.isocalendar().week.astype(int)

# 수요
ret = pd.read_csv(sorted(config.RAW.glob("kosis/retail_index_*.csv"))[-1])
food = ret[ret["group_code"] == "G31"].pivot(index="ym", columns="index_code", values="value")
food = food.rename(columns={"T2": "d_food_real", "T3": "d_food_sa"})[["d_food_real", "d_food_sa"]].reset_index()
p["ym"] = p["year"] * 100 + p["month"]
p = p.merge(food, on="ym", how="left")

# 명절: 당일이 이번 주 또는 다음 주 (week_start ~ week_start+13일)
hol = pd.read_csv(EXT / "holidays.csv", parse_dates=["main_day"])
def near_holiday(ws):
    d = (hol["main_day"] - ws).dt.days
    return int(((d >= 0) & (d <= 13)).any())
p["hol"] = p["week_start"].map(near_holiday)

# 태풍: 그 주에 태풍 자료 날짜가 있으면 1
ty = pd.read_csv(EXT / "typhoons.csv", parse_dates=["kma_date"])
ty_weeks = set(ty["kma_date"] - pd.to_timedelta(ty["kma_date"].dt.day_of_week, unit="D"))
p["typhoon"] = p["week_start"].isin(ty_weeks).astype(int)

# 노지/시설
p = p.merge(pd.read_csv(EXT / "open_field.csv")[["item", "open"]], on="item", how="left")

# 로그 변수
p["ln_p"] = np.log(p["price_kg"])
p["ln_s"] = np.log(p["supply_main_kg"])
p["ln_s_all"] = np.log(p["supply_all_kg"])
p["ln_d"] = np.log(p["d_food_real"])

# 급등 (조기경보): 같은 시즌 안에서 4주 전과 비교 (주가 연속일 때만)
p = p.sort_values(["item", "week_start"])
lag4 = p.groupby("item")[["ln_p", "t"]].shift(4)
p["ret4"] = np.where(p["t"] - lag4["t"] == 4, p["ln_p"] - lag4["ln_p"], np.nan)
thr = p[p["year"].isin(config.TRAIN_YEARS)].groupby("item")["ret4"].quantile(0.9).rename("surge_thr")
p = p.merge(thr, on="item")
p["surge"] = np.where(p["ret4"].notna(), (p["ret4"] >= p["surge_thr"]).astype(float), np.nan)
p["sample"] = np.where(p["year"].isin(config.TRAIN_YEARS), "train", "test")

front = ["item", "series", "open", "week_start", "t", "year", "month", "woy", "sample",
         "ln_p", "price_kg", "hdd30"] + [f"hdd30_l{k}" for k in range(1, 7)] + ["hdd30_f1", "hdd30_f2",
         "hdd28", "hdd33", "hdd30_33", "hdd33p", "hotdays", "hdd30_2w", "hot_streak2", "tmax_mean",
         "ln_s", "supply_main_kg", "ln_s_all", "supply_all_kg", "ln_d", "d_food_real", "d_food_sa",
         "hol", "typhoon", "rain", "heavy_rain", "ret4", "surge_thr", "surge", "n_trades", "qty_price_kg"]
p = p[front].sort_values(["item", "week_start"]).reset_index(drop=True)

config.PROCESSED.mkdir(parents=True, exist_ok=True)
p.to_parquet(config.PROCESSED / "panel_weekly.parquet", index=False)
p.to_csv(config.PROCESSED / "panel_weekly.csv", index=False, encoding="utf-8-sig")

print("패널:", p.shape, "| 품목별 주 수:", p.groupby("item").size().to_dict())
na = p.isna().sum(); print("결측 있는 열:", na[na > 0].to_dict())
print(p.groupby("item")[["price_kg", "hdd30", "hotdays", "supply_main_kg", "surge"]].mean().round(2).to_string())
print("→", config.PROCESSED / "panel_weekly.parquet")
