# Trend Radar V2
개인용 공개 정적 대시보드. 마켓노트와 분리. 데이터와 결과는 공개 Pages에 게시됩니다.
## 기본 설정
- GitHub Actions secret: YOUTUBE_API_KEY (기존 사용).
- Settings > Pages > Source: GitHub Actions.
- 자동 갱신: 매시간 UTC 17분 (KST 17분), 실제 지연 가능. 09시/18시 KST 전체 검색, 초기 V2 1회 전체 검색. Actions > Trend Radar > Run workflow 수동 실행 가능. full_search 선택 시 전체 검색 요청(예산 제한 적용).
- 전체 검색 44회(고정 20개 한영 검색 40회, 4개 지역 무검색어 발굴 4회), 하루 기록 90회 상한. 실패한 요청 또는 다른 API 클라이언트 호출은 기록되지 않을 수 있으므로 공급자 프로젝트 할당량을 확인.
- 국가별 mostPopular는 미국/한국/일본/영국과 음악/게임/엔터테인먼트 카테고리별 원본 차트이며 미지원 차트는 오류로 표기.
- 180초 이하 최근 영상 후보는 Shorts 확정이 아니며, 지역은 해당 국가에서 볼 수 있는 검색 결과이지 실제 시청자 국적이 아님.
- 이전 공개 보고서를 불러와 원본 영상별 조회수 관측 이력과 Google Trends 관측 날짜를 최대 28일 유지. 수집 성공 시 갱신하고 실패 시 직전 배포 보존. 이력은 전용 DB가 아닌 Pages 최신 보고서에 있으므로 장기 아카이브 보장 없음. 날짜별 트렌드는 Google Trends 표본이며 연속 유행 기간이 아님. 오래된 데이터가 남지 않도록 정상 갱신/삭제 여부 확인.
## 선택 설정 (기본 OFF)
- YouTube 추가 분석 약관에 실제로 동의하고 사용 사례 허용 확인 후 Actions repository variable YOUTUBE_DERIVED_APPROVED=1. [추가 정책](https://developers.google.com/youtube/terms/derived-metrics-policy). 자체 계산 지표는 공식 수치와 구별. 미승인 상태는 원본 조회수/구독자 수와 이력만 표시.
- Reddit은 Agent-Reach 공개 검색만 운영. 공식 API 인증 정보 및 승인 변수는 자동 실행에 전달하지 않음. Google Trends 최신 검색어를 검색 힌트로 활용하고 게시 시각을 검증. 실제 최신성이나 인기도는 공개 검색 공급자의 데이터에 의존.
- Google Trends RSS는 지역별 공개 피드. HTTP 오류 및 결측은 별도 상태.
- Reddit 공개 검색(Agent-Reach)은 매일 09:17·18:17 KST 및 수동/배포 실행에 수집. X 수집과 표시 제거. 종합 TOP20에는 Reddit 최대 4개 우선 배치(복수 출처 언급 우선); 게시 시각·인기 지표가 불명확한 경우 검색 후보로 표시. 공식 Reddit API는 승인된 키가 설정된 경우만 사용.
## 검증
python -m unittest -v, node --check site/v2.js. 로컬은 python -m http.server 8000 --directory site.

### 국내 3.0
global_top.py 실행 시 korea.py가 공개 목록과 RSS의 제목·링크만 kr.json으로 저장한다. 이전 Pages의 24시간 내 관측 자료를 최대 48회 보관한다. 크롤링 허용 여부를 매 실행 확인하며 접근 실패한 목록은 미수집으로 표시한다. 나열 순서는 출처별 목록 순서로 실제 조회수 순위와 다를 수 있다.
국내 추천은 출처 추가당 25점, 목록 상위 최대 20점, 최근 비교 순위 상승 최대 30점, Google 등장 8점을 활용한다. 제목 단어가 두 개 이상이고 긴 쪽 단어 수의 55% 이상 겹치면 묶는다. 선점 후보는 표본 기반이며 전체 영상 수를 의미하지 않는다.
