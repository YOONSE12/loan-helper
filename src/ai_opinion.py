"""AI 심사 의견 (7단계에서 만들고 9단계에서 Ollama로 바꿈).

코드가 계산해 둔 숫자를 내 컴퓨터에서 돌아가는 AI(Ollama)에게 넘기고,
쉬운 한국어 문장으로 풀어 쓰게 한다. 자료가 컴퓨터 밖으로 나가지 않고,
인터넷과 API 키가 필요 없다.

역할 나누기:
  - 연체 확률, 승인율, 연체율, 이익, 이유: 모델과 코드가 계산한다 (4~5단계).
  - AI: 그 숫자를 문장으로 옮기기만 한다. 숫자를 새로 만들거나 바꾸지 않는다.

AI가 숫자를 지어내지 않게 하는 장치:
  1. 지시문에서 "자료에 있는 숫자만 쓸 것"을 요구한다.
  2. 답에 나온 숫자를 모두 뽑아 자료에 있는 숫자인지 검사한다 (find_unknown_numbers).
  3. 화면에서 AI에게 준 자료를 그대로 볼 수 있다.

AI를 쓸 수 없을 때(Ollama가 꺼져 있음, 모델을 받지 않음, 답이 너무 늦음)는
코드가 정해진 문장 틀에 숫자를 넣어 만든 자동 요약을 대신 돌려준다.
"""

import json
import os
import re
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

from labels import format_money

# 프로젝트 폴더의 .env에서 설정을 읽는다 (없어도 된다).
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# Ollama는 내 컴퓨터에서 이 주소로 질문을 받는다.
# 다른 주소를 쓰려면 .env에 OLLAMA_URL=주소 를 적는다.
DEFAULT_URL = "http://localhost:11434"

# 쓸 모델을 순서대로 적는다. 앞의 모델이 실패하면 다음 모델을 쓴다.
# 2026-12-30에 gemma3:4b와 exaone3.5:2.4b를 같은 자료로 비교했다. exaone은 더 빨랐지만
# "늘었다/줄었다"를 거꾸로 쓰는 일이 잦아서 gemma만 쓴다 (docs/ai-log.md의 9단계).
# 메모리 8GB인 M1 맥북에서 gemma3:4b는 한 번에 12~35초가 걸렸다.
# .env에 OLLAMA_MODEL=모델이름 을 적으면 그 모델을 가장 먼저 쓴다.
DEFAULT_MODELS = ["gemma3:4b"]
CONNECT_TIMEOUT_SECONDS = 3   # Ollama가 켜져 있는지 확인할 때 기다리는 시간
TIMEOUT_SECONDS = 120         # 답을 기다리는 시간. 이 안에 답이 없으면 포기한다
TRIES_PER_MODEL = 2           # 숫자 검사에 걸리면 같은 모델에 한 번 더 요청한다
CUSTOMER_TITLE = "**이 고객에 대한 의견**"   # 지시문에서 정한 고객 의견의 제목

INSTRUCTIONS = """당신은 대출 심사 결과를 쉬운 말로 풀어 주는 도우미입니다.
읽는 사람은 금융을 잘 모르는 대학생입니다.

사용자가 주는 JSON 자료에는 통계 모델과 프로그램이 이미 계산한 결과가 들어 있습니다.
당신의 일은 이 결과를 쉬운 한국어 문장으로 옮기는 것뿐입니다.

반드시 지킬 규칙:
1. 숫자는 자료에 적힌 것만, 적힌 모양 그대로 쓰세요. 반올림하거나 단위를 바꾸지 마세요.
2. 새로운 숫자를 만들지 마세요. 더하기, 빼기, 나누기, "몇 배", "절반" 같은 계산을 하지 마세요. 차이는 자료에 이미 계산되어 있습니다.
3. 승인 여부는 자료의 "판정"을 그대로 따르세요. 당신이 승인이나 거절을 결정하지 않습니다.
4. 고객의 이유는 자료의 "연체 확률을 올린 이유"와 "연체 확률을 내린 이유"에 있는 것만 쓰세요. 올린 이유와 내린 이유를 한 문장에 섞지 말고 따로 말하세요. 목록에 없는 이유를 추측해서 덧붙이지 마세요.
5. "이 값을 바꾸면 연체가 줄어든다"처럼 원인과 결과로 단정하지 마세요. 모델이 그렇게 계산했다고만 말하세요.
6. 자료에 "주의"나 "참고"가 있으면 그 내용을 꼭 전하세요.
7. 전원 승인과 비교할 때는 "전원 승인과 비교한 차이"에 적힌 말(낮아짐, 높아짐, 늘어남, 줄어듦)을 그대로 쓰세요. 이 말은 "현재 기준이 전원 승인보다 어떻다"는 뜻입니다. 방향을 뒤집어서 말하지 마세요.
8. "전체의 몇 %"처럼 자료에 없는 비율을 새로 구하지 마세요. 숫자가 크다, 작다 같은 평가도 덧붙이지 마세요.

쓰는 형식:
- 첫 줄에 "**승인 기준에 대한 의견**"이라고 쓰고, 그 아래에 3~4문장으로 씁니다. 현재 기준의 결과, 전원 승인과 비교해 얻는 것과 잃는 것, 추천 기준과의 관계를 담으세요.
- 자료에 "고객"이 있으면 한 줄을 띄우고 "**이 고객에 대한 의견**"이라고 쓴 뒤 2~3문장으로 씁니다. 연체 확률, 판정, 주요 이유를 담으세요. "고객"이 없으면 이 부분은 쓰지 마세요.
- 제목은 위의 두 가지만 쓰세요. "참고", "주의" 같은 제목을 새로 만들지 말고, 그 내용은 "승인 기준에 대한 의견" 안에 문장으로 넣으세요.
- 목록, 번호, 표는 쓰지 말고 문장으로만 쓰세요. 존댓말(~입니다, ~습니다)로 쓰세요.
- 전문 용어는 풀어 쓰세요. 같은 내용을 두 번 쓰지 마세요. 인사말이나 맺음말은 쓰지 마세요."""


