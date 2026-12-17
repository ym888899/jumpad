#!/usr/bin/env python3
"""
점프애드 SEO 빌드 스크립트
=====================================================================
이 파일 하나만 고치면 사이트 전체의 SEO 산출물이 다시 만들어진다.

  1) 파비콘 · 앱 아이콘 · webmanifest
     favicon.ico(16/32/48), favicon-48x48.png, favicon-96x96.png,
     favicon-192x192.png, apple-touch-icon.png(180), site.webmanifest
  2) 모든 공개 HTML 의 <head> 아이콘 링크 통일
  3) index.html / services/*.html 의 JSON-LD(@graph) 생성
     Organization · LocalBusiness · WebSite · WebPage · SiteNavigationElement
     ItemList(9개 상품: 네이버 이미지 캐러셀) · BreadcrumbList · FAQPage · VideoObject
  4) sitemap.xml (이미지 태그 포함) · image-sitemap.xml · rss.xml
  5) robots.txt · 404.html · llms.txt
  6) IndexNow 키 파일 + 변경 URL 통보 (--indexnow)

사용법
  python3 build_seo.py             # 산출물 생성·갱신
  python3 build_seo.py --check     # 아무것도 쓰지 않고 검사만
  python3 build_seo.py --indexnow  # 생성 후 네이버·Bing 에 변경 통보

상품을 추가·수정할 때
  SERVICES 표에 항목을 추가하고 services/<slug>.html 을 만든 뒤 실행하면
  아이콘·구조화 데이터·사이트맵·이미지 사이트맵·RSS·llms.txt 가 함께 갱신된다.
=====================================================================
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import pathlib
import re
import sys
import urllib.request

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent
POSTS_JSON = ROOT / "columns" / "posts.json"

SITE = "https://jumpad.kr/"
SITE_NAME = "점프애드"
LAST_CONTENT_UPDATE = "2026-12-10"  # 주요 SEO 개편 반영일 (사이트맵 lastmod)
INDEXNOW_KEY = "9f4c1a72b8e35d604c7a91e2d5b3f806"
DESC_MAX_CHARS = 80  # 네이버 서치어드바이저 기준: description·og:description 80자 이내

ORG = {
    "name": "점프애드",
    "legalName": "(주)더제이엠그룹",
    "alternateName": "JUMPAD",
    "taxID": "352-87-00902",
    "telephone": "+82-10-9856-7234",
    "email": "lym7234@jmgroup.kr",
    "street": "방배천로2안길 27, 3층(방배동)",
    "postalCode": "06692",
    "geo": {"lat": 37.4782744, "lng": 126.9837537},
    "locality": "서울특별시 서초구",
    "region": "서울특별시",
    # 메타 description·og:description 은 네이버 서치어드바이저 기준 80자 이내여야 한다.
    # (index.html 의 <meta name="description"> 와 같은 문장을 쓴다)
    "description": (
        "플레이스·스마트스토어·리뷰·가구매·언론홍보·블로그·카페·당근·영상·웹사이트 마케팅을 한 팀이 운영합니다. "
        "30초 무료 진단으로 상담하세요."
    ),
    "slogan": "누적 송출 15만 건, 함께한 고객사 1만 8천 곳, 파트너 매체 157곳",
    "foundingDate": "2017-10-10",
}

def org_ref() -> dict:
    """다른 페이지에서 @id 만 참조하지 않도록, 그래프에 함께 넣는 요약 Organization."""
    return {
        "@type": ["Organization", "ProfessionalService", "LocalBusiness"],
        "@id": f"{SITE}#organization",
        "name": ORG["name"],
        "legalName": ORG["legalName"],
        "url": SITE,
        "logo": {"@type": "ImageObject", "url": SITE + "logo-512.png",
                 "width": 512, "height": 512},
        "image": {"@type": "ImageObject", "url": SITE + "og-image.png",
                  "width": 1200, "height": 630},
        "priceRange": "₩₩",
        "telephone": ORG["telephone"],
        "email": ORG["email"],
        "address": {
            "@type": "PostalAddress",
            "streetAddress": ORG["street"],
            "addressLocality": ORG["locality"],
            "addressRegion": ORG["region"],
            "postalCode": ORG["postalCode"],
            "addressCountry": "KR",
        },
        "geo": {"@type": "GeoCoordinates",
                "latitude": ORG["geo"]["lat"], "longitude": ORG["geo"]["lng"]},
        "openingHoursSpecification": {
            "@type": "OpeningHoursSpecification",
            "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
            "opens": "09:30",
            "closes": "18:30",
        },
    }


# 상품(서비스) 9개 — 순서가 홈페이지 노출 순서 = ItemList position
SERVICES = [
    {
        "slug": "place",
        "name": "네이버 플레이스 마케팅",
        "short": "플레이스",
        "description": "플레이스 검색 노출과 저장·길찾기·전화 동선 정비, 트래픽·블로그·영수증 리뷰·예약자 리뷰 운영을 한 팀이 진행합니다.",
        "caption": "네이버 플레이스 마케팅 — 검색하면 보이고, 보이면 찾아오는 매장",
    },
    {
        "slug": "store",
        "name": "쇼핑몰 마케팅",
        "short": "쇼핑몰",
        "description": "스마트스토어를 기본으로 쿠팡·에이블리·오늘의집까지. 채널마다 다른 트래픽과 리뷰를 한 팀이 운영해 상품 페이지와 구매 전환을 함께 끌어올립니다.",
        "caption": "쇼핑몰 마케팅 — 검색에서 보이고, 리뷰 보고 사는 상품",
    },
    {
        "slug": "review",
        "name": "리뷰 마케팅",
        "short": "리뷰",
        "description": "플레이스·스마트스토어·쿠팡·에이블리·오늘의집. 채널마다 다른 리뷰를 한 팀이 운영해, 고객이 믿고 고를 수 있는 상태를 만듭니다. 플랫폼 정책과 표시광고 기준을 먼저 확인합니다.",
        "caption": "리뷰 마케팅 — 리뷰가 쌓이면, 손님이 먼저 고릅니다",
    },
    {
        "slug": "press",
        "name": "언론홍보",
        "short": "언론홍보",
        "description": "보도자료 기획·작성부터 언론사 선정, 검수, 송출, 키워드 검색 노출 확인까지 대행합니다. 약 150개 매체 중 소재에 맞는 곳을 골라 배포하고, 기사 링크로 결과를 보고합니다.",
        "caption": "언론홍보 — 우리 회사 소식을, 기사로 검색되게",
        "price": {"min": "40000", "note": "일반 소재 기준 시작가 · 건별 진행"},
    },
    {
        "slug": "blog",
        "name": "블로그 마케팅",
        "short": "블로그",
        "description": "블로그 스킨·기자단·키워드 콘텐츠까지, 블로그에 필요한 세 가지를 한 팀이 기획하고 운영합니다. 매장과 상품을 직접 취재해 매번 새 원고로 씁니다.",
        "caption": "블로그 마케팅 — 검색하면 나오는 글, 들어오고 싶은 블로그",
        "price": {"min": "30000", "note": "기자단 1건 30,000원(최소 10건) · 스킨 제작 150,000원 · 부가세 별도"},
    },
    {
        "slug": "cafe",
        "asset_slug": "momcafe",
        "name": "카페 바이럴",
        "short": "카페",
        "description": "실제 이용 후기를 바탕으로 전문 작성가가 원고를 작성하고, 약 1,300개 카페 리스트 중 업종·지역에 맞는 곳에 게시합니다. 게시 후 실회원 댓글과 좋아요까지 관리합니다.",
        "caption": "카페 바이럴 — 검색보다 먼저 보는 곳, 카페에서 알려지게",
        "price": {"min": "15000", "note": "1건 15,000원~ (최소 30건) · 부가세 별도"},
    },
    {
        "slug": "danggeun",
        "name": "당근 마케팅",
        "short": "당근",
        "description": "당근 동네생활 글 배포와 인증 후기로 반경 8km 이웃에게 우리 가게를 알립니다. 실제 이용 후기와 작성자 대댓글로 자연스러운 반응까지 관리합니다.",
        "caption": "당근 마케팅 — 우리 동네 이웃에게, 가게 이야기가 당게",
        "price": {"min": "150000", "note": "동네생활 글 5건 150,000원 · 부가세 별도"},
    },
    {
        "slug": "video",
        "name": "영상 제작",
        "short": "영상 제작",
        "description": "쇼츠·릴스·클립 숏폼을 기획부터 촬영·편집까지. 컷 편집·자막·음악·효과음·썸네일과 시안 수정까지 기본으로 포함해, 채널에 바로 올릴 수 있는 영상으로 만듭니다.",
        "caption": "영상 제작 — 스크롤을 멈추게 하는 세로형 홍보 영상",
        "price": {"min": "50000", "note": "1편 기준 시작가 · 시안 수정 포함"},
    },
    {
        "slug": "web",
        "name": "웹사이트 제작",
        "short": "웹사이트",
        "description": "랜딩페이지·브랜드 사이트·스토어 페이지. 목적에 맞는 구조를 먼저 설계하고, 디자인·퍼블리싱·문의 연결까지 한 팀이 만들어 문의와 구매로 이어지는 흐름을 완성합니다.",
        "caption": "웹사이트 제작 — 보기 좋은 사이트보다, 문의가 들어오는 사이트",
    },
]
for _s in SERVICES:
    _asset = _s.get("asset_slug", _s["slug"])
    _s["path"] = f"services/{_s['slug']}.html"
    _s["url"] = SITE + _s["path"]
    _s["image"] = f"assets/services/{_asset}-thumb.webp"
    _s["details"] = [f"assets/services/{_asset}-detail-0{i}.webp" for i in (1, 2, 3)]

INDEX = {
    "path": "index.html",
    "url": SITE,
    "title": "점프애드 | 플레이스·스마트스토어·리뷰·가구매·언론보도 마케팅",
    "description": ORG["description"],
    "image": "og-image.png",
    "priority": "1.0",
    "changefreq": "weekly",
}

HOME_IMAGES = [
    ("og-image.png", "점프애드 브랜드 대표 이미지 — 상승 화살표 로고와 9개 상품"),
    ("assets/client-logos.webp", "점프애드와 함께한 주요 고객사 42개사 로고"),
]

ICON_BLOCK = """<link rel="icon" href="{p}favicon.ico" sizes="any">
<link rel="icon" href="{p}favicon.svg" type="image/svg+xml">
<link rel="icon" type="image/png" sizes="48x48" href="{p}favicon-48x48.png">
<link rel="icon" type="image/png" sizes="96x96" href="{p}favicon-96x96.png">
<link rel="icon" type="image/png" sizes="192x192" href="{p}favicon-192x192.png">
<link rel="apple-touch-icon" sizes="180x180" href="{p}apple-touch-icon.png">
<link rel="manifest" href="{p}site.webmanifest">"""


# ---------------------------------------------------------------------------
# 유틸
# ---------------------------------------------------------------------------
def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


class Writer:
    """--check 모드에서는 쓰지 않고, 기대 내용과 다른 파일만 보고한다."""

    def __init__(self, check: bool):
        self.check = check
        self.changed: list[str] = []
        self.errors: list[str] = []

    def text(self, path: pathlib.Path, content: str, label: str | None = None) -> None:
        label = label or path.name
        old = read(path) if path.exists() else None
        if old == content:
            return
        self.changed.append(label)
        if not self.check:
            path.write_text(content, encoding="utf-8")
            print(f"  ✓ {label} 갱신")

    def binary(self, path: pathlib.Path, data: bytes) -> None:
        if path.exists() and path.read_bytes() == data:
            return
        self.changed.append(path.name)
        if not self.check:
            path.write_bytes(data)
            print(f"  ✓ {path.name} 생성")


def load_posts() -> list[dict]:
    data = json.loads(read(POSTS_JSON))
    posts = sorted(data.get("posts", []), key=lambda p: p["date"], reverse=True)
    for p in posts:
        page = ROOT / "columns" / f"{p['slug']}.html"
        if not page.exists():
            sys.exit(f"칼럼 HTML 이 없습니다: columns/{p['slug']}.html")
    return posts


# ---------------------------------------------------------------------------
# 1) 파비콘 · 아이콘 · webmanifest
# ---------------------------------------------------------------------------
def build_icons(w: Writer) -> None:
    src = ROOT / "logo-512.png"
    if not src.exists():
        sys.exit("logo-512.png 가 없습니다.")
    logo = Image.open(src).convert("RGB")

    sizes = {"favicon-48x48.png": 48, "favicon-96x96.png": 96, "favicon-192x192.png": 192,
             "apple-touch-icon.png": 180}

    import io
    for name, px in sizes.items():
        buf = io.BytesIO()
        logo.resize((px, px), Image.LANCZOS).save(buf, format="PNG", optimize=True)
        w.binary(ROOT / name, buf.getvalue())

    # 멀티사이즈 ICO (16 · 32 · 48)
    import io
    buf = io.BytesIO()
    base = logo.resize((256, 256), Image.LANCZOS)
    base.save(buf, format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    w.binary(ROOT / "favicon.ico", buf.getvalue())

    manifest = {
        "name": "점프애드 — 온라인 마케팅 대행사",
        "short_name": "점프애드",
        "description": ORG["description"],
        "lang": "ko",
        "dir": "ltr",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#FFFFFF",
        "theme_color": "#0B1F3A",
        "icons": [
            {"src": "/favicon-48x48.png", "sizes": "48x48", "type": "image/png"},
            {"src": "/favicon-96x96.png", "sizes": "96x96", "type": "image/png"},
            {"src": "/favicon-192x192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/logo-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "/favicon.svg", "sizes": "any", "type": "image/svg+xml"},
        ],
    }
    w.text(ROOT / "site.webmanifest",
           json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", "site.webmanifest")


# ---------------------------------------------------------------------------
# 2) <head> 아이콘 링크 통일
# ---------------------------------------------------------------------------
def public_pages() -> list[pathlib.Path]:
    pages = [ROOT / "index.html", ROOT / "columns.html"]
    pages += [p for p in sorted((ROOT / "services").glob("*.html")) if p.name != "momcafe.html"]
    pages += sorted((ROOT / "columns").glob("*.html"))
    pages.append(ROOT / "sent.html")
    return [p for p in pages if p.exists()]


def icon_prefix(page: pathlib.Path) -> str:
    return "" if page.parent == ROOT else "../"


def sync_head(w: Writer) -> None:
    for page in public_pages():
        text = read(page)
        prefix = icon_prefix(page)
        block = ICON_BLOCK.format(p=prefix)
        # 기존 아이콘/manifest 링크 제거
        new = re.sub(r'[ \t]*<link rel="(?:icon|apple-touch-icon|manifest)"[^>]*>\n?', "", text)
        if new == text and block in text:
            continue
        # <title> 바로 뒤에 통일 블록 삽입
        m = re.search(r"<title>.*?</title>\n", new, re.S)
        if not m:
            w.errors.append(f"{page.relative_to(ROOT)}: <title> 없음")
            continue
        new = new[: m.end()] + block + "\n" + new[m.end():]
        w.text(page, new, str(page.relative_to(ROOT)))


# ---------------------------------------------------------------------------
# 3) JSON-LD
# ---------------------------------------------------------------------------
LDJSON_START = "<!-- JSON-LD:START -->"
LDJSON_END = "<!-- JSON-LD:END -->"


def dump_ldgraph(graph: list[dict]) -> str:
    payload = json.dumps({"@context": "https://schema.org", "@graph": graph},
                         ensure_ascii=False, indent=2)
    return f'{LDJSON_START}\n<script type="application/ld+json">\n{payload}\n</script>\n{LDJSON_END}'


def set_jsonld(w: Writer, page: pathlib.Path, graph: list[dict]) -> None:
    text = read(page)
    block = dump_ldgraph(graph)
    if LDJSON_START in text and LDJSON_END in text:
        new = re.sub(re.escape(LDJSON_START) + r".*?" + re.escape(LDJSON_END), lambda _m: block,
                     text, count=1, flags=re.S)
    else:
        m = re.search(r'<script type="application/ld\+json">.*?</script>', text, re.S)
        if not m:
            w.errors.append(f"{page.relative_to(ROOT)}: JSON-LD 블록 없음")
            return
        new = text[: m.start()] + block + text[m.end():]
    w.text(page, new, f"{page.relative_to(ROOT)} (JSON-LD)")


def org_node() -> dict:
    return {
        "@type": ["Organization", "ProfessionalService", "LocalBusiness"],
        "@id": f"{SITE}#organization",
        "name": ORG["name"],
        "legalName": ORG["legalName"],
        "alternateName": ORG["alternateName"],
        "url": SITE,
        "logo": {"@type": "ImageObject", "@id": f"{SITE}#logo",
                 "url": SITE + "logo-512.png", "width": 512, "height": 512,
                 "caption": "점프애드 로고"},
        "image": {"@id": f"{SITE}#ogimage"},
        "description": ORG["description"],
        "slogan": ORG["slogan"],
        "foundingDate": ORG["foundingDate"],
        "telephone": ORG["telephone"],
        "email": ORG["email"],
        "taxID": ORG["taxID"],
        "priceRange": "₩₩",
        "currenciesAccepted": "KRW",
        "areaServed": {"@type": "Country", "name": "대한민국"},
        "address": {
            "@type": "PostalAddress",
            "streetAddress": ORG["street"],
            "addressLocality": ORG["locality"],
            "addressRegion": ORG["region"],
            "postalCode": ORG["postalCode"],
            "addressCountry": "KR",
        },
        "geo": {"@type": "GeoCoordinates",
                "latitude": ORG["geo"]["lat"], "longitude": ORG["geo"]["lng"]},
        "contactPoint": {
            "@type": "ContactPoint",
            "telephone": ORG["telephone"],
            "email": ORG["email"],
            "contactType": "customer service",
            "areaServed": "KR",
            "availableLanguage": ["ko"],
        },
        "openingHoursSpecification": {
            "@type": "OpeningHoursSpecification",
            "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
            "opens": "09:30",
            "closes": "18:30",
        },
        "makesOffer": [
            {"@type": "Offer", "itemOffered": {"@type": "Service", "name": s["name"],
                                               "url": s["url"]}} for s in SERVICES
        ],
    }


def parse_home_faq() -> list[dict]:
    """홈페이지 FAQ 섹션을 그대로 읽어 FAQPage 로 만든다(화면 = 구조화 데이터)."""
    text = read(ROOT / "index.html")
    items = re.findall(
        r'<details class="faq-item[^"]*">\s*<summary>(.*?)</summary>\s*<div class="faq-a">(.*?)</div>',
        text, re.S)
    def clean(s: str) -> str:
        s = re.sub(r"<br\s*/?>", " ", s)
        s = re.sub(r"<[^>]+>", "", s)
        return html.unescape(re.sub(r"\s+", " ", s)).strip()
    qa = []
    for q, a in items:
        qa.append({"@type": "Question", "name": clean(q),
                   "acceptedAnswer": {"@type": "Answer", "text": clean(a)}})
    return qa


def service_offer(s: dict) -> dict:
    offer = {
        "@type": "Offer",
        "url": s["url"],
        "priceCurrency": "KRW",
        "availability": "https://schema.org/InStock",
        "category": "온라인 마케팅 대행",
    }
    if s.get("price"):
        offer["price"] = s["price"]["min"]
        offer["priceSpecification"] = {
            "@type": "PriceSpecification",
            "priceCurrency": "KRW",
            "minPrice": s["price"]["min"],
            "description": s["price"]["note"],
        }
    else:
        offer["description"] = "상품 구성과 예산에 따라 견적을 안내합니다. 30초 무료 진단 후 상담으로 확정합니다."
    return offer


def service_image(s: dict) -> dict:
    return {"@type": "ImageObject", "url": SITE + s["image"],
            "width": 1200, "height": 750, "caption": s["caption"]}


def build_index_jsonld(w: Writer) -> None:
    faq = parse_home_faq()
    graph: list[dict] = [
        org_node(),
        {
            "@type": "ImageObject",
            "@id": f"{SITE}#ogimage",
            "url": SITE + "og-image.png",
            "width": 1200,
            "height": 630,
            "caption": "점프애드 — 플레이스·쇼핑몰·리뷰·언론홍보·바이럴 마케팅 대행사",
        },
        {
            "@type": "WebSite",
            "@id": f"{SITE}#website",
            "url": SITE,
            "name": SITE_NAME,
            "alternateName": "JUMPAD",
            "inLanguage": "ko-KR",
            "publisher": {"@id": f"{SITE}#organization"},
            "potentialAction": {
                "@type": "SearchAction",
                "target": {"@type": "EntryPoint",
                           "urlTemplate": SITE + "columns.html?q={search_term_string}"},
                "query-input": "required name=search_term_string",
            },
        },
        {
            "@type": "WebPage",
            "@id": f"{SITE}#webpage",
            "url": SITE,
            "name": INDEX["title"],
            "description": INDEX["description"],
            "inLanguage": "ko-KR",
            "isPartOf": {"@id": f"{SITE}#website"},
            "about": {"@id": f"{SITE}#organization"},
            "primaryImageOfPage": {"@id": f"{SITE}#ogimage"},
            "breadcrumb": {"@id": f"{SITE}#breadcrumb"},
        },
        {
            "@type": "BreadcrumbList",
            "@id": f"{SITE}#breadcrumb",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "점프애드 홈", "item": SITE}
            ],
        },
    ]

    nav = [
        ("상품", SITE + "#services"),
        ("칼럼", SITE + "columns.html"),
        ("무료 진단", SITE + "#diagnosis"),
        ("문의하기", SITE + "#contact"),
        ("플레이스", SITE + "services/place.html"),
        ("쇼핑몰", SITE + "services/store.html"),
        ("언론홍보", SITE + "services/press.html"),
    ]
    for i, (name, url) in enumerate(nav, 1):
        graph.append({
            "@type": "SiteNavigationElement",
            "@id": f"{SITE}#nav-{i}",
            "name": name,
            "url": url,
            "isPartOf": {"@id": f"{SITE}#website"},
        })

    graph.append({
        "@type": "ItemList",
        "@id": f"{SITE}#services-list",
        "name": "점프애드 온라인 마케팅 상품 9개",
        "description": "플레이스·쇼핑몰·리뷰·언론홍보·블로그·카페 바이럴·당근·영상·웹사이트까지, 점프애드가 운영하는 9개 상품입니다.",
        "numberOfItems": len(SERVICES),
        "itemListOrder": "https://schema.org/ItemListOrderAscending",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": i,
                "name": s["name"],
                "url": s["url"],
                "image": service_image(s),
                "description": s["description"],
            }
            for i, s in enumerate(SERVICES, 1)
        ],
    })

    # 9개 상품의 상세(Offer·ImageObject)는 별도 Service 노드로 둔다.
    # (ListItem 안에 item 과 url 을 함께 넣으면 Google 이 '상호 배타적 속성' 오류로 본다)
    for s in SERVICES:
        graph.append({
            "@type": "Service",
            "@id": s["url"] + "#service",
            "name": s["name"],
            "serviceType": s["name"],
            "description": s["description"],
            "url": s["url"],
            "image": service_image(s),
            "areaServed": {"@type": "Country", "name": "대한민국"},
            "provider": {"@id": f"{SITE}#organization"},
            "offers": service_offer(s),
        })

    if faq:
        graph.append({"@type": "FAQPage", "@id": f"{SITE}#faq", "mainEntity": faq})

    graph.append({
        "@type": "VideoObject",
        "@id": f"{SITE}#intro-video",
        "name": "점프애드 15초 소개 영상",
        "description": "플레이스·쇼핑몰·리뷰부터 언론홍보·영상 제작까지, 점프애드가 하는 일을 15초로 정리한 소개 영상입니다.",
        "thumbnailUrl": [SITE + "assets/jumpad-intro-poster.jpg"],
        "contentUrl": SITE + "assets/jumpad-intro.mp4",
        "uploadDate": "2026-12-05T00:00:00+09:00",
        "duration": "PT15S",
        "inLanguage": "ko-KR",
        "isFamilyFriendly": True,
        "publisher": {"@id": f"{SITE}#organization"},
    })

    set_jsonld(w, ROOT / "index.html", graph)


def build_service_jsonld(w: Writer) -> None:
    for s in SERVICES:
        page = ROOT / s["path"]
        graph = [
            org_ref(),
            {
                "@type": "Service",
                "@id": s["url"] + "#service",
                "name": s["name"],
                "serviceType": s["name"],
                "description": s["description"],
                "url": s["url"],
                "image": service_image(s),
                "areaServed": {"@type": "Country", "name": "대한민국"},
                "provider": {"@id": f"{SITE}#organization"},
                "offers": service_offer(s),
            },
            {
                "@type": "WebPage",
                "@id": s["url"] + "#webpage",
                "url": s["url"],
                "name": f"{s['name']} 상세 | 점프애드",
                "description": s["description"],
                "inLanguage": "ko-KR",
                "isPartOf": {"@id": f"{SITE}#website"},
                "about": {"@id": s["url"] + "#service"},
                "primaryImageOfPage": service_image(s),
                "breadcrumb": {"@id": s["url"] + "#breadcrumb"},
            },
            {
                "@type": "BreadcrumbList",
                "@id": s["url"] + "#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "점프애드", "item": SITE},
                    {"@type": "ListItem", "position": 2, "name": "상품", "item": SITE + "#services"},
                    {"@type": "ListItem", "position": 3, "name": s["name"], "item": s["url"]},
                ],
            },
            {
                "@type": "FAQPage",
                "@id": s["url"] + "#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": f"{s['name']} 비용은 얼마인가요?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": (s["price"]["note"] if s.get("price") else "업종·목표·진행 범위에 따라 맞춤 견적을 안내하며, 부가세는 별도입니다. 30초 무료 진단을 남기시면 바로 안내해 드립니다."),
                        },
                    },
                    {
                        "@type": "Question",
                        "name": f"{s['name']} 진행 시 어떤 점이 포함되나요?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": s["description"],
                        },
                    },
                    {
                        "@type": "Question",
                        "name": "지방 매장이나 소규모 브랜드도 진행 가능한가요?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": "모든 기획·운영·상담 과정이 온라인으로 진행되므로 전국 어디서나 진행할 수 있습니다.",
                        },
                    },
                ],
            },
        ]
        set_jsonld(w, page, graph)


def column_image(p: dict) -> str:
    """칼럼 대표 이미지의 사이트 루트 기준 경로."""
    return p.get("image") or f"assets/columns/{p['slug']}.webp"


def build_column_media(w: Writer, posts: list[dict]) -> None:
    """칼럼 대표 이미지를 og:image·twitter:image·Article JSON-LD image 에 연결한다.

    posts.json 의 image 한 곳만 고치면 머리 메타와 구조화 데이터가 함께 맞춰진다.
    """
    for p in posts:
        page = ROOT / "columns" / f"{p['slug']}.html"
        text = read(page)
        img_url = SITE + column_image(p)
        width = int(p.get("image_w") or 1200)
        height = int(p.get("image_h") or 675)

        m = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
        if not m:
            w.errors.append(f"columns/{p['slug']}.html: JSON-LD 없음")
            continue
        data = json.loads(m.group(1))
        for node in data.get("@graph", []):
            if node.get("@type") in ("Article", "BlogPosting"):
                node["image"] = {"@type": "ImageObject", "url": img_url,
                                 "width": width, "height": height,
                                 "caption": p["title"]}
                node["isPartOf"] = {"@type": "WebSite", "@id": f"{SITE}#website",
                                   "name": SITE_NAME, "url": SITE}
        new_block = '<script type="application/ld+json">\n' + \
                    json.dumps(data, ensure_ascii=False, indent=2) + "\n</script>"
        text = text[: m.start()] + new_block + text[m.end():]

        text = re.sub(r'(<meta property="og:image" content=")[^"]*(")',
                      lambda mm: mm.group(1) + img_url + mm.group(2), text, count=1)
        text = re.sub(r'(<meta name="twitter:image" content=")[^"]*(")',
                      lambda mm: mm.group(1) + img_url + mm.group(2), text, count=1)
        if 'property="og:image:width"' not in text:
            text = text.replace(
                f'<meta property="og:image" content="{img_url}">',
                f'<meta property="og:image" content="{img_url}">\n'
                f'<meta property="og:image:width" content="{width}">\n'
                f'<meta property="og:image:height" content="{height}">\n'
                f'<meta property="og:image:type" content="image/webp">', count=1)
        w.text(page, text, f"columns/{p['slug']}.html (대표 이미지 메타)")


# ---------------------------------------------------------------------------
# 4) sitemap · image-sitemap · rss
# ---------------------------------------------------------------------------
def sitemap_rows(posts: list[dict]) -> list[tuple[str, str, str, str]]:
    rows = [
        (SITE, LAST_CONTENT_UPDATE, "weekly", "1.0"),
        (SITE + "columns.html", LAST_CONTENT_UPDATE, "daily", "0.9"),
        (SITE + "privacy.html", LAST_CONTENT_UPDATE, "yearly", "0.3"),
    ]
    for s in SERVICES:
        rows.append((s["url"], LAST_CONTENT_UPDATE, "monthly", "0.9"))
    for p in posts:
        rows.append((SITE + f"columns/{p['slug']}.html", p["date"], "monthly", "0.8"))
    return rows


def xml_escape(s: str) -> str:
    return html.escape(s, quote=True)


def build_sitemap(w: Writer, posts: list[dict]) -> None:
    parts = []
    for loc, last, freq, prio in sitemap_rows(posts):
        imgs = []
        if loc == SITE:
            imgs = [(SITE + f, c) for f, c in HOME_IMAGES]
            imgs += [(SITE + s["image"], s["caption"]) for s in SERVICES]
        else:
            for s in SERVICES:
                if s["url"] == loc:
                    imgs = [(SITE + s["image"], s["caption"])]
                    imgs += [(SITE + d, f"{s['name']} 상세 이미지 {i}")
                             for i, d in enumerate(s["details"], 1)]
            for p in posts:
                if SITE + f"columns/{p['slug']}.html" == loc:
                    imgs = [(SITE + column_image(p), p.get("image_alt") or p["title"])]
        img_xml = "".join(
            f"\n    <image:image>\n      <image:loc>{xml_escape(u)}</image:loc>"
            f"\n      <image:title>{xml_escape(c)}</image:title>\n    </image:image>"
            for u, c in imgs)
        parts.append(
            f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{last}</lastmod>"
            f"\n    <changefreq>{freq}</changefreq>\n    <priority>{prio}</priority>{img_xml}\n  </url>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
           '        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
           + "\n".join(parts) + "\n</urlset>\n")
    w.text(ROOT / "sitemap.xml", xml, "sitemap.xml")


def build_image_sitemap(w: Writer, posts: list[dict]) -> None:
    entries = [(SITE, HOME_IMAGES[0][0], HOME_IMAGES[0][1])]
    entries += [(SITE, f, c) for f, c in HOME_IMAGES[1:]]
    entries += [(SITE, s["image"], s["caption"]) for s in SERVICES]
    for s in SERVICES:
        for i, d in enumerate(s["details"], 1):
            entries.append((s["url"], d, f"{s['name']} 상세 이미지 {i}"))
    for p in posts:
        entries.append((SITE + f"columns/{p['slug']}.html", column_image(p),
                        p.get("image_alt") or p["title"]))
    entries.append((SITE, "assets/jumpad-intro-poster.jpg", "점프애드 15초 소개 영상 썸네일"))
    entries.append((SITE, "logo-512.png", "점프애드 로고"))

    rows: dict[str, list[tuple[str, str]]] = {}
    for page_url, img, caption in entries:
        rows.setdefault(page_url, []).append((img, caption))
    body = []
    for page_url, imgs in rows.items():
        img_xml = "".join(
            f"\n    <image:image>\n      <image:loc>{SITE + i}</image:loc>"
            f"\n      <image:title>{xml_escape(c)}</image:title>\n    </image:image>"
            for i, c in imgs)
        body.append(f"  <url>\n    <loc>{page_url}</loc>{img_xml}\n  </url>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
           '        xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
           + "\n".join(body) + "\n</urlset>\n")
    w.text(ROOT / "image-sitemap.xml", xml, "image-sitemap.xml")


def build_rss(w: Writer, posts: list[dict]) -> None:
    def rfc822(date: str) -> str:
        d = dt.datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=dt.timezone(dt.timedelta(hours=9)))
        return d.strftime("%a, %d %b %Y %H:%M:%S +0900")

    items = []
    for p in posts:
        link = SITE + f"columns/{p['slug']}.html"
        items.append(f"""    <item>
      <title>{xml_escape(p['title'])}</title>
      <link>{link}</link>
      <guid isPermaLink="true">{link}</guid>
      <pubDate>{rfc822(p['date'])}</pubDate>
      <category>{xml_escape(p['primary'])}</category>
      <description>{xml_escape(p['summary'])}</description>
    </item>""")
    rss = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>점프애드 칼럼 — 플레이스·쇼핑몰·언론홍보 실무 노트</title>
    <link>{SITE}columns.html</link>
    <atom:link href="{SITE}rss.xml" rel="self" type="application/rss+xml"/>
    <description>플레이스, 쇼핑몰(스마트스토어·쿠팡·오늘의집·에이블리) 리뷰, 언론홍보, 맘카페 바이럴까지. 현장에서 직접 확인한 온라인 마케팅 실무를 점프애드가 매일 한 편씩 정리합니다.</description>
    <language>ko</language>
    <lastBuildDate>{rfc822(posts[0]['date'] if posts else LAST_CONTENT_UPDATE)}</lastBuildDate>
    <generator>build_seo.py</generator>
{chr(10).join(items)}
  </channel>
</rss>
"""
    w.text(ROOT / "rss.xml", rss, "rss.xml")


