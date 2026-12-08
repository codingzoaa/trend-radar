# Trend Radar
공개 정적 웹사이트 및 클라우드 YouTube 검색 수집기. 마켓노트와 분리.
- Settings > Secrets and variables > Actions > New repository secret: YOUTUBE_API_KEY (실제 키는 공개 금지)
- Settings > Pages > Source: GitHub Actions.
- Actions > Trend Radar > Run workflow. collect=false는 초기 빈 화면만 배포(최초 1회에만 사용); true는 수집 후 성공 시 배포.
- 매일 09:00 / 18:00 KST 예정(실행 지연 가능). 실행당 최대 40회 search.list, 2회 80회. 프로젝트 실제 할당량 확인.
- 실패하면 배포하지 않아 직전 사이트 보존. 원본 API 응답 및 인증 정보는 저장소에 커밋하지 않음. 게시 데이터는 공개 영상 메타데이터 표본.
- python -m unittest -v 실행. 로컬은 python -m http.server 8000 --directory site.
- 이 버전은 고정 20개 소재의 영어/한국어 제목 검색만 비교. 실제 조회수 증가, 전체 시장 수요, 시청자 국적, 정확한 Shorts 여부 미확인. Reddit/X/Agent-Reach 로그인 세션 미연동. 북마크는 기기별 저장.
- YouTube API 정책 및 보존/갱신 요건을 준수. 자동 갱신 중단 시 오래된 데이터는 재검토 및 삭제.
