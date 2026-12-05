#!/usr/bin/env python3
"""
점프애드 칼럼 빌드 스크립트
=====================================================================
`columns/posts.json` 한 곳만 고치면 아래 세 곳이 자동으로 갱신됩니다.

  1) columns.html        — 칼럼 목록 카드 (<!-- POSTS:START --> ~ <!-- POSTS:END -->)
  2) index.html          — 메인 뉴스룸 최신 4편 (<!-- LATEST:START --> ~ <!-- LATEST:END -->)
  3) columns/<slug>.html — 본문 최상단 대표 .webp 이미지(figure) 자동 삽입
                           (<!-- HERO-IMG:START --> ~ <!-- HERO-IMG:END -->)
  4) sitemap.xml · image-sitemap.xml · rss.xml · llms.txt
     + og:image · Article JSON-LD image · 모든 구조화 데이터 (build_seo.py 가 담당)

새 칼럼을 매일 1편 발행하는 순서
  1. columns/_template.html 을 복사해 columns/<slug>.html 을 만들고 본문을 채운다.
  2. assets/columns/<slug>.webp (1200×675, 80KB 이하) 대표 이미지를 만든다.
  3. columns/posts.json 의 posts 배열 맨 앞에 항목을 추가한다(image·image_w·image_h·image_alt 포함).
  4. python3 build_columns.py   ← 이미지가 없거나 80KB 를 넘으면 여기서 멈춘다.
  5. git add -A && git commit && git push  (GitHub Pages 자동 반영)

사용법:
  python3 build_columns.py            # 동기화
  python3 build_columns.py --check    # 파일을 쓰지 않고 검사만
=====================================================================
"""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
POSTS_JSON = ROOT / "columns" / "posts.json"
SITE = "https://jumpad.kr/"

POSTS_START = "<!-- POSTS:START -->"
POSTS_END = "<!-- POSTS:END -->"
LATEST_START = "<!-- LATEST:START -->"
LATEST_END = "<!-- LATEST:END -->"
HERO_START = "<!-- HERO-IMG:START -->"
HERO_END = "<!-- HERO-IMG:END -->"
IMAGE_MAX_BYTES = 80 * 1024
IMAGE_W, IMAGE_H = 1200, 675


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def load_posts() -> list[dict]:
    data = json.loads(POSTS_JSON.read_text(encoding="utf-8"))
    posts = data.get("posts", [])
    if not posts:
        sys.exit("posts.json 에 글이 없습니다.")
    # 최신순 정렬 (날짜 내림차순, 같은 날짜면 파일 순서 유지)
    posts = sorted(posts, key=lambda p: p["date"], reverse=True)
    for p in posts:
        missing = [k for k in ("slug", "title", "primary", "cats", "date", "read", "hook", "summary") if k not in p]
        if missing:
            sys.exit(f"{p.get('slug', '?')} 항목에 빠진 필드: {', '.join(missing)}")
        page = ROOT / "columns" / f"{p['slug']}.html"
        if not page.exists():
            sys.exit(f"칼럼 HTML 이 없습니다: columns/{p['slug']}.html")
    return posts


def post_image(p: dict) -> str:
    """대표 이미지의 사이트 루트 기준 경로(기본값 assets/columns/<slug>.webp)."""
    return p.get("image") or f"assets/columns/{p['slug']}.webp"


def hero_figure(p: dict) -> str:
    alt = p.get("image_alt") or p["title"]
    w = int(p.get("image_w") or IMAGE_W)
    h = int(p.get("image_h") or IMAGE_H)
    return (
        f'      <figure class="c-fig">\n'
        f'        <img src="../{esc(post_image(p))}" alt="{esc(alt)}" '
        f'width="{w}" height="{h}" fetchpriority="high" decoding="async">\n'
        f'      </figure>\n      '
    )


