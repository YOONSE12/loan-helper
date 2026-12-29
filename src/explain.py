"""고객별로 연체 확률을 올리거나 내린 주요 이유를 계산한다.

계산 방법:
  로지스틱 회귀는 "가중치 × 값"을 모두 더한 점수를 확률로 바꾼다.
  그래서 열마다 "가중치 × (이 고객의 값 - 평균 고객의 값)"을 구하면
  그 열이 이 고객의 점수를 평균 고객보다 얼마나 올리거나 내렸는지 알 수 있다.
  이 값을 "영향"이라고 부른다. 양수면 연체 확률을 올렸고, 음수면 내렸다.

  이유는 모델의 가중치로만 계산한다. AI가 지어내는 부분은 없다.
"""

import joblib
import numpy as np
import pandas as pd

from columns import FEATURE_COLS, FEATURE_LABELS, MODEL_PATH
from features import source_feature


def load_model(path=MODEL_PATH):
    """저장된 모델 묶음(준비 기준, 모델, 평균 고객 값)을 불러온다."""
    return joblib.load(path)


def predict_proba(bundle, df):
    """고객들의 연체 확률(0~1)을 계산한다."""
    X = bundle["preparer"].transform(df)
    return bundle["model"].predict_proba(X)[:, 1]


def contributions(bundle, df):
    """고객마다, 원래 열 18개 각각의 영향을 계산한 표를 돌려준다.

    줄은 고객, 칸은 원래 열이다.
    한 열에서 나온 모델 열이 여러 개면(예: 대출 목적의 항목들) 영향을 더해 하나로 합친다.
    """
    X = bundle["preparer"].transform(df)
    weights = pd.Series(bundle["model"].coef_[0], index=X.columns)
    each = (X - bundle["average"]) * weights          # 모델 열마다의 영향
    grouped = each.T.groupby(source_feature).sum().T  # 원래 열 단위로 합치기
    return grouped[FEATURE_COLS]


def base_score(bundle):
    """평균 고객의 점수. 여기에 영향을 모두 더하면 그 고객의 점수가 된다."""
    weights = bundle["model"].coef_[0]
    return bundle["model"].intercept_[0] + float(np.dot(weights, bundle["average"]))


def score_to_proba(score):
    """점수를 확률로 바꾼다 (로지스틱 함수)."""
    return 1 / (1 + np.exp(-score))


def top_reasons(bundle, customer, n=3):
    """고객 1명의 연체 확률을 올린 이유와 내린 이유를 n개씩 돌려준다.

    customer는 고객 1명의 정보가 담긴 한 줄짜리 표(DataFrame)다.
    """
    impact = contributions(bundle, customer).iloc[0]
    table = pd.DataFrame({
        "항목": [FEATURE_LABELS[c] for c in impact.index],
        "값": [customer.iloc[0][c] for c in impact.index],
        "영향": impact.values,
    })
    up = table[table["영향"] > 0].sort_values("영향", ascending=False).head(n)
    down = table[table["영향"] < 0].sort_values("영향").head(n)
    return up.reset_index(drop=True), down.reset_index(drop=True)


# 영향이 이 값보다 작은 항목은 이유로 보여주지 않는다.
# 작은 영향까지 보여주면 "불량 기록이 있어서 확률이 내려갔다"처럼
# 상식과 반대인 설명이 나와 오해를 부르기 때문이다.
# 0.15로 정한 근거: 시험용 고객으로 세어 보니 0.05에서는 7.1%, 0.1에서는 3.3%의 고객에게
# 그런 설명이 나왔고, 0.15에서는 한 명도 없었다. 대신 2.9%의 고객은 보여줄 이유가 없다.
MIN_IMPACT = 0.15


def impact_level(impact):
    """영향의 크기를 쉬운 말로 바꾼다. 구분선(0.3, 0.15)은 보기 편하게 정한 값이다."""
    size = abs(impact)
    if size >= 0.3:
        return "큼"
    if size >= 0.15:
        return "보통"
    return "작음"


def reason_table(bundle, customer, n=3, min_impact=MIN_IMPACT):
    """화면과 AI 설명에 쓸 이유 표를 만든다.

    연체 확률을 올린 이유와 내린 이유를 n개씩, 영향이 큰 순서로 담는다.
    영향이 min_impact보다 작은 항목은 뺀다.
    칸: 항목, 값(화면용 글자), 방향("올림"/"내림"), 크기("큼"/"보통"/"작음"), 영향(숫자)
    """
    from labels import format_value   # 화면용 표현은 labels.py에 있다

    impact = contributions(bundle, customer).iloc[0]
    rows = []
    for col, value in impact.items():
        if abs(value) < min_impact:
            continue
        rows.append({
            "항목": FEATURE_LABELS[col],
            "값": format_value(col, customer.iloc[0][col]),
            "방향": "올림" if value > 0 else "내림",
            "크기": impact_level(value),
            "영향": float(value),
        })
    table = pd.DataFrame(rows, columns=["항목", "값", "방향", "크기", "영향"])
    up = table[table["방향"] == "올림"].sort_values("영향", ascending=False).head(n)
    down = table[table["방향"] == "내림"].sort_values("영향").head(n)
    return pd.concat([up, down], ignore_index=True)
