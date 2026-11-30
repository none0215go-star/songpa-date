"""송파 인기 랭킹: 네이버 방문자 리뷰 수를 매주 기록하고, 지난주 대비 증가량 TOP 5를 뽑음

사용법:
  python3 tools/trending.py seed        # 송파 카페·식당 목록 늘리기 (블로그·검색에서 매장 수집)
  python3 tools/trending.py snapshot    # 모든 매장의 리뷰 수를 오늘 날짜로 기록
  python3 tools/trending.py rank        # 지난 기록(6~8일 전) 대비 증가 TOP 5 → data/trending/날짜.md
  python3 tools/trending.py weekly      # seed + snapshot + rank 한 번에 (GitHub Actions용)

데이터:
  data/places.json             매장 목록 {placeId: {name, kind(cafe/food), category, address, road, instagram}}
  data/snapshots/날짜.json      {placeId: {"v": 방문자리뷰수, "s": 평점, "b": 블로그리뷰수}}
"""
import datetime as dt, html, json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SNAP = DATA / "snapshots"
PLACES = DATA / "places.json"
KST = dt.timezone(dt.timedelta(hours=9))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"
UA_M = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"
AREA = "송파구"
CAFE_WORDS = ("카페", "디저트", "베이커리", "제과", "커피", "케이크", "도넛", "빙수", "차,")
SEED_QUERIES = [
    "송파 카페", "잠실 카페", "송리단길 카페", "석촌호수 카페", "방이동 카페", "문정동 카페", "가락동 카페", "위례 카페",
    "송파 맛집", "잠실 맛집", "송리단길 맛집", "방이동 맛집", "석촌 맛집", "문정동 맛집", "가락동 맛집", "잠실새내 맛집",
    "송파 베이커리", "잠실 빵집", "송파 데이트", "잠실 술집", "송리단길 와인바", "방이동 이자카야",
]


