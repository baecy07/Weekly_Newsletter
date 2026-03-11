# 로컬 실행 테스트 가이드

## 1) 설치
```bash
cd Weekly_Newsletter
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
```

## 2) 환경변수 설정
```bash
cp .env.example .env
# .env 파일에 OPENAI_API_KEY, NOTION_API_KEY, NOTION_DATABASE_ID 입력
```

## 3) 최소 동작 확인
```bash
python -m compileall .
python main.py
```

## 참고
- `OPENAI_API_KEY` 미설정 시 분석 단계에서 자동으로 제외 처리되어 프로세스가 즉시 크래시하지 않습니다.
- `NOTION_*` 미설정 시 업로드 단계에서 명확한 오류 메시지가 출력됩니다.
