"""post.json → 1080x1350 캐러셀 이미지 (PNG + 인스타 업로드용 JPEG)

사용법: python3 tools/render.py content/2026-11-w5
결과:   content/<id>/out/slide01.png ... , slide01.jpg ...
"""
import json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = (ROOT / "assets" / "fonts").as_uri()


def font_css():
    css = ""
    for w in (400, 500, 600, 700):
        css += f"@font-face{{font-family:Plex;font-weight:{w};src:url({FONTS}/ibm-plex-sans-kr-korean-{w}-normal.woff2)}}"
        css += f"@font-face{{font-family:PlexL;font-weight:{w};src:url({FONTS}/ibm-plex-sans-kr-latin-{w}-normal.woff2)}}"
    css += f"@font-face{{font-family:GB;font-weight:700;src:url({FONTS}/gowun-batang-korean-700-normal.woff2)}}"
    css += f"@font-face{{font-family:GBL;font-weight:700;src:url({FONTS}/gowun-batang-latin-700-normal.woff2)}}"
    return css


BASE_CSS = """
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;overflow:hidden;background:#1a1714;color:#fff;font-family:PlexL,Plex,sans-serif}
.serif{font-family:GBL,GB,serif}
.ph{position:absolute;inset:0;background-size:cover;background-position:center}
.credit{position:absolute;font-size:17px;letter-spacing:.02em;opacity:.78;color:#fff;text-shadow:0 1px 4px rgba(0,0,0,.6)}
.glass{background:rgba(20,18,16,.34);backdrop-filter:blur(16px) saturate(1.2);-webkit-backdrop-filter:blur(16px) saturate(1.2);border:1px solid rgba(255,255,255,.18)}
.chip{display:inline-flex;align-items:center;gap:10px;background:rgba(255,255,255,.18);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border:1.5px solid rgba(255,255,255,.45);border-radius:40px;font-weight:600;letter-spacing:-.01em}
.kw{color:#FFD98A}
"""


def cover(d, p):
    return f"""
<div class="ph" style="background-image:url({p['img']}/{d['img']})"></div>
<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(20,16,12,.05) 30%,rgba(20,16,12,.85) 100%)"></div>
<div style="position:absolute;top:56px;left:64px;right:64px;display:flex;justify-content:space-between;font-weight:600;font-size:24px;letter-spacing:.12em">
  <span>{p['issue']}</span><span>{p['handle']}</span></div>
<div style="position:absolute;left:64px;right:64px;bottom:120px">
  <div class="chip" style="font-size:26px;padding:10px 24px;margin-bottom:34px">{d['badge']}</div>
  <div class="serif" style="font-weight:700;font-size:104px;line-height:1.18;letter-spacing:-.01em">{d['title']}</div>
  <div style="margin-top:26px;font-size:34px;font-weight:400;letter-spacing:-.02em;opacity:.92">{d['sub']}</div>
</div>
<div class="credit" style="right:64px;bottom:44px">photo · {d['credit']}</div>
"""


