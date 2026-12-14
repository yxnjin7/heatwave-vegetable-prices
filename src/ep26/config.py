"""프로젝트 경로와 연구 설계 상수. 모든 스크립트·노트북은 여기서 import한다."""

from pathlib import Path

# ── 경로 ─────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data"
RAW = DATA / "raw"              # 원본 다운로드 그대로 (수정 금지)
EXTERNAL = DATA / "external"    # 수작업 매핑표 (주산지, 명절, 태풍 등)
INTERIM = DATA / "interim"      # 정제 중간 산출물
PROCESSED = DATA / "processed"  # 회귀에 바로 쓰는 품목×주 패널

OUTPUTS = ROOT / "outputs"
FIGURES = OUTPUTS / "figures"
TABLES = OUTPUTS / "tables"

# ── 연구 설계 (regression_guide 기준) ───────────────
ITEMS = ["적상추", "시금치", "대파", "다다기오이"]

YEARS = range(2018, 2027)          # 2018~2026
MONTHS = [6, 7, 8, 9]              # 분석 월 (6~9월)
TRAIN_YEARS = range(2018, 2025)    # 조기경보: 추정 구간
TEST_YEARS = range(2025, 2027)     # 조기경보: 사후검증 구간 (추정에 미사용)

HDD_BASE = 30.0                    # 고온도일 기준온도 (메인)
HDD_BASE_ROBUST = [28.0, 33.0]     # 강건성 검정
HDD_SPLIT = 33.0                   # 비선형성: HDD_30–33 vs HDD_33+

LAGS = range(0, 5)                 # 모형 3: HEAT_t ~ HEAT_{t-4}
LAGS_EXTENDED = range(0, 7)        # −4주가 유의하면 −6까지
