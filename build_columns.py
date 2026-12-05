#!/usr/bin/env python3
"""
점프애드 칼럼 빌드 스크립트
=====================================================================
`columns/posts.json` 한 곳만 고치면 아래 세 곳이 자동으로 갱신됩니다.

  1) columns.html        — 칼럼 목록 카드 (<!-- POSTS:START --> ~ <!-- POSTS:END -->)
  2) index.html          — 메인 뉴스룸 최신 4편 (<!-- LATEST:START --> ~ <!-- LATEST:END -->)
  3) sitemap.xml         — 홈 / 칼럼 목록 / 개별 칼럼 URL

새 칼럼을 매일 1편 발행하는 순서
  1. columns/_template.html 을 복사해 columns/<slug>.html 을 만들고 본문을 채운다.
  2. columns/posts.json 의 posts 배열 맨 앞에 항목을 추가한다.
  3. python3 build_columns.py
  4. git add -A && git commit && git push  (GitHub Pages 자동 반영)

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

# 칼럼과 별개로 사이트맵에 계속 남겨야 하는 자체 페이지 (경로, lastmod, changefreq, priority)
STATIC_PAGES = [
    ("services/place.html", "2026-12-05", "monthly", "0.9"),
    ("services/store.html", "2026-12-05", "monthly", "0.9"),
    ("services/review.html", "2026-12-05", "monthly", "0.9"),
    ("services/press.html", "2026-12-05", "monthly", "0.9"),
    ("services/blog.html", "2026-12-05", "monthly", "0.9"),
    ("services/momcafe.html", "2026-12-05", "monthly", "0.9"),
    ("services/danggeun.html", "2026-12-05", "monthly", "0.9"),
    ("services/video.html", "2026-12-05", "monthly", "0.9"),
    ("services/web.html", "2026-12-05", "monthly", "0.9"),
]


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
    return f"""        <a class="news-card reveal" href="{SITE}columns/{esc(p['slug'])}.html">
          <span class="{thumb_class('news-thumb', p.get('thumb'))}">
            <span class="news-cat">{esc(p['primary'])}</span>
            <span class="news-hook">{hook_html(p['hook'])}</span>
            <span class="news-num">{idx:02d}</span>
          </span>
          <span class="news-body">
            <span class="news-title">{esc(p['title'])}</span>
            <span class="news-meta">{date_dot(p['date'])}<i></i>{esc(p['read'])}</span>
          </span>
        </a>"""


def list_card(p: dict, idx: int) -> str:
    cats = "|".join(p.get("cats") or [p["primary"]])
    search = " ".join([p["title"], p["summary"], p["primary"], " ".join(p.get("tags", [])), " ".join(p.get("cats", []))]).lower()
    return f"""        <a class="col-card" href="columns/{esc(p['slug'])}.html" data-cats="{esc(cats)}" data-search="{esc(search)}">
          <span class="{thumb_class('col-thumb', p.get('thumb'))}">
            <span class="col-cat">{esc(p['primary'])}</span>
            <span class="col-hook">{hook_html(p['hook'])}</span>
            <span class="col-num">{idx:02d}</span>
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


def build_sitemap(posts: list[dict], updated: str, check: bool) -> None:
    rows = [
        (SITE, updated, "weekly", "1.0"),
        (SITE + "columns.html", updated, "daily", "0.9"),
    ]
    # 상품 상세 등 칼럼이 아닌 자체 페이지 — 칼럼 빌드로 지워지지 않게 여기서 함께 만든다.
    for path, last, freq, prio in STATIC_PAGES:
        rows.append((SITE + path, last, freq, prio))
    for p in posts:
        rows.append((f"{SITE}columns/{p['slug']}.html", p["date"], "monthly", "0.8"))
    items = "\n".join(
        f"""  <url>
    <loc>{loc}</loc>
    <lastmod>{last}</lastmod>
    <changefreq>{freq}</changefreq>
    <priority>{prio}</priority>
  </url>""" for loc, last, freq, prio in rows
    )
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{items}
</urlset>
"""
    target = ROOT / "sitemap.xml"
    old = target.read_text(encoding="utf-8") if target.exists() else ""
    if old == xml:
        print("  = sitemap.xml: 변경 없음")
        return
    if not check:
        target.write_text(xml, encoding="utf-8")
    print(f"  ✓ sitemap.xml: URL {len(rows)}개")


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
    build_sitemap(posts, updated, args.check)
    update_count(len(posts), args.check)
    ok &= verify_static(args.check)

    if not ok:
        sys.exit(1)
    print("완료. 커밋 & push 하면 GitHub Pages 에 반영됩니다.")


if __name__ == "__main__":
    main()
