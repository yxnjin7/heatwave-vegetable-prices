"""가락시장 정산 건별 자료 → 주간 가격·반입량·여름 주산지

입력: data/raw/kat/garak_<연도>.csv (04_collect_garak_trades.py)
출력:
  data/interim/garak_price_weekly.csv    품목×시리즈×주: kg당 가격(물량 가중), 물량, 거래 건수
  data/interim/garak_supply_region_weekly.csv  품목×산지(시군)×주: 반입량(kg)
  data/interim/summer_main_regions.csv   품목별 6~9월 반입량 상위 산지와 비중

가격 기준
  - 등급: 특·상만 사용
  - kg당 가격 = Σ총금액 / Σ물량(kg). 주 단위로 물량 가중 평균을 낸다
  - 주: 월요일에 시작하는 주. week_start가 그 주의 월요일
uv run python scripts/06_build_garak_weekly.py
"""

import pandas as pd

from ep26 import config

# 가격 시리즈: (품목, 시리즈명) → 포함할 소분류(품종)
SERIES = {
    ("상추", "적상추"): ["적상추"],
    ("상추", "적계열"): ["적상추", "적포기"],
    ("상추", "청상추"): ["청상추"],
    ("시금치", "시금치"): ["시금치(일반)"],
    ("대파", "대파"): ["대파(일반)"],
    ("오이", "백다다기"): ["백다다기"],
}
MAIN = {"상추": "적계열", "시금치": "시금치", "대파": "대파", "오이": "백다다기"}  # 메인 시리즈. 상추: 가락 적상추 물량은 대부분 "적포기"로 거래돼 적계열 사용 (2026-11-29)
GRADES = ["특", "상"]

files = sorted(config.RAW.glob("kat/garak_*.csv"))
raw = pd.concat([pd.read_csv(f, low_memory=False) for f in files], ignore_index=True)
raw["date"] = pd.to_datetime(raw["trd_clcln_ymd"])
raw = raw[raw["unit_nm"] == "kg"].copy()
raw["week_start"] = raw["date"] - pd.to_timedelta(raw["date"].dt.day_of_week, unit="D")

# 산지명을 '시도 시군'으로 통일 (예: "충남 논산시 양촌면 남산리" → "충청남도 논산시")
SIDO = {"서울": "서울특별시", "부산": "부산광역시", "대구": "대구광역시", "인천": "인천광역시", "광주": "광주광역시",
        "대전": "대전광역시", "울산": "울산광역시", "세종": "세종특별자치시", "경기": "경기도", "강원": "강원특별자치도",
        "강원도": "강원특별자치도", "충북": "충청북도", "충남": "충청남도", "전북": "전북특별자치도", "전라북도": "전북특별자치도",
        "전남": "전라남도", "경북": "경상북도", "경남": "경상남도", "제주": "제주특별자치도", "제주도": "제주특별자치도"}


def to_sigungu(name) -> str:
    parts = str(name).split()
    if not parts or parts[0] in ("nan", "."):
        return "미상"
    sido = SIDO.get(parts[0], parts[0])
    return f"{sido} {parts[1]}" if len(parts) > 1 else sido


raw["region"] = raw["plor_nm"].map(to_sigungu)
print("연도:", sorted(raw["date"].dt.year.unique()), "| 거래", len(raw), "건")

# 1) 가격
rows = []
for (item, name), kinds in SERIES.items():
    d = raw[(raw["item"] == item) & raw["gds_sclsf_nm"].isin(kinds) & raw["grd_nm"].isin(GRADES)]
    w = (d.groupby("week_start")
           .agg(totprc=("totprc", "sum"), qty_kg=("unit_tot_qty", "sum"), n_trades=("totprc", "size"),
                n_days=("date", "nunique"))
           .reset_index())
    w["price_kg"] = w["totprc"] / w["qty_kg"]
    w.insert(0, "series", name)
    w.insert(0, "item", item)
    w["main"] = MAIN[item] == name
    rows.append(w)
price = pd.concat(rows, ignore_index=True)

# 2) 산지별 주간 반입량 (모든 등급·주요 품종)
main_kinds = {item: SERIES[(item, MAIN[item])] for item in MAIN}
mask = raw.apply(lambda r: r["gds_sclsf_nm"] in main_kinds[r["item"]], axis=1)
sup = raw[mask]
supply = (sup.groupby(["item", "region", "week_start"])["unit_tot_qty"].sum()
            .rename("qty_kg").reset_index())

# 3) 여름 주산지 순위 (6~9월 전체 기간 합)
tot = sup.groupby(["item", "region"])["unit_tot_qty"].sum().rename("qty_kg").reset_index()
tot["share"] = tot["qty_kg"] / tot.groupby("item")["qty_kg"].transform("sum")
tot["rank"] = tot.groupby("item")["qty_kg"].rank(ascending=False, method="first").astype(int)
regions = tot.sort_values(["item", "rank"]).query("rank <= 10")

out = config.INTERIM
price.to_csv(out / "garak_price_weekly.csv", index=False, encoding="utf-8-sig")
supply.to_csv(out / "garak_supply_region_weekly.csv", index=False, encoding="utf-8-sig")
regions.to_csv(out / "summer_main_regions.csv", index=False, encoding="utf-8-sig")

print("\n[주간 가격: 시리즈별 주 수 · 평균 kg당 가격 · 거래 0인 주]")
print(price.groupby(["item", "series"]).agg(weeks=("week_start", "size"), price_kg=("price_kg", "mean"),
                                             min_trades=("n_trades", "min")).round(0).to_string())
print("\n[여름 주산지 상위 5]")
for item, g in regions.groupby("item"):
    top = ", ".join(f"{r.region} {r.share:.0%}" for r in g.head(5).itertuples())
    print(f"{item}: {top}")
