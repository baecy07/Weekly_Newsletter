import os

from dotenv import load_dotenv

# .env 로드
load_dotenv()

# OpenAI 설정
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")
OPENAI_TIMEOUT = float(os.getenv("OPENAI_TIMEOUT", "120"))  # API 호출 타임아웃(초)

# Notion 설정
NOTION_API_KEY = os.getenv("NOTION_API_KEY")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID")

# 크롤링 설정
SCRAPE_TIMEOUT = int(os.getenv("SCRAPE_TIMEOUT", "10"))
USER_AGENT = os.getenv(
    "USER_AGENT",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AI-Industry-Screener/1.0",
)

HEADERS = {
    "User-Agent": USER_AGENT,
}

# 사이트별 베이스 URL
INVEN_NEWS_LIST_URL = "https://www.inven.co.kr/webzine/news/?hotnews=1"
AITIMES_NEWS_LIST_URL = "https://www.aitimes.com/news/articleList.html?sc_section_code=S1N1"

# 조회일 기준 N일 이내 기사만 수집 (0이면 기간 제한 없음)
ARTICLE_DAYS_LIMIT = int(os.getenv("ARTICLE_DAYS_LIMIT", "7"))

