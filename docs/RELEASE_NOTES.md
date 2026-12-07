# 1.3.1 preview — Windows T3 0.1.14 compatibility

T3 업데이트 후 Codex 대화 자동 갱신이 멈추는 문제를 해결했습니다. 기존 도구는 T3 0.1.9의 DB 구조만 지원했으며, 이번 Windows 버전은 **T3 0.1.14 / 마이그레이션 130**을 추가로 지원합니다. 검증되지 않은 DB 구조에 대한 쓰기 차단은 유지합니다.

1. 아래 **T3-Codex-AutoSync-Windows.zip**을 내려받아 압축을 풉니다.
2. **Install.cmd**를 다시 실행합니다. 직접 지정한 설치·데이터 경로가 있다면 기존 경로를 사용하세요.
3. Codex의 최종 답변이 끝난 뒤 T3를 완전히 종료하고 **T3 Code (Auto Sync)**로 실행합니다.

새 대화 가져오기, 기존 대화 추가 답변, 중복 방지, 검색 색인·항목 수, 백업 및 트랜잭션 롤백을 검사했습니다. 공식 Windows T3 서버의 재시작 후 CLI 조회도 검증합니다. [검증 범위](https://github.com/IEDGEI/t3code-sync/blob/main/docs/VERIFICATION.md)를 확인하세요.

**이번 배포는 Windows용입니다.** Mac·Linux 다운로드는 [1.3.0 릴리스](https://github.com/IEDGEI/t3code-sync/releases/tag/v1.3.0-preview)에 있으며, 해당 패키지의 검증 대상은 T3 0.1.9입니다.

---

Adds a separately verified T3 0.1.14 / migration-130 compatibility profile while preserving 0.1.9 support. The updater now validates timeline-count and search triggers as part of the latest schema fingerprint, with a second check inside the write transaction.

Download the Windows ZIP, rerun `Install.cmd` using your existing custom paths if applicable, then fully quit and reopen T3 through Auto Sync after Codex finishes replying. Python 3.9+ and Node.js 24.15+ with SQLite FTS5 are the tested runtimes. The installer does not download dependencies. Published Mac/Linux packages remain at 1.3.0; native 0.1.14 validation in this update covers Windows only.
