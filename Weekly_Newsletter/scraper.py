from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import List, Optional

import requests
from bs4 import BeautifulSoup

from config import (
    SCRAPE_TIMEOUT,
    HEADERS,
    INVEN_NEWS_LIST_URL,
    AITIMES_NEWS_LIST_URL,
    ARTICLE_DAYS_LIMIT,
)

# 인벤 기사 링크 패턴: webzine/news?news=숫자
INVEN_NEWS_LINK_RE = re.compile(r"news=\d+", re.IGNORECASE)

# 날짜 파싱용: YYYY.MM.DD, YYYY-MM-DD, YYYY/MM/DD, MM.DD(연도 없으면 올해)
DATE_YMD_RE = re.compile(r"(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})")
DATE_MD_RE = re.compile(r"(\d{1,2})[.\-/](\d{1,2})")


@dataclass
class Article:
    source: str          # "inven" or "aitimes"
    category_hint: str   # "game" or "ai"
    title: str
    url: str
    published_at: Optional[str]
    content: str


def _get_soup(url: str) -> BeautifulSoup:
    resp = requests.get(url, headers=HEADERS, timeout=SCRAPE_TIMEOUT)
    resp.raise_for_status()
    # 한글 인코딩 보정
    if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
        resp.encoding = resp.apparent_encoding
    return BeautifulSoup(resp.text, "html.parser")