def place(d, p):
    """배경 = 상호명이 보이는 외관, 위쪽에 음식 사진을 오려 붙인 느낌으로 작게 배치"""
    pics = d.get("pics", [])
    n = len(pics)
    size = d.get("pics_size") or {1: 340, 2: 330, 3: 280}.get(n, 300)
    top0 = d.get("pics_top", 150)
    gap = 36 if n == 3 else 0
    if n == 2:  # 좌우로 벌려서 배치
        xs = [96, 1080 - 96 - size]
    else:
        total = n * size + (n - 1) * gap
        start = (1080 - total) // 2
        xs = [start + i * (size + gap) for i in range(n)]
    tops = [top0 + (i % 2) * 40 if n == 2 else top0 for i in range(n)]
    cards = "".join(
        f'<div style="position:absolute;left:{x}px;top:{t}px;width:{size}px">'
        f'<div style="width:{size}px;height:{size}px;background:url({p['img']}/{img}) center/cover;'
        f'box-shadow:0 14px 34px rgba(0,0,0,.45),0 2px 6px rgba(0,0,0,.3)"></div>'
        f'<div style="text-align:center;margin-top:12px"><span style="background:rgba(0,0,0,.55);font-size:19px;font-weight:600;padding:4px 12px;border-radius:6px">{lbl}</span></div></div>'
        for (img, lbl), x, t in zip(pics, xs, tops))
    tags = "".join(f'<span style="background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.28);border-radius:30px;padding:5px 14px;margin-right:8px">{t}</span>' for t in d.get("tags", []))
    return f"""
<div class="ph" style="background-image:url({p['img']}/{d['bg']});background-position:{d.get('bg_pos','center')};{MIXF if p.get('style')=='mix' else 'filter:saturate(.8) brightness(.82) contrast(1.05)'}"></div>
<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.25) 0%,rgba(0,0,0,0) 30%,rgba(0,0,0,0) 50%,rgba(0,0,0,.72) 100%)"></div>
{cards}
<div style="position:absolute;left:72px;right:72px;bottom:120px;text-shadow:0 2px 10px rgba(0,0,0,.45)">
  <div style="font-size:24px;font-weight:600;opacity:.9">{d['no']:02d}</div>
  <div style="display:flex;align-items:baseline;gap:14px;margin-top:2px;flex-wrap:wrap">
    <span style="font-size:60px;font-weight:700;letter-spacing:-.04em;line-height:1.1">{d['name']}</span>
    <span style="font-size:26px;font-weight:500;letter-spacing:-.02em;opacity:.92">| {d['near']}</span>
  </div>
  <div style="margin-top:22px;font-size:27px;font-weight:400;letter-spacing:-.025em;line-height:1.55">{d['line']}<br>{d['sub']}</div>
  <div style="margin-top:20px;font-size:19px;font-weight:500">{tags}</div>
</div>
<div style="position:absolute;left:0;right:0;bottom:48px;text-align:center;font-size:24px;font-weight:700;letter-spacing:.04em;opacity:.9">{p['handle'].lstrip('@')}</div>
<div class="credit" style="left:40px;top:44px">photo · {d['credit']}</div>
"""


def outro(d, p):
    rows = "".join(
        f'<div style="display:flex;gap:26px;padding:22px 0;border-bottom:1px solid rgba(255,255,255,.25)">'
        f'<span class="serif" style="font-weight:700;width:60px;color:#E8C27A">{i+1:02d}</span>'
        f'<span style="font-weight:600;width:330px">{n}</span><span style="opacity:.8">{a}</span></div>'
        for i, (n, a) in enumerate(d["list"]))
    cta = d.get("cta") or f"댓글에 <b style='color:#E8C27A'>'{p['keyword']}'</b> 남기면<br>{len(d['list'])}곳 지도 + 주차 정보를 DM으로 보내드려요 📩"
    return f"""
<div class="ph" style="background-image:url({p['img']}/{d['img']});{MIXF if p.get('style')=='mix' else ''}"></div>
<div style="position:absolute;inset:0;background:rgba(24,19,15,.72)"></div>
<div style="position:absolute;left:72px;right:72px;top:150px">
  <div class="serif" style="font-weight:700;font-size:72px;line-height:1.25">{d['title']}</div>
  <div style="margin-top:60px;font-size:30px">{rows}</div>
  <div style="margin-top:70px;font-size:30px;line-height:1.6;opacity:.95">{cta}</div>
  <div style="margin-top:28px;font-size:30px;font-weight:700;color:#E8C27A">{p['handle']}</div>
</div>
<div class="credit" style="right:64px;bottom:48px">photo · {d['credit']}</div>
"""


