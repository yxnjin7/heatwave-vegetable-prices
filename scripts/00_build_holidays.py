"""명절(설·추석) 당일 표 생성 → data/external/holidays.csv (키 불필요).

HOL 더미(명절 직전 1~2주)는 패널 빌드 단계에서 이 날짜로 만든다.
"""

import holidays
import pandas as pd

from ep26 import config

rows = []
for y in config.YEARS:
    for d, name in holidays.KR(years=y, language="ko").items():
        if name in ("설날", "추석"):  # 전날·다음날·대체공휴일 제외, 당일만
            rows.append({"year": y, "holiday": "설" if name == "설날" else "추석", "main_day": d})

df = pd.DataFrame(rows).sort_values("main_day")
out = config.EXTERNAL / "holidays.csv"
df.to_csv(out, index=False, encoding="utf-8-sig")
print(df.to_string(index=False))
print("→", out)
