"""인스타 장기 토큰(60일) 연장. 50일마다 한 번 실행하면 됨.
사용법: IG_ACCESS_TOKEN=... python3 tools/refresh_token.py  → 새 토큰 출력"""
import os, requests
r = requests.get("https://graph.instagram.com/refresh_access_token",
                 params={"grant_type": "ig_refresh_token", "access_token": os.environ["IG_ACCESS_TOKEN"]}, timeout=20)
r.raise_for_status(); d = r.json()
print("새 토큰:", d["access_token"]); print("유효기간(초):", d.get("expires_in"))
