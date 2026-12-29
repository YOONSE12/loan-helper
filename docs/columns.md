# 열(컬럼) 설명

`db/loans.db`의 `loans` 표에 들어 있는 열 30개의 뜻과 쓰는 곳을 적는다.
열 목록의 기준은 `src/columns.py`이다. 여기 내용과 다르면 코드가 맞다.

## 1. 예측에 쓰는 열 (18개)

대출을 신청하는 시점에 이미 알고 있는 정보만 넣었다.

| 열 | 뜻 | 비고 |
|---|---|---|
| `loan_amnt` | 신청한 대출 금액 (달러) | |
| `annual_inc` | 연소득 (달러) | 아주 큰 값이 있음 (최대 825만 달러) |
| `dti` | 소득 대비 부채 비율 (%) | 999 같은 이상한 값이 있음 |
| `fico_score` | 신용 점수 | 원본의 `fico_range_low`와 `fico_range_high`의 평균 |
| `emp_length_years` | 근속 연수 | 0은 1년 미만, 10은 10년 이상. 빈칸 6.05% |
| `home_ownership` | 주택 소유 형태 | MORTGAGE, RENT, OWN이 대부분. ANY, NONE, OTHER는 합쳐서 16건 |
| `verification_status` | 소득 확인 여부 | Not Verified, Source Verified, Verified |
| `purpose` | 대출 목적 | 13가지. 빚 통합이 57% |
| `credit_history_years` | 신용 거래 기간 (년) | 대출 실행일에서 원본의 `earliest_cr_line`을 뺀 값 |
| `delinq_2yrs` | 최근 2년간 연체 횟수 | |
| `inq_last_6mths` | 최근 6개월간 신용 조회 횟수 | |
| `open_acc` | 현재 열려 있는 신용 계좌 수 | |
| `pub_rec` | 공공 기록상 불량 기록 수 | |
| `revol_bal` | 카드 등 회전 신용 잔액 (달러) | |
| `revol_util` | 회전 신용 한도 사용률 (%) | 빈칸 0.05% |
| `total_acc` | 지금까지 가진 신용 계좌 총수 | |
| `mort_acc` | 주택담보대출 계좌 수 | 빈칸 1.03% |
| `pub_rec_bankruptcies` | 공공 기록상 파산 횟수 | |

빈칸은 2단계에서 채우지 않았다. 학습용과 시험용을 나눈 뒤 4단계에서 채운다.

## 2. 정답 열 (1개)

| 열 | 뜻 |
|---|---|
| `is_default` | 연체 확정(Charged Off)이면 1, 상환 완료(Fully Paid)면 0 |

## 3. 이익 계산에만 쓰는 열 (6개)

예측에는 절대 쓰지 않는다.

| 열 | 뜻 | 예측에 쓰지 않는 이유 |
|---|---|---|
| `int_rate` | 이자율 (%) | Lending Club이 심사한 뒤 정한 값이라, 쓰면 남의 심사 결과를 베끼게 됨 |
| `installment` | 월 납입액 (달러) | 이자율로 계산되는 값 |
| `funded_amnt` | 실제로 빌려준 금액 (달러) | 심사가 끝난 뒤 정해지는 값 |
| `total_pymnt` | 고객이 실제로 갚은 총액 (달러) | 대출 후에야 알 수 있음 |
| `recoveries` | 연체 확정 후 회수한 금액 (달러) | 대출 후에야 알 수 있음 |
| `collection_recovery_fee` | 회수에 든 수수료 (달러) | 대출 후에야 알 수 있음 |

## 4. 참고용 열 (5개)

| 열 | 뜻 | 비고 |
|---|---|---|
| `id` | 대출 번호 | |
| `issue_month` | 대출 실행 연월 (예: 2015-12) | 원본의 `issue_d`를 바꾼 값 |
| `issue_year` | 대출 실행 연도 | |
| `loan_status` | 원본의 대출 상태 | Fully Paid 또는 Charged Off |
| `grade` | Lending Club이 매긴 등급 (A~G) | 예측에 쓰지 않음. SQL 분석에서 묶어 볼 때만 사용 |

## 원본에서 읽지 않은 열

원본에는 열이 151개 있고 그중 30개만 읽었다. 읽지 않은 열은 크게 세 종류다.

- 대출 후 정보: 마지막 납부일, 남은 원금, 연체 후 조정 내역 등
- Lending Club의 심사 결과: 세부 등급(`sub_grade`) 등
- 이번 과제에 쓰지 않기로 한 정보: 직업명, 우편번호, 주(州), 공동 신청 정보 등
