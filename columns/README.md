# 점프애드 칼럼 — 매일 1편 발행 가이드

칼럼은 **정적 HTML 한 편 = 독립 URL 하나**로 발행합니다. 네이버·구글 검색에 각 글이 따로 색인되도록 하기 위해서입니다.

## 폴더 구조

```
jump-ad/
├─ columns.html          # 칼럼 목록 (필터·검색) — build_columns.py 가 카드 자동 갱신
├─ build_columns.py      # 목록·메인 최신 4편·본문 상단 이미지·사이트맵 동기화 스크립트
├─ sitemap.xml           # 홈 / columns.html / 상품 / 개별 칼럼 URL (+ 대표 이미지)
└─ columns/
   ├─ posts.json         # 발행 목록 (여기만 고치면 됨)
   ├─ column.css         # 칼럼 공통 스타일
   ├─ _template.html     # 새 글 템플릿
   └─ <slug>.html        # 개별 칼럼 (독립 URL)
assets/columns/<slug>.webp   # 칼럼 대표 이미지 (1200×675 · 80KB 이하)
```

## 매일 1편 발행 순서

1. `columns/_template.html`을 복사해 `columns/<slug>.html`을 만듭니다.
   - slug 예: `place-photo-guide`, `coupang-review-30days`
   - 영문 소문자·하이픈만 사용합니다(URL이 됩니다).
   - `<!-- HERO-IMG:START -->` ~ `<!-- HERO-IMG:END -->` 마커는 지우지 마세요. 본문 최상단 대표 이미지가 들어가는 자리입니다.
2. 파일 안의 `[교체]` 표시를 모두 바꿉니다.
   - `<title>`, `meta description`, `canonical`, `og:*`, JSON-LD의 제목·날짜·slug
   - **`meta description` · `og:description` · `twitter:description` 은 세 곳 모두 같은 문장, 80자 이내**
     (네이버 서치어드바이저가 80자 초과를 경고합니다. 넘으면 `build_columns.py --check`가 실패합니다.)
   - 본문은 **1,500자 이상**, H2 4개 이상, 실제 사례·체크리스트 포함
   - 해당 상품 상세페이지(`../services/<slug>.html`) 내부 링크 1개 이상
3. 대표 이미지를 `assets/columns/<slug>.webp`로 만듭니다.
   - **1200×675, 80KB 이하 WebP** (og:image·본문 상단·image-sitemap에 같이 쓰입니다)
   - 80KB를 넘거나 파일이 없으면 `build_columns.py`가 멈춥니다.
4. `columns/posts.json`의 `posts` 배열 **맨 앞**에 항목을 추가합니다.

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
  "service": "place",
  "image": "assets/columns/place-photo-guide.webp",
  "image_w": 1200,
  "image_h": 675,
  "image_alt": "플레이스 사진 순서 — 점프애드 칼럼 대표 이미지"
}
```

- `cats`에 여러 개를 넣으면 목록 필터 여러 곳에 노출됩니다.
  (예: `["쇼핑몰", "리뷰"]`, `["언론홍보", "블로그", "카페", "당근"]`)
  - 필터 값: `플레이스` `쇼핑몰` `리뷰` `언론홍보` `블로그` `카페` `당근` `영상` `웹사이트`
- `thumb`는 1~5 (썸네일 색상 변형).
- `service`는 문의 폼 자동 선택 값: `place` `store` `review` `press` `blog` `momcafe` `danggeun` `video` `web`
- `image`는 사이트 루트 기준 경로입니다. 생략하면 `assets/columns/<slug>.webp`로 간주합니다.

5. 동기화하고 배포합니다.

```bash
cd /workspace/jump-ad
python3 build_columns.py          # columns.html · index.html 최신 4편 · sitemap.xml 갱신
git add -A
git commit -m "칼럼: <제목>"
git push
```

GitHub Pages가 1~2분 안에 자동 반영합니다.

## 확인

- 목록: https://jumpad.kr/columns.html
- 새 글: https://jumpad.kr/columns/`<slug>`.html
- 사이트맵: https://jumpad.kr/sitemap.xml

네이버 서치어드바이저에 사이트맵을 제출해 두면 새 URL이 자동으로 수집 요청됩니다.

## 주의

- `_template.html`은 목록에 노출되지 않습니다(파일명이 `_`로 시작, posts.json에 없음).
- 날짜(`date`)는 `YYYY-MM-DD` 형식이어야 정렬이 맞습니다.
- 글을 지울 때는 HTML 파일 삭제 + posts.json 항목 삭제 후 `build_columns.py`를 다시 실행하세요.

## 공개되지 않는 내부 파일 (건드리지 마세요)

`build_columns.py` · `build_seo.py` · `columns/posts.json` · `columns/README.md` · `columns/_template.html`은
사이트 소스에만 있고 **jumpad.kr 에서는 404** 입니다. 저장소 루트의 `_config.yml` `exclude:` 목록이
GitHub Pages(Jekyll) 빌드에서 이 파일들을 빼기 때문입니다.

- 이 목록에서 빼면 `https://jumpad.kr/columns/posts.json` 처럼 내부 파일이 그대로 공개됩니다. 추가하지 마세요.
- 내부 파일을 새로 만들 때는 이름을 `_`로 시작하게 하거나(`_note.md` 등) `_config.yml` `exclude:`에 넣으세요.
- `python3 build_seo.py --check` 는 404 여부까지는 확인하지 않습니다. 배포 후 한 번씩 직접 확인하세요.
