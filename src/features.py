"""모델에 넣기 전에 데이터를 준비한다 (빈칸, 극단값, 글자 열, 크기 맞추기).

중요한 규칙:
  기준값(중간값, 자르는 값, 평균 등)은 fit()에서 학습용 데이터로만 계산한다.
  시험용이나 새 고객에게는 transform()으로 그 기준을 그대로 적용한다.
  시험용으로 기준을 정하면 시험 문제를 미리 본 것과 같아지기 때문이다.
"""

import pandas as pd

from columns import CATEGORY_COLS, FEATURE_COLS, NUMBER_COLS

COMMON_HOMES = ["MORTGAGE", "RENT", "OWN"]   # 이 셋이 아니면 OTHER로 합친다
MISSING_FLAG = "emp_length_years__빈칸"       # 근속 연수가 빈칸이었는지 표시하는 열


class Preparer:
    """데이터 준비 기준을 기억해 두었다가 똑같이 적용하는 도구."""

    def fit(self, df):
        """학습용 데이터에서 기준값을 계산해 기억한다."""
        df = self._merge_rare(df[FEATURE_COLS])
        numbers = df[NUMBER_COLS]

        self.low = numbers.quantile(0.01)     # 하위 1% 값: 이보다 작으면 이 값으로 올린다
        self.high = numbers.quantile(0.99)    # 상위 1% 값: 이보다 크면 이 값으로 내린다
        clipped = numbers.clip(self.low, self.high, axis=1)

        self.median = clipped.median()        # 빈칸을 채울 중간값
        filled = clipped.fillna(self.median)

        self.mean = filled.mean()             # 크기 맞추기에 쓸 평균
        self.std = filled.std()               # 크기 맞추기에 쓸 표준편차

        # 글자 열마다 학습용에 나온 항목 목록을 기억한다
        self.categories = {c: sorted(df[c].unique()) for c in CATEGORY_COLS}
        return self

    def transform(self, df):
        """기억한 기준으로 데이터를 모델이 읽을 수 있는 숫자 표로 바꾼다."""
        df = self._merge_rare(df[FEATURE_COLS])
        out = pd.DataFrame(index=df.index)

        # 1) 숫자 열: 극단값 자르기 → 빈칸 채우기 → 평균 0, 표준편차 1로 맞추기
        numbers = df[NUMBER_COLS].clip(self.low, self.high, axis=1).fillna(self.median)
        out[NUMBER_COLS] = (numbers - self.mean) / self.std

        # 2) 근속 연수가 빈칸이었으면 1, 아니면 0
        out[MISSING_FLAG] = df["emp_length_years"].isna().astype(float)

        # 3) 글자 열: 항목마다 0 또는 1인 열을 만든다 (예: purpose=car)
        #    학습용에 없던 항목이 들어오면 모든 열이 0이 된다.
        for col in CATEGORY_COLS:
            for value in self.categories[col]:
                out[f"{col}={value}"] = (df[col] == value).astype(float)
        return out

    @staticmethod
    def _merge_rare(df):
        """드문 주택 소유 형태(ANY, NONE 등)를 OTHER 하나로 합친다."""
        df = df.copy()
        rare = ~df["home_ownership"].isin(COMMON_HOMES)
        df.loc[rare, "home_ownership"] = "OTHER"
        return df


def source_feature(model_col):
    """모델 열 이름이 원래 어떤 열에서 나왔는지 돌려준다.

    예: "purpose=car" → "purpose", "emp_length_years__빈칸" → "emp_length_years"
    """
    return model_col.split("=")[0].split("__")[0]
