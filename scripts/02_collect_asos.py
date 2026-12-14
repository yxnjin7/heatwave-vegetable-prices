"""ASOS 일자료 수집 (후보 관측소) → data/raw/asos/asos_daily_<수집일>.csv

후보 관측소 목록: data/external/asos_candidate_stations.csv
이미 받은 raw 파일에 있는 관측소는 건너뛰고, 새 관측소만 받아 새 파일로 저장한다 (raw는 수정하지 않음).
uv run python scripts/02_collect_asos.py
"""

import pandas as pd

from ep26 import config
from ep26.sources import asos

stations = pd.read_csv(config.EXTERNAL / "asos_candidate_stations.csv")
raw_dir = config.RAW / "asos"
have = set()
for f in raw_dir.glob("asos_daily_*.csv"):
    have |= set(pd.read_csv(f, usecols=["stn_id"])["stn_id"].unique())
todo = [s for s in stations["stn_id"] if s not in have]
print("이미 있음:", sorted(have), "| 새로 받을 관측소:", todo, flush=True)
if todo:
    df = asos.fetch_stations(todo, config.YEARS)
    out = raw_dir / f"asos_daily_{pd.Timestamp.today():%Y%m%d}_add.csv"
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(df.groupby("stn_name")["tmax"].agg(["count", "max"]))
    print("→", out)
