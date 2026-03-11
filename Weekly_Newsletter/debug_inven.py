"""인벤 목록 페이지 구조 확인용 (실행 후 삭제 가능)"""
import re
import requests
from bs4 import BeautifulSoup

url = "https://www.inven.co.kr/webzine/news/?hotnews=1"
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0"}
r = requests.get(url, headers=headers, timeout=15)
r.encoding = r.apparent_encoding
soup = BeautifulSoup(r.text, "html.parser")

# news=숫자 형태 기사 링크
links = soup.find_all("a", href=True)
for a in links:
    h = a.get("href", "")
    if re.search(r"news=\d+", h):
        t = (a.get_text(strip=True) or "")[:70]
        if len(t) > 3:
            print("LINK:", h[:85], "|", t)
print("---")
# article 내부
for art in soup.select("article"):
    for la in art.find_all("a", href=True):
        href = la.get("href", "")
        if "news=" in href:
            print("IN ARTICLE:", href[:85], "|", (la.get_text(strip=True) or "")[:50])
# body 내 id/class로 뉴스 목록 추측
for tid in ["newsList", "article-list", "webzineBody", "content"]:
    el = soup.find(id=tid) or soup.find(class_=re.compile(tid, re.I))
    if el:
        a_count = len(el.find_all("a", href=re.compile(r"news=\d+")))
        print(f"id/class ~{tid}: {a_count} news links")
