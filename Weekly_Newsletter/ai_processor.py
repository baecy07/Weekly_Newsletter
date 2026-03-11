from __future__ import annotations

import json
from typing import Dict, Any

from openai import OpenAI

from config import OPENAI_API_KEY, OPENAI_MODEL, OPENAI_TIMEOUT
from scraper import Article

if not OPENAI_API_KEY:
    raise RuntimeError("OPENAI_API_KEY 가 .env 에 설정되어 있지 않습니다.")

client = OpenAI(api_key=OPENAI_API_KEY, timeout=OPENAI_TIMEOUT)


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
  "summary": "핵심 3줄 요약. 문장은 줄바꿈(\\n)으로 구분합니다.",
  "insight": "본부 전략 관점에서의 1줄 시사점"
}
""".strip()


def analyze_article(article: Article) -> Dict[str, Any]:
    """
    OpenAI API 를 호출하여 기사 1개를 분석하고 JSON 결과를 반환.
    파싱 실패 시 is_selected=False 로 떨어지도록 방어적으로 처리.
    """
    hint = "game" if article.category_hint == "game" else "ai"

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
        response = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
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

    # JSON 파싱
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

    return {
        "is_selected": is_selected,
        "category": category,
        "importance": importance,
        "summary": summary,
        "insight": insight,
    }

