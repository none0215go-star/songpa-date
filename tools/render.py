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
    total = sum(1 for s in p["slides"] if s["kind"] == "place")
    tags = "".join(f'<span style="background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.22);border-radius:30px;padding:6px 16px;margin-right:8px">{t}</span>' for t in d["tags"])
    info = "".join(
        f'<div style="display:grid;grid-template-columns:88px 1fr;align-items:baseline;margin-bottom:10px">'
        f'<span style="font-size:18px;font-weight:600;letter-spacing:.1em;opacity:.6">{k}</span>'
        f'<span style="font-size:23px;font-weight:400;letter-spacing:-.015em;line-height:1.5">{v}</span></div>'
        for k, v in d["info"])
    return f"""
<div class="ph" style="background-image:url({p['img']}/{d['img']})"></div>
<div style="position:absolute;left:0;right:0;bottom:0;height:600px;background:linear-gradient(180deg,rgba(0,0,0,0),rgba(0,0,0,.38))"></div>
<div class="credit" style="right:32px;top:32px">photo · {d['credit']}</div>
<div class="glass" style="position:absolute;left:40px;right:40px;bottom:40px;padding:36px 44px 34px;border-radius:26px">
  <div style="display:flex;justify-content:space-between;align-items:center">
    <span style="font-size:18px;font-weight:600;letter-spacing:.18em;opacity:.72">{d['no']:02d} / {total:02d} &nbsp;—&nbsp; {d['en'].upper()}</span>
  </div>
  <div style="font-size:58px;font-weight:700;letter-spacing:-.035em;line-height:1.15;margin-top:14px">{d['name']}</div>
  <div style="font-size:27px;font-weight:500;letter-spacing:-.02em;line-height:1.45;opacity:.88;margin-top:10px">{d['line']}</div>
  <div style="height:1px;background:rgba(255,255,255,.24);margin:24px 0 20px"></div>
  {info}
  <div style="margin-top:20px;font-size:19px;font-weight:500;letter-spacing:-.01em">{tags}</div>
</div>
"""


def outro(d, p):
    rows = "".join(
        f'<div style="display:flex;gap:26px;padding:22px 0;border-bottom:1px solid rgba(255,255,255,.25)">'
        f'<span class="serif" style="font-weight:700;width:60px;color:#E8C27A">{i+1:02d}</span>'
        f'<span style="font-weight:600;width:330px">{n}</span><span style="opacity:.8">{a}</span></div>'
        for i, (n, a) in enumerate(d["list"]))
    cta = d.get("cta") or f"댓글에 <b style='color:#E8C27A'>'{p['keyword']}'</b> 남기면<br>5곳 지도 + 주차 정보를 DM으로 보내드려요 📩"
    return f"""
<div class="ph" style="background-image:url({p['img']}/{d['img']})"></div>
<div style="position:absolute;inset:0;background:rgba(24,19,15,.72)"></div>
<div style="position:absolute;left:72px;right:72px;top:150px">
  <div class="serif" style="font-weight:700;font-size:72px;line-height:1.25">{d['title']}</div>
  <div style="margin-top:60px;font-size:30px">{rows}</div>
  <div style="margin-top:70px;font-size:30px;line-height:1.6;opacity:.95">{cta}</div>
  <div style="margin-top:28px;font-size:30px;font-weight:700;color:#E8C27A">{p['handle']}</div>
</div>
<div class="credit" style="right:64px;bottom:48px">photo · {d['credit']}</div>
"""


KIND = {"cover": cover, "place": place, "outro": outro}


def main(post_dir):
    post_dir = Path(post_dir).resolve()
    p = json.loads((post_dir / "post.json").read_text(encoding="utf-8"))
    p["img"] = (post_dir / "images").as_uri()
    out = post_dir / "out"
    out.mkdir(exist_ok=True)
    css = font_css() + BASE_CSS
    n = len(p["slides"])
    for i, s in enumerate(p["slides"], 1):
        html = f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{KIND[s['kind']](s, p)}</body></html>"
        (out / f"slide{i:02d}.html").write_text(html, encoding="utf-8")
    subprocess.run(["node", str(ROOT / "tools" / "shot.js"), str(out), str(n)], check=True)
    # 인스타그램 API는 JPEG만 받음
    from PIL import Image
    for i in range(1, n + 1):
        Image.open(out / f"slide{i:02d}.png").convert("RGB").save(out / f"slide{i:02d}.jpg", quality=92)
    (out / "caption.txt").write_text(p["caption"], encoding="utf-8")
    print(f"{n}장 렌더링 완료 → {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "content/2026-11-w5")
