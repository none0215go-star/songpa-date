"""댓글 키워드 → 자동 DM 서버 (Instagram 공식 API · Instagram 로그인 방식)

동작:
  1) 누군가 게시물에 댓글을 달면 Meta가 이 서버의 /webhook 으로 알려줌
  2) 댓글에 키워드('지도', '주차' 등)가 있으면
     - 댓글 단 사람에게 DM 발송 (Private Reply: 댓글 1개당 1번, 댓글 후 7일 이내만 가능)
     - 댓글에 "DM 보냈어요" 대댓글 달기
  3) 같은 댓글에는 두 번 보내지 않음 (sent.json 에 기록)

필요한 환경변수 (.env 참고):
  IG_USER_ID, IG_ACCESS_TOKEN, APP_SECRET, VERIFY_TOKEN
실행:
  pip install -r requirements.txt
  python3 autodm/app.py            # 기본 포트 8000
"""
import hashlib, hmac, json, os, random, re, threading
from pathlib import Path

import requests
from flask import Flask, abort, request

ROOT = Path(__file__).resolve().parent.parent
GRAPH = os.environ.get("GRAPH_BASE", "https://graph.instagram.com/v23.0")
IG_USER_ID = os.environ.get("IG_USER_ID", "")
TOKEN = os.environ.get("IG_ACCESS_TOKEN", "")
APP_SECRET = os.environ.get("APP_SECRET", "")
VERIFY_TOKEN = os.environ.get("VERIFY_TOKEN", "songpa-date-verify")
DRY_RUN = os.environ.get("DRY_RUN") == "1"  # 1이면 실제 발송 없이 로그만

MEDIA_MAP = ROOT / "autodm" / "media_map.json"  # {인스타 게시물 id: "content/2026-11-w5"} — publish.py가 자동 기록
SENT = ROOT / "autodm" / "sent.json"
_lock = threading.Lock()
app = Flask(__name__)


def _load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def post_for_media(media_id):
    """게시물 id로 어떤 콘텐츠의 DM을 보낼지 찾음. 모르면 가장 최근 콘텐츠."""
    mp = _load(MEDIA_MAP, {})
    rel = mp.get(media_id)
    if not rel:
        dirs = sorted(p for p in (ROOT / "content").iterdir() if (p / "post.json").exists())
        if not dirs:
            return None
        rel = dirs[-1]
    return json.loads((ROOT / rel / "post.json").read_text(encoding="utf-8"))


def norm(s):
    return re.sub(r"\s+", "", s or "").lower()


def matches(text, post):
    t = norm(text)
    keys = post.get("keyword_aliases") or [post.get("keyword", "")]
    return any(norm(k) and norm(k) in t for k in keys)


def ig_post(path, payload):
    if DRY_RUN:
        print("[DRY_RUN] POST", path, json.dumps(payload, ensure_ascii=False)[:200])
        return {"dry_run": True}
    r = requests.post(f"{GRAPH}/{path}", json=payload, headers={"Authorization": f"Bearer {TOKEN}"}, timeout=20)
    if r.status_code >= 400:
        print("API 오류", r.status_code, r.text)
    r.raise_for_status()
    return r.json()


def handle_comment(value):
    cid = value.get("id")
    text = value.get("text", "")
    frm = value.get("from", {}) or {}
    media_id = (value.get("media") or {}).get("id", "")
    if not cid or frm.get("id") == IG_USER_ID:  # 내 계정이 단 댓글(대댓글)은 무시
        return "skip:self"
    post = post_for_media(media_id)
    if not post or not matches(text, post):
        return "skip:nokeyword"
    with _lock:
        sent = _load(SENT, [])
        if cid in sent:
            return "skip:dup"
        sent.append(cid)
        SENT.write_text(json.dumps(sent[-5000:]), encoding="utf-8")
    # 1) DM (Private Reply)
    ig_post(f"{IG_USER_ID}/messages", {"recipient": {"comment_id": cid}, "message": {"text": post["dm"]["message"]}})
    # 2) 공개 대댓글
    reply = random.choice(post["dm"]["public_replies"])
    ig_post(f"{cid}/replies", {"message": f"@{frm.get('username', '')} {reply}".strip()})
    print(f"DM 발송 완료 → @{frm.get('username')} (comment {cid})")
    return "sent"


def valid_signature(raw):
    if not APP_SECRET:
        return True  # 로컬 테스트용
    sig = request.headers.get("X-Hub-Signature-256", "")
    expected = "sha256=" + hmac.new(APP_SECRET.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)


@app.get("/webhook")
def verify():
    # Meta 개발자 콘솔에서 웹훅 등록할 때 1번 호출됨
    if request.args.get("hub.mode") == "subscribe" and request.args.get("hub.verify_token") == VERIFY_TOKEN:
        return request.args.get("hub.challenge", "")
    abort(403)


@app.post("/webhook")
def receive():
    raw = request.get_data()
    if not valid_signature(raw):
        abort(401)
    data = request.get_json(force=True, silent=True) or {}
    results = []
    for entry in data.get("entry", []):
        for ch in entry.get("changes", []):
            if ch.get("field") == "comments":
                try:
                    results.append(handle_comment(ch.get("value", {})))
                except Exception as e:  # 실패해도 Meta에는 200을 돌려줘야 재시도 폭탄이 안 옴
                    print("처리 실패:", e)
                    results.append("error")
    return {"ok": True, "results": results}


@app.get("/")
def health():
    return "songpa.date autodm ok"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
