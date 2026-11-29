"""렌더링된 캐러셀을 인스타그램에 자동 게시 (Instagram 공식 Content Publishing API)

사용법:
  python3 tools/publish.py content/2026-11-w5            # 실제 게시
  python3 tools/publish.py content/2026-11-w5 --dry-run  # 요청만 출력
  python3 tools/publish.py --due                          # 승인됐고 시간이 된 콘텐츠 모두 게시 (GitHub Actions용)

조건:
  - 이미지가 인터넷에서 열리는 주소(https)여야 함 → PUBLIC_BASE_URL/content/<id>/out/slide01.jpg
    (이 저장소를 GitHub에 올리면 raw.githubusercontent.com 주소를 그대로 쓸 수 있음)
  - post.json 에 "approved": true 가 있어야 --due 에서 게시됨 (사람 검수 후 승인)
  - 음악은 API로 넣을 수 없음 → 게시 후 앱에서 '음악 추가'로 넣기 (게시 후 변경 가능)
"""
import datetime as dt, json, os, sys, time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
GRAPH = os.environ.get("GRAPH_BASE", "https://graph.instagram.com/v23.0")
IG_USER_ID = os.environ.get("IG_USER_ID", "")
TOKEN = os.environ.get("IG_ACCESS_TOKEN", "")
# 지정 안 하면 GitHub Actions의 저장소 이름으로 자동 생성 (공개 저장소 raw 주소)
PUBLIC_BASE_URL = (os.environ.get("PUBLIC_BASE_URL") or (
    f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/main" if os.environ.get("GITHUB_REPOSITORY") else ""
)).rstrip("/")
KST = dt.timezone(dt.timedelta(hours=9))


def call(method, path, dry, **params):
    if dry:
        print(f"[DRY_RUN] {method} {path}", {k: (v[:80] + '…' if isinstance(v, str) and len(v) > 80 else v) for k, v in params.items()})
        return {"id": f"dry_{path.split('/')[-1]}_{len(params)}", "status_code": "FINISHED"}
    r = requests.request(method, f"{GRAPH}/{path}", params=params if method == "GET" else None,
                         data=params if method == "POST" else None,
                         headers={"Authorization": f"Bearer {TOKEN}"}, timeout=60)
    if r.status_code >= 400:
        raise RuntimeError(f"{r.status_code} {r.text}")
    return r.json()


def wait_ready(cid, dry):
    for _ in range(30):
        st = call("GET", cid, dry, fields="status_code")
        if st.get("status_code") == "FINISHED":
            return
        if st.get("status_code") == "ERROR":
            raise RuntimeError(f"컨테이너 처리 실패: {cid}")
        time.sleep(5)
    raise TimeoutError(cid)


def publish(post_dir, dry=False):
    post_dir = Path(post_dir).resolve()
    rel = post_dir.relative_to(ROOT).as_posix()
    post = json.loads((post_dir / "post.json").read_text(encoding="utf-8"))
    slides = sorted((post_dir / "out").glob("slide*.jpg"))
    if not 2 <= len(slides) <= 20:
        raise SystemExit(f"캐러셀은 2~20장이어야 함 (현재 {len(slides)}장). 먼저 render.py 실행")
    if not PUBLIC_BASE_URL and not dry:
        raise SystemExit("PUBLIC_BASE_URL 환경변수가 필요해요")

    children = []
    for f in slides:
        url = f"{PUBLIC_BASE_URL}/{rel}/out/{f.name}"
        c = call("POST", f"{IG_USER_ID}/media", dry, image_url=url, is_carousel_item="true")
        children.append(c["id"])
    for c in children:
        wait_ready(c, dry)
    car = call("POST", f"{IG_USER_ID}/media", dry, media_type="CAROUSEL",
               children=",".join(children), caption=post["caption"])
    wait_ready(car["id"], dry)
    res = call("POST", f"{IG_USER_ID}/media_publish", dry, creation_id=car["id"])
    media_id = res["id"]
    print(f"게시 완료! media id = {media_id}")

    if not dry:
        # 자동 DM 서버가 이 게시물의 댓글에 어떤 DM을 보낼지 알 수 있게 기록
        mp_path = ROOT / "autodm" / "media_map.json"
        mp = json.loads(mp_path.read_text()) if mp_path.exists() else {}
        mp[media_id] = rel
        mp_path.write_text(json.dumps(mp, ensure_ascii=False, indent=1))
        (post_dir / "published.json").write_text(json.dumps(
            {"media_id": media_id, "published_at": dt.datetime.now(KST).isoformat()}, indent=1))
    return media_id


def due_posts():
    now = dt.datetime.now(KST)
    for pj in sorted((ROOT / "content").glob("*/post.json")):
        d = pj.parent
        post = json.loads(pj.read_text(encoding="utf-8"))
        if (d / "published.json").exists() or not post.get("approved"):
            continue
        at = post.get("publish_at")  # 예: "2026-12-04T19:00:00+09:00"
        if at and dt.datetime.fromisoformat(at) > now:
            continue
        yield d


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if "--due" in sys.argv:
        targets = list(due_posts())
        print(f"게시 대상 {len(targets)}개")
        for d in targets:
            publish(d, dry)
    else:
        publish(args[0] if args else "content/2026-11-w5", dry)
