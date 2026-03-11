from __future__ import annotations

from datetime import datetime
from typing import Dict, Any, Optional

from notion_client import Client

from config import NOTION_API_KEY, NOTION_DATABASE_ID
from scraper import Article

_notion: Optional[Client] = None


def _get_notion_client() -> Client:
    global _notion
    if _notion is None:
        if not NOTION_API_KEY:
            raise RuntimeError("NOTION_API_KEY 가 .env 에 설정되어 있지 않습니다.")
        _notion = Client(auth=NOTION_API_KEY)
    return _notion


def _exists_page_with_url(url: str) -> bool:
    """
    노션 DB 의 URL 속성에 해당 URL 이 이미 존재하는지 여부를 반환.
    DB ID로 조회할 때는 레거시 databases/query 엔드포인트 사용.
    """
    if not NOTION_DATABASE_ID:
        raise RuntimeError("NOTION_DATABASE_ID 가 .env 에 설정되어 있지 않습니다.")

    try:
        notion = _get_notion_client()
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
        return False


def create_page(article: Article, analysis: Dict[str, Any]) -> None:
    """노션 DB에 기사 페이지 생성."""
    if not NOTION_DATABASE_ID:
        raise RuntimeError("NOTION_DATABASE_ID 가 .env 에 설정되어 있지 않습니다.")

    notion = _get_notion_client()

    category_name = analysis.get("category", "게임")
    summary = analysis.get("summary") or ""
    insight = analysis.get("insight") or ""
    upload_date = datetime.today().date().isoformat()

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
