from __future__ import annotations

from datetime import datetime
from typing import Dict, Any

from notion_client import Client

from config import NOTION_API_KEY, NOTION_DATABASE_ID
from scraper import Article

if not NOTION_API_KEY:
    raise RuntimeError("NOTION_API_KEY 가 .env 에 설정되어 있지 않습니다.")
if not NOTION_DATABASE_ID:
    raise RuntimeError("NOTION_DATABASE_ID 가 .env 에 설정되어 있지 않습니다.")

notion = Client(auth=NOTION_API_KEY)


def _exists_page_with_url(url: str) -> bool:
    """
    노션 DB 의 URL 속성에 해당 URL 이 이미 존재하는지 여부를 반환.
    DB ID로 조회할 때는 레거시 databases/query 엔드포인트 사용.
    (data_sources.query 는 data_source_id 용이라 기존 database_id 와 호환되지 않을 수 있음)
    """
    try:
        resp = notion.request(
            path=f"databases/{NOTION_DATABASE_ID}/query",
            method="POST",
            body={
                "filter": {
                    "property": "URL",
                    "url": {"equals": url},
                },
                "page_size": 1,
            },
        )
        return len(resp.get("results", [])) > 0
    except Exception:
        # 레거시 엔드포인트 실패 시 중복 체크 스킵 (페이지 생성은 계속 진행)
        return False


def create_page(article: Article, analysis: Dict[str, Any]) -> None:
    """
    현재 노션 DB 스키마:
      - 기사명 (Title)
      - 카테고리 (Select: 게임 / AI)
      - 날짜 (Date: 업로드 날짜)

    URL 프로퍼티가 없으므로, URL 중복 체크는 하지 않고 단순히 새 페이지를 추가합니다.
    """
    category_name = analysis.get("category", "게임")
    summary = analysis.get("summary") or ""
    insight = analysis.get("insight") or ""
    upload_date = datetime.today().date().isoformat()

    # URL 중복 체크: 이미 동일 URL 이 있으면 아무 것도 하지 않고 리턴
    if _exists_page_with_url(article.url):
        return

    notion.pages.create(
        parent={"database_id": NOTION_DATABASE_ID},
        properties={
            "기사명": {
                "title": [
                    {
                        "text": {
                            "content": article.title,
                        }
                    }
                ]
            },
            "카테고리": {
                "select": {
                    "name": category_name,
                }
            },
            "날짜": {
                "date": {
                    "start": upload_date,
                }
            },
            "URL": {
                "url": article.url,
            },
        },
        children=[
            {
                "object": "block",
                "heading_2": {
                    "rich_text": [
                        {
                            "type": "text",
                            "text": {"content": "요약 (3줄)"},
                        }
                    ]
                },
            },
            {
                "object": "block",
                "paragraph": {
                    "rich_text": [
                        {
                            "type": "text",
                            "text": {"content": summary},
                        }
                    ]
                },
            },
            {
                "object": "block",
                "heading_2": {
                    "rich_text": [
                        {
                            "type": "text",
                            "text": {"content": "전략적 시사점"},
                        }
                    ]
                },
            },
            {
                "object": "block",
                "paragraph": {
                    "rich_text": [
                        {
                            "type": "text",
                            "text": {"content": insight},
                        }
                    ]
                },
            },
            {
                "object": "block",
                "heading_2": {
                    "rich_text": [
                        {
                            "type": "text",
                            "text": {"content": "기사 본문"},
                        }
                    ]
                },
            },
            {
                "object": "block",
                "paragraph": {
                    "rich_text": [
                        {
                            "type": "text",
                            "text": {"content": article.content},
                        }
                    ]
                },
            },
        ],
    )

