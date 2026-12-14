"""KOSIS Open API (통계표 자료 조회). 키: .env KOSIS_API_KEY"""

from __future__ import annotations

import os

import pandas as pd
import requests
from dotenv import load_dotenv

URL = "https://kosis.kr/openapi/Param/statisticsParameterData.do"


def _key() -> str:
    load_dotenv()
    key = (os.getenv("KOSIS_API_KEY") or "").strip()
    if not key:
        raise RuntimeError(".env에 KOSIS_API_KEY를 입력하세요.")
    return key


def get_table(org_id: str, tbl_id: str, itm_ids: list[str], start: str, end: str,
              prd_se: str = "Y", **obj_levels: str) -> pd.DataFrame:
    """통계표 자료. obj_levels 예: objL1="ALL", objL2="..." (분류값 ID, 여러 개는 '+'로)."""
    params = dict(method="getList", apiKey=_key(), orgId=org_id, tblId=tbl_id,
                  itmId="+".join(itm_ids) + "+", prdSe=prd_se,
                  startPrdDe=start, endPrdDe=end, format="json", jsonVD="Y")
    params.update({k: (v if v.endswith("+") or v == "ALL" else v + "+") for k, v in obj_levels.items()})
    r = requests.get(URL, params=params, timeout=120)
    r.raise_for_status()
    js = r.json()
    if isinstance(js, dict) and "err" in js:
        raise RuntimeError(f"KOSIS {tbl_id}: {js.get('errMsg')}")
    df = pd.DataFrame(js)
    df["DT"] = pd.to_numeric(df["DT"].replace({"-": None}), errors="coerce")
    return df