def load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def save(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def get(url, ua=UA, **params):
    """curl로 요청 (네이버는 짧은 시간 많은 요청을 429로 막음 → 간격 두고 재시도)"""
    import subprocess, urllib.parse
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    for wait in (0, 20, 60):
        time.sleep(wait)
        r = subprocess.run(["curl", "-s", "-L", "-m", "25", "-A", ua, "-w", "\n%{http_code}", url], capture_output=True)
        body, _, code = r.stdout.rpartition(b"\n")
        if code != b"429":
            return body.decode("utf-8", "replace")
    return ""


def place_info(pid):
    """네이버 플레이스 페이지에서 매장 정보 + 리뷰 수"""
    try:
        time.sleep(1.2)  # 매장 페이지는 천천히
        t = get(f"https://pcmap.place.naver.com/place/{pid}/home")
    except Exception:
        return None
    m = re.search(r'"PlaceDetailBase:%s":(\{.*?"visitorReviewsTotal":[^,]+,"visitorReviewsScore":[^,]+,"cafeBlogReviewsTotal":[^,]+)' % pid, t)
    if not m:
        return None
    blob = m.group(1)

    def g(key, num=False):
        mm = re.search(r'"%s":(null|"((?:[^"\\]|\\.)*)"|[0-9.]+)' % key, blob)
        if not mm or mm.group(1) == "null":
            return None
        if mm.group(2) is not None:
            return json.loads('"' + mm.group(2) + '"')
        return float(mm.group(1)) if num else mm.group(1)

    ig = re.search(r"instagram\.com/([A-Za-z0-9_.]+)", t)
    return {
        "name": g("name"), "category": g("category") or "", "address": g("roadAddress") or "",
        "road": g("road") or "", "instagram": ig.group(1) if ig and ig.group(1) not in ("p", "reel", "explore", "share", "stories", "accounts") else "",
        "v": int(g("visitorReviewsTotal", True) or 0), "s": g("visitorReviewsScore", True), "b": int(g("cafeBlogReviewsTotal", True) or 0),
    }


def kind_of(category):
    return "cafe" if any(w in category for w in CAFE_WORDS) else "food"


def discover_ids():
    """블로그 최신글·통합검색에 등장한 플레이스 ID 수집"""
    ids = set()
    for q in SEED_QUERIES:
        for where in ("blog", "nexearch"):
            try:
                t = get("https://search.naver.com/search.naver", where=where, query=q, **({"nso": "so:dd,p:1m"} if where == "blog" else {}))
            except Exception:
                continue
            ids |= set(re.findall(r"place(?:Id)?[/=\"':]+(\d{6,11})", t))
            if where == "blog":  # 블로그 글 본문의 지도 첨부에서 ID 추출
                for bid, no in list(set(re.findall(r"https://blog\.naver\.com/([\w-]+)/(\d+)", t)))[:15]:
                    try:
                        b = get(f"https://m.blog.naver.com/PostView.naver?blogId={bid}&logNo={no}", UA_M)
                        ids |= set(re.findall(r'"placeId"\s*:\s*"?(\d{6,11})', html.unescape(b)))
                    except Exception:
                        pass
            time.sleep(0.5)
    return ids


def seed():
    places = load(PLACES, {})
    new = [i for i in discover_ids() if i not in places]
    print(f"새로 발견한 ID {len(new)}개 확인 중...")
    with ThreadPoolExecutor(1) as ex:
        infos = list(ex.map(place_info, new))
    added = 0
    for pid, info in zip(new, infos):
        if not info or AREA not in info["address"]:
            continue
        cat = info["category"]
        if not any(w in cat for w in CAFE_WORDS + ("음식", "식당", "한식", "양식", "일식", "중식", "고기", "요리", "주점", "술집", "바", "이자카야",
                                                   "와인", "파스타", "피자", "버거", "브런치", "국수", "카레", "초밥", "돈가스", "분식", "족발", "치킨", "곱창", "해물", "베트남", "태국", "멕시코")):
            continue
        places[pid] = {k: info[k] for k in ("name", "category", "address", "road", "instagram")} | {"kind": kind_of(cat)}
        added += 1
    save(PLACES, places)
    print(f"매장 {added}곳 추가 → 총 {len(places)}곳")


def snapshot():
    places = load(PLACES, {})
    day = dt.datetime.now(KST).date().isoformat()
    with ThreadPoolExecutor(1) as ex:
        infos = list(ex.map(place_info, places))
    snap = {}
    for pid, info in zip(places, infos):
        if info:
            snap[pid] = {"v": info["v"], "s": info["s"], "b": info["b"]}
            places[pid].update({k: info[k] for k in ("name", "category", "address", "road", "instagram") if info[k]})
    save(SNAP / f"{day}.json", snap)
    save(PLACES, places)
    print(f"{day} 기록 완료: {len(snap)}/{len(places)}곳")


def rank(top=5):
    files = sorted(SNAP.glob("*.json"))
    if len(files) < 2:
        print("비교할 지난 기록이 아직 없어요 (최소 1주 뒤에 다시 실행)")
        return
    latest = files[-1]
    d1 = dt.date.fromisoformat(latest.stem)
    base = [f for f in files[:-1] if 6 <= (d1 - dt.date.fromisoformat(f.stem)).days <= 8] or files[:-1]
    base = base[-1]
    a, b = load(base, {}), load(latest, {})
    places = load(PLACES, {})
    rows = []
    for pid, now in b.items():
        if pid in a and pid in places:
            rows.append({"id": pid, **places[pid], "delta": now["v"] - a[pid]["v"], "total": now["v"], "score": now["s"]})
    out = [f"# 송파 리뷰 급상승 TOP {top} ({base.stem} → {latest.stem})", "",
           "기준: 네이버 방문자 리뷰 증가 수 (영수증 리뷰 = 실제 방문)", ""]
    for kind, label in (("cafe", "☕ 카페"), ("food", "🍽 식당·술집")):
        best = sorted((r for r in rows if r["kind"] == kind), key=lambda r: -r["delta"])[:top]
        out += [f"## {label}", "", "| 순위 | 매장 | 이번 주 리뷰 | 누적 | 평점 | 인스타 | 주소 |", "|---|---|---|---|---|---|---|"]
        out += [f"| {i} | {r['name']} | +{r['delta']} | {r['total']} | {r['score'] or '-'} | {'@' + r['instagram'] if r['instagram'] else '-'} | {r['address']} |"
                for i, r in enumerate(best, 1)]
        out.append("")
    p = DATA / "trending" / f"{latest.stem}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "weekly"
    if cmd in ("seed", "weekly"):
        seed()
    if cmd in ("snapshot", "weekly"):
        snapshot()
    if cmd in ("rank", "weekly"):
        rank()