def sync_hero(posts: list[dict], check: bool) -> bool:
    """칼럼 본문 최상단에 대표 .webp 이미지를 넣는다(posts.json 만 고치면 반영).

    마커가 있으면 그 사이를 교체하고, 없으면 <div class="article"> 바로 뒤에 삽입한다.
    마커는 반드시 줄의 시작(들여쓰기 허용)에 있어야 하므로, 설명 문장 속에 같은
    문자열이 들어 있어도 잘못 잡지 않는다.
    """
    ok = True
    pattern = re.compile(
        r"(?m)^([ \t]*)<!-- HERO-IMG:START -->.*?^[ \t]*<!-- HERO-IMG:END -->", re.S)
    for p in posts:
        page = ROOT / "columns" / f"{p['slug']}.html"
        text = page.read_text(encoding="utf-8")
        fig = hero_figure(p)
        if pattern.search(text):
            new = pattern.sub(lambda m: f"{m.group(1)}{HERO_START}\n{fig}{HERO_END}", text, count=1)
        else:
            m = re.search(r'<div class="article">\n', text)
            if not m:
                print(f"  ! columns/{p['slug']}.html: 삽입 위치(<div class=\"article\">)를 찾지 못했습니다.")
                ok = False
                continue
            new = text[:m.end()] + f"{HERO_START}\n{fig}{HERO_END}\n" + text[m.end():]
            print(f"  + columns/{p['slug']}.html: 이미지 마커가 없어 본문 상단에 삽입")
        if new == text:
            print(f"  확인 columns/{p['slug']}.html: 대표 이미지 최신")
            continue
        if not check:
            page.write_text(new, encoding="utf-8")
        print(f"  {'>' if check else '✓'} columns/{p['slug']}.html: 대표 이미지 {post_image(p)}")
    return ok


def verify_images(posts: list[dict]) -> bool:
    """대표 이미지가 webp 이고 80KB 이하인지 확인한다(매일 발행 시 자동 검사)."""
    ok = True
    for p in posts:
        rel = post_image(p)
        path = ROOT / rel
        if not path.exists():
            print(f"  ✗ {p['slug']}: 대표 이미지 없음 — {rel}")
            ok = False
            continue
        if path.suffix.lower() != ".webp":
            print(f"  ✗ {p['slug']}: webp 가 아닙니다 — {rel}")
            ok = False
        size = path.stat().st_size
        label = "✓" if size <= IMAGE_MAX_BYTES else "✗"
        print(f"  {label} {p['slug']}: {rel} · {size / 1024:.1f}KB")
        if size > IMAGE_MAX_BYTES:
            print(f"  ✗ {p['slug']}: 이미지가 80KB 를 넘습니다 ({size / 1024:.1f}KB)")
            ok = False
    return ok


def thumb_class(base: str, thumb: int | str | None) -> str:
    try:
        n = int(thumb or 1)
    except (TypeError, ValueError):
        n = 1
    return base if n <= 1 else f"{base} v{min(n, 5)}"


def hook_html(hook) -> str:
    if isinstance(hook, list):
        return "<br>".join(esc(h) for h in hook)
    return esc(str(hook))


def date_dot(date: str) -> str:
    return date.replace("-", ".")


def index_card(p: dict, idx: int) -> str:
    alt = p.get("image_alt") or p["title"]
    w = int(p.get("image_w") or IMAGE_W)
    h = int(p.get("image_h") or IMAGE_H)
    return f"""        <a class="news-card reveal" href="{SITE}columns/{esc(p['slug'])}.html">
          <span class="news-thumb">
            <img class="news-thumb-img" src="{esc(post_image(p))}" alt="{esc(alt)}" width="{w}" height="{h}" loading="lazy" decoding="async">
          </span>
          <span class="news-body">
            <span class="news-title">{esc(p['title'])}</span>
            <span class="news-meta">{date_dot(p['date'])}<i></i>{esc(p['read'])}</span>
          </span>
        </a>"""


def list_card(p: dict, idx: int) -> str:
    cats = "|".join(p.get("cats") or [p["primary"]])
    search = " ".join([p["title"], p["summary"], p["primary"], " ".join(p.get("tags", [])), " ".join(p.get("cats", []))]).lower()
    alt = p.get("image_alt") or p["title"]
    w = int(p.get("image_w") or IMAGE_W)
    h = int(p.get("image_h") or IMAGE_H)
    return f"""        <a class="col-card" href="columns/{esc(p['slug'])}.html" data-cats="{esc(cats)}" data-search="{esc(search)}">
          <span class="col-thumb">
            <img class="col-thumb-img" src="{esc(post_image(p))}" alt="{esc(alt)}" width="{w}" height="{h}" loading="lazy" decoding="async">
          </span>
          <span class="col-body">
            <span class="col-title">{esc(p['title'])}</span>
            <span class="col-sum">{esc(p['summary'])}</span>
            <span class="col-meta">{date_dot(p['date'])}<i></i>{esc(p['read'])} 읽기</span>
          </span>
        </a>"""


