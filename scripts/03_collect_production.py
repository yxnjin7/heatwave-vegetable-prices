"""시도별 채소 재배면적·생산량 (통계청 농작물생산조사) → data/raw/kosis/production_sido_<수집일>.csv

품목: 시금치·상추(엽채류), 오이(과채류), 대파(조미채소). 계 / 노지 / 시설.
※ 상추는 적·청 구분이 없고, 오이는 다다기 구분이 없다 (품목 전체 기준).
uv run python scripts/03_collect_production.py
"""

import pandas as pd

from ep26 import config
from ep26.sources import kosis

# (통계표, {항목ID: (품목, 재배유형, 지표)})
TABLES = {
    "DT_1ET0028": {
        "T48": ("시금치", "계", "면적"), "T52": ("시금치", "계", "생산량"),
        "T54": ("시금치", "노지", "면적"), "T58": ("시금치", "노지", "생산량"),
        "T60": ("시금치", "시설", "면적"), "T64": ("시금치", "시설", "생산량"),
        "T66": ("상추", "계", "면적"), "T70": ("상추", "계", "생산량"),
        "T72": ("상추", "노지", "면적"), "T76": ("상추", "노지", "생산량"),
        "T78": ("상추", "시설", "면적"), "T82": ("상추", "시설", "생산량"),
    },
    "DT_1ET0027": {
        "T30": ("오이", "계", "면적"), "T32": ("오이", "계", "생산량"),
        "T33": ("오이", "노지", "면적"), "T35": ("오이", "노지", "생산량"),
        "T36": ("오이", "시설", "면적"), "T38": ("오이", "시설", "생산량"),
    },
    "DT_1ET0291": {
        "T40": ("대파", "계", "면적"), "T44": ("대파", "계", "생산량"),
        "T46": ("대파", "노지", "면적"), "T50": ("대파", "노지", "생산량"),
        "T52": ("대파", "시설", "면적"), "T56": ("대파", "시설", "생산량"),
    },
}

frames = []
for tbl, items in TABLES.items():
    df = kosis.get_table("101", tbl, list(items), "2018", "2025", objL1="ALL")
    meta = df["ITM_ID"].map(items)
    df["item"], df["type"], df["measure"] = zip(*meta)
    frames.append(df[["PRD_DE", "C1", "C1_NM", "item", "type", "measure", "DT", "UNIT_NM", "TBL_ID"]])
    print(tbl, len(df), "행")

out_df = (pd.concat(frames)
            .rename(columns={"PRD_DE": "year", "C1": "sido_code", "C1_NM": "sido", "DT": "value", "UNIT_NM": "unit"}))
out = config.RAW / "kosis" / f"production_sido_{pd.Timestamp.today():%Y%m%d}.csv"
out_df.to_csv(out, index=False, encoding="utf-8-sig")
print("→", out)
