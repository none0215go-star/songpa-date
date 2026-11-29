# @songpa.date 자동화

송파 신상 카페·맛집 카드뉴스를 **찾고 → 만들고 → 올리고 → 댓글에 자동 DM**까지 하는 도구 모음.

```
[월 09시 자동] tools/collect.py        네이버 블로그 최신글 → 이번 주 신상 후보 candidates/날짜.md
      ↓ 사람(또는 Claude)이 5곳 고르기 → content/<주차>/post.json + images/
[Claude 세션]   tools/render.py         카드뉴스 7장 (1080×1350 JPG) + 캡션 → out/ 만 저장소에 커밋
      ↓ 확인 후 post.json 에 "approved": true, "publish_at": "2026-12-04T19:00:00+09:00"
[예약시간 자동] tools/publish.py --due  인스타그램 캐러셀 게시
      ↓
[24시간 자동]  autodm/app.py           댓글에 '지도'·'주차' → DM으로 지도+주차 정보 + 대댓글
```

## 폴더
| 경로 | 내용 |
|---|---|
| `content/2026-11-w5/post.json` | 카드 문구, 캡션, 댓글 키워드, DM 내용 (매주 이 파일만 새로 만들면 됨) |
| `content/2026-11-w5/images/` | 카드에 쓸 사진 |
| `content/2026-11-w5/out/` | 완성된 카드 `slide01~07.jpg`, `caption.txt` |
| `tools/collect.py` | 신상 후보 수집 |
| `tools/render.py` | 카드 렌더링 |
| `tools/publish.py` | 인스타 자동 게시 |
| `autodm/app.py` | 댓글 → 자동 DM 서버 |
| `.github/workflows/` | 매주 수집 / 렌더링 / 예약 게시 자동 실행 |

---

## 댓글 자동 DM: 두 가지 방법

### A. 매니챗(ManyChat) — 코딩 없이 10분, 지금 바로 추천
Meta 공식 파트너라 앱 심사가 필요 없어요.
1. manychat.com 가입 → **Instagram 연결** (프로페셔널 계정 필요)
2. Automation → **New Automation** → 트리거 **"User comments on your Post or Reel"**
3. 게시물: *Any post* (또는 해당 게시물) / 키워드: `지도`, `주차`, `정보`
4. **Reply to comment** 켜기 → 문구 3개 (post.json 의 `public_replies` 복사)
5. **Send DM** → 메시지에 post.json 의 `dm.message` 복사 → Publish
6. 매주 새 게시물 올릴 때 DM 내용만 이번 주 것으로 교체

### B. 직접 서버 (`autodm/app.py`) — 무료, 매주 DM 내용 자동 교체
post.json 만 만들면 게시물별로 맞는 DM을 알아서 보내요. 아래 "1회 설정"의 3~5단계가 필요해요.

---

## 1회 설정

### 1) 인스타 계정
- 설정 → 계정 유형 및 도구 → **프로페셔널 계정(크리에이터)** 으로 전환

### 2) GitHub 저장소 (자동 실행 + 이미지 공개 주소)
1. github.com 에서 **공개(Public)** 저장소 `songpa-date` 생성 → 이 폴더 업로드
2. Settings → Secrets and variables → Actions
   - **Secrets**: `IG_USER_ID`, `IG_ACCESS_TOKEN`
   - **Variables**: `PUBLIC_BASE_URL` = `https://raw.githubusercontent.com/<아이디>/songpa-date/main`
3. Actions 탭에서 워크플로 사용 허용

### 3) Meta 개발자 앱 (자동 게시 + 자동 DM용)
1. developers.facebook.com → 앱 만들기 → 유형 **비즈니스** → 제품 **Instagram** 추가
2. **API setup with Instagram login** → `@songpa.date` 로그인 연결
3. 권한: `instagram_business_basic`, `instagram_business_content_publish`,
   `instagram_business_manage_comments`, `instagram_business_manage_messages`
4. **Generate token** → 장기 토큰(60일) 복사 → GitHub Secret `IG_ACCESS_TOKEN`
   - 같은 화면의 인스타 계정 ID → `IG_USER_ID`
   - 50일마다 `python3 tools/refresh_token.py` 로 연장
5. 앱 설정 → 기본 설정의 **앱 시크릿** → `APP_SECRET`
6. 다른 사람 댓글 알림을 받으려면 앱을 **Live 모드**로 전환 → 개인정보처리방침 URL에 `https://github.com/<아이디>/songpa-date/blob/main/PRIVACY.md` 입력

### 4) 자동 DM 서버 띄우기 (Render.com 무료)
1. render.com 가입 → **New → Blueprint** → GitHub 저장소 선택 (`render.yaml` 자동 인식)
2. 환경변수 4개 입력: `IG_USER_ID`, `IG_ACCESS_TOKEN`, `APP_SECRET`, `VERIFY_TOKEN`
3. 생성된 주소 예: `https://songpa-date-autodm.onrender.com`

### 5) 웹훅 연결
Meta 앱 → Instagram → **Webhooks**
- Callback URL: `https://songpa-date-autodm.onrender.com/webhook`
- Verify token: `VERIFY_TOKEN` 과 같은 값
- 구독 필드: **comments** ✅

> 무료 서버는 15분 동안 요청이 없으면 잠들어요. 첫 댓글은 DM이 30초쯤 늦을 수 있어요.

---

## 매주 하는 일 (5분)
1. 월요일에 생성된 `candidates/날짜.md` 확인 → 5곳 고르기
2. `content/2026-11-w5` 폴더를 복사해 새 주차 폴더를 만들고 `post.json`·`images/` 교체
   (Claude에게 "이번 주 후보로 post.json 만들어줘" 라고 하면 됨)
3. 푸시 → 자동 렌더링된 `out/slide*.jpg` 확인
4. `post.json` 에 `"approved": true`, `"publish_at": "...+09:00"` 추가 → 푸시 → 예약 시간에 자동 게시
5. (선택) 앱에서 게시물 → 수정 → **음악 추가** (API로는 음악을 넣을 수 없음)

## 로컬에서 테스트
```bash
pip install -r requirements.txt && npm i playwright
python3 tools/collect.py                                   # 후보 수집
python3 tools/render.py content/2026-11-w5                 # 카드 만들기
python3 tools/publish.py content/2026-11-w5 --dry-run      # 게시 요청 미리보기
DRY_RUN=1 python3 autodm/app.py                            # DM 서버 (발송 없이 로그만)
```

## 주의
- **사진 저작권**: `images/` 사진은 네이버 블로거들의 저작물이에요. 게시 전에 허락을 받거나 직접 찍은 사진으로 바꾸세요. 출처는 카드에 표기돼요.
- 네이버 검색 결과 HTML 구조가 바뀌면 `collect.py` 를 수정해야 할 수 있어요.
- DM(Private Reply)은 **댓글 1개당 1번, 댓글 후 7일 이내**만 보낼 수 있어요 (인스타 정책).
- 인스타 API 게시는 하루 최대 50개, 이미지는 JPEG만 가능해요.
