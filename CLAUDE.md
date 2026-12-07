# GOAT STOCK(고트스톡) 작업 규칙 — Claude용

## 일하는 순서 (보리스 체르니 4원칙, 2026-12-07 회장님 지시)
1. 고치기 전 → 먼저 질문: 관련 코드를 읽고 원인을 확인한 뒤 고친다. 추측으로 고치지 않는다.
2. 만들기 전 → 계획부터: 새 기능·큰 수정은 3~5줄 계획을 먼저 보고하고 승인 뒤 만든다.
3. 자주 쓰는 명령은 이 파일에 적는다(아래).
4. 여러 작업은 세션을 나눠 맡긴다(한 세션에 한 주제).
- 최소 코드(ponytail): 필요한 것만, 추가보다 삭제. 입력 검증·오류 처리·보안은 줄이지 않는다.
- 토큰 최소화: 필요한 파일·줄만 읽기, 긴 출력 금지.

## 금지
- 운영 배포(main 푸시는 곧 배포)·결제·삭제·외부 발송·비밀번호 입력은 회장님 승인 후에만.
- 파일에 비밀번호·키·계좌·개인정보·내부 주소 금지. .env 읽기·출력 금지.
- 매매 신호는 참고용·수익 보장 없음 명시. 주문·계좌 연결 기능 금지.

## 자주 쓰는 명령
- 회귀 시험(배포 전 필수, '== 배포 가능' 확인): `bash tools/qa/run_all.sh`
- 빠른 기능 시험: `cd tools/qa && node ftest.js && node ftest5.js`
- 배포할 때 캐시 버전 올리기: sw.js의 `const C="goat-vYYYYMMDDx-dYYYYMMDDm"` 변경
- 푸시 전: `git pull --rebase` (PC가 자료 커밋을 올림. sw.js 충돌은 C 줄 하나만 남김)
- 워크플로 수동 실행: `gh api -X POST repos/goatstock/kospi-radar/actions/workflows/<이름>.yml/dispatches -f ref=main`
- 감시 결과 보기: `gh run list -w watch.yml -L 3`

## 구조 요약
- 웹: Cloudflare Worker goatstock-web(D1) ← tools/web-worker.js, 대시보드에 붙여넣어 배포
- 시세 중계: goatstock-live ← tools/live-worker.js (서비스 바인딩 전용)
- 앱 파일 업로드: main 푸시 → sync.yml → tools/deploy/upload.js (index.html 등 + data/ + static/)
- 분석 자료(data/KR·US): 회장님 PC 레이더 프로그램이 커밋(PC 꺼지면 멈춤)
- 지수 일봉(static/idx_hist.json): sector.yml이 서버에서 수집
