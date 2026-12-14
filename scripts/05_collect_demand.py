"""수요 변수 D: 소매판매액지수 (2020=100, 월) → data/raw/kosis/retail_index_<수집일>.csv

KOSIS 101 DT_1K41012 · 음식료품(G31)과 총지수(G0) · 경상/불변/계절조정 지수.
uv run python scripts/05_collect_demand.py
"""

import pandas as pd

from ep26 import config
from ep26.sources import kosis

df = kosis.get_table("101", "DT_1K41012", ["T1", "T2", "T3"], "201801", "202612",
                     prd_se="M", objL1="G31+G0")
out_df = (df[["PRD_DE", "C1", "C1_NM", "ITM_ID", "ITM_NM", "DT"]]
          .rename(columns={"PRD_DE": "ym", "C1": "group_code", "C1_NM": "group",
                           "ITM_ID": "index_code", "ITM_NM": "index", "DT": "value"}))
out = config.RAW / "kosis" / f"retail_index_{pd.Timestamp.today():%Y%m%d}.csv"
out_df.to_csv(out, index=False, encoding="utf-8-sig")
print(out_df.groupby(["group", "index"])["ym"].agg(["min", "max", "count"]))
print("→", out)