# ───────────────────────── AI에게 줄 자료 ─────────────────────────

# 고객의 이유를 방향별로 담을 때 쓰는 이름
REASON_KEYS = {"올림": "연체 확률을 올린 이유", "내림": "연체 확률을 내린 이유"}

def _change(amount, text, up="높아짐", down="낮아짐"):
    """차이를 부호 대신 말로 적는다. 예: -7.63 → "7.63%p 낮아짐"

    "-7.63%p 낮아짐"처럼 부호와 말이 겹치면 읽기 어려워서 부호는 뺀다.
    text는 부호 없이 화면 모양으로 만든 글자다.
    """
    if text.lstrip("0.,%p달러만 ") == "":     # 반올림하면 0인 경우
        return "차이 없음"
    return f"{text} {up if amount > 0 else down}"


def _result_facts(result):
    """기준 하나의 결과를 화면에 보이는 모양 그대로 글자로 바꾼다."""
    return {
        "승인율": f"{result['승인율']:.1f}%",
        "승인건수": f"{int(result['승인건수']):,}건",
        "거절건수": f"{int(result['거절건수']):,}건",
        "승인한 고객의 연체율": f"{result['연체율']:.2f}%",
        "총이익": format_money(result["총이익"]),
        "이익률": f"{result['이익률']:.2f}%",
    }


def build_facts(cutoff, cost_pct, result, everyone, recommended, recommended_result,
                total_loans, min_approved, customer=None):
    """AI에게 넘길 자료를 만든다.

    숫자는 모두 여기서 화면과 같은 모양의 글자로 바꿔 둔다.
    AI가 계산할 필요가 없도록 차이도 미리 계산해서 넣는다.

    customer는 {"연체 확률": 0.49, "승인": False, "이유": 이유 표(DataFrame)} 모양이다.
    이유 표의 "방향"은 "올림" 또는 "내림"이다.
    """
    d_rate = result["연체율"] - everyone["연체율"]
    d_profit = result["총이익"] - everyone["총이익"]
    d_margin = result["이익률"] - everyone["이익률"]
    facts = {
        "대상": f"36개월 대출, 2015년에 실행된 {total_loans:,}건",
        "승인 기준": f"모델이 계산한 연체 확률이 {cutoff}% 이하인 고객만 승인",
        "비용률 가정": f"빌려준 금액의 {cost_pct}% (임시로 정한 값)",
        "현재 기준의 결과": _result_facts(result),
        "전원 승인했을 때": {
            "연체율": f"{everyone['연체율']:.2f}%",
            "총이익": format_money(everyone["총이익"]),
            "이익률": f"{everyone['이익률']:.2f}%",
        },
        "전원 승인과 비교한 차이": {
            "연체율": _change(d_rate, f"{abs(d_rate):.2f}%p"),
            "총이익": _change(d_profit, format_money(abs(d_profit)), "늘어남", "줄어듦"),
            "이익률": _change(d_margin, f"{abs(d_margin):.2f}%p"),
        },
        "추천 기준": {
            "기준": f"{recommended}% 이하 승인",
            "설명": "2012~2014년 대출에서 총이익이 가장 컸던 기준",
            "현재 기준과 같은가": "같음" if recommended == cutoff else "다름",
            "추천 기준의 결과": _result_facts(recommended_result),
        },
    }
    if result["거절건수"] == 0:
        facts["참고"] = "이 기준에서는 거절되는 고객이 없어서 전원 승인과 결과가 같다."
    if result["승인건수"] < min_approved:
        facts["주의"] = (
            f"승인한 고객이 {int(result['승인건수']):,}명뿐이라 연체율과 이익률은 믿기 어렵다."
        )
    if customer is not None:
        # 이유를 "올린 이유"와 "내린 이유"로 나눠 담는다.
        # 한 목록에 섞어 주면 작은 AI 모델이 방향을 헷갈려서 올린 이유를 내린 이유처럼 쓴다.
        reasons = customer["이유"]
        facts["고객"] = {
            "모델이 계산한 연체 확률": f"{customer['연체 확률'] * 100:.1f}%",
            "판정": "승인" if customer["승인"] else "거절",
        }
        if len(reasons) == 0:
            facts["고객"]["이유"] = "평균 고객과 뚜렷하게 다른 점이 없음"
        else:
            for direction in ("올림", "내림"):
                found = [
                    {"항목": r["항목"], "값": r["값"], "영향": r["크기"]}
                    for _, r in reasons.iterrows() if r["방향"] == direction
                ]
                facts["고객"][REASON_KEYS[direction]] = found if found else "없음"
    return facts


