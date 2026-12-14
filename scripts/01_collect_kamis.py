"""KAMIS 서울 도매가격 (일별) 수집 → data/raw/kamis/kamis_daily_<수집일>.csv

- dailyPriceByCategoryList(채소류 200, 도매 02, 서울 1101)로 하루씩 받는다.
  periodProductList는 인증 후에도 최근 1년만 돌려주기 때문 (2026-12-02 확인).
- 기간: 2018~2026 각 5~9월 (5월은 4주 상승률·시차 계산용)
- 월 단위로 data/raw/kamis/parts/에 저장 → 중단돼도 다시 실행하면 이어 받음
- 저장 품목: 상추(214) · 시금치(213) · 파(246) · 오이(223)의 모든 품종·등급 (당일 가격 dpr1)
uv run python scripts/01_collect_kamis.py
"""

import time

import pandas as pd

from ep26 import config
from ep26.sources import kamis

ITEM_CODES = {"214", "213", "246", "223"}
MONTHS = [5, 6, 7, 8, 9]
KEEP = ["date", "item_name", "item_code", "kind_name", "kind_code", "rank", "rank_code", "unit", "dpr1"]

out_dir = config.RAW / "kamis"
part_dir = out_dir / "parts"
part_dir.mkdir(parents=True, exist_ok=True)
today = pd.Timestamp.today().normalize()

for y in config.YEARS:
    for m in MONTHS:
        part = part_dir / f"kamis_{y}_{m:02d}.csv"
        start = pd.Timestamp(year=y, month=m, day=1)
        if part.exists() or start >= today:
            continue
        days = pd.date_range(start, start + pd.offsets.MonthEnd(0), freq="D")
        frames = []
        for d in days[days < today]:
            df = kamis.fetch_day(d.strftime("%Y-%m-%d"))
            if len(df):
                frames.append(df[df["item_code"].isin(ITEM_CODES)][KEEP])
            time.sleep(0.2)
        mdf = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=KEEP)
        mdf.to_csv(part, index=False, encoding="utf-8-sig")
        print(f"  {y}-{m:02d}: {mdf['date'].nunique()}일, {len(mdf)}행", flush=True)

allp = pd.concat([pd.read_csv(p, dtype=str) for p in sorted(part_dir.glob("kamis_*.csv"))], ignore_index=True)
out = out_dir / f"kamis_daily_{today:%Y%m%d}.csv"
allp.to_csv(out, index=False, encoding="utf-8-sig")
print("합계", len(allp), "행 →", out)