def notice(d, p):
    """사진 없는 소식 카드 (예고·새 소식). 트리는 CSS로 직접 그림 → 저작권 걱정 없음"""
    import random
    random.seed(d.get("no", 0))
    lights = "".join(
        f'<div style="position:absolute;left:{x}px;top:{y}px;width:{r}px;height:{r}px;border-radius:50%;background:{c};box-shadow:0 0 {r*3}px {c}"></div>'
        for x, y, r, c in [(540 + random.randint(-int((yy-170)*0.55), int((yy-170)*0.55)), yy, random.choice([8, 10, 12]),
                            random.choice(["#FFD98A", "#FFF3C4", "#FF8A8A", "#9EE6B8"])) for yy in [random.randint(230, 760) for _ in range(46)]])
    tags = "".join(f'<span style="background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.28);border-radius:30px;padding:5px 14px;margin-right:8px">{t}</span>' for t in d.get("tags", []))
    return f"""
<div style="position:absolute;inset:0;background:radial-gradient(ellipse at 50% 35%,#21345c 0%,#0e1830 55%,#070c1a 100%)"></div>
<div style="position:absolute;inset:0;background-image:radial-gradient(#ffffff55 1px,transparent 1.5px);background-size:60px 60px;opacity:.35"></div>
<div style="position:absolute;left:540px;top:150px;transform:translateX(-50%);font-size:70px;filter:drop-shadow(0 0 18px #FFD98A)">⭐</div>
<div style="position:absolute;left:0;right:0;top:220px;height:560px;background:linear-gradient(180deg,#2f7a55,#1d5a3d);clip-path:polygon(50% 0,72% 38%,64% 38%,82% 70%,72% 70%,92% 100%,8% 100%,28% 70%,18% 70%,36% 38%,28% 38%)"></div>
<div style="position:absolute;left:510px;top:780px;width:60px;height:60px;background:#5b3a24"></div>
{lights}
<div style="position:absolute;left:72px;top:72px" class="chip"><span style="font-size:24px;padding:8px 20px">{d['badge']}</span></div>
<div class="credit" style="right:40px;top:44px">{d['credit']}</div>
<div style="position:absolute;left:72px;right:72px;bottom:120px;text-shadow:0 2px 10px rgba(0,0,0,.45)">
  <div style="font-size:24px;font-weight:600;opacity:.9">{d['no']:02d}</div>
  <div style="display:flex;align-items:baseline;gap:14px;margin-top:2px;flex-wrap:wrap">
    <span style="font-size:60px;font-weight:700;letter-spacing:-.04em;line-height:1.1">{d['name']}</span>
    <span style="font-size:26px;font-weight:500;letter-spacing:-.02em;opacity:.92">| {d['near']}</span>
  </div>
  <div style="margin-top:22px;font-size:27px;font-weight:400;letter-spacing:-.025em;line-height:1.55">{d['line']}<br>{d['sub']}</div>
  <div style="margin-top:20px;font-size:19px;font-weight:500">{tags}</div>
</div>
<div style="position:absolute;left:0;right:0;bottom:48px;text-align:center;font-size:24px;font-weight:700;letter-spacing:.04em;opacity:.9">{p['handle'].lstrip('@')}</div>
"""



MIXF = "filter:saturate(.7) contrast(.93) brightness(.9) sepia(.08)"

# ───────── 잔잔한(calm) 스타일: 사진 위주, 작은 글씨, 차분한 색감 ─────────
FILM = "filter:saturate(.78) contrast(.94) brightness(1.03) sepia(.06)"


def calm_cover(d, p):
    return f"""
<div class="ph" style="background-image:url({p['img']}/{d['img']});background-position:{d.get('bg_pos','center')};{FILM}"></div>
<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 55%,rgba(0,0,0,.38) 100%)"></div>
<div style="position:absolute;left:64px;right:64px;bottom:96px;color:#fff;text-shadow:0 1px 8px rgba(0,0,0,.25)">
  <div style="font-size:56px;font-weight:600;letter-spacing:-.03em;line-height:1.35">{d['title']}</div>
</div>
<div style="position:absolute;right:40px;bottom:36px;font-size:17px;opacity:.75;color:#fff">{d['credit']}</div>
"""