def facts_to_text(facts):
    """자료를 AI에게 보낼 JSON 글자로 바꾼다."""
    return json.dumps(facts, ensure_ascii=False, indent=2)


# ───────────────────────── 숫자 검사 ─────────────────────────

_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _numbers_in(text):
    """글에서 숫자를 모두 뽑아 값으로 바꾼다. "1,471만" → 1471.0, "12.60%" → 12.6"""
    values = set()
    for found in _NUMBER.findall(text):
        cleaned = found.replace(",", "").rstrip(".")
        if cleaned:
            values.add(round(float(cleaned), 6))
    return values


def find_unknown_numbers(answer, facts):
    """AI의 답에 나온 숫자 중 자료에 없는 것을 찾아 돌려준다.

    빈 목록이면 통과다. 부호(+, -)는 무시하고 크기만 비교한다.
    "절반", "두 배"처럼 글자로 쓴 숫자는 잡지 못한다 (지시문으로만 막는다).
    """
    allowed = _numbers_in(facts_to_text(facts))
    return sorted(_numbers_in(answer) - allowed)


# ───────────────────────── 자동 요약 (AI 없이) ─────────────────────────

def template_summary(facts):
    """AI를 쓸 수 없을 때 보여줄 요약. 정해진 문장 틀에 숫자를 넣어 만든다."""
    now = facts["현재 기준의 결과"]
    diff = facts["전원 승인과 비교한 차이"]
    rec = facts["추천 기준"]
    lines = [
        "**승인 기준에 대한 요약**",
        "",
        f"기준은 '{facts['승인 기준']}'입니다. 이 기준으로는 승인율이 {now['승인율']}"
        f"({now['승인건수']} 승인, {now['거절건수']} 거절)이고, 승인한 고객의 연체율은 "
        f"{now['승인한 고객의 연체율']}, 총이익은 {now['총이익']}, 이익률은 {now['이익률']}입니다. "
        f"전원 승인했을 때와 비교하면 연체율은 {diff['연체율']}, 총이익은 {diff['총이익']}, "
        f"이익률은 {diff['이익률']}입니다. "
        + ("현재 기준은 추천 기준과 같습니다." if rec["현재 기준과 같은가"] == "같음"
           else f"추천 기준은 {rec['기준']}입니다."),
    ]
    if "주의" in facts:
        lines.append(f"주의: {facts['주의']}")
    customer = facts.get("고객")
    if customer:
        lines += ["", "**이 고객에 대한 요약**", ""]
        text = f"모델이 계산한 연체 확률은 {customer['모델이 계산한 연체 확률']}이고 판정은 {customer['판정']}입니다."
        if "이유" in customer:
            text += " 평균 고객과 뚜렷하게 다른 점은 없습니다."
        else:
            for key in REASON_KEYS.values():
                if isinstance(customer[key], list):
                    parts = [f"{r['항목']} {r['값']}" for r in customer[key]]
                    text += f" {key}는 " + ", ".join(parts) + "입니다."
        lines.append(text)
    return "\n".join(lines)


# ───────────────────────── Ollama 호출 ─────────────────────────