# ---------------------------------------------------------------------------
# 5) robots.txt · 404 · llms.txt
# ---------------------------------------------------------------------------
def build_robots(w: Writer) -> None:
    robots = f"""# 점프애드 (jumpad.kr) — 검색로봇 정책
# 공개 페이지는 모두 수집을 허용하고, 접수 완료 화면만 제외합니다.

User-agent: *
Allow: /
Disallow: /sent.html

# ── 검색엔진 ───────────────────────────────────────────────
User-agent: Googlebot
Allow: /
Disallow: /sent.html

User-agent: Googlebot-Image
Allow: /

# 네이버 Yeti
User-agent: Yeti
Allow: /
Disallow: /sent.html

# Bing · IndexNow
User-agent: Bingbot
Allow: /
Disallow: /sent.html

# 다음 Daumoa
User-agent: Daumoa
Allow: /
Disallow: /sent.html

# ── AI 검색 · 생성형 엔진 ──────────────────────────────────
# ChatGPT 검색 (OpenAI)
User-agent: OAI-SearchBot
Allow: /

# OpenAI 크롤러
User-agent: GPTBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: anthropic-ai
Allow: /

User-agent: Claude-Web
Allow: /

User-agent: Google-Extended
Allow: /

User-agent: Applebot
Allow: /

User-agent: Applebot-Extended
Allow: /

User-agent: meta-externalagent
Allow: /

Sitemap: {SITE}sitemap.xml
Sitemap: {SITE}image-sitemap.xml
Sitemap: {SITE}rss.xml

# ── 사이트 소유 확인 ───────────────────────────────────────
# Daum 웹마스터도구 인증 코드 (임의로 삭제하지 마세요)
# https://jumpad.kr 등록분
#DaumWebMasterTool:aabda816e4c193f92d657e83cbbac61f3c57ebffe9975dc376cb92ffe00b83ae:1kNYC9tT1d+z9+cZN4i42A==
"""
    w.text(ROOT / "robots.txt", robots, "robots.txt")