def _parse_article_date(value: Optional[str]) -> Optional[date]:
    """
    기사 날짜 문자열을 date 로 변환. 여러 형식 지원.
    value 가 None 이거나 파싱 실패 시 None 반환.
    """
    if not value or not value.strip():
        return None
    s = value.strip()
    # YYYY.MM.DD / YYYY-MM-DD / YYYY/MM/DD
    m = DATE_YMD_RE.search(s)
    if m:
        try:
            y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            return date(y, mo, d)
        except ValueError:
            pass
    # MM.DD / MM-DD (연도 없음 → 올해)
    m = DATE_MD_RE.search(s)
    if m:
        try:
            mo, d = int(m.group(1)), int(m.group(2))
            return date(date.today().year, mo, d)
        except ValueError:
            pass
    # datetime 속성 (HTML time 등)
    for fmt in ("%Y-%m-%d", "%Y.%m.%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            return datetime.strptime(s[:10], "%Y-%m-%d").date()
        except ValueError:
            pass
    return None


def _filter_articles_within_days(articles: List[Article], days: int) -> List[Article]:
    """
    조회일(오늘) 기준 days 일 이내 기사만 남김.
    published_at 이 없거나 파싱 불가면 포함 (누락 방지).
    """
    if days <= 0:
        return articles
    today = date.today()
    cutoff = today - timedelta(days=days)
    result: List[Article] = []
    for a in articles:
        d = _parse_article_date(a.published_at)
        if d is None:
            result.append(a)
            continue
        if cutoff <= d <= today:
            result.append(a)
    return result


def fetch_inven_articles(limit: int = 10, delay_sec: float = 0.5) -> List[Article]:
    """
    인벤 웹진 뉴스 목록에서 기사 링크를 수집해 본문까지 가져옴.
    목록 페이지는 article 내부 또는 전역의 a[href*='news=숫자'] 로 기사 링크가 노출됨.
    """
    articles: List[Article] = []
    seen_urls: set[str] = set()

    soup = _get_soup(INVEN_NEWS_LIST_URL)

    # 기사 링크: href에 news=숫자 가 있는 a 태그만 (목록/카테고리 링크 제외)
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not INVEN_NEWS_LINK_RE.search(href):
            continue
        # 목록 페이지 자체 링크 제외 (news= 없이 hotnews만 있는 경우는 이미 위에서 제외됨)
        if "webzine" not in href and "inven.co.kr" not in href:
            continue

        # 절대 URL
        if href.startswith("//"):
            url = "https:" + href
        elif href.startswith("/"):
            url = "https://www.inven.co.kr" + href
        else:
            url = href

        # 쿼리 정규화로 중복 제거 (같은 기사가 여러 번 링크된 경우)
        if url in seen_urls:
            continue
        seen_urls.add(url)

        title = a.get_text(strip=True)
        if not title or len(title) < 2:
            continue

        try:
            article_content, published_at = _fetch_inven_article(url)
        except Exception:
            continue

        articles.append(
            Article(
                source="inven",
                category_hint="game",
                title=title,
                url=url,
                published_at=published_at,
                content=article_content,
            )
        )

        if len(articles) >= limit:
            break

        time.sleep(delay_sec)

    return articles


def _parse_inven_article_date(soup: BeautifulSoup) -> Optional[str]:
    """인벤 기사 페이지 soup 에서 날짜 문자열 추출 (YYYY-MM-DD 형태로 반환)."""
    # time[datetime], meta article:published_time
    time_el = soup.select_one("time[datetime]")
    if time_el and time_el.get("datetime"):
        raw = time_el["datetime"]
        d = _parse_article_date(raw) or _parse_article_date(raw[:10])
        return d.isoformat() if d else None
    meta = soup.select_one('meta[property="article:published_time"], meta[name="pubdate"]')
    if meta and meta.get("content"):
        raw = meta["content"]
        d = _parse_article_date(raw) or _parse_article_date(raw[:10])
        return d.isoformat() if d else None
    # 본문 상단 또는 byline 에서 YYYY.MM.DD / YYYY-MM-DD 패턴 검색
    body = soup.select_one("#webzineBody, .articleBody, .news_body, body")
    if body:
        text = body.get_text()
        m = DATE_YMD_RE.search(text)
        if m:
            try:
                y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                return date(y, mo, d).isoformat()
            except ValueError:
                pass
    return None


def _fetch_inven_article(url: str) -> tuple[str, Optional[str]]:
    """인벤 기사 URL 한 번 요청으로 본문과 날짜 추출. (content, published_at) 반환."""
    soup = _get_soup(url)
    # 본문
    content_container = (
        soup.select_one("#webzineBody .articleBody")
        or soup.select_one("#webzineBody #articleBody")
        or soup.select_one("#webzineBody .news_body")
        or soup.select_one(".articleBody")
        or soup.select_one("#articleBody")
        or soup.select_one(".news_body")
        or soup.select_one("#webzineBody")
    )
    if not content_container:
        content_container = soup.body or soup
    paragraphs = content_container.select("p")
    if not paragraphs:
        text = content_container.get_text(separator="\n", strip=True)
    else:
        lines = [p.get_text(" ", strip=True) for p in paragraphs]
        text = "\n".join(line for line in lines if line)
    # 날짜
    published_at = _parse_inven_article_date(soup)
    return text, published_at


def fetch_aitimes_articles(limit: int = 10, delay_sec: float = 0.5) -> List[Article]:
    """
    AI타임스 최신 뉴스 섹션에서 기사 목록을 가져와 Article 리스트로 변환.
    """
    articles: List[Article] = []

    soup = _get_soup(AITIMES_NEWS_LIST_URL)

    items = soup.select("section.article-list li, div.list-block div.list-block") or soup.select(
        "div#section-list article"
    )

    if not items:
        items = soup.select("a[href*='/news/articleView.html']")

    for item in items:
        a = item.select_one("a[href*='/news/articleView.html']")
        if not a:
            a = item if item.name == "a" and "/news/articleView.html" in item.get("href", "") else None
        if not a or not a.get("href"):
            continue

        title = a.get_text(strip=True)
        href = a["href"]

        if href.startswith("//"):
            url = "https:" + href
        elif href.startswith("/"):
            url = "https://www.aitimes.com" + href
        else:
            url = href

        date_el = item.select_one(".byline em, .date, span.date")
        published_at = date_el.get_text(strip=True) if date_el else None

        try:
            article_content = _scrape_aitimes_article_content(url)
        except Exception:
            continue

        articles.append(
            Article(
                source="aitimes",
                category_hint="ai",
                title=title,
                url=url,
                published_at=published_at,
                content=article_content,
            )
        )

        if len(articles) >= limit:
            break

        time.sleep(delay_sec)

    return articles


def _scrape_aitimes_article_content(url: str) -> str:
    soup = _get_soup(url)

    content_container = (
        soup.select_one("div#article-view-content-div")
        or soup.select_one("div.article-body")
        or soup.select_one("div#article-view-content")
    )

    if not content_container:
        content_container = soup.body or soup

    paragraphs = content_container.select("p")
    if not paragraphs:
        text = content_container.get_text(separator="\n", strip=True)
        return text

    lines = [p.get_text(" ", strip=True) for p in paragraphs]
    text = "\n".join(line for line in lines if line)
    return text


def fetch_all_articles(limit_per_source: int = 10) -> List[Article]:
    """인벤 + AI타임스 기사 전체를 모아서 반환. 조회일 기준 ARTICLE_DAYS_LIMIT 일 이내만 포함."""
    inven_articles = fetch_inven_articles(limit=limit_per_source)
    aitimes_articles = fetch_aitimes_articles(limit=limit_per_source)
    combined = inven_articles + aitimes_articles
    return _filter_articles_within_days(combined, ARTICLE_DAYS_LIMIT)

