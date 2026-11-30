"""이번 주 신상 후보 수집: 네이버 블로그 최신글(1개월) → 매장별로 묶어서 점수화

사용법: python3 tools/collect.py [--area 송파구] [--out candidates]
결과:   candidates/YYYY-MM-DD.md (사람이 보고 고르는 리스트), .json (사진 URL 포함)

점수 기준
  + 블로그 글 수 (요즘 화제성)
  + '신상', '오픈', '새로 생긴' 언급 (신규성)
  + 네이버 플레이스 ID가 클수록 최근 등록 (신규성 보조 지표)
"""
import argparse, datetime as dt, html, json, re, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
UA_PC = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"
UA_M = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"
QUERIES = ["{a} 신상카페", "{a} 신상 베이커리", "{a} 새로 생긴 카페", "송리단길 신상", "잠실 신상카페", "석촌 신상 빵집", "{a} 오픈 카페"]
NEW_WORDS = ["신상", "오픈", "새로 생긴", "새로생긴", "그랜드 오픈", "가오픈"]
# 체인점·프랜차이즈는 신상 소개에서 제외 (필요하면 추가)
CHAINS = ["스타벅스", "투썸", "이디야", "메가커피", "메가MGC", "컴포즈", "빽다방", "할리스", "커피빈", "폴바셋", "파스쿠찌", "엔제리너스",
          "탐앤탐스", "더벤티", "매머드", "공차", "팀홀튼", "블루보틀", "콩카페", "파리바게뜨", "뚜레쥬르", "던킨", "크리스피", "배스킨", "설빙",
          "아티제", "카페게이트", "커피나무", "요거프레소", "요거브릭", "드롭탑", "감성커피", "텐퍼센트", "나이스투썸", "노티드", "런던베이글"]
SKIP_NAMES = ["송리단길", "석촌호수", "롯데월드몰", "방이동 먹자골목"]
CAFE_WORDS = ["카페", "커피", "베이커리", "빵", "디저트", "케이크", "라떼"]


def search(q):
    r = requests.get("https://search.naver.com/search.naver", headers={"User-Agent": UA_PC}, timeout=20,
                     params={"where": "blog", "query": q, "nso": "so:dd,p:1m"})
    return set(re.findall(r"https://blog\.naver\.com/([\w-]+)/(\d+)", r.text))


def fetch_post(key):
    bid, no = key
    try:
        t = requests.get(f"https://m.blog.naver.com/PostView.naver?blogId={bid}&logNo={no}",
                         headers={"User-Agent": UA_M}, timeout=20).text
    except Exception:
        return None
    m = re.search(r'<meta property="og:title" content="([^"]*)"', t)
    title = html.unescape(m.group(1)) if m else ""
    text = " ".join(re.sub("<[^>]+>", "", html.unescape(x)) for x in
                    re.findall(r'<p class="se-text-paragraph[^"]*"[^>]*>(.*?)</p>', t, re.S))
    places = []
    for mm in re.finditer(r"data-linkdata='(\{[^']*\"placeId\"[^']*\})'", t):
        try:
            j = json.loads(html.unescape(mm.group(1)))
            places.append({"id": str(j.get("placeId")), "name": j.get("name"), "address": j.get("address", "")})
        except Exception:
            pass
    imgs = [u.split("?")[0].replace("mblogthumb-phinf.pstatic.net", "postfiles.pstatic.net")
            for u in re.findall(r'data-lazy-src="(https://[^"]*pstatic\.net[^"]*)"', t)]
    return {"url": f"https://blog.naver.com/{bid}/{no}", "title": title, "text": re.sub(r"\s+", " ", text),
            "places": places, "imgs": imgs}


def place_instagram(pid):
    """네이버 플레이스 공식 정보에 등록된 인스타 계정 (없으면 빈 문자열)"""
    try:
        t = requests.get(f"https://pcmap.place.naver.com/place/{pid}/home", headers={"User-Agent": UA_PC}, timeout=20).text
    except Exception:
        return ""
    m = re.search(r"instagram\.com/([A-Za-z0-9_.]+)", t)
    return m.group(1) if m and m.group(1) not in ("p", "reel", "explore", "share", "stories", "accounts") else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", default="송파구")
    ap.add_argument("--out", default="candidates")
    ap.add_argument("--top", type=int, default=15)
    a = ap.parse_args()
    short = a.area.replace("구", "")

    keys = set()
    for q in QUERIES:
        keys |= search(q.format(a=short))
        time.sleep(1)
    print(f"블로그 글 {len(keys)}개 수집")
    with ThreadPoolExecutor(6) as ex:
        posts = [p for p in ex.map(fetch_post, keys) if p]

    shops = defaultdict(lambda: {"posts": [], "imgs": [], "new_hits": 0})
    for p in posts:
        blob = p["title"] + " " + p["text"][:3000]
        for pl in p["places"]:
            if a.area not in pl["address"] or (pl["name"] or "") in SKIP_NAMES or any(c in (pl["name"] or "") for c in CHAINS):
                continue
            if not any(w in (pl["name"] or "") + blob for w in CAFE_WORDS):
                continue
            s = shops[pl["id"]]
            s.update(id=pl["id"], name=pl["name"], address=pl["address"])
            s["posts"].append({"url": p["url"], "title": p["title"]})
            s["imgs"] += [{"src": i, "post": p["url"]} for i in p["imgs"][:15]]
            s["new_hits"] += sum(w in blob for w in NEW_WORDS)

    max_id = max((int(s["id"]) for s in shops.values()), default=1)
    for s in shops.values():
        s["score"] = round(len(s["posts"]) * 2 + min(s["new_hits"], 6) + 4 * int(s["id"]) / max_id, 2)
    ranked = sorted(shops.values(), key=lambda s: -s["score"])[: a.top]

    for s in ranked:
        s["instagram"] = place_instagram(s["id"])

    out = ROOT / a.out
    out.mkdir(exist_ok=True)
    day = dt.date.today().isoformat()
    (out / f"{day}.json").write_text(json.dumps(ranked, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [f"# {a.area} 신상 후보 ({day})", "", "| 순위 | 매장 | 인스타 | 주소 | 블로그 글 | 점수 | 네이버 지도 |", "|---|---|---|---|---|---|---|"]
    for i, s in enumerate(ranked, 1):
        lines.append(f"| {i} | {s['name']} | {'@' + s['instagram'] if s['instagram'] else '-'} | {s['address']} | {len(s['posts'])} | {s['score']} | https://map.naver.com/p/entry/place/{s['id']} |")
    lines += ["", "## 매장별 참고 글"]
    for s in ranked:
        lines.append(f"\n### {s['name']}")
        lines += [f"- [{p['title'][:60]}]({p['url']})" for p in s["posts"][:5]]
    (out / f"{day}.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"후보 {len(ranked)}곳 → {out}/{day}.md")


if __name__ == "__main__":
    main()
