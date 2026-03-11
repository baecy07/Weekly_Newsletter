from __future__ import annotations

from typing import List

from scraper import fetch_all_articles, Article
from ai_processor import analyze_article
from notion_api import create_page


def process_articles(articles: List[Article]) -> None:
    total = len(articles)
    selected_count = 0
    created_count = 0

    print(f"총 수집 기사 수: {total}")

    for idx, article in enumerate(articles, start=1):
        print(f"\n[{idx}/{total}] '{article.title}' 분석 중...")

        try:
            analysis = analyze_article(article)
        except Exception as e:
            print(f"→ 분석 중 오류 발생 (건너뜀): {e}")
            continue

        if not analysis.get("is_selected", False):
            print("→ 전략 기준 미충족으로 제외(is_selected=false).")
            continue

        selected_count += 1
        print(
            f"→ 선정됨 (category={analysis.get('category')}, "
            f"importance={analysis.get('importance')})"
        )

        try:
            create_page(article, analysis)
            created_count += 1
            print("→ 노션에 새 페이지 생성 완료.")
        except Exception as e:
            print(f"→ 노션 업로드 중 오류 발생: {e}")
            continue

    print("\n===== 처리 요약 =====")
    print(f"총 기사 수: {total}")
    print(f"선정된 기사 수(is_selected=true): {selected_count}")
    print(f"노션에 신규로 추가된 기사 수: {created_count}")


def main() -> None:
    print("인벤/AI타임스 기사 수집 중...")
    try:
        articles = fetch_all_articles(limit_per_source=10)
    except Exception as e:
        print(f"기사 수집 중 오류 발생: {e}")
        print("네트워크/프록시 설정 및 대상 사이트 접근 가능 여부를 확인하세요.")
        return

    if not articles:
        print("수집된 기사가 없습니다.")
        return

    process_articles(articles)


if __name__ == "__main__":
    main()