def build_404(w: Writer) -> None:
    service_links = "\n".join(
        f'        <a href="/{s["path"]}">{s["short"]}</a>' for s in SERVICES)
    page = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>페이지를 찾을 수 없습니다 (404) | 점프애드</title>
<meta name="robots" content="noindex,nofollow">
<link rel="canonical" href="{SITE}">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="stylesheet" href="/assets/site-header.css?v=20261205b">
<style>
  :root{{ color-scheme:light; --navy:#0B1F3A; --blue:#1D6FE8; --line:#E4EAF3; --muted:#5A6B82; }}
  *{{ box-sizing:border-box; }}
  body{{ margin:0; min-height:100vh; display:flex; flex-direction:column;
    font-family:'SUIT','SUIT Variable',-apple-system,BlinkMacSystemFont,system-ui,sans-serif;
    background:radial-gradient(1200px 600px at 50% -10%, #EAF2FE 0%, #fff 60%); color:var(--navy); }}
  .page-body{{ flex:1; display:grid; place-items:center; padding:32px 20px; }}
  .wrap{{ width:100%; max-width:640px; text-align:center; }}
  .code{{ display:inline-block; font-size:13px; font-weight:800; letter-spacing:.14em;
    color:var(--blue); background:#EAF2FE; border-radius:999px; padding:8px 16px; }}
  h1{{ margin:18px 0 10px; font-size:clamp(26px,5vw,38px); line-height:1.3; letter-spacing:-.03em; }}
  p{{ margin:0 auto 26px; max-width:460px; color:var(--muted); line-height:1.7; font-size:15px; }}
  .cta{{ display:inline-flex; gap:10px; flex-wrap:wrap; justify-content:center; }}
  .btn{{ display:inline-flex; align-items:center; height:50px; padding:0 24px; border-radius:12px;
    background:var(--blue); color:#fff; font-weight:800; text-decoration:none; }}
  .btn.ghost{{ background:#fff; color:var(--navy); border:1px solid var(--line); }}
  nav{{ margin-top:30px; padding-top:24px; border-top:1px solid var(--line); }}
  nav b{{ display:block; font-size:12px; letter-spacing:.12em; color:var(--muted); margin-bottom:12px; }}
  nav a{{ display:inline-block; margin:4px 6px; padding:8px 14px; border-radius:999px;
    background:#F4F7FC; color:#20334D; font-size:13.5px; font-weight:700; text-decoration:none; }}
  nav a:hover{{ background:#EAF2FE; color:var(--blue); }}
</style>
<script src="/assets/site-header.js?v=20261205b" defer></script>
</head>
<body>
<header class="site-header" id="siteHeader">
  <div class="wrap header-inner">
    <a class="brand" href="/index.html" aria-label="점프애드 홈으로">
      <span class="logo-mark" aria-hidden="true">
        <svg viewBox="0 0 568 538">
          <path fill="#000" d="M70 368H156V538H0V448Z"/>
          <path fill="#000" d="M261 248H342V538H186V328Z"/>
          <path fill="#0037FD" d="M568 0V228H521V538H372V236L440 159H344Z"/>
        </svg>
      </span>
      <span class="brand-txt"><strong>점프애드</strong><em>JUMPAD</em></span>
    </a>

    <nav class="nav" id="deskNav" aria-label="주요 메뉴">
      <a href="/index.html#services">상품</a>
      <a href="/columns.html">칼럼</a>
      <a href="/index.html#contact">문의하기</a>
    </nav>

    <div class="header-actions">
      <a class="btn btn-primary btn-sm header-call" href="tel:01098567234">
        <svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="M6.2 3.5h3l1.9 4.7-2.2 1.1a11.4 11.4 0 0 0 5.3 5.3l1.1-2.2 4.7 1.9v3a2 2 0 0 1-2.1 2A16.3 16.3 0 0 1 4.2 5.6a2 2 0 0 1 2-2.1Z"/></svg>010-9856-7234
      </a>
      <button class="menu-btn" id="menuBtn" type="button" aria-label="메뉴 열기" aria-expanded="false" aria-controls="mobileNav">
        <i></i><i></i><i></i>
      </button>
    </div>
  </div>

  <div class="mobile-nav" id="mobileNav">
    <a href="/index.html#services">상품 <span>01</span></a>
    <a href="/columns.html">칼럼 <span>02</span></a>
    <a href="/index.html#contact">문의하기 <span>03</span></a>
    <a class="btn btn-primary btn-block" href="/index.html#contact">무료 상담 신청하기</a>
  </div>
</header>

  <div class="page-body">
  <main class="wrap">
    <span class="code">404 · NOT FOUND</span>
    <h1>찾으시는 페이지가 없습니다</h1>
    <p>주소가 바뀌었거나 삭제된 페이지입니다. 아래에서 원하시는 페이지로 바로 이동하세요.
       궁금한 점은 전화 <a href="tel:01098567234">010-9856-7234</a> 또는 카카오톡으로 문의해 주세요.</p>
    <div class="cta">
      <a class="btn" href="/">홈으로 이동</a>
      <a class="btn ghost" href="/columns.html">칼럼 보기</a>
      <a class="btn ghost" href="/#contact">상담 문의</a>
    </div>
    <nav aria-label="상품 바로가기">
      <b>상품 바로가기</b>
{service_links}
    </nav>
  </main>
  </div>
</body>
</html>
"""
    w.text(ROOT / "404.html", page, "404.html")


def build_llms(w: Writer, posts: list[dict]) -> None:
    lines = [
        f"# {SITE_NAME} (JumpAd)",
        "",
        f"> 점프애드는 {ORG['legalName']}이 운영하는 온라인 마케팅 대행사입니다. "
        "네이버 플레이스, 스마트스토어·쿠팡·에이블리·오늘의집 쇼핑몰, 리뷰, 언론홍보, 블로그, "
        "카페 바이럴, 당근, 숏폼 영상 제작, 웹사이트 제작까지 9개 채널을 한 팀이 운영합니다.",
        "",
        "## 회사 정보",
        f"- 상호: {ORG['name']} / 사업자명: {ORG['legalName']} / 영문: {ORG['alternateName']}",
        f"- 대표자: 이정목",
        f"- 사업자등록번호: {ORG['taxID']}",
        "- 통신판매업신고번호: 제2026-서울서초-2319호",
        f"- 주소: {ORG['locality']} {ORG['street']}",
        f"- 전화: {ORG['telephone']}",
        f"- 이메일: {ORG['email']}",
        "- 카카오톡 오픈채팅: https://open.kakao.com/o/ssTyF4Ti",
        "- 운영시간: 월~금 09:30–18:30 (토·일·공휴일 휴무)",
        f"- 설립: {ORG['foundingDate']}",
        f"- 규모: {ORG['slogan']}",
        "",
        "## 상품(서비스) 9개",
    ]
    for s in SERVICES:
        price = s["price"]["note"] + f" ({int(s['price']['min']):,}원~)" if s.get("price") else "상담 후 견적"
        lines.append(f"- [{s['name']}]({s['url']}): {s['description']} — 비용: {price}")
    lines += [
        "",
        "## 주요 페이지",
        f"- 홈: {SITE}",
        f"- 상품 전체: {SITE}#services",
        f"- 무료 진단·견적: {SITE}#diagnosis",
        f"- 상담 문의: {SITE}#contact",
        f"- 칼럼 목록: {SITE}columns.html",
        f"- 칼럼 RSS: {SITE}rss.xml",
        f"- 사이트맵: {SITE}sitemap.xml",
        f"- 전체 상세 컨텍스트(AI용): {SITE}llms-full.txt",
        "",
        "## 칼럼 (최신순)",
    ]
    for p in posts:
        lines.append(f"- [{p['title']}]({SITE}columns/{p['slug']}.html) — {p['date']} · {p['summary']}")
    faq_items = parse_home_faq()
    if faq_items:
        lines += ["", "## 자주 묻는 질문"]
        for q in faq_items:
            lines.append(f"- Q. {q['name']}  ")
            lines.append(f"  A. {q['acceptedAnswer']['text']}")
    lines += [
        "",
        "## 참고",
        "- 상담·견적은 무료이며, 계약을 강요하지 않습니다.",
        "- 언론홍보와 영상 제작은 건별로 진행하며, 채널별 맞춤 범위는 상담으로 조정합니다.",
        "- 광고비는 대행비와 별도로 집행됩니다.",
        "- 모든 과정은 온라인으로 진행되어 전국 어디서나 가능합니다.",
        "",
        f"최종 갱신: {LAST_CONTENT_UPDATE}",
        "",
    ]
    w.text(ROOT / "llms.txt", "\n".join(lines), "llms.txt")

    # AI 검색·생성형 엔진(ChatGPT, Claude, Gemini, Perplexity)용 상세 컨텍스트 llms-full.txt
    full_lines = list(lines[:-2]) + [
        "",
        "---",
        "",
        "## 서비스별 상세 안내 (AI 검색 인용용 요약)",
    ]
    for s in SERVICES:
        price = s["price"]["note"] + f" ({int(s['price']['min']):,}원~)" if s.get("price") else "상담 후 맞춤 견적"
        svc_html = read(ROOT / "services" / f"{s['slug']}.html")
        # 주요 본문 문단·리스트 추출
        paras = re.findall(r"<(?:p|li|h2|h3)[^>]*>(.*?)</(?:p|li|h2|h3)>", svc_html, re.S)
        cleaned = []
        for x in paras:
            t = html.unescape(re.sub(r"<[^>]+>", " ", x))
            t = re.sub(r"\s+", " ", t).strip()
            if len(t) > 12 and t not in cleaned:
                cleaned.append(t)
        full_lines.append("")
        full_lines.append(f"### {s['name']} ({s['url']})")
        full_lines.append(f"- 핵심 설명: {s['description']}")
        full_lines.append(f"- 비용 기준: {price}")
        if cleaned:
            full_lines.append("- 주요 내용: " + " / ".join(cleaned[:12]))
    full_lines += ["", "---", "", "## 최신 칼럼 전문 요약"]
    for p in posts:
        col_html = read(ROOT / "columns" / f"{p['slug']}.html")
        m_art = re.search(r'<div class="article">(.*?)</div>\s*<div class="col-cta', col_html, re.S)
        body_txt = ""
        if m_art:
            body_txt = html.unescape(re.sub(r"<[^>]+>", " ", m_art.group(1)))
            body_txt = re.sub(r"\s+", " ", body_txt).strip()[:1200]
        full_lines.append("")
        full_lines.append(f"### {p['title']} ({SITE}columns/{p['slug']}.html)")
        full_lines.append(f"- 발행일: {p['date']} | 카테고리: {p['primary']}")
        full_lines.append(f"- 요약: {p['summary']}")
        if body_txt:
            full_lines.append(f"- 본문 발췌: {body_txt}")
    full_lines += ["", f"최종 갱신: {LAST_CONTENT_UPDATE}", ""]
    w.text(ROOT / "llms-full.txt", "\n".join(full_lines), "llms-full.txt")


# ---------------------------------------------------------------------------
# 6) IndexNow
# ---------------------------------------------------------------------------
def build_indexnow_key(w: Writer) -> None:
    w.text(ROOT / f"{INDEXNOW_KEY}.txt", INDEXNOW_KEY, f"{INDEXNOW_KEY}.txt")


def ping_indexnow(urls: list[str]) -> None:
    payload = json.dumps({
        "host": "jumpad.kr",
        "key": INDEXNOW_KEY,
        "keyLocation": f"{SITE}{INDEXNOW_KEY}.txt",
        "urlList": urls,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow", data=payload,
        headers={"Content-Type": "application/json; charset=utf-8",
                 "User-Agent": "JumpAd-SEO/1.0"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f"  IndexNow → HTTP {resp.status}")
    except urllib.error.HTTPError as e:
        print(f"  IndexNow → HTTP {e.code} {e.reason}")
    except Exception as e:  # noqa: BLE001
        print(f"  IndexNow 실패: {e}")


# ---------------------------------------------------------------------------
# 7) 검증
# ---------------------------------------------------------------------------
def validate() -> list[str]:
    problems: list[str] = []

    def parse_jsonld(path: pathlib.Path) -> None:
        text = read(path)
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
        if not blocks:
            problems.append(f"{path.relative_to(ROOT)}: JSON-LD 없음")
        for b in blocks:
            try:
                json.loads(b)
            except json.JSONDecodeError as e:
                problems.append(f"{path.relative_to(ROOT)}: JSON-LD 파싱 실패 ({e})")

    indexable = [p for p in public_pages() if p.name != "sent.html"]
    for page in indexable:
        text = read(page)
        rel = page.relative_to(ROOT)
        parse_jsonld(page)
        # 네이버 서치어드바이저 "description 80자 초과" 경고 방지 — 검색 결과에 쓰이는 설명은 80자 이내
        for label, pat in (
            ("meta description", r'<meta name="description" content="([^"]*)"'),
            ("og:description", r'<meta property="og:description" content="([^"]*)"'),
            ("twitter:description", r'<meta name="twitter:description" content="([^"]*)"'),
        ):
            found = re.search(pat, text, re.I)
            if not found:
                continue
            value = html.unescape(found.group(1)).strip()
            if len(value) > DESC_MAX_CHARS:
                problems.append(
                    f"{rel}: {label} {len(value)}자 — {DESC_MAX_CHARS}자 초과 (앞부분: {value[:30]}…)")
        for tag, pat in (
            ("<title>", r"<title>[^<]+</title>"),
            ("meta description", r'<meta name="description" content="[^"]+"'),
            ("canonical", r'<link rel="canonical" href="https://jumpad\.kr/'),
            ("og:title", r'property="og:title"'),
            ("og:description", r'property="og:description"'),
            ("og:image", r'property="og:image"'),
            ("og:url", r'property="og:url"'),
            ("twitter:card", r'name="twitter:card"'),
            ("twitter:title", r'name="twitter:title"'),
            ("twitter:description", r'name="twitter:description"'),
            ("twitter:image", r'name="twitter:image"'),
            ("lang=ko", r'<html[^>]+lang="ko"'),
            ("charset", r'<meta charset="utf-8">'),
            ("favicon.ico", r'rel="icon" href="[^"]*favicon\.ico"'),
            ("apple-touch-size", r'rel="apple-touch-icon"'),
            ("manifest", r'rel="manifest"'),
        ):
            if not re.search(pat, text, re.I):
                problems.append(f"{rel}: {tag} 누락")
        # H1 은 정확히 1개
        h1 = len(re.findall(r"<h1[\s>]", text))
        if h1 != 1:
            problems.append(f"{rel}: H1 {h1}개")
        # 이미지 alt
        for img in re.findall(r"<img\b[^>]*>", text):
            if "alt=" not in img and "alt=" not in img.lower():
                problems.append(f"{rel}: alt 없는 img — {img[:60]}")
        # 아이콘 링크가 pages/small 중복 정의되지 않았는지
        if text.count('rel="manifest"') != 1:
            problems.append(f"{rel}: manifest 링크 {text.count('rel=\"manifest\"')}개")

    for name in ("sitemap.xml", "image-sitemap.xml", "rss.xml"):
        try:
            import xml.etree.ElementTree as ET
            ET.parse(ROOT / name)
        except FileNotFoundError:
            problems.append(f"{name} 없음")
        except ET.ParseError as e:
            problems.append(f"{name}: XML 파싱 실패 ({e})")

    sm = read(ROOT / "sitemap.xml") if (ROOT / "sitemap.xml").exists() else ""
    if "sent.html" in sm:
        problems.append("sitemap.xml 에 sent.html 포함")

    # 페이지 메타·구조화 데이터가 SERVICES 표와 어긋나지 않는지 (상품 추가·수정 시 자동 점검)
    locs = set(re.findall(r"<loc>([^<]+)</loc>", sm))
    expected = {r[0] for r in sitemap_rows(load_posts())}
    for missing in sorted(expected - locs):
        problems.append(f"sitemap.xml 누락: {missing}")
    for s in SERVICES:
        text = read(ROOT / s["path"])
        if f'property="og:image" content="{SITE}{s["image"]}"' not in text:
            problems.append(f"{s['path']}: og:image 가 {s['image']} 가 아님")
        if f'<link rel="canonical" href="{s["url"]}">' not in text:
            problems.append(f"{s['path']}: canonical 불일치")
        if s["name"] not in text:
            problems.append(f"{s['path']}: 상품명 '{s['name']}' 누락")

    # 칼럼 대표 이미지(.webp): 파일·용량·치수·alt·og/twitter/JSON-LD 연결까지
    for p in load_posts():
        rel = column_image(p)
        page = ROOT / "columns" / f"{p['slug']}.html"
        text = read(page)
        img_url = SITE + rel
        w0 = int(p.get("image_w") or 1200)
        h0 = int(p.get("image_h") or 675)
        path = ROOT / rel
        if not path.exists():
            problems.append(f"columns/{p['slug']}.html: 대표 이미지 없음 — {rel}")
        else:
            if path.suffix.lower() != ".webp":
                problems.append(f"{rel}: webp 가 아님")
            if path.stat().st_size > 80 * 1024:
                problems.append(f"{rel}: {path.stat().st_size / 1024:.0f}KB — 80KB 초과")
            with Image.open(path) as im:
                if im.size != (w0, h0):
                    problems.append(
                        f"{rel}: 실제 {im.size[0]}×{im.size[1]} / posts.json {w0}×{h0}")
        if f'property="og:image" content="{img_url}"' not in text:
            problems.append(f"columns/{p['slug']}.html: og:image 가 {rel} 가 아님")
        if f'name="twitter:image" content="{img_url}"' not in text:
            problems.append(f"columns/{p['slug']}.html: twitter:image 가 {rel} 가 아님")
        m = re.search(r'<figure class="c-fig">\s*<img[^>]*src="\.\./' + re.escape(rel) + r'"[^>]*>', text)
        if not m:
            problems.append(f"columns/{p['slug']}.html: 본문 상단 대표 이미지(figure) 없음")
        elif "alt=" not in m.group(0):
            problems.append(f"columns/{p['slug']}.html: 대표 이미지 alt 누락")
        mj = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
        if mj:
            try:
                data = json.loads(mj.group(1))
                for node in data.get("@graph", []):
                    if node.get("@type") in ("Article", "BlogPosting"):
                        img = node.get("image")
                        got = img.get("url") if isinstance(img, dict) else img
                        if got != img_url:
                            problems.append(
                                f"columns/{p['slug']}.html: JSON-LD image 가 {rel} 가 아님")
            except json.JSONDecodeError as e:
                problems.append(f"columns/{p['slug']}.html: JSON-LD 파싱 실패 ({e})")

    sent = read(ROOT / "sent.html")
    if not re.search(r'name="robots" content="noindex', sent):
        problems.append("sent.html: noindex 누락")
    if "None" in read(ROOT / "site.webmanifest") if (ROOT / "site.webmanifest").exists() else False:
        problems.append("site.webmanifest 값 누락")

    # 화면 텍스트와 FAQPage 일치 확인
    idx = read(ROOT / "index.html")
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', idx, re.S)
    if m:
        data = json.loads(m.group(1))
        for node in data.get("@graph", []):
            if node.get("@type") == "FAQPage":
                for q in node["mainEntity"]:
                    if q["name"] not in idx:
                        problems.append(f"FAQPage 질문이 화면에 없음: {q['name'][:30]}")
    return problems


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def sync_service_pages(w: Writer, posts: list[dict]) -> None:
    """상세페이지에 HTML 텍스트 단가·FAQ 및 관련 칼럼 내부 링크를 자동 반영한다."""
    SEO_START = "<!-- SEO-TEXT:START -->"
    SEO_END = "<!-- SEO-TEXT:END -->"
    for s in SERVICES:
        page = ROOT / s["path"]
        text = read(page)
        text = text.replace("서울특별시 서초구 방배천로2안길 27, 3층(방배동, 현성)", "서울특별시 서초구 방배천로2안길 27, 3층(방배동)")
        price_txt = html.escape(s["price"]["note"]) if s.get("price") else "업종·목표·진행 범위에 따라 맞춤 견적을 안내하며, 부가세는 별도입니다. 30초 무료 진단을 남기시면 바로 안내해 드립니다."
        rel_posts = [p for p in posts if s["short"] in p.get("primary", "") or s["short"] in " ".join(p.get("cats", []))]
        for p in posts:
            if p not in rel_posts and len(rel_posts) < 3:
                rel_posts.append(p)
        rel_posts = rel_posts[:3]
        col_links = "".join(
            f'<li style="margin:6px 0;"><a href="../columns/{html.escape(p["slug"])}.html" style="color:#1D6FE8;font-weight:700;text-decoration:none;">{html.escape(p["title"])} →</a></li>'
            for p in rel_posts
        )
        block = f"""{SEO_START}
  <section style="padding:36px 0 12px;border-top:1px solid #E4EAF3;background:#F8FAFD;">
    <div class="wrap" style="max-width:860px;">
      <div style="background:#fff;border:1px solid #E4EAF3;border-radius:16px;padding:24px;margin-bottom:18px;">
        <h2 style="font-size:18px;font-weight:800;color:#0B1F3A;margin:0 0 10px;">{html.escape(s['name'])} 비용 및 진행 안내</h2>
        <p style="font-size:14.5px;line-height:1.7;color:#2A394D;margin:0 0 8px;">{html.escape(s['description'])}</p>
        <p style="font-size:14px;font-weight:700;color:#1558BE;margin:0;">비용 기준: {price_txt}</p>
      </div>
      <div style="background:#fff;border:1px solid #E4EAF3;border-radius:16px;padding:24px;margin-bottom:18px;">
        <h2 style="font-size:18px;font-weight:800;color:#0B1F3A;margin:0 0 12px;">자주 묻는 질문</h2>
        <dl style="margin:0;display:grid;gap:12px;">
          <div>
            <dt style="font-size:14.5px;font-weight:800;color:#0B1F3A;">Q. {html.escape(s['name'])} 비용은 얼마인가요?</dt>
            <dd style="margin:4px 0 0;font-size:14px;line-height:1.65;color:#47586E;">{price_txt}</dd>
          </div>
          <div>
            <dt style="font-size:14.5px;font-weight:800;color:#0B1F3A;">Q. {html.escape(s['name'])} 진행 시 어떤 점이 포함되나요?</dt>
            <dd style="margin:4px 0 0;font-size:14px;line-height:1.65;color:#47586E;">{html.escape(s['description'])}</dd>
          </div>
          <div>
            <dt style="font-size:14.5px;font-weight:800;color:#0B1F3A;">Q. 지방 매장이나 소규모 브랜드도 진행 가능한가요?</dt>
            <dd style="margin:4px 0 0;font-size:14px;line-height:1.65;color:#47586E;">모든 기획·운영·상담 과정이 온라인으로 진행되므로 전국 어디서나 진행할 수 있습니다.</dd>
          </div>
        </dl>
      </div>
      <div style="background:#fff;border:1px solid #E4EAF3;border-radius:16px;padding:22px 24px;">
        <h2 style="font-size:17px;font-weight:800;color:#0B1F3A;margin:0 0 10px;">함께 읽으면 좋은 점프애드 칼럼</h2>
        <ul style="margin:0;padding-left:18px;font-size:14px;">{col_links}</ul>
      </div>
    </div>
  </section>
  {SEO_END}"""
        pat = re.compile(re.escape(SEO_START) + r".*?" + re.escape(SEO_END), re.S)
        if pat.search(text):
            new = pat.sub(lambda _m: block, text, count=1)
        elif '<section class="pd-foot">' in text:
            new = text.replace('<section class="pd-foot">', block + '\n\n  <section class="pd-foot">', 1)
        else:
            new = text
        w.text(page, new, s["path"])


def build(check: bool = False) -> list[str]:
    w = Writer(check)
    posts = load_posts()

    print("아이콘 · 매니페스트")
    build_icons(w)
    print("head 아이콘 링크")
    sync_head(w)
    print("상세페이지 SEO 텍스트 · 내부링크")
    sync_service_pages(w, posts)
    print("구조화 데이터")
    build_index_jsonld(w)
    build_service_jsonld(w)
    build_column_media(w, posts)
    print("사이트맵 · RSS")
    build_sitemap(w, posts)
    build_image_sitemap(w, posts)
    build_rss(w, posts)
    print("robots · 404 · llms.txt")
    build_robots(w)
    build_404(w)
    build_llms(w, posts)
    print("IndexNow 키")
    build_indexnow_key(w)

    problems = list(w.errors)
    if check:
        if w.changed:
            problems.append("--check: 갱신이 필요한 파일 — " + ", ".join(sorted(set(w.changed))))
    problems += validate()
    return problems


def main() -> None:
    ap = argparse.ArgumentParser(description="점프애드 SEO 산출물 생성·검증")
    ap.add_argument("--check", action="store_true", help="쓰지 않고 검사만")
    ap.add_argument("--indexnow", action="store_true", help="생성 후 IndexNow 통보")
    args = ap.parse_args()

    problems = build(check=args.check)
    if problems:
        print("\n문제:")
        for p in problems:
            print("  ✗", p)
        sys.exit(1)
    else:
        print("\n검증 통과: HTML 메타·JSON-LD·사이트맵·RSS·아이콘 모두 정상")

    if args.indexnow:
        urls = [r[0] for r in sitemap_rows(load_posts())]
        print(f"\nIndexNow 통보 {len(urls)}개 URL")
        ping_indexnow(urls)


if __name__ == "__main__":
    main()
