# 점프애드 칼럼 — 매일 1편 발행 가이드

칼럼은 **정적 HTML 한 편 = 독립 URL 하나**로 발행합니다. 네이버·구글 검색에 각 글이 따로 색인되도록 하기 위해서입니다.

## 폴더 구조

```
jump-ad/
├─ columns.html          # 칼럼 목록 (필터·검색) — build_columns.py 가 카드 자동 갱신
├─ build_columns.py      # 목록·메인 최신 4편·sitemap.xml 동기화 스크립트
├─ sitemap.xml           # 홈 / columns.html / 개별 칼럼 URL
└─ columns/
   ├─ posts.json         # 발행 목록 (여기만 고치면 됨)
   ├─ column.css         # 칼럼 공통 스타일
   ├─ _template.html     # 새 글 템플릿
   └─ <slug>.html        # 개별 칼럼 (독립 URL)
```

## 매일 1편 발행 순서

1. `columns/_template.html`을 복사해 `columns/<slug>.html`을 만듭니다.
   - slug 예: `place-photo-guide`, `coupang-review-30days`
   - 영문 소문자·하이픈만 사용합니다(URL이 됩니다).
2. 파일 안의 `[교체]` 표시를 모두 바꿉니다.
   - `<title>`, `meta description`, `canonical`, `og:*`, JSON-LD의 제목·날짜·slug
   - 본문은 **1,500자 이상**, H2 4개 이상, 실제 사례·체크리스트 포함
3. `columns/posts.json`의 `posts` 배열 **맨 앞**에 항목을 추가합니다.

```json
{
  "slug": "place-photo-guide",
  "title": "플레이스 사진, 몇 장을 어떤 순서로 올려야 할까",
  "primary": "플레이스",
  "cats": ["플레이스"],
  "tags": ["플레이스 사진", "상위노출", "매장 사진"],
  "date": "2026-12-04",
  "read": "5분",
  "hook": ["사진 순서", "첫 장의 역할"],
  "summary": "검색 결과에 보이는 첫 장부터 방문 결정을 만드는 사진 구성법.",
  "thumb": 2,
  "service": "place"
}
```

- `cats`에 여러 개를 넣으면 목록 필터 여러 곳에 노출됩니다.
  (예: `["스마트스토어", "리뷰·체험단"]`)
- `thumb`는 1~5 (썸네일 색상 변형).
- `service`는 문의 폼 자동 선택 값: `place` `store` `review` `traffic` `press` `blog` `momcafe` `video` `web` `other`

4. 동기화하고 배포합니다.

```bash
cd /workspace/jump-ad
python3 build_columns.py          # columns.html · index.html 최신 4편 · sitemap.xml 갱신
git add -A
git commit -m "칼럼: <제목>"
git push
```

GitHub Pages가 1~2분 안에 자동 반영합니다.

## 확인

- 목록: https://ym888899.github.io/jumpad/columns.html
- 새 글: https://ym888899.github.io/jumpad/columns/`<slug>`.html
- 사이트맵: https://ym888899.github.io/jumpad/sitemap.xml

네이버 서치어드바이저에 사이트맵을 제출해 두면 새 URL이 자동으로 수집 요청됩니다.

## 주의

- `_template.html`은 목록에 노출되지 않습니다(파일명이 `_`로 시작, posts.json에 없음).
- 날짜(`date`)는 `YYYY-MM-DD` 형식이어야 정렬이 맞습니다.
- 글을 지울 때는 HTML 파일 삭제 + posts.json 항목 삭제 후 `build_columns.py`를 다시 실행하세요.