def _url():
    """Ollama 주소. .env에 OLLAMA_URL이 있으면 그것을 쓴다."""
    return (os.getenv("OLLAMA_URL", "").strip() or DEFAULT_URL).rstrip("/")


def _models():
    """쓸 모델 목록. .env에 OLLAMA_MODEL이 있으면 그것을 맨 앞에 둔다."""
    first = os.getenv("OLLAMA_MODEL", "").strip()
    return ([first] if first else []) + [m for m in DEFAULT_MODELS if m != first]


def _safe_error(error):
    """오류 내용을 화면에 보여줄 짧은 글로 바꾼다."""
    return f"{type(error).__name__}: {error}"[:200]


def _installed_models():
    """Ollama에 받아 둔 모델 이름 목록. Ollama가 꺼져 있으면 오류가 난다."""
    with urllib.request.urlopen(_url() + "/api/tags", timeout=CONNECT_TIMEOUT_SECONDS) as response:
        data = json.loads(response.read().decode("utf-8"))
    return [m["name"] for m in data.get("models", [])]


def _ask_once(model, facts, feedback=""):
    """Ollama에게 한 번 물어보고 답 글자를 돌려준다."""
    prompt = "다음 자료를 쉬운 문장으로 정리해 주세요.\n\n" + facts_to_text(facts)
    if "고객" not in facts:     # 작은 모델은 고객이 없어도 고객 의견을 지어내서, 여기서 한 번 더 알려준다
        prompt += "\n\n이 자료에는 고객이 없습니다. \"승인 기준에 대한 의견\"만 쓰고, 고객에 대한 부분은 쓰지 마세요."
    if feedback:
        prompt += "\n\n" + feedback
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": prompt},
        ],
        "stream": False,                    # 답을 한 번에 받는다
        "options": {"temperature": 0.2},    # 낮을수록 답이 덜 흔들린다
    }
    request = urllib.request.Request(
        _url() + "/api/chat",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        data = json.loads(response.read().decode("utf-8"))
    return (data.get("message", {}).get("content") or "").strip()


def _tidy(answer, facts):
    """AI의 답을 화면에 보여주기 좋게 다듬는다. 글의 내용은 바꾸지 않는다."""
    # 고객이 없는데도 고객 의견 제목을 붙이는 경우가 있어서, 그 제목부터 뒤는 잘라낸다.
    if "고객" not in facts and CUSTOMER_TITLE in answer:
        answer = answer[:answer.index(CUSTOMER_TITLE)].rstrip()
    # 굵은 제목 줄 다음에 빈 줄을 넣는다. 빈 줄이 없으면 화면에서 제목과 본문이 한 줄로 붙는다.
    return re.sub(r"(?m)^(\*\*[^*\n]+\*\*)[ \t]*\n(?!\n)", r"\1\n\n", answer)


def _fallback(facts, memo):
    """AI 대신 자동 요약을 돌려준다."""
    return {"글": template_summary(facts), "출처": "자동 요약", "모델": None, "메모": memo}


def generate_opinion(facts):
    """AI 심사 의견을 만든다.

    돌려주는 값:
      {"글": 의견 글, "출처": "ai" 또는 "자동 요약", "모델": 모델 이름 또는 None, "메모": 과정 설명}
    """
    try:
        installed = _installed_models()
    except Exception as error:      # Ollama가 꺼져 있거나 주소가 틀림
        return _fallback(facts, f"Ollama에 연결하지 못했습니다. Ollama가 켜져 있는지 확인하세요. ({_safe_error(error)})")

    notes = []
    for model in _models():
        if model not in installed:
            notes.append(f"{model} 모델을 받지 않음 (터미널에서 ollama pull {model})")
            continue
        feedback = ""
        for _ in range(TRIES_PER_MODEL):
            try:
                answer = _ask_once(model, facts, feedback)
            except Exception as error:      # 답이 너무 늦음, 메모리 부족 등
                notes.append(f"{model} 호출 실패 ({_safe_error(error)})")
                break                       # 이 모델은 포기하고 다음 모델로
            if not answer:
                notes.append(f"{model}이 빈 답을 돌려줌")
                break
            unknown = find_unknown_numbers(answer, facts)
            if not unknown:
                return {"글": _tidy(answer, facts), "출처": "ai", "모델": model, "메모": " / ".join(notes)}
            shown = ", ".join(f"{n:g}" for n in unknown)
            notes.append(f"{model}의 답에 자료에 없는 숫자({shown})가 있어 버림")
            feedback = (f"직전 답에는 자료에 없는 숫자({shown})가 있었습니다. "
                        "자료에 적힌 숫자만, 적힌 모양 그대로 써서 다시 작성하세요.")
    return _fallback(facts, " / ".join(notes))
