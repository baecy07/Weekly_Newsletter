from __future__ import annotations

import json
from typing import Dict, Any, Optional

from openai import OpenAI

from config import OPENAI_API_KEY, OPENAI_MODEL, OPENAI_TIMEOUT
from scraper import Article


SYSTEM_PROMPT = """
당신은 게임 및 인공지능(AI) 산업 전략 담당자의 시각에서 뉴스를 평가하는 분석가입니다.
주어진 기사 제목과 본문을 읽고, 아래 기준에 따라 본부 전략 수립에 유의미한 기사인지 판단하십시오.

[게임 산업 선정 기준]
- 시장 동향: 글로벌/국내 매출, 장르적 흐름, 플랫폼 변화 등
- 경쟁사 분석: 주요 게임사(넥슨, NC, 텐센트, 넷이즈 등) 신작, 실적, 전략 등
- 규제 이슈: 확률형 아이템, 판호, 게임 정책 변화 등
- 기타 이슈: 규제 위반 등으로 논란이 된 이슈 등

[AI 산업 선정 기준]
- 시장 동향: 빅테크 기업의 사업 방향, 시장 규모 전망 등
- 신규 프로그램/기술 출시: 신규 LLM, 업무 자동화 도구, 개발 보조 AI 툴 등
- 규제 이슈: AI 윤리, 저작권 분쟁, 국가별 진흥 및 규제 법안 등

[제외 조건 (is_selected=false)]
- 단순 게임 업데이트, 점검 안내, 이벤트 홍보 등
- 단순 인사 이동, 업계 가십, 단순 제품 보도자료 등
- 본부 비즈니스와 무관한 일반 IT 하드웨어 소식 등

[출력 형식]
아래 JSON 형식만 출력하십시오. 설명이나 마크다운을 붙이지 마십시오.

{
  "is_selected": true 또는 false,
  "category": "게임" 또는 "AI",
  "importance": 1~5 사이의 정수,
  "reason_tags": ["market", "competition", "regulation", "technology", "business_model", "risk"] 중 1개 이상,
  "summary": "핵심 3줄 요약. 문장은 줄바꿈(\\n)으로 구분합니다.",
  "insight": "본부 전략 관점에서의 1줄 시사점"
}

[선정 판단 규칙]
- 아래 중 1개 이상에 강하게 해당하면 is_selected=true:
  1) 시장 규모/성장률/매출/수익성/점유율 변화
  2) 주요 경쟁사(빅테크/주요 게임사)의 전략 변화, 투자, 출시, 제휴, 철수
  3) 규제/정책/법무 이슈(국가 법안, 판결, 저작권, 개인정보, 플랫폼 정책)
  4) 실무 도입 가능한 기술 변화(LLM 성능/비용 혁신, 자동화 생산성 영향)
- 아래에 해당하면 원칙적으로 is_selected=false:
  - 단순 업데이트/이벤트/점검/홍보성 기사
  - 단순 인사 이동/수상/행사 스케치
  - 구체적 수치나 전략 변화 근거가 없는 단순 보도자료

[importance 기준]
- 5: 사업 방향/예산/로드맵 수정이 필요한 수준
- 4: 분기 내 대응 전략 수립이 필요한 수준
- 3: 추적 관찰 가치가 높은 수준
- 2: 참고용 일반 동향
- 1: 실무 의사결정 기여도가 낮음
""".strip()


EXCLUDE_KEYWORDS = (
    "업데이트", "점검", "이벤트", "사전예약", "출시 기념", "쿠폰", "캐시백", "체험단", "기념",
    "화보", "인터뷰", "행사", "리뷰", "공개 테스트", "패치노트",
)

STRATEGIC_KEYWORDS = (
    "매출", "점유율", "투자", "인수", "합병", "규제", "법안", "저작권", "정책", "실적",
    "파트너십", "출시", "모델", "GPU", "비용", "생산성", "수익화", "시장", "전략",
)

_client: Optional[OpenAI] = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        if not OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY 가 .env 에 설정되어 있지 않습니다.")
        _client = OpenAI(api_key=OPENAI_API_KEY, timeout=OPENAI_TIMEOUT)
    return _client


def _rule_based_gate(article: Article) -> bool:
    text = f"{article.title}\n{article.content[:1500]}"
    lower = text.lower()
    if any(k.lower() in lower for k in EXCLUDE_KEYWORDS):
        return False
    if any(k.lower() in lower for k in STRATEGIC_KEYWORDS):
        return True
    return False


def analyze_article(article: Article) -> Dict[str, Any]:
    hint = "game" if article.category_hint == "game" else "ai"
    gate_selected = _rule_based_gate(article)

    user_prompt = f"""
[기사 메타 정보]
- source: {article.source}
- category_hint: {hint}
- url: {article.url}

[제목]
{article.title}

[본문]
{article.content[:6000]}
""".strip()

    try:
        client = _get_client()
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
    except Exception as e:
        return {
            "is_selected": False,
            "category": "게임" if hint == "game" else "AI",
            "importance": 1,
            "summary": f"OpenAI API 호출 실패: {e}",
            "insight": "API 오류로 인해 기사를 평가하지 못했습니다.",
        }

    content = response.choices[0].message.content or ""

    try:
        data = json.loads(content)
    except Exception:
        try:
            start = content.index("{")
            end = content.rindex("}") + 1
            data = json.loads(content[start:end])
        except Exception:
            return {
                "is_selected": False,
                "category": "게임" if hint == "game" else "AI",
                "importance": 1,
                "summary": "모델 응답을 JSON 으로 파싱하지 못했습니다.",
                "insight": "형식 오류로 인해 기사를 평가하지 못했습니다.",
            }

    is_selected = bool(data.get("is_selected", False))
    category = data.get("category") or ("게임" if hint == "game" else "AI")
    if category not in ("게임", "AI"):
        category = "게임" if hint == "game" else "AI"

    importance = data.get("importance", 1)
    try:
        importance = int(importance)
    except Exception:
        importance = 1
    importance = max(1, min(5, importance))

    summary = data.get("summary") or ""
    insight = data.get("insight") or ""

    if is_selected and not gate_selected:
        lowered = f"{summary}\n{insight}".lower()
        if not any(k.lower() in lowered for k in STRATEGIC_KEYWORDS):
            is_selected = False

    if is_selected and (not summary.strip() or not insight.strip()):
        is_selected = False

    return {
        "is_selected": is_selected,
        "category": category,
        "importance": importance,
        "summary": summary,
        "insight": insight,
    }