def replace_block(path: pathlib.Path, start: str, end: str, body: str, check: bool) -> bool:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pattern.search(text):
        print(f"  ! {path.name}: {start} ~ {end} 마커를 찾지 못했습니다.")
        return False
    new = pattern.sub(lambda _m: f"{start}\n{body}\n        {end}", text, count=1)
    if new == text:
        print(f"  = {path.name}: 변경 없음")
        return True
    if not check:
        path.write_text(new, encoding="utf-8")
    marker = "news-card" if "news-card" in body else "col-card"
    print(f"  {'>' if check else '✓'} {path.name}: 카드 {body.count(marker)}개 반영")
    return True


def verify_static(check: bool) -> bool:
    """마커 안에 정적 <a> 카드가 실제로 들어갔는지 확인한다.

    포털 크롤러는 JS를 실행하지 않으므로, 원본 HTML 소스 안에
    칼럼 링크(<a href=...>)가 직접 있어야 한다.
    """
    ok = True
    for name, start, end, marker in (
        ("index.html", LATEST_START, LATEST_END, "news-card"),
        ("columns.html", POSTS_START, POSTS_END, "col-card"),
    ):
        text = (ROOT / name).read_text(encoding="utf-8")
        m = re.search(re.escape(start) + r"(.*?)" + re.escape(end), text, re.S)
        if not m:
            print(f"  ✗ {name}: 마커 없음")
            ok = False
            continue
        block = m.group(1)
        cards = block.count(marker)
        links = len(re.findall(r"<a\s[^>]*href=\"[^\"]*columns/[^\"]+\.html\"", block))
        label = "확인" if check else "✓"
        print(f"  {label} {name}: 정적 카드 {cards}개 · 정적 칼럼 링크 {links}개")
        if cards == 0 or links < cards:
            print(f"  ✗ {name}: 정적 링크가 부족합니다 (카드 {cards} / 링크 {links})")
            ok = False
    return ok


def update_count(total: int, check: bool) -> None:
    """칼럼 수 문구를 정적 HTML에도 박아 둔다 (JS 없이 보는 크롤러 대응)."""
    target = ROOT / "columns.html"
    text = target.read_text(encoding="utf-8")
    pattern = re.compile(r'(<p id="colCount">전체 <b>)(\d+)(</b>편 · 최신순</p>)')
    m = pattern.search(text)
    if not m:
        print("  ! columns.html: colCount 문구를 찾지 못했습니다.")
        return
    if int(m.group(2)) == total:
        print(f"  = columns.html: 전체 {total}편 표기 유지")
        return
    if not check:
        target.write_text(pattern.sub(lambda mm: f"{mm.group(1)}{total}{mm.group(3)}", text, count=1), encoding="utf-8")
    print(f"  ✓ columns.html: 전체 {total}편 표기" if not check else f"  확인 columns.html: 전체 {m.group(2)}편 → {total}편")


def main() -> None:
    ap = argparse.ArgumentParser(description="점프애드 칼럼 목록/메인/사이트맵 동기화")
    ap.add_argument("--check", action="store_true", help="파일을 쓰지 않고 검사만")
    args = ap.parse_args()

    posts = load_posts()
    updated = max(p["date"] for p in posts)
    print(f"칼럼 {len(posts)}편 · 최신 {updated}")

    index_body = "\n".join(index_card(p, i + 1) for i, p in enumerate(posts[:4]))
    list_body = "\n".join(list_card(p, i + 1) for i, p in enumerate(posts))

    ok = True
    ok &= replace_block(ROOT / "index.html", LATEST_START, LATEST_END, index_body, args.check)
    ok &= replace_block(ROOT / "columns.html", POSTS_START, POSTS_END, list_body, args.check)
    update_count(len(posts), args.check)
    print("대표 이미지")
    ok &= verify_images(posts)
    print("본문 상단 이미지")
    ok &= sync_hero(posts, args.check)
    ok &= verify_static(args.check)

    # 사이트맵·이미지 사이트맵·RSS·llms.txt·구조화 데이터까지 함께 갱신 (build_seo.py)
    import build_seo
    seo_problems = build_seo.build(check=args.check)
    for p in seo_problems:
        print("  ✗", p)
    ok &= not seo_problems

    if not ok:
        sys.exit(1)
    print("완료. 커밋 & push 하면 GitHub Pages 에 반영됩니다.")


if __name__ == "__main__":
    main()
