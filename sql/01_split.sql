-- 학습용과 시험용 나누기
--
-- 과거 대출(2012~2014년)로 배우고, 그 뒤 대출(2015년)로 시험한다.
-- 실제 심사도 "과거 기록으로 만든 모델을 앞으로 들어올 신청에 쓰는" 것이라서
-- 연도로 나누는 쪽이 무작위로 나누는 것보다 실제 상황에 가깝다.
--
-- 뷰(VIEW)는 조회문에 이름을 붙여 저장해 둔 것이다.
-- 표처럼 쓸 수 있지만 데이터를 복사하지 않으므로 loans 표가 바뀌면 함께 바뀐다.

-- ### 학습용·시험용 뷰 만들기
DROP VIEW IF EXISTS train_loans;
DROP VIEW IF EXISTS test_loans;

CREATE VIEW train_loans AS
SELECT * FROM loans WHERE issue_year <= 2014;   -- 학습용: 2012~2014년

CREATE VIEW test_loans AS
SELECT * FROM loans WHERE issue_year = 2015;    -- 시험용: 2015년

-- ### 나눈 결과 확인
SELECT '학습용 (2012~2014)' AS 구분, COUNT(*) AS 건수,
       ROUND(AVG(is_default) * 100, 2) AS 연체율
FROM train_loans
UNION ALL
SELECT '시험용 (2015)', COUNT(*), ROUND(AVG(is_default) * 100, 2)
FROM test_loans
UNION ALL
SELECT '전체', COUNT(*), ROUND(AVG(is_default) * 100, 2)
FROM loans;