def calm_place(d, p):
    return f"""
<div class="ph" style="background-image:url({p['img']}/{d['bg']});background-position:{d.get('bg_pos','center')};{FILM}"></div>
<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 62%,rgba(0,0,0,.42) 100%)"></div>
<div style="position:absolute;left:64px;right:64px;bottom:76px;color:#fff;text-shadow:0 1px 8px rgba(0,0,0,.25)">
  <div style="font-size:48px;font-weight:600;letter-spacing:-.03em">{d['name']}</div>
  <div style="font-size:28px;font-weight:400;opacity:.95;margin-top:14px;letter-spacing:-.015em;line-height:1.55">{d['line']}<br>{d['near']}</div>
</div>
<div style="position:absolute;right:40px;top:36px;font-size:17px;opacity:.75;color:#fff;text-shadow:0 1px 4px rgba(0,0,0,.4)">{d['credit']}</div>
"""


def calm_outro(d, p):
    rows = "".join(
        f'<div style="display:flex;padding:24px 0;border-bottom:1px solid rgba(60,50,40,.14)">'
        f'<span style="width:64px;opacity:.45">{i+1:02d}</span><span style="flex:1">{n}</span><span style="opacity:.55">{a}</span></div>'
        for i, (n, a) in enumerate(d["list"]))
    kw = p.get('keyword', '')
    return f"""
<div style="position:absolute;inset:0;background:#F2EEE7"></div>
<div style="position:absolute;left:88px;right:88px;top:150px;color:#3b342d">
  <div style="font-size:52px;font-weight:600;letter-spacing:-.03em;line-height:1.35">{d['title']}</div>
  <div style="margin-top:72px;font-size:30px;font-weight:400;letter-spacing:-.015em">{rows}</div>
  <div style="margin-top:80px;font-size:28px;line-height:1.7;opacity:.75">댓글에 '{kw}' 남겨주시면<br>지도와 주차 정보를 보내드려요</div>
  <div style="margin-top:28px;font-size:24px;letter-spacing:.05em;opacity:.55">{p['handle']}</div>
</div>
"""


CALM = {"cover": calm_cover, "place": calm_place, "outro": calm_outro, "notice": calm_place}

KIND = {"cover": cover, "place": place, "outro": outro, "notice": notice}


def main(post_dir):
    post_dir = Path(post_dir).resolve()
    p = json.loads((post_dir / "post.json").read_text(encoding="utf-8"))
    p["img"] = (post_dir / "images").as_uri()
    out = post_dir / "out"
    out.mkdir(exist_ok=True)
    css = font_css() + BASE_CSS
    n = len(p["slides"])
    for i, s in enumerate(p["slides"], 1):
        html = f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{(CALM if p.get('style')=='calm' or (p.get('style')=='mix' and s['kind']=='cover') else KIND)[s['kind']](s, p)}</body></html>"
        (out / f"slide{i:02d}.html").write_text(html, encoding="utf-8")
    subprocess.run(["node", str(ROOT / "tools" / "shot.js"), str(out), str(n)], check=True)
    # 인스타그램 API는 JPEG만 받음
    from PIL import Image
    for i in range(1, n + 1):
        Image.open(out / f"slide{i:02d}.png").convert("RGB").save(out / f"slide{i:02d}.jpg", quality=92)
    (out / "caption.txt").write_text(p["caption"], encoding="utf-8")
    if p.get("dm"):  # 매니챗에 붙여넣을 DM 문구
        (out / "manychat_dm.txt").write_text(p["dm"]["message"], encoding="utf-8")
    if p.get("captions_multi"):  # 인스타 '여러 캡션'용 (사진별 캡션)
        (out / "captions_multi.txt").write_text("".join(
            f"━━━━━━━━ {i}장 캡션 ━━━━━━━━\n{c}\n\n" for i, c in enumerate(p["captions_multi"], 1)), encoding="utf-8")
    print(f"{n}장 렌더링 완료 → {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "content/2026-11-w5")
