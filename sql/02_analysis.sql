-- 3단계 SQL 분석: 어떤 고객이 연체를 많이 하는가
--
-- 1번과 2번은 전체(loans)를 보고, 3~8번은 학습용(train_loans)만 본다.
-- 시험용을 미리 들여다보면 "처음 보는 데이터로 시험한다"는 의미가 약해지기 때문이다.
--
-- 자주 쓰는 표현:
--   AVG(is_default) * 100  → 연체율(%). is_default가 1 또는 0이라서 평균이 곧 비율이다.
--   ROUND(값, 2)           → 소수 둘째 자리까지 반올림

-- ### 1. 전체 요약
-- COUNT(*)는 줄 수를 세고, AVG는 평균을 낸다.
SELECT COUNT(*)                          AS 건수,
       SUM(is_default)                   AS 연체건수,
       ROUND(AVG(is_default) * 100, 2)   AS 연체율,
       ROUND(AVG(loan_amnt))             AS 평균대출금액,
       ROUND(AVG(annual_inc))            AS 평균연소득,
       ROUND(AVG(int_rate), 2)           AS 평균이자율
FROM loans;

-- ### 2. 연도별 연체율
-- GROUP BY는 같은 값끼리 묶어서 묶음마다 계산한다.
SELECT issue_year                        AS 실행연도,
       COUNT(*)                          AS 건수,
       ROUND(AVG(is_default) * 100, 2)   AS 연체율,
       ROUND(AVG(int_rate), 2)           AS 평균이자율
FROM loans
GROUP BY issue_year
ORDER BY issue_year;

-- ### 3. 신용 점수 구간별 연체율
-- CASE WHEN은 조건에 따라 값을 바꾼다. 여기서는 점수를 구간 이름으로 바꾼다.
SELECT CASE
           WHEN fico_score < 680 THEN '1) 680 미만'
           WHEN fico_score < 700 THEN '2) 680~699'
           WHEN fico_score < 720 THEN '3) 700~719'
           WHEN fico_score < 740 THEN '4) 720~739'
           ELSE                       '5) 740 이상'
       END                               AS 신용점수구간,
       COUNT(*)                          AS 건수,
       ROUND(AVG(is_default) * 100, 2)   AS 연체율
FROM train_loans
GROUP BY 신용점수구간
ORDER BY 신용점수구간;

-- ### 4. 소득 대비 부채 비율(DTI) 구간별 연체율
SELECT CASE
           WHEN dti < 10 THEN '1) 10 미만'
           WHEN dti < 20 THEN '2) 10~19'
           WHEN dti < 30 THEN '3) 20~29'
           ELSE               '4) 30 이상'
       END                               AS 부채비율구간,
       COUNT(*)                          AS 건수,
       ROUND(AVG(is_default) * 100, 2)   AS 연체율
FROM train_loans
GROUP BY 부채비율구간
ORDER BY 부채비율구간;

-- ### 5. 대출 목적별 연체율
-- HAVING은 묶은 뒤에 거르는 조건이다. 건수가 너무 적은 목적은 연체율을 믿기 어려워서 뺀다.
-- ORDER BY ... DESC는 큰 값부터 보여준다.
SELECT purpose                           AS 대출목적,
       COUNT(*)                          AS 건수,
       ROUND(AVG(is_default) * 100, 2)   AS 연체율
FROM train_loans
GROUP BY purpose
HAVING COUNT(*) >= 300
ORDER BY 연체율 DESC;

-- ### 6. 주택 소유 형태와 소득 확인 여부별 연체율
-- GROUP BY에 열을 두 개 쓰면 두 값의 조합마다 묶는다.
-- WHERE는 묶기 전에 거르는 조건이다. 건수가 거의 없는 주택 형태는 뺀다.
SELECT home_ownership                    AS 주택소유형태,
       verification_status               AS 소득확인여부,
       COUNT(*)                          AS 건수,
       ROUND(AVG(is_default) * 100, 2)   AS 연체율
FROM train_loans
WHERE home_ownership IN ('MORTGAGE', 'OWN', 'RENT')
GROUP BY home_ownership, verification_status
ORDER BY home_ownership, verification_status;

-- ### 7. 소득 5등분별 연체율
-- NTILE(5)는 줄을 순서대로 세운 뒤 같은 크기의 5묶음으로 나누고 1~5 번호를 붙인다.
-- 이렇게 "줄마다 주변 줄을 보고 계산하는" 함수를 윈도우 함수라고 한다.
-- WITH는 조회 결과에 이름을 붙여 바로 아래에서 다시 쓰게 해 준다.
WITH ranked AS (
    SELECT annual_inc,
           is_default,
           NTILE(5) OVER (ORDER BY annual_inc) AS 소득분위
    FROM train_loans
)
SELECT 소득분위,
       COUNT(*)                          AS 건수,
       ROUND(MIN(annual_inc))            AS 최저소득,
       ROUND(MAX(annual_inc))            AS 최고소득,
       ROUND(AVG(is_default) * 100, 2)   AS 연체율
FROM ranked
GROUP BY 소득분위
ORDER BY 소득분위;

-- ### 8. Lending Club 등급별 연체율, 이자율, 대출 1건당 실제 손익
-- 등급은 예측에 쓰지 않는다. 5단계 이익 계산의 가정을 정할 때 참고하려고 본다.
-- 실제 손익 = 고객이 갚은 총액 - 빌려준 금액
SELECT grade                                           AS 등급,
       COUNT(*)                                        AS 건수,
       ROUND(AVG(is_default) * 100, 2)                 AS 연체율,
       ROUND(AVG(int_rate), 2)                         AS 평균이자율,
       ROUND(AVG(total_pymnt - funded_amnt))           AS 건당평균손익,
       ROUND(SUM(total_pymnt - funded_amnt) * 100.0
             / SUM(funded_amnt), 2)                    AS 빌려준돈대비손익률
FROM train_loans
GROUP BY grade
ORDER BY grade;

-- ### 8-1. 상환 완료와 연체 확정의 건당 손익 비교
SELECT loan_status                                     AS 상태,
       COUNT(*)                                        AS 건수,
       ROUND(AVG(funded_amnt))                         AS 평균빌려준금액,
       ROUND(AVG(total_pymnt))                         AS 평균갚은금액,
       ROUND(AVG(total_pymnt - funded_amnt))           AS 건당평균손익,
       ROUND(SUM(total_pymnt - funded_amnt) * 100.0
             / SUM(funded_amnt), 2)                    AS 빌려준돈대비손익률
FROM train_loans
GROUP BY loan_status;
