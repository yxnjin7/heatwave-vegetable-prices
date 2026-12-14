"""가락시장 정산 건별 자료 (산지 포함) 수집 → data/raw/kat/garak_<연도>.csv

4개 품목 × 6~9월 × 2018~2026.
- 월 단위로 data/raw/kat/parts/에 중간 저장한다. 중단되면 다시 실행해서 이어 받는다.
- 한 해의 4개월이 다 모이면 연도 파일로 합친다. 연도 파일이 이미 있으면 그 해는 건너뛴다.
- 트래픽 한도: 개발계정은 하루 10,000건이다.
uv run python scripts/04_collect_garak_trades.py [연도 ...]
"""

import sys

import pandas as pd

from ep26 import config
from ep26.sources import kat

# 품목: (대분류, 중분류). 소분류(품종)는 받은 뒤 거른다 (예: 오이 02=백다다기)
ITEMS = {"상추": ("10", "05"), "시금치": ("10", "08"), "대파": ("12", "02"), "오이": ("09", "01")}
MONTHS = [6, 7, 8, 9]

out_dir = config.RAW / "kat"
part_dir = out_dir / "parts"
part_dir.mkdir(parents=True, exist_ok=True)
years = [int(y) for y in sys.argv[1:]] or list(config.YEARS)
today = pd.Timestamp.today().normalize()

for y in years:
    out = out_dir / f"garak_{y}.csv"
    if out.exists():
        print(y, "이미 있음 → 건너뜀", flush=True); continue
    parts = []
    for m in MONTHS:
        part = part_dir / f"garak_{y}_{m:02d}.csv"
        parts.append(part)
        if part.exists():
            continue
        start = pd.Timestamp(year=y, month=m, day=1)
        if start >= today:
            continue
        days = pd.date_range(start, start + pd.offsets.MonthEnd(0), freq="D")
        days = days[days < today]
        frames = []
        for d in days:
            for item, (l, mc) in ITEMS.items():
                df = kat.fetch_day(d.strftime("%Y-%m-%d"), l, mc)
                if len(df):
                    df.insert(0, "item", item)
                    frames.append(df)
        month_df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        month_df.to_csv(part, index=False, encoding="utf-8-sig")
        print(f"  {y}-{m:02d}: {len(month_df)}건", flush=True)
    done = [p for p in parts if p.exists()]
    if len(done) == len(MONTHS):
        year_df = pd.concat([pd.read_csv(p) for p in done], ignore_index=True)
        year_df.to_csv(out, index=False, encoding="utf-8-sig")
        print(y, len(year_df), "건 →", out, flush=True)
